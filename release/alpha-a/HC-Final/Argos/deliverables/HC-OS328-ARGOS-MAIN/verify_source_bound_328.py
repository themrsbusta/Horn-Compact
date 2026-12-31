#!/usr/bin/env python3
"""Offline in-memory audit for HC-SOURCE-BOUND-SUPPLY-VERIFY-328."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import struct
from zipfile import ZipFile

ROOT = Path("/home/busta/armazenamento/HD-NTFS/Horn-Compact")
SRC = ROOT / "HC-GC-SOURCE-BOUND-MAHJONG-324-c64415c4169026d1-e161b2c6.zip"
REP = ROOT / "HC-GC-EXPORT-REPRO-CHECK-325-466e6017ca58beab-aeaba0a0.zip"
OUT = Path(__file__).resolve().parent
SRC_SHA = "c64415c4169026d184b6887c5bbb0ec8ca109c8b9caf0a17ecbf1a7965d79013"
REP_SHA = "466e6017ca58beab85a8af62fd7eac36a53cb46b3ec3033c586a79560eab8e28"
PACK_SHA = "4f48575a0341415f24eac9935eb0c5454de4a24eb36769fa03484f2e3c8ce976"
NATIVE = "lib/armeabi-v7a/libgodot_android.so"
NOTICES = [
    "assets/hc-licenses/AUTHORS.md", "assets/hc-licenses/COPYRIGHT.txt",
    "assets/hc-licenses/LICENSE.txt", "assets/hc-licenses/LOGO_LICENSE.md",
    "assets/licenses/AUTHORS.md", "assets/licenses/COPYRIGHT.txt",
    "assets/licenses/LICENSE.txt", "assets/licenses/LOGO_LICENSE.md",
]

def digest(b):
    return sha256(b).hexdigest()

def read_json(b, name):
    try:
        return json.loads(b)
    except Exception as exc:
        raise ValueError(f"invalid JSON {name}: {exc}") from exc

def open_zip(b, name):
    z = ZipFile(BytesIO(b))
    names = [i.filename for i in z.infolist()]
    if len(names) != len(set(names)):
        raise ValueError(f"duplicate ZIP member in {name}")
    unsafe = [n for n in names if not n or n.startswith("/") or "\\" in n or
              any(p in ("", ".", "..") for p in PurePosixPath(n).parts)]
    if unsafe:
        raise ValueError(f"unsafe ZIP path in {name}: {unsafe[:3]}")
    bad = z.testzip()
    if bad:
        raise ValueError(f"CRC failure in {name}: {bad}")
    return z

def outer(path, expected):
    b = path.read_bytes()
    if digest(b) != expected:
        raise ValueError(f"outer hash mismatch: {path}")
    z = open_zip(b, path.name)
    m = read_json(z.read("EVIDENCE-MANIFEST.json"), path.name + " manifest")
    files = m.get("files", {})
    actual = set(z.namelist()) - {"EVIDENCE-MANIFEST.json"}
    if actual != set(files):
        raise ValueError(f"manifest coverage mismatch: {path.name}")
    bad = []
    for n, e in files.items():
        d = z.read(n)
        if e != {"bytes": len(d), "sha256": digest(d)}:
            bad.append(n)
    if bad:
        raise ValueError(f"manifest digest mismatch: {bad[:5]}")
    return b, z, m

def members(b, name):
    z = open_zip(b, name)
    return z, {i.filename: z.read(i.filename) for i in z.infolist()}

def sig(name):
    n = name.upper()
    return n.startswith("META-INF/") and (n.endswith((".SF", ".RSA", ".DSA", ".EC")) or
                                            n == "META-INF/MANIFEST.MF")

def elf(b):
    if b[:4] != b"\x7fELF" or len(b) < 64 or b[5] != 1:
        raise ValueError("unsupported or invalid ELF")
    cls, machine = b[4], struct.unpack_from("<H", b, 18)[0]
    if cls == 1:
        off, ent, count, fmt = (struct.unpack_from("<I", b, 28)[0],
                               struct.unpack_from("<H", b, 42)[0],
                               struct.unpack_from("<H", b, 44)[0], "<IIIIIIII")
    elif cls == 2:
        off, ent, count, fmt = (struct.unpack_from("<Q", b, 32)[0],
                               struct.unpack_from("<H", b, 54)[0],
                               struct.unpack_from("<H", b, 56)[0], "<IIQQQQQQ")
    else:
        raise ValueError("invalid ELF class")
    if ent < struct.calcsize(fmt) or off + ent * count > len(b):
        raise ValueError("invalid ELF program header table")
    loads = [struct.unpack_from(fmt, b, off + ent*i)[7]
             for i in range(count) if struct.unpack_from(fmt, b, off + ent*i)[0] == 1]
    return {"class": cls, "machine": machine, "program_headers": count, "pt_load_p_align": loads}

def verify_apk_role(stock, os220, expected):
    if digest(stock) != expected["stock"]["sha256"]:
        raise ValueError("stock APK role/hash mismatch")
    if digest(os220) != expected["os220"]["sha256"]:
        raise ValueError("OS220 APK role/hash mismatch")

def verify_notices(apk_members):
    missing = [n for n in NOTICES if n not in apk_members]
    if missing:
        raise ValueError("missing third-party notices: " + ", ".join(missing))

def read_task_review(folder: Path):
    sums = {}
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split(maxsplit=1)
        name = name.strip().lstrip("*")
        path = folder / name
        if not path.is_file() or digest(path.read_bytes()) != expected:
            raise ValueError(f"independent review checksum mismatch: {folder.name}/{name}")
        sums[name] = expected
    if not {"Report.md", "artifact-audit.json", "cleanup.yaml"}.issubset(sums):
        raise ValueError(f"independent review checksum list incomplete: {folder.name}")
    return sums, read_json((folder / "artifact-audit.json").read_bytes(), folder.name + " audit")

def main():
    src_bytes, src_zip, src_manifest = outer(SRC, SRC_SHA)
    rep_bytes, rep_zip, rep_manifest = outer(REP, REP_SHA)
    s = {n: src_zip.read(n) for n in src_zip.namelist()}
    r = {n: rep_zip.read(n) for n in rep_zip.namelist()}
    base = "artifacts/experiments/hc-mahjong-source-bound-stock-os220-315/"
    pack315 = s[base + "project.zip"]
    pack323 = r["artifacts/experiments/hc-mahjong-export-recheck-323/project.zip"]
    if digest(pack315) != PACK_SHA or digest(pack323) != PACK_SHA or pack315 != pack323:
        raise ValueError("OS315/OS323 package correspondence failed")
    pack_zip, pack_members = members(pack315, "OS315 project.zip")
    export_members = read_json(s["docs/agents/gc-b-315-source-bound/export-members.json"], "export-members.json")
    if set(pack_members) != set(export_members):
        raise ValueError("project.zip member set differs from export-members.json")
    pack_bad = [n for n, e in export_members.items()
                if e.get("sha256") != digest(pack_members[n]) or
                e.get("method") != pack_zip.getinfo(n).compress_type]
    if pack_bad:
        raise ValueError("project.zip member mismatch: " + ", ".join(pack_bad[:5]))
    export_names = [n.lower() for n in rep_zip.namelist()]
    export_bundle_scope = {
        "contains_apk": any(n.endswith(".apk") for n in export_names),
        "contains_aab": any(n.endswith(".aab") for n in export_names),
        "contains_android_manifest": any(n.endswith("androidmanifest.xml") for n in export_names),
        "contains_native_so": any(n.endswith(".so") for n in export_names),
        "notice_or_license_paths": [n for n in rep_zip.namelist() if any(
            k in n.lower() for k in ("license", "licence", "notice", "copyright"))],
        "project_zip_notice_or_license_paths": [n for n in pack_members if any(
            k in n.lower() for k in ("license", "licence", "notice", "copyright"))],
    }
    script_path = "docs/agents/gc-b-315-source-bound/source_315.py"
    scripts_equal = s[script_path] == r[script_path]
    if not scripts_equal:
        raise ValueError("source_315.py differs between bundles")

    ver_path = "docs/agents/gc-b-315-source-bound/verification.json"
    ver_bytes = s[ver_path]
    ver = read_json(ver_bytes, ver_path)
    exp = read_json(s["docs/agents/gc-b-315-source-bound/export.json"], "export.json")
    repro = read_json(r["docs/hc-export-repro-check-325.json"], "325 report")
    recheck = read_json(s["docs/agents/gc-b-315-source-bound/recheck.json"], "recheck.json")
    if exp.get("pack_sha256") != PACK_SHA or ver.get("export_sha256") != PACK_SHA:
        raise ValueError("OS315 reports do not bind to the package hash")
    if repro.get("sha256") != PACK_SHA or repro.get("members") != len(pack_members):
        raise ValueError("OS323 recheck report disagrees with package")
    snapshot = read_json(s["docs/agents/gc-b-315-source-bound/snapshot.json"], "snapshot.json")
    original = snapshot["original"]
    snapshot_sha = digest(json.dumps(original, sort_keys=True).encode("utf-8"))
    if snapshot_sha != exp.get("source_snapshot_sha256") or snapshot_sha != recheck.get("source_snapshot_sha256"):
        raise ValueError("snapshot hash differs from export/recheck reports")
    snapshot_overlap = sorted(set(original) & set(pack_members))
    snapshot_overlap_matches = [n for n in snapshot_overlap if original[n] == digest(pack_members[n])]
    if len(snapshot_overlap) != 14 or len(snapshot_overlap_matches) != len(snapshot_overlap):
        raise ValueError("snapshot-to-pack shared-path hashes mismatch")

    stock = s[base + "stock.apk"]
    os220 = s[base + "os220.apk"]
    verify_apk_role(stock, os220, ver["apks"])
    stock_zip, sm = members(stock, "stock.apk")
    os220_zip, om = members(os220, "os220.apk")
    if len(stock) != ver["apks"]["stock"]["bytes"] or len(os220) != ver["apks"]["os220"]["bytes"]:
        raise ValueError("APK byte count mismatch")
    if set(sm) != set(om):
        raise ValueError("APK member-name sets differ")
    apk_pack_matches = {}
    for label, z, apk_members in (("stock", stock_zip, sm), ("os220", os220_zip, om)):
        mismatches = []
        for name, payload in pack_members.items():
            apk_name = "assets/" + name
            if apk_name not in apk_members or apk_members[apk_name] != payload:
                mismatches.append(name)
            elif z.getinfo(apk_name).compress_type != pack_zip.getinfo(name).compress_type:
                mismatches.append(name + " [compression method]")
        if mismatches:
            raise ValueError(f"{label} APK pack mapping mismatch: {mismatches[:5]}")
        apk_pack_matches[label] = len(pack_members)
    all_diffs = [n for n in sm if sm[n] != om[n]]
    expected_diffs = {"META-INF/HC-TEST.RSA", "META-INF/HC-TEST.SF", "META-INF/MANIFEST.MF", NATIVE}
    if set(all_diffs) != expected_diffs:
        raise ValueError("APK difference paths differ from expected signature/native set: " + str(all_diffs))
    diffs = [n for n in sm if sm[n] != om[n] and not sig(n)]
    if set(diffs) != {NATIVE}:
        raise ValueError("unexpected non-signature APK payload differences: " + str(diffs[:10]))
    if digest(sm[NATIVE]) != ver["apks"]["stock"]["native_sha256"]:
        raise ValueError("stock native hash mismatch")
    if digest(om[NATIVE]) != ver["apks"]["os220"]["native_sha256"]:
        raise ValueError("OS220 native hash mismatch")
    if exp.get("tools", {}).get("os220") != digest(om[NATIVE]):
        raise ValueError("OS220 native differs from export.json")
    stock_elf, os220_elf = elf(sm[NATIVE]), elf(om[NATIVE])
    if os220_elf["machine"] != 40 or not os220_elf["pt_load_p_align"] or any(
            a != 16384 for a in os220_elf["pt_load_p_align"]):
        raise ValueError("OS220 ELF machine or 16 KiB load alignment mismatch")
    verify_notices(sm)
    verify_notices(om)
    notice_hashes = {n: digest(sm[n]) for n in NOTICES}
    if any(sm[n] != om[n] for n in NOTICES):
        raise ValueError("third-party notices differ between APKs")

    b_dir = ROOT / "HC-OS328-B-SOURCE-BOUND-AUDIT"
    c_dir = ROOT / "HC-OS328-C-APK-EXPORT-AUDIT"
    b_sums, b_review = read_task_review(b_dir)
    c_sums, c_review = read_task_review(c_dir)
    if b_review.get("archive", {}).get("sha256") != digest(src_bytes):
        raise ValueError("B review archive hash differs from main read")
    if b_review.get("pack", {}).get("sha256") != digest(pack315):
        raise ValueError("B review project-pack hash differs from main read")
    if b_review.get("apk_pair", {}).get("payload_difference_count") != 4:
        raise ValueError("B review APK pair difference count differs")
    if c_review.get("input", {}).get("sha256") != digest(rep_bytes):
        raise ValueError("C review export bundle hash differs from main read")
    if c_review.get("project_zip", {}).get("sha256") != digest(pack323):
        raise ValueError("C review project-pack hash differs from main read")
    if c_review.get("direct_findings", {}).get("outer_apk_aab_android_manifest_paths") != []:
        raise ValueError("C review does not confirm missing Android artifact paths")

    negatives = {}
    try:
        verify_apk_role(os220, stock, ver["apks"])
    except ValueError as exc:
        negatives["apk_swap"] = {"rejected": True, "reason": str(exc)}
    else:
        raise AssertionError("swapped APK roles were accepted")
    changed = bytearray(om[NATIVE]); at = len(changed) // 2; changed[at] ^= 1
    if digest(changed) == ver["apks"]["os220"]["native_sha256"]:
        raise AssertionError("altered native payload was accepted")
    negatives["native_payload_byte_changed"] = {"rejected": True, "offset": at,
                                                "reason": "OS220 native member SHA-256 mismatch"}
    missing = dict(om); missing.pop("assets/licenses/LICENSE.txt", None)
    try:
        verify_notices(missing)
    except ValueError as exc:
        negatives["notice_removed"] = {"rejected": True, "reason": str(exc)}
    else:
        raise AssertionError("missing notice was accepted")
    declared = src_manifest["files"][ver_path]
    altered_report = bytearray(ver_bytes); altered_report[len(altered_report)//2] ^= 1
    if digest(altered_report) == declared["sha256"]:
        raise AssertionError("altered report was accepted")
    negatives["report_byte_changed"] = {"rejected": True,
                                        "reason": "source bundle evidence-manifest SHA-256 mismatch"}

    actual_apks = {
        "stock": {"bytes": len(stock), "sha256": digest(stock), "members": len(sm),
                  "native_bytes": len(sm[NATIVE]), "native_sha256": digest(sm[NATIVE]),
                  "native_elf": stock_elf},
        "os220": {"bytes": len(os220), "sha256": digest(os220), "members": len(om),
                  "native_bytes": len(om[NATIVE]), "native_sha256": digest(om[NATIVE]),
                  "native_elf": os220_elf},
    }
    audit = {
        "format": "hc-os328-source-bound-audit/1",
        "task_id": "HC-SOURCE-BOUND-SUPPLY-VERIFY-328",
        "status": "completed_with_findings",
        "scope": "Offline in-memory archive, APK, member, notice, and report checks; no extraction/build/network/Android execution.",
        "inputs": {
            "source_bound_324": {"path": str(SRC), "bytes": len(src_bytes), "sha256": digest(src_bytes),
                                 "zip_crc": "passed", "members": len(src_zip.namelist()),
                                 "manifest_files": len(src_manifest["files"]), "manifest_coverage": "passed"},
            "export_repro_325": {"path": str(REP), "bytes": len(rep_bytes), "sha256": digest(rep_bytes),
                                 "zip_crc": "passed", "members": len(rep_zip.namelist()),
                                 "manifest_files": len(rep_manifest["files"]), "manifest_coverage": "passed"},
        },
        "project_zip": {"bytes": len(pack315), "sha256": digest(pack315), "members": len(pack_members),
                        "os315_os323_byte_identical": True,
                        "all_member_hashes_and_compression_methods_match_export_members": True,
                        "source_315_py_byte_identical_across_bundles": scripts_equal,
                        "snapshot": {"maps": {k: len(v) for k, v in snapshot.items() if isinstance(v, dict)},
                                     "original_map_canonical_json_sha256": snapshot_sha,
                                     "shared_path_count": len(snapshot_overlap),
                                     "shared_path_hash_matches": len(snapshot_overlap_matches)}},
        "export_repro_bundle_scope": export_bundle_scope,
        "apks": actual_apks,
        "apk_pack_mapping": {"stock_matched_payloads": apk_pack_matches["stock"],
                             "os220_matched_payloads": apk_pack_matches["os220"],
                             "compression_method_matched": True},
        "apk_pair": {"same_member_name_set": True, "all_different_payload_paths": all_diffs,
                     "only_non_signature_payload_difference": NATIVE,
                     "all_other_non_signature_payloads_byte_identical": True,
                     "eight_notice_paths_present_and_identical": True, "notice_sha256": notice_hashes},
        "independent_reviews": {
            "B": {"task_id": b_review.get("task_id"), "status": "checksums_verified_and_cross_checked",
                  "report_sha256": b_sums["Report.md"], "artifact_audit_sha256": b_sums["artifact-audit.json"],
                  "findings": "28/28 manifest entries, 115/115 pack members and payloads in each APK; original source tree and base APKs remain absent."},
            "C": {"task_id": c_review.get("task_id"), "status": "checksums_verified_and_cross_checked",
                  "report_sha256": c_sums["Report.md"], "artifact_audit_sha256": c_sums["artifact-audit.json"],
                  "findings": "325 contains only project ZIP/reports, no APK/AAB/AndroidManifest/so/notices; documented APK pins were not directly rehashed from that bundle."},
        },
        "negative_controls": negatives,
        "claims_not_proved": [
            "The stock native library's source provenance: the referenced OS100 APK/source is absent from the two input bundles.",
            "APK signature validity, signer identity, and signing schemes were not cryptographically reverified; the recorded claims were treated as report data.",
            "Android installation, runtime behavior, GLES2 execution, performance, or compatibility on a device.",
            "A trusted signature over the supplied evidence bundles; embedded manifests are internally consistent, not external attestations.",
            "Legal completeness of third-party notices beyond presence and byte equality of the eight named files.",
            "Reconstruction of the complete original source tree from snapshot hashes; a complete checkout and import cache are absent.",
        ],
        "existing_verifier": {"path_in_325": "tools/verify-hc-export-repro-325.py",
                              "sha256": digest(r["tools/verify-hc-export-repro-325.py"]),
                              "handling": "Inspected; it expects an extracted source/repeat/report workspace layout not present in these bundles. This verifier independently reproduces the package hash/member checks without executing packaged scripts."},
    }
    audit_path = OUT / "artifact-audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = f"""# HC-OS328 — auditoria source-bound offline

