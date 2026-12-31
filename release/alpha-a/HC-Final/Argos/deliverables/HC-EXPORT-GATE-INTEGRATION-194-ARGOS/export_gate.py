"""Opt-in strict gate for a Godot export command; default mode is exact argv passthrough."""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import io
import json
import stat
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


TASK_ID = "HC-EXPORT-GATE-INTEGRATION-194"
OS189_SHA256 = "1d07ca5853d65d511cf40a775ec056dbaa5290b1862ffc066b2d3e164b2f8096"
PROFILE_SPECS = {
    "173": {
        "archive_sha256": "09b29b11f3093f6b9a4b30bf61117bc5b914aeddb61e28d383151351fa65aeaf",
        "member": "profiles/godot36-hc-canvas-no-freetype-173.py",
        "sha256": "93441a709180c5519a840e1ca6c3f593db7ba000122c34e531dfc3c0f783e821",
        "path": "profiles/godot36-hc-canvas-no-freetype-173.py",
        "regex": True,
    },
    "181": {
        "archive_sha256": "255cd73077666c39a60bf931c15564bc950edb8ef6dbaea9c6825245bdc5be8b",
        "member": "profiles/godot36-hc-canvas-no-regex-181.py",
        "sha256": "b413709e5f8726bf1c80dec5dda0bbed5b978fff82677cf600d2a4e4a46f9f7e",
        "path": "profiles/godot36-hc-canvas-no-regex-181.py",
        "regex": False,
    },
}
DEFAULT_OS189 = Path(
    "/home/busta/armazenamento/HD-NTFS/Horn-Compact/"
    "HC-GC-PROFILE-PREFLIGHT-189-1d07ca5853d65d51-3c7d435e.zip"
)
DEFAULT_PROFILE_BUNDLES = {
    "173": Path(
        "/home/busta/armazenamento/HD-NTFS/Horn-Compact/"
        "HC-GC-CANVAS-NO-FREETYPE-173-09b29b11f3093f6b-b8983537.zip"
    ),
    "181": Path(
        "/home/busta/armazenamento/HD-NTFS/Horn-Compact/"
        "HC-GC-CANVAS-NO-REGEX-181-255cd73077666c39-24662aeb.zip"
    ),
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_member(name: str) -> bool:
    path = PurePosixPath(name)
    return bool(name) and not path.is_absolute() and ".." not in path.parts and "\\" not in name and ":" not in name


def _read_local_regular_file(path: Path) -> bytes:
    raw_path = Path(path)
    if ".." in raw_path.parts or str(raw_path).startswith(("//", "\\\\")):
        raise ValueError("unsafe_local_input_path")
    path = raw_path.absolute()
    for parent in reversed(path.parents):
        try:
            if parent.is_symlink():
                raise ValueError("linked_local_input_path")
        except OSError as exc:
            raise ValueError("unreadable_local_input_path") from exc
    try:
        info = path.lstat()
    except OSError as exc:
        raise ValueError("local_input_missing") from exc
    if stat.S_ISLNK(info.st_mode):
        raise ValueError("linked_local_input_path")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("local_input_not_regular_file")
    return path.read_bytes()


def verified_bundle_members(path: Path, expected_bundle_sha256: str) -> dict[str, bytes]:
    """Verify a pinned ZIP and its complete evidence manifest before returning member bytes."""
    raw = _read_local_regular_file(path)
    if sha256(raw) != expected_bundle_sha256:
        raise ValueError("bundle_sha256_mismatch")
    with ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise ValueError("bundle_crc_failure")
        names = [item.filename for item in archive.infolist()]
        if len(names) != len(set(names)) or any(not _safe_member(name) for name in names):
            raise ValueError("unsafe_or_duplicate_bundle_member")
        if "EVIDENCE-MANIFEST.json" not in names:
            raise ValueError("evidence_manifest_missing")
        manifest = json.loads(archive.read("EVIDENCE-MANIFEST.json"))
        expected = manifest.get("files")
        actual = set(names) - {"EVIDENCE-MANIFEST.json"}
        if not isinstance(expected, dict) or set(expected) != actual:
            raise ValueError("evidence_manifest_member_set_mismatch")
        result: dict[str, bytes] = {}
        for name in sorted(expected):
            data = archive.read(name)
            record = expected[name]
            if len(data) != record.get("bytes") or sha256(data) != record.get("sha256"):
                raise ValueError("evidence_manifest_hash_mismatch:" + name)
            result[name] = data
        return result


def verified_profile_bytes(path: Path, profile: str) -> bytes:
    spec = PROFILE_SPECS[profile]
    raw = _read_local_regular_file(path)
    if sha256(raw) != spec["archive_sha256"]:
        raise ValueError("profile_bundle_sha256_mismatch")
    with ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise ValueError("profile_bundle_crc_failure")
        names = [item.filename for item in archive.infolist()]
        if len(names) != len(set(names)) or spec["member"] not in names:
            raise ValueError("profile_member_missing_or_duplicate")
        data = archive.read(spec["member"])
    if sha256(data) != spec["sha256"]:
        raise ValueError("profile_sha256_mismatch")
    return data


def _profile_assignments(data: bytes) -> dict[str, object]:
    tree = ast.parse(data.decode("utf-8-sig"))
    values: dict[str, object] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        try:
            values[node.targets[0].id] = ast.literal_eval(node.value)
        except (ValueError, TypeError):
            continue
    return values


class PreflightRuntime:
    """Load the pinned OS189 implementation in a self-cleaning temp tree."""

    def __init__(self, os189_bundle: Path, profile_bundle: Path, profile: str):
        if profile not in PROFILE_SPECS:
            raise ValueError("unsupported_profile")
        self.profile = profile
        self.os189_bundle = Path(os189_bundle)
        self.profile_bundle = Path(profile_bundle)
        self._temp: tempfile.TemporaryDirectory[str] | None = None
        self.module = None

    def __enter__(self) -> "PreflightRuntime":
        members = verified_bundle_members(self.os189_bundle, OS189_SHA256)
        profile_data = verified_profile_bytes(self.profile_bundle, self.profile)
        spec_data = PROFILE_SPECS[self.profile]
        values = _profile_assignments(profile_data)
        if values.get("module_freetype_enabled") != "no" or values.get("module_webp_enabled") != "no":
            raise ValueError("pinned_profile_policy_mismatch")
        if self.profile == "173" and "module_regex_enabled" in values:
            raise ValueError("pinned_profile_policy_mismatch")
        if self.profile == "181" and values.get("module_regex_enabled") != "no":
            raise ValueError("pinned_profile_policy_mismatch")

        self._temp = tempfile.TemporaryDirectory(prefix="hc-os194-preflight-")
        try:
            return self._load_staged_members(members, profile_data, spec_data)
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _load_staged_members(self, members: dict[str, bytes], profile_data: bytes, spec_data: dict) -> "PreflightRuntime":
        if self._temp is None:
            raise RuntimeError("preflight_temp_directory_not_started")
        root = Path(self._temp.name)
        for name, data in members.items():
            if name.startswith("tools/") and name.endswith(".py"):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        profile_path = root / spec_data["path"]
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_bytes(profile_data)
        script_path = root / "tools/preflight-hc-profile-export-189.py"
        module_spec = importlib.util.spec_from_file_location("hc_os189_preflight_194", script_path)
        if module_spec is None or module_spec.loader is None:
            raise ValueError("os189_import_failed")
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)

        def pinned_profile_policy(number: str):
            pinned = PROFILE_SPECS.get(number)
            if pinned is None or number != self.profile:
                raise ValueError("profile_not_pinned_for_this_run")
            current = (root / pinned["path"]).read_bytes()
            if sha256(current) != pinned["sha256"]:
                raise ValueError("profile_identity_mismatch")
            return (
                {"path": pinned["path"], "sha256": pinned["sha256"], "freetype": False, "regex": pinned["regex"]},
                module.GUARD.FONT | (set() if pinned["regex"] else module.GUARD.REGEX),
            )

        # OS189's original profile resolver loads OS163's SCons declarations.
        # The authorized bundles do not contain that full build closure, so this
        # run pins and validates the exact profile bytes and derives only the
        # capability subset recorded by OS186. No live SCons resolution is claimed.
        module.GUARD.profile_policy = pinned_profile_policy
        self.module = module
        return self

    def preflight(self, project: Path, certify: bool = True) -> dict:
        if self.module is None:
            raise RuntimeError("preflight_runtime_not_started")
        return self.module.preflight(Path(project), self.profile, certify=certify)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._temp is not None:
            self._temp.cleanup()
            self._temp = None


