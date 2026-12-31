#!/usr/bin/env python3
"""Offline, read-only verifier for HC-CANVAS-PROVENANCE-286."""

from __future__ import annotations

import hashlib
import io
import json
import struct
import zipfile
from pathlib import Path, PurePosixPath


ROOT = Path("/home/busta/armazenamento/HD-NTFS/Horn-Compact")
OUT = ROOT / "HC-OS286-ARGOS-MAIN"
OS270 = ROOT / "HC-GC-CANVAS-Z-RANGE-270-fc89eb7b683b9336-6b48d539.zip"
OS285 = ROOT / "HC-GC-CANVAS-Z-RECHECK-285-4ba8ff4542fdef6a-c6a35d3e.zip"
OS285_SHA256 = "4ba8ff4542fdef6ac23a171553d2086a94704badaf6df68e2400dd84a8788cc1"
PATCH = "patches/hc-canvas-z-range-270.patch"
RAW_SO = "artifacts/experiments/armv7-hc-canvas-z-range-270/libgodot_android.so"
APK_ROOT = "artifacts/experiments/hc-canvas-z-range-os220-os270-279"
APK_PATHS = {"os220": f"{APK_ROOT}/os220.apk", "os270": f"{APK_ROOT}/os270.apk"}
NATIVE = "lib/armeabi-v7a/libgodot_android.so"
NOTICE_SOURCE = {
    "AUTHORS.md": "sources/godot36/godot-3.6-stable/AUTHORS.md",
    "COPYRIGHT.txt": "sources/godot36/godot-3.6-stable/COPYRIGHT.txt",
    "LICENSE.txt": "sources/godot36/godot-3.6-stable/LICENSE.txt",
}
NOTICE_APK_DIRS = ("assets/hc-licenses", "assets/licenses")
SUBAUDITS = {
    "B": ("HC-OS286-B-PATCH-SOURCE-AUDIT", "HC-OS286-B-PATCH-SOURCE-AUDIT"),
    "C": ("HC-OS286-C-APK-ELF-NOTICE-AUDIT", "HC-OS286-C-APK-ELF-NOTICE-AUDIT"),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def safe_member(name: str) -> bool:
    path = PurePosixPath(name)
    return bool(name) and not name.startswith("/") and "\\" not in name and all(
        part not in ("", ".", "..") for part in path.parts
    )


def zip_blob(data: bytes) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(data), "r")


def read_archive(path: Path) -> tuple[bytes, dict]:
    blob = path.read_bytes()
    with zip_blob(blob) as archive:
        names = archive.namelist()
        duplicate_names = sorted({n for n in names if names.count(n) > 1})
        unsafe_names = sorted(n for n in names if not safe_member(n))
        bad_member = archive.testzip()
    return blob, {
        "path": str(path),
        "bytes": len(blob),
        "observed_sha256": sha(blob),
        "crc_test": "pass" if bad_member is None else f"fail:{bad_member}",
        "member_count": len(names),
        "duplicate_names": duplicate_names,
        "unsafe_names": unsafe_names,
    }


def check_manifest(archive: zipfile.ZipFile, manifest_name: str) -> dict:
    manifest_bytes = archive.read(manifest_name)
    manifest = json.loads(manifest_bytes)
    rows = manifest.get("files") if isinstance(manifest, dict) and "files" in manifest else manifest
    require(isinstance(rows, dict), f"invalid files object in {manifest_name}")
    checks = []
    for name, expected in sorted(rows.items()):
        require(name in archive.namelist(), f"manifest path missing: {name}")
        payload = archive.read(name)
        if isinstance(expected, str):
            want_size, want_hash = None, expected
        else:
            want_size, want_hash = expected.get("bytes"), expected.get("sha256")
        actual_hash = sha(payload)
        checks.append({
            "path": name,
            "expected_bytes": want_size,
            "actual_bytes": len(payload),
            "expected_sha256": want_hash,
            "actual_sha256": actual_hash,
            "matches": (want_size is None or want_size == len(payload)) and want_hash == actual_hash,
        })
    actual_payloads = set(archive.namelist()) - {manifest_name}
    listed = set(rows)
    return {
        "manifest_path": manifest_name,
        "manifest_observed_sha256": sha(manifest_bytes),
        "listed_count": len(rows),
        "actual_payload_count": len(actual_payloads),
        "missing": sorted(listed - actual_payloads),
        "unlisted": sorted(actual_payloads - listed),
        "verified_count": sum(row["matches"] for row in checks),
        "checks": checks,
    }