## Resultado

**Concluída com achados.** Os dois ZIPs de entrada passaram CRC, verificação de caminhos, cobertura dos manifests e conferência de tamanho/SHA-256 de cada membro. O `project.zip` do OS315 no bundle 324 e o `project.zip` do OS323 no bundle 325 têm SHA-256 `{digest(pack315)}` e são byte a byte idênticos. Os {len(pack_members)} membros do pacote conferem em hash e método de compressão com `export-members.json`; `source_315.py` é byte a byte igual nos dois bundles.

Os APKs stock e OS220 conferem em tamanho e SHA-256 com `verification.json`. Cada APK contém os 115 payloads do `project.zip` sob `assets/`, com bytes e método de compressão iguais ao pack. Os dois APKs têm o mesmo conjunto de membros; os quatro caminhos de payload que diferem são três entradas de assinatura e `{NATIVE}`. Ignoradas as entradas de assinatura, a única diferença é `{NATIVE}`. O hash da biblioteca OS220 confere também com `export.json`, e os oito arquivos de aviso/licença indicados estão presentes e têm bytes iguais nos dois APKs. Os quatro controles negativos em memória rejeitaram troca de papéis dos APKs, payload nativo alterado, aviso removido e relatório adulterado.

Os APKs e os oito avisos são lidos do bundle 324. O bundle 325 e seu `project.zip` não contêm APK/AAB, `AndroidManifest.xml`, `.so` nem caminhos de avisos/licenças; esse ZIP sustenta a rechecagem do pacote de projeto, não a composição dos APKs.