def _write_report(path: Path, report: dict) -> None:
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise ValueError("report_path_exists_or_is_link")
    if not path.parent.is_dir():
        raise ValueError("report_parent_missing")
    for parent in [path.parent, *path.parent.parents]:
        if parent.is_symlink():
            raise ValueError("report_path_contains_link")
    data = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(data)


def _strict_args(argv: list[str]):
    if "--" not in argv:
        raise ValueError("strict_mode_requires_command_separator")
    boundary = argv.index("--")
    gate_argv, command = argv[:boundary], argv[boundary + 1 :]
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--hc-strict", action="store_true")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--profile", choices=sorted(PROFILE_SPECS), required=True)
    parser.add_argument("--os189-bundle", type=Path, default=DEFAULT_OS189)
    parser.add_argument("--profile-bundle", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(gate_argv)
    if not args.hc_strict or not command:
        raise ValueError("strict_mode_requires_export_command")
    if args.profile_bundle is None:
        args.profile_bundle = DEFAULT_PROFILE_BUNDLES[args.profile]
    return args, command


def _looks_like_godot_cli(program: str) -> bool:
    name = Path(program).name.lower()
    if name.endswith(".exe"):
        name = name[:-4]
    return name == "godot" or name.startswith(("godot-", "godot_", "godot.")) or (
        name.startswith("godot") and len(name) > 5 and name[5].isdigit()
    )


def _project_binding(project: Path, command: list[str]) -> Path:
    """Bind the preflighted directory to Godot's --path or the child's cwd."""
    if not _looks_like_godot_cli(command[0]):
        raise ValueError("strict_mode_requires_direct_godot_cli")
    raw = Path(project)
    if ".." in raw.parts or str(raw).startswith(("//", "\\\\")):
        raise ValueError("unsafe_project_path")
    project_dir = raw.absolute()
    for parent in reversed(project_dir.parents):
        if parent.is_symlink():
            raise ValueError("linked_project_path")
    if project_dir.is_symlink():
        raise ValueError("linked_project_path")
    if not project_dir.is_dir():
        raise ValueError("project_directory_missing")
    project_dir = project_dir.resolve(strict=True)

    explicit_paths: list[str] = []
    index = 1
    while index < len(command):
        token = command[index]
        if token in ("--path", "-p"):
            if index + 1 >= len(command):
                raise ValueError("export_command_path_value_missing")
            explicit_paths.append(command[index + 1])
            index += 2
            continue
        if token.startswith("--path="):
            explicit_paths.append(token.split("=", 1)[1])
        elif token.startswith("-p="):
            explicit_paths.append(token.split("=", 1)[1])
        index += 1
    if len(explicit_paths) > 1:
        raise ValueError("export_command_has_multiple_project_paths")
    if explicit_paths:
        candidate = Path(explicit_paths[0])
        if not candidate.is_absolute():
            candidate = project_dir / candidate
        candidate = candidate.absolute()
        for parent in reversed(candidate.parents):
            if parent.is_symlink():
                raise ValueError("linked_export_command_project_path")
        if candidate.is_symlink() or not candidate.is_dir():
            raise ValueError("export_command_project_path_invalid")
        if candidate.resolve(strict=True) != project_dir:
            raise ValueError("export_command_project_path_mismatch")
    return project_dir


def run_export(argv: list[str], runner=subprocess.run, runtime_factory=PreflightRuntime) -> int:
    """No strict switch means exact argv passthrough; strict runs preflight first."""
    if not argv or argv[0] != "--hc-strict":
        return int(runner(argv, check=False).returncode)
    try:
        args, command = _strict_args(argv)
        report_path = args.report
        if report_path.exists() or report_path.is_symlink() or not report_path.parent.is_dir():
            raise ValueError("invalid_report_path")
        for parent in [report_path.parent, *report_path.parent.parents]:
            if parent.is_symlink():
                raise ValueError("invalid_report_path")
        result = None
        error = None
        project_cwd = None
        try:
            project_cwd = _project_binding(args.project, command)
            with runtime_factory(args.os189_bundle, args.profile_bundle, args.profile) as preflight:
                result = preflight.preflight(project_cwd, certify=True)
        except (OSError, ValueError, KeyError, UnicodeError, RuntimeError, zlib.error) as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
        status = result.get("status") if result else "error"
        rejected = bool(result and result.get("rejected"))
        unverified = bool(result and result.get("unverified"))
        if not error and status == "certified_subset" and not rejected and not unverified:
            gate_status, rc = "passed", None
        elif rejected or status == "rejected":
            gate_status, rc = "rejected", 1
        else:
            gate_status, rc = "indeterminate", 2
        report = {
            "format": "hc-export-gate/194",
            "task_id": TASK_ID,
            "mode": "strict",
            "profile": args.profile,
            "gate_status": gate_status,
            "preflight_status": status,
            "preflight": result,
            "error": error,
            "package_argv_count": len(command),
            "package_executable": Path(command[0]).name,
            "package_cwd": str(project_cwd) if project_cwd is not None else None,
            "package_command_started": gate_status == "passed",
            "package_exit_code": None,
            "package_error": None,
        }
        if gate_status == "passed":
            try:
                child = runner(command, check=False, cwd=project_cwd)
                report["package_exit_code"] = int(child.returncode)
                rc = int(child.returncode)
            except OSError as exc:
                report["package_command_started"] = False if isinstance(exc, (FileNotFoundError, PermissionError)) else "unknown"
                report["package_error"] = {"type": type(exc).__name__, "message": str(exc)}
                rc = 2
        _write_report(report_path, report)
        return int(rc)
    except (OSError, ValueError, SystemExit) as exc:
        if isinstance(exc, SystemExit):
            return int(exc.code) if isinstance(exc.code, int) else 2
        return 2


def main(argv: list[str] | None = None) -> int:
    return run_export(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