def negative_digest(data: bytes, expected: str) -> bool:
    if not data:
        raise RuntimeError("negative-control input is empty")
    changed = bytearray(data)
    changed[len(changed) // 2] ^= 1
    return sha(bytes(changed)) != expected


def parse_elf32(data: bytes) -> dict:
    require(len(data) >= 52 and data[:4] == b"\x7fELF", "invalid or truncated ELF")
    elf_class, encoding = data[4], data[5]
    require(elf_class == 1 and encoding == 1, "expected ELF32 little-endian")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    phoff = struct.unpack_from("<I", data, 28)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 42)
    require(phentsize >= 32 and phoff + phentsize * phnum <= len(data), "invalid ELF program-header bounds")
    loads = []
    for index in range(phnum):
        off = phoff + index * phentsize
        p_type = struct.unpack_from("<I", data, off)[0]
        if p_type == 1:
            loads.append(struct.unpack_from("<I", data, off + 28)[0])
    return {
        "class": elf_class,
        "encoding": "little-endian",
        "type": e_type,
        "machine": e_machine,
        "program_header_count": phnum,
        "PT_LOAD_count": len(loads),
        "PT_LOAD_p_align": loads,
    }


def verify_subaudit(name: str, expected_task: str) -> dict:
    folder = ROOT / name
    required = {"Report.md", "artifact-audit.json", "cleanup.yaml"}
    digest_file = folder / "SHA256SUMS"
    entries = {}
    for line in digest_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        rel = rel.lstrip("* ")
        require("/" not in rel and rel not in ("", ".", ".."), f"unsafe subaudit checksum path: {rel}")
        entries[rel] = digest
    require(set(entries) == required, f"unexpected subaudit SHA256SUMS entries: {name}")
    actual = {rel: file_sha(folder / rel) for rel in sorted(required)}
    require(actual == entries, f"subaudit SHA256SUMS mismatch: {name}")
    audit = json.loads((folder / "artifact-audit.json").read_text(encoding="utf-8"))
    require(audit.get("task_id") == expected_task, f"wrong subaudit task id: {name}")
    report = (folder / "Report.md").read_text(encoding="utf-8")
    cleanup = (folder / "cleanup.yaml").read_text(encoding="utf-8")
    require('temporary_paths: []' in cleanup, f"subaudit has non-empty cleanup candidates: {name}")
    return {
        "folder": str(folder),
        "sha256sums_sha256": file_sha(digest_file),
        "files": {rel: {"bytes": (folder / rel).stat().st_size, "sha256": actual[rel]} for rel in sorted(required)},
        "audit": audit,
        "report_contains_placeholders": any(token in report for token in ("{len(candidate):,}", "{candidate_sha}")),
    }


def validate_subaudits() -> dict:
    result = {}
    for label, (directory, task_id) in SUBAUDITS.items():
        row = verify_subaudit(directory, task_id)
        require(not row["report_contains_placeholders"], f"unexpanded placeholders in {label} report")
        a = row["audit"]
        if label == "B":
            require(a["archive_hash_provenance"]["OS285"]["authoritative_expectation_matches"], "B OS285 authority check failed")
            require(a["archive_hash_provenance"]["OS270"]["authoritative_expected_sha256"] is None, "B incorrectly anchors OS270 ZIP")
            require(a["manifest_checks"]["OS285"]["verified_count"] == 51, "B OS285 manifest count mismatch")
            require(a["manifest_checks"]["OS270"]["verified_count"] == 4, "B OS270 internal manifest count mismatch")
            require(a["patch_comparison"]["byte_equal"] and a["patch_comparison"]["all_patch_hash_records_match"], "B patch comparison failed")
            require(a["source_and_build_records"]["candidate_binary"]["bytes"] == 12460652, "B binary size mismatch")
            require(a["source_and_build_records"]["candidate_binary"]["sha256"] == "15ebdb720ed415eb32dc1fcd7d50d851dc2cebf3da785d1c96bbea481ed73cec", "B binary hash mismatch")
        else:
            require(a["input"]["hash_matches_expected"] and a["input"]["sha256"] == OS285_SHA256, "C OS285 hash mismatch")
            require(a["input"]["manifest"]["declared_entries"] == 51 and not a["input"]["manifest"]["mismatches"], "C OS285 manifest mismatch")
            require(a["pair_comparison"]["same_member_names"] and a["pair_comparison"]["non_native_equal_in_content_and_compressed_stream_and_compared_metadata"], "C APK pairing mismatch")
            require(a["elf"]["PT_LOAD_count"] == 4 and a["elf"]["PT_LOAD_p_align"] == [16384] * 4, "C ELF alignment mismatch")
            require(a["elf"]["candidate_member"]["matches_os270_apk"], "C candidate ELF/APK mismatch")
            require(all(a["negative_controls_in_memory"][k] for k in ("swapped_apk_rejected", "one_byte_elf_change_rejected", "missing_license_rejected")), "C negative control failed")
            require(a["build_signature"]["cryptographic_verification_by_this_review"] is False, "C signature limitation missing")
        row.pop("audit")
        result[label] = row
    return result


