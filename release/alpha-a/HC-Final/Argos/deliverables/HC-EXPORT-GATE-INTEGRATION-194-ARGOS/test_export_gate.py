"""Local regression tests for the opt-in export gate using the pinned OS189 fixtures."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import zlib
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("hc_export_gate_194", HERE / "export_gate.py")
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


def extracting_runner(calls: list[list[str]], returncode: int = 0, cwds: list | None = None):
    def run(command, check=False, cwd=None):
        calls.append(list(command))
        if cwds is not None:
            cwds.append(str(cwd) if cwd is not None else None)
        return SimpleNamespace(returncode=returncode)

    return run


def strict_args(project: Path, report: Path, profile: str = "181") -> list[str]:
    return [
        "--hc-strict",
        "--project",
        str(project),
        "--profile",
        profile,
        "--report",
        str(report),
        "--",
        "godot-export",
        "--path",
        str(project),
        "--headless",
        "--export-release",
        "Android",
        "res://build.apk",
    ]


class ExportGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(prefix="hc-os194-tests-")
        cls.root = Path(cls.temp.name)
        members = GATE.verified_bundle_members(GATE.DEFAULT_OS189, GATE.OS189_SHA256)
        prefix = "fixtures/hc-profile-export-preflight-189/"
        for name, data in members.items():
            if name.startswith(prefix):
                target = cls.root / name.removeprefix(prefix)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_default_path_is_exact_argv_passthrough(self):
        calls = []
        command = ["godot", "--hc-strict", "--headless", "--path", "game", "--export-release", "Android", "out.apk"]

        def forbidden_runtime(*args):
            raise AssertionError("default path must not run preflight")

        rc = GATE.run_export(command, runner=extracting_runner(calls, 17), runtime_factory=forbidden_runtime)
        self.assertEqual(rc, 17)
        self.assertEqual(calls, [command])

    def test_real_child_exit_code_is_returned(self):
        report = self.root / "child-exit-report.json"
        args = strict_args(self.root / "clean", report)
        child = self.root / "godot-test-child"
        child.write_text(f"#!{sys.executable}\nraise SystemExit(7)\n", encoding="utf-8")
        child.chmod(0o755)
        args[args.index("--") + 1 :] = [str(child), "--path", str(self.root / "clean")]
        rc = GATE.run_export(args)
        self.assertEqual(rc, 7)
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(audit["package_command_started"])
        self.assertEqual(audit["package_exit_code"], 7)

    def test_missing_export_command_is_reported_after_gate(self):
        report = self.root / "missing-command-report.json"
        args = strict_args(self.root / "clean", report)
        args[args.index("--") + 1 :] = [str(self.root / "godot-no-such-export-command")]
        rc = GATE.run_export(args)
        self.assertEqual(rc, 2)
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["preflight_status"], "certified_subset")
        self.assertFalse(audit["package_command_started"])
        self.assertEqual(audit["package_error"]["type"], "FileNotFoundError")

    def test_preflight_zlib_error_is_reported_and_fails_closed(self):
        calls = []

        class BrokenPngRuntime:
            def __init__(self, *args):
                pass

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return None

            def preflight(self, project, certify=True):
                raise zlib.error("synthetic invalid deflate data")

        report = self.root / "zlib-error-report.json"
        rc = GATE.run_export(
            strict_args(self.root / "clean", report),
            runner=extracting_runner(calls),
            runtime_factory=BrokenPngRuntime,
        )
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["error"]["type"], "error")

    def test_runtime_cleans_temp_directory_when_import_fails(self):
        created_paths = []
        real_temporary_directory = GATE.tempfile.TemporaryDirectory

        def tracked_temporary_directory(*args, **kwargs):
            temporary = real_temporary_directory(*args, **kwargs)
            created_paths.append(Path(temporary.name))
            return temporary

        runtime = GATE.PreflightRuntime(
            GATE.DEFAULT_OS189,
            GATE.DEFAULT_PROFILE_BUNDLES["181"],
            "181",
        )
        with patch.object(
            GATE.tempfile,
            "TemporaryDirectory",
            side_effect=tracked_temporary_directory,
        ):
            with patch.object(
                GATE.importlib.util,
                "module_from_spec",
                side_effect=ImportError("synthetic module import failure"),
            ):
                with self.assertRaisesRegex(ImportError, "synthetic module import failure"):
                    runtime.__enter__()

        self.assertEqual(len(created_paths), 1)
        self.assertFalse(created_paths[0].exists())
        self.assertIsNone(runtime._temp)

    def test_non_godot_child_is_rejected_in_strict_mode(self):
        calls = []
        report = self.root / "driver-rejected-report.json"
        args = strict_args(self.root / "clean", report)
        args[args.index("--") + 1 :] = ["python3", "build_android.py"]
        rc = GATE.run_export(args, runner=extracting_runner(calls))
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["error"]["message"], "strict_mode_requires_direct_godot_cli")

    def test_report_does_not_persist_signing_secret_arguments(self):
        calls = []
        report = self.root / "secret-redaction-report.json"
        args = strict_args(self.root / "clean", report)
        args.extend(["--ks-pass", "pass:synthetic-secret-for-test"])
        rc = GATE.run_export(args, runner=extracting_runner(calls))
        self.assertEqual(rc, 0)
        self.assertEqual(calls[0][-2:], ["--ks-pass", "pass:synthetic-secret-for-test"])
        data = report.read_text(encoding="utf-8")
        self.assertNotIn("synthetic-secret-for-test", data)
        audit = json.loads(data)
        self.assertEqual(audit["package_argv_count"], len(calls[0]))

    def test_valid_control_runs_package_after_certification(self):
        calls = []
        cwds = []
        project = self.root / "clean"
        report = self.root / "valid-report.json"
        rc = GATE.run_export(strict_args(project, report), runner=extracting_runner(calls, cwds=cwds))
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(cwds, [str(project.resolve())])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["gate_status"], "passed")
        self.assertEqual(audit["preflight_status"], "certified_subset")
        self.assertTrue(audit["package_command_started"])

    def test_valid_control_for_second_pinned_profile(self):
        calls = []
        report = self.root / "valid-173-report.json"
        rc = GATE.run_export(
            strict_args(self.root / "clean", report, profile="173"),
            runner=extracting_runner(calls),
        )
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["profile"], "173")
        self.assertEqual(audit["preflight_status"], "certified_subset")

    def test_prohibited_capability_rejects_before_package(self):
        calls = []
        report = self.root / "forbidden-report.json"
        rc = GATE.run_export(
            strict_args(self.root / "forbidden", report), runner=extracting_runner(calls)
        )
        self.assertEqual(rc, 1)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["gate_status"], "rejected")
        self.assertFalse(audit["package_command_started"])

    def test_webp_rejects_before_package(self):
        calls = []
        report = self.root / "webp-report.json"
        rc = GATE.run_export(
            strict_args(self.root / "webp-cache", report), runner=extracting_runner(calls)
        )
        self.assertEqual(rc, 1)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        reasons = [item["reason"] for item in audit["preflight"]["rejected"]]
        self.assertIn("webp_stex", reasons)

    def test_os189_does_not_certify_opaque_project_binary_in_export_zip(self):
        with GATE.PreflightRuntime(GATE.DEFAULT_OS189, GATE.DEFAULT_PROFILE_BUNDLES["181"], "181") as preflight:
            result = preflight.module.preflight(
                self.root / "clean",
                "181",
                certify=True,
                export=self.root / "archives" / "clean.zip",
            )
        self.assertEqual(result["status"], "not_certified")
        self.assertTrue(result["unverified"])

    def test_indeterminate_result_fails_closed(self):
        calls = []
        report = self.root / "opaque-report.json"
        rc = GATE.run_export(strict_args(self.root / "opaque", report), runner=extracting_runner(calls))
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["gate_status"], "indeterminate")
        self.assertFalse(audit["package_command_started"])

    def test_invalid_project_path_fails_closed_before_package(self):
        calls = []
        report = self.root / "missing-report.json"
        rc = GATE.run_export(
            strict_args(self.root / "missing-project", report), runner=extracting_runner(calls)
        )
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["gate_status"], "indeterminate")
        self.assertEqual(audit["error"]["message"], "project_directory_missing")

    def test_mismatched_export_project_path_fails_closed(self):
        calls = []
        project = self.root / "clean"
        report = self.root / "mismatched-project-report.json"
        args = strict_args(project, report)
        args[args.index("--") + 3] = str(self.root / "forbidden")
        rc = GATE.run_export(args, runner=extracting_runner(calls))
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["error"]["message"], "export_command_project_path_mismatch")

    def test_linked_bundle_path_fails_closed_before_package(self):
        calls = []
        linked = self.root / "linked-os189.zip"
        linked.symlink_to(GATE.DEFAULT_OS189)
        report = self.root / "linked-bundle-report.json"
        args = strict_args(self.root / "clean", report)
        args[args.index("--report") + 2 : args.index("--report") + 2] = [
            "--os189-bundle",
            str(linked),
        ]
        rc = GATE.run_export(args, runner=extracting_runner(calls))
        self.assertEqual(rc, 2)
        self.assertEqual(calls, [])
        audit = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(audit["error"]["message"], "linked_local_input_path")

    def test_report_bytes_are_deterministic(self):
        calls = []
        command = strict_args(self.root / "clean", self.root / "deterministic-a.json")
        rc_a = GATE.run_export(command, runner=extracting_runner(calls))
        command[6] = str(self.root / "deterministic-b.json")
        rc_b = GATE.run_export(command, runner=extracting_runner(calls))
        self.assertEqual((rc_a, rc_b), (0, 0))
        self.assertEqual(
            (self.root / "deterministic-a.json").read_bytes(),
            (self.root / "deterministic-b.json").read_bytes(),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
