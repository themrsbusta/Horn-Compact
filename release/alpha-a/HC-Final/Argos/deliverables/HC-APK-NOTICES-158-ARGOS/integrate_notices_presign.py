#!/usr/bin/env python3
"""Build and audit an unsigned APK copy with pinned notice assets in memory.

This utility never signs, aligns, installs, or modifies its input. If --out-apk
is omitted, the rebuilt unsigned bytes are discarded after the audit is written.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
import re
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZIP_STORED, ZipFile, ZipInfo

SIGNATURE_ENTRY = re.compile(
    r"^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)$", re.I
)
FORMAT = "hc-apk-notices-presign-audit/1"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_signature_entry(name: str) -> bool:
    return bool(SIGNATURE_ENTRY.fullmatch(name))


def safe_asset_path(name: str) -> str:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or not p.parts:
        raise ValueError(f"unsafe notice destination: {name!r}")
    return str(p)


def build_unsigned_copy(
    apk_bytes: bytes,
    notices: dict[str, bytes],
) -> tuple[bytes, dict]:
    """Repack APK contents, remove JAR signature entries, add stored notices."""
    with ZipFile(io.BytesIO(apk_bytes), "r") as src:
        bad = src.testzip()
        if bad is not None:
            raise ValueError(f"input APK CRC failure at {bad!r}")
        names = [item.filename for item in src.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("input APK contains duplicate entry names")

        normalized = {safe_asset_path(name): data for name, data in notices.items()}
        if len(normalized) != len(notices):
            raise ValueError("duplicate normalized notice destinations")
        overlap = sorted(set(names) & set(normalized))
        if overlap:
            raise ValueError(f"notice destination already exists in input: {overlap}")

        kept = [item for item in src.infolist() if not is_signature_entry(item.filename)]
        removed = [item for item in src.infolist() if is_signature_entry(item.filename)]
        source_content = {}
        buf = io.BytesIO()
        with ZipFile(buf, "w", allowZip64=True) as dst:
            dst.comment = src.comment
            for item in kept:
                meta = copy.copy(item)
                data = src.read(item.filename)
                source_content[item.filename] = sha256(data)
                # Preserve non-signature entry metadata and compression method.
                dst.writestr(meta, data)
            for name, data in sorted(normalized.items()):
                meta = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                meta.compress_type = ZIP_STORED
                meta.create_system = 3
                meta.external_attr = (stat.S_IFREG | 0o644) << 16
                dst.writestr(meta, data)

    result = buf.getvalue()
    with ZipFile(io.BytesIO(result), "r") as rebuilt:
        bad = rebuilt.testzip()
        if bad is not None:
            raise ValueError(f"output APK CRC failure at {bad!r}")
        output_names = [item.filename for item in rebuilt.infolist()]
        if len(output_names) != len(set(output_names)):
            raise ValueError("output APK contains duplicate entry names")
        if any(is_signature_entry(name) for name in output_names):
            raise ValueError("signature entry survived unsigned repack")
        output_content = {name: sha256(rebuilt.read(name)) for name in output_names if name not in normalized}
        if source_content != output_content:
            raise ValueError("retained APK payload hashes changed during repack")
        notice_inventory = {}
        for name, data in sorted(normalized.items()):
            info = rebuilt.getinfo(name)
            got = rebuilt.read(name)
            if got != data:
                raise ValueError(f"notice payload changed: {name}")
            notice_inventory[name] = {
                "bytes": len(got),
                "compressed_bytes": info.compress_size,
                "crc32": f"{info.CRC:08x}",
                "sha256": sha256(got),
                "method": info.compress_type,
            }

        source_raw = sum(item.file_size for item in kept)
        source_compressed = sum(item.compress_size for item in kept)
        output_raw = sum(item.file_size for item in rebuilt.infolist())
        output_compressed = sum(item.compress_size for item in rebuilt.infolist())
        audit = {
            "format": FORMAT,
            "input_apk_sha256": sha256(apk_bytes),
            "input_apk_bytes": len(apk_bytes),
            "input_members": len(names),
            "retained_members": len(kept),
            "removed_signature_entries": [item.filename for item in removed],
            "added_notices": notice_inventory,
            "output_apk_sha256": sha256(result),
            "output_apk_bytes": len(result),
            "output_members": len(output_names),
            "retained_payload_hashes_unchanged": True,
            "source_signature_removed": True,
            "output_signed": False,
            "source_entry_raw_bytes_after_signature_removal": source_raw,
            "output_entry_raw_bytes": output_raw,
            "raw_entry_delta_bytes": output_raw - source_raw,
            "source_entry_compressed_bytes_after_signature_removal": source_compressed,
            "output_entry_compressed_bytes": output_compressed,
            "compressed_entry_delta_bytes": output_compressed - source_compressed,
            "complete_apk_delta_bytes": len(result) - len(apk_bytes),
            "output_crc": "passed",
            "limitations": [
                "The rebuilt output is unsigned and must be aligned and signed anew before distribution.",
                "This tool does not verify APK v1/v2/v3 signatures, 16 KiB alignment, installation, or startup.",
                "This test proves byte-preserving retained payloads for this repack, not legal completeness.",
            ],
        }
    return result, audit


def load_inputs(bundle_path: Path, apk_member: str, manifest_path: Path, notice_dir: Path):
    bundle_bytes = bundle_path.read_bytes()
    with ZipFile(io.BytesIO(bundle_bytes), "r") as bundle:
        bad = bundle.testzip()
        if bad is not None:
            raise ValueError(f"bundle CRC failure at {bad!r}")
        apk_bytes = bundle.read(apk_member)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    prefix = manifest.get("destination_prefix")
    if not isinstance(prefix, str) or not prefix.endswith("/"):
        raise ValueError("notice manifest has no valid destination_prefix")
    notices = {}
    source_records = []
    for record in manifest.get("notice_files", []):
        staged = Path(record["destination"])
        source = notice_dir / staged.name
        data = source.read_bytes()
        expected_sha = record["sha256"]
        if len(data) != record["bytes"] or sha256(data) != expected_sha:
            raise ValueError(f"staged notice does not match manifest: {source}")
        target = safe_asset_path(prefix + staged.name)
        notices[target] = data
        source_records.append({
            "source_member": record["source_member"],
            "destination": target,
            "bytes": len(data),
            "sha256": sha256(data),
        })
    if len(notices) != len(manifest.get("notice_files", [])):
        raise ValueError("duplicate notice target in manifest")
    if not notices:
        raise ValueError("notice manifest is empty")
    return bundle_bytes, apk_bytes, notices, source_records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--apk-member", required=True)
    parser.add_argument("--notice-manifest", type=Path, required=True)
    parser.add_argument("--notice-dir", type=Path, required=True)
    parser.add_argument("--audit-out", type=Path, required=True)
    parser.add_argument("--out-apk", type=Path, help="optional new unsigned derivative; never overwrites")
    args = parser.parse_args()
    if args.out_apk is not None and args.out_apk.exists():
        raise SystemExit(f"refusing to overwrite output: {args.out_apk}")
    bundle_before = sha256(args.bundle.read_bytes())
    bundle_bytes, apk_bytes, notices, source_records = load_inputs(
        args.bundle, args.apk_member, args.notice_manifest, args.notice_dir
    )
    rebuilt, audit = build_unsigned_copy(apk_bytes, notices)
    bundle_after = sha256(args.bundle.read_bytes())
    if bundle_before != bundle_after or bundle_before != sha256(bundle_bytes):
        raise ValueError("source bundle changed during audit")
    audit.update({
        "source_bundle": str(args.bundle),
        "source_bundle_sha256_before": bundle_before,
        "source_bundle_sha256_after": bundle_after,
        "apk_member": args.apk_member,
        "notice_manifest": str(args.notice_manifest),
        "notice_sources": source_records,
    })
    if args.out_apk is not None:
        args.out_apk.parent.mkdir(parents=True, exist_ok=True)
        with args.out_apk.open("xb") as f:
            f.write(rebuilt)
        audit["unsigned_derivative_path"] = str(args.out_apk)
    args.audit_out.parent.mkdir(parents=True, exist_ok=True)
    with args.audit_out.open("x", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