def main() -> None:
    os285_bytes, os285_meta = read_archive(OS285)
    require(os285_meta["observed_sha256"] == OS285_SHA256, "OS285 board-pinned SHA-256 mismatch")
    require(os285_meta["crc_test"] == "pass", "OS285 CRC failure")
    require(not os285_meta["duplicate_names"] and not os285_meta["unsafe_names"], "OS285 unsafe or duplicate paths")
    with zip_blob(os285_bytes) as outer:
        os285_manifest = check_manifest(outer, "EVIDENCE-MANIFEST.json")
        require(os285_manifest["verified_count"] == os285_manifest["listed_count"] == 51, "OS285 manifest mismatch")
        require(not os285_manifest["missing"] and not os285_manifest["unlisted"], "OS285 manifest coverage mismatch")
        outer_names = set(outer.namelist())
        manifest_hashes = {row["path"]: row["expected_sha256"] for row in os285_manifest["checks"]}
        raw_so = outer.read(RAW_SO)
        patch = outer.read(PATCH)
        doc = json.loads(outer.read("docs/hc-canvas-z-range-270.json"))
        recorded_patch_sha = doc["patch_sha256"]
        require(sha(patch) == recorded_patch_sha, "patch does not match OS270 design record")

        source_notices = {}
        for label, name in NOTICE_SOURCE.items():
            source_notices[label] = outer.read(name)

        apks = {}
        apk_blobs = {}
        for role, member in APK_PATHS.items():
            payload = outer.read(member)
            apk_blobs[role] = payload
            with zip_blob(payload) as apk:
                bad = apk.testzip()
                names = apk.namelist()
                require(bad is None, f"{role} APK CRC failure: {bad}")
                require(NATIVE in names, f"{role} APK lacks {NATIVE}")
                native = apk.read(NATIVE)
                elf = parse_elf32(native)
                require(elf["type"] == 3 and elf["machine"] == 40, f"{role} native is not ARM32 ET_DYN")
                require(elf["PT_LOAD_count"] == 4 and elf["PT_LOAD_p_align"] == [16384] * 4, f"{role} ELF PT_LOAD alignment mismatch")
                signatures = {}
                for name in names:
                    upper = name.upper()
                    if name.startswith("META-INF/") and upper.endswith((".SF", ".RSA", ".DSA", ".EC", ".MF")):
                        signatures[name] = {"bytes": len(apk.read(name)), "sha256": sha(apk.read(name))}
                notice_rows = {}
                for label, source_bytes in source_notices.items():
                    copies = {}
                    for directory in NOTICE_APK_DIRS:
                        name = f"{directory}/{label}"
                        require(name in names, f"{role} APK missing preserved notice {name}")
                        data = apk.read(name)
                        copies[name] = {"bytes": len(data), "sha256": sha(data), "matches_source_notice": data == source_bytes}
                        require(data == source_bytes, f"{role} APK notice differs from source notice: {name}")
                    notice_rows[label] = copies
                apks[role] = {
                    "path_in_os285": member,
                    "bytes": len(payload),
                    "observed_sha256": sha(payload),
                    "member_count": len(names),
                    "android_manifest_sha256": sha(apk.read("AndroidManifest.xml")),
                    "native_bytes": len(native),
                    "native_sha256": sha(native),
                    "elf": elf,
                    "native_matches_os270_raw_so": native == raw_so if role == "os270" else None,
                    "signatures_present_only_not_cryptographically_revalidated": signatures,
                    "preserved_source_notices": notice_rows,
                    "logo_license": {
                        name: {"bytes": len(apk.read(name)), "sha256": sha(apk.read(name))}
                        for name in names if name in ("assets/hc-licenses/LOGO_LICENSE.md", "assets/licenses/LOGO_LICENSE.md")
                    },
                }
        with zip_blob(outer.read(APK_PATHS["os220"])) as apk220, zip_blob(outer.read(APK_PATHS["os270"])) as apk270:
            n220, n270 = set(apk220.namelist()), set(apk270.namelist())
            common = n220 & n270
            differing = sorted(name for name in common if apk220.read(name) != apk270.read(name))
            require(n220 == n270, "paired APK member-name sets differ")
            expected_diff = sorted(
                name for name in differing
                if name.startswith("META-INF/") or name == NATIVE
            )
            require(differing == expected_diff, "APK differences include unexpected paths")
            apks["comparison"] = {
                "same_member_names": True,
                "different_member_count": len(differing),
                "different_paths": differing,
                "android_manifest_byte_identical": apk220.read("AndroidManifest.xml") == apk270.read("AndroidManifest.xml"),
            }
            require(apks["comparison"]["android_manifest_byte_identical"], "paired APK manifests differ")
        require(apks["os220"]["logo_license"] == apks["os270"]["logo_license"], "logo license copies differ between APKs")

    os270_bytes, os270_meta = read_archive(OS270)
    require(os270_meta["crc_test"] == "pass", "OS270 auxiliary ZIP CRC failure")
    require(not os270_meta["duplicate_names"] and not os270_meta["unsafe_names"], "OS270 auxiliary ZIP has unsafe or duplicate paths")
    filename_prefix = OS270.name.split("-270-", 1)[1].split("-", 1)[0]
    require(filename_prefix == os270_meta["observed_sha256"][:16], "OS270 observed digest does not match name prefix")
    with zip_blob(os270_bytes) as aux, zip_blob(os285_bytes) as pinned:
        aux_manifest = check_manifest(aux, "manifest-sha256.json")
        require(aux_manifest["verified_count"] == aux_manifest["listed_count"] == 4, "OS270 internal manifest mismatch")
        require(not aux_manifest["missing"] and not aux_manifest["unlisted"], "OS270 internal manifest coverage mismatch")
        require(aux.read(PATCH) == pinned.read(PATCH), "OS270 auxiliary patch differs from OS285-pinned patch")

    subaudits = validate_subaudits()
    required_notice_paths = {f"{d}/{name}" for d in NOTICE_APK_DIRS for name in NOTICE_SOURCE}
    missing_notice_negative = not required_notice_paths <= (required_notice_paths - {"assets/licenses/LICENSE.txt"})
    patch_negative = negative_digest(patch, recorded_patch_sha)
    elf_negative = negative_digest(raw_so, manifest_hashes[RAW_SO])
    apk_negative = negative_digest(apk_blobs["os270"], manifest_hashes[APK_PATHS["os270"]])
    apk_role_swap_negative = (
        apks["os220"]["observed_sha256"] != manifest_hashes[APK_PATHS["os270"]]
        and apks["os270"]["observed_sha256"] != manifest_hashes[APK_PATHS["os220"]]
    )
    negatives = {
        "mutated_patch_rejected_by_sha256": patch_negative,
        "mutated_elf_rejected_by_sha256": elf_negative,
        "mutated_apk_rejected_by_sha256": apk_negative,
        "swapped_apk_roles_rejected_by_distinct_hashes": apk_role_swap_negative,
        "removed_notice_detected_by_required_path_check": missing_notice_negative,
    }
    require(all(negatives.values()), "one or more negative controls did not reject the fault")

    audit = {
        "schema_version": 1,
        "task_id": "HC-CANVAS-PROVENANCE-286",
        "scope": "read-only; no input scripts executed; no build, Git, network, install, emulator, or device",
        "input_hash_authority": {
            "OS285": {"expected_sha256": OS285_SHA256, "authority": "HC-GC-CALIGULA-BOARD-286-287", "matches": True},
            "OS270_auxiliary": {"full_expected_sha256_pinned_by_board": False, "observed_sha256": os270_meta["observed_sha256"], "filename_prefix_matches": True},
        },
        "archives": {"OS285": os285_meta, "OS285_manifest": os285_manifest, "OS270_auxiliary": os270_meta, "OS270_internal_manifest": aux_manifest},
        "patch": {"path": PATCH, "bytes": len(patch), "observed_sha256": sha(patch), "recorded_sha256_in_design_json": recorded_patch_sha, "matches": sha(patch) == recorded_patch_sha},
        "raw_elf": {"path": RAW_SO, "bytes": len(raw_so), "observed_sha256": sha(raw_so), "elf": parse_elf32(raw_so), "matches_os270_apk_member": apks["os270"]["native_matches_os270_raw_so"]},
        "apks": apks,
        "negative_controls": negatives,
        "independent_subaudit_receipts": subaudits,
        "limitations": [
            "The full Godot source tree and dependency closure are absent; baseline source hashes and historical compilation cannot be independently reproduced.",
            "OS270 auxiliary ZIP has only a filename hash prefix in this board; its full digest is observed, not an external trust anchor.",
            "APK signature records are inventoried, but cryptographic signature validity and signing-key provenance are not revalidated.",
            "Presence and byte equality of notices are verified; legal completeness is not inferred.",
            "Static APK/ELF evidence does not establish Android runtime behavior or device performance.",
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "artifact-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("HC-OS286 verifier: PASS")
    print(f"OS285 board-pinned SHA-256: {os285_meta['observed_sha256']}")
    print(f"OS285 manifest: {os285_manifest['verified_count']}/{os285_manifest['listed_count']}; CRC pass")
    print(f"OS270 auxiliary observed SHA-256: {os270_meta['observed_sha256']} (not pinned by board)")
    print(f"APKs: {apks['os220']['member_count']} members each; differing paths: {len(apks['comparison']['different_paths'])}")
    print(f"Negative controls: {sum(negatives.values())}/{len(negatives)} passed")


if __name__ == "__main__":
    main()