O mapa original de `snapshot.json` tem 143 caminhos. Seu SHA-256 canônico confere com `export.json` e `recheck.json`; os 14 caminhos compartilhados por nome com o pack têm hashes coincidentes. Isso confirma coerência dos registros e desses membros incluídos, sem substituir a árvore original ausente.

## Artefatos

| Entrada | Bytes | SHA-256 | Membros | Arquivos cobertos pelo manifest |
|---|---:|---|---:|---:|
| ZIP 324 source-bound | {len(src_bytes)} | `{digest(src_bytes)}` | {len(src_zip.namelist())} | {len(src_manifest['files'])} |
| ZIP 325 export-repro | {len(rep_bytes)} | `{digest(rep_bytes)}` | {len(rep_zip.namelist())} | {len(rep_manifest['files'])} |
| Pacote OS315/OS323 | {len(pack315)} | `{digest(pack315)}` | {len(pack_members)} | {len(pack_members)} |
| APK stock | {len(stock)} | `{digest(stock)}` | {len(sm)} | — |
| APK OS220 | {len(os220)} | `{digest(os220)}` | {len(om)} | — |

ELF stock observado: classe {stock_elf['class']}, máquina {stock_elf['machine']}, `PT_LOAD p_align` `{stock_elf['pt_load_p_align']}`. ELF OS220 observado: classe {os220_elf['class']}, máquina {os220_elf['machine']}, `PT_LOAD p_align` `{os220_elf['pt_load_p_align']}`.

## Limites

É uma validação estática dos bytes fornecidos. O APK stock é descrito como derivado da OS100, mas a referência OS100 não está nestes insumos. O certificado, os esquemas de assinatura e sua validade aparecem nos relatórios, mas não foram verificados de novo com `apksigner` ou chave/certificado de referência. Não houve instalação ou execução Android. A presença dos oito avisos não prova completude legal. Os manifests dos bundles são coerentes com os bytes, mas não são assinaturas externas de origem.

O pacote contém 115 membros exportados, não uma árvore-fonte completa. Os hashes do snapshot declarados não permitem reconstruir de forma independente todo o checkout e o cache de importação ausentes.

## Reexecução

```sh
python3 verify_source_bound_328.py
sha256sum -c SHA256SUMS
```

O verificador usa apenas a biblioteca padrão do Python e mantém inputs intactos. Não extraiu arquivos nem executou scripts dentro dos ZIPs.
"""
    report_path = OUT / "Report.md"
    report_path.write_text(report, encoding="utf-8")
    cleanup = f"""format: horn-compact-cleanup/v1
task_id: HC-SOURCE-BOUND-SUPPLY-VERIFY-328
created_by: Argos
output_directory: {OUT}
temporary_paths: []
retained_deliverables:
  - {OUT / 'verify_source_bound_328.py'}
  - {OUT / 'Report.md'}
  - {OUT / 'artifact-audit.json'}
  - {OUT / 'cleanup.yaml'}
  - {OUT / 'SHA256SUMS'}
note: Inputs were read in memory; no temporary extraction or scratch files were created.
"""
    cleanup_path = OUT / "cleanup.yaml"
    cleanup_path.write_text(cleanup, encoding="utf-8")
    files = [OUT / "verify_source_bound_328.py", report_path, audit_path, cleanup_path]
    (OUT / "SHA256SUMS").write_text("".join(f"{digest(p.read_bytes())}  {p.name}\n" for p in files), encoding="utf-8")
    print(json.dumps({"status": "completed_with_findings", "output": str(OUT),
                      "negative_controls": negatives, "project_zip_sha256": digest(pack315),
                      "stock_apk_sha256": digest(stock), "os220_apk_sha256": digest(os220)}, indent=2))

if __name__ == "__main__":
    main()
