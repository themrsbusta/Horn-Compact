#!/usr/bin/env python3
"""Assemble and verify the OS312 AAR from the pinned dual-ABI source pair."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from copy import copy
import json
from pathlib import Path
import struct
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


INPUT = Path("/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-DUAL-AAR-INPUTS-312-63eb7dcb9f16a0b0-8bcde203.zip")
BASE = Path("/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OFFLINE-DUAL-AAR-39/horn-compact-gles2-offline-modules-dual-experimental.aar")
OUT_DIR = Path(__file__).resolve().parent
OUTPUT = OUT_DIR / "horn-compact-gles2-fork-2d-dual-os312.aar"
INPUT_SHA = "63eb7dcb9f16a0b00bdccdd3a277b5ab1fee3f5024b3ae8924039b30332eae1e"
BASE_SHA = "cb58fd7ae4d539188418c8012cffd80a37588fded8bac700c8c1c66616e79a16"
ABIS = {
    "arm64-v8a": {
        "source": "artifacts/experiments/arm64-hc-canvas-lean-245/os220/libgodot_android.so",
        "sha256": "ad6f9e7d8341524e0825a4e789ad093eb3c2f444cd1946d39bf380098437584a",
        "elf_class": 2,
        "machine": 183,
    },
    "armeabi-v7a": {
        "source": "artifacts/experiments/armv7-hc-canvas-lean-formats-220/libgodot_android.so",
        "sha256": "0b946921da646bad36f4720aef29ba8edfb23a782d81a62492bd1c0e70a8571b",
        "elf_class": 1,
        "machine": 40,
    },
}


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def fail(message: str) -> None:
    raise ValueError(message)


def elf_info(data: bytes) -> dict:
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[5] != 1:
        fail("Not a supported little-endian ELF")
    klass = data[4]
    machine = struct.unpack_from("<H", data, 18)[0]
    if klass == 1:
        phoff = struct.unpack_from("<I", data, 28)[0]
        entsize = struct.unpack_from("<H", data, 42)[0]
        count = struct.unpack_from("<H", data, 44)[0]
        align_offset, align_fmt, minimum = 28, "<I", 32
    elif klass == 2:
        phoff = struct.unpack_from("<Q", data, 32)[0]
        entsize = struct.unpack_from("<H", data, 54)[0]
        count = struct.unpack_from("<H", data, 56)[0]
        align_offset, align_fmt, minimum = 48, "<Q", 56
    else:
        fail(f"Unsupported ELF class {klass}")
    if entsize < minimum or phoff + entsize * count > len(data):
        fail("Invalid ELF program-header table")
    loads = []
    for i in range(count):
        off = phoff + i * entsize
        if struct.unpack_from("<I", data, off)[0] == 1:
            loads.append(struct.unpack_from(align_fmt, data, off + align_offset)[0])
    return {"elf_class": klass, "machine": machine, "load_alignments": loads}


def read_members(data: bytes) -> dict[str, bytes]:
    with ZipFile(BytesIO(data)) as archive:
        if archive.testzip() is not None:
            fail("AAR CRC check failed")
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            fail("Duplicate AAR member names")
        return {i.filename: archive.read(i.filename) for i in infos}


def verify_member_map(members: dict[str, bytes], baseline: dict[str, bytes], natives: dict[str, bytes]) -> None:
    expected_names = set(baseline) | {f"jni/{abi}/libgodot_android.so" for abi in ABIS}
    if set(members) != expected_names:
        fail("AAR member set mismatch")
    for name, data in baseline.items():
        if digest(members[name]) != digest(data):
            fail("Non-JNI member differs: " + name)
    for abi, meta in ABIS.items():
        name = f"jni/{abi}/libgodot_android.so"
        data = members[name]
        if digest(data) != meta["sha256"] or data != natives[abi]:
            fail("Native SHA/content mismatch: " + abi)
        info = elf_info(data)
        if info["elf_class"] != meta["elf_class"] or info["machine"] != meta["machine"]:
            fail("Wrong ELF identity: " + abi)
        if not info["load_alignments"] or any(x != 16384 for x in info["load_alignments"]):
            fail("ELF PT_LOAD alignment is not 16 KiB: " + abi)


def assemble(base_members: dict[str, bytes], base_infos: dict[str, ZipInfo], natives: dict[str, bytes]) -> bytes:
    out = BytesIO()
    with ZipFile(out, "w") as dst:
        for name, data in base_members.items():
            info = copy(base_infos[name])
            dst.writestr(info, data, compresslevel=9)
        for abi in sorted(ABIS):
            name = f"jni/{abi}/libgodot_android.so"
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            dst.writestr(info, natives[abi], compresslevel=9)
    return out.getvalue()


def reject(label: str, action) -> dict:
    try:
        action()
    except ValueError as exc:
        return {"case": label, "rejected": True, "reason": str(exc)}
    fail("Negative case was accepted: " + label)


def main() -> None:
    if digest(INPUT.read_bytes()) != INPUT_SHA:
        fail("Input archive SHA mismatch")
    if digest(BASE.read_bytes()) != BASE_SHA:
        fail("Base AAR SHA mismatch")
    with ZipFile(INPUT) as archive:
        if archive.testzip() is not None:
            fail("Input ZIP CRC check failed")
        if len(archive.namelist()) != len(set(archive.namelist())):
            fail("Duplicate input member names")
        manifest = json.loads(archive.read("EVIDENCE-MANIFEST.json"))
        if set(archive.namelist()) - {"EVIDENCE-MANIFEST.json"} != set(manifest["files"]):
            fail("Input manifest coverage mismatch")
        for name, record in manifest["files"].items():
            data = archive.read(name)
            if len(data) != record["bytes"] or digest(data) != record["sha256"]:
                fail("Input manifest mismatch: " + name)
        native_bytes = {abi: archive.read(meta["source"]) for abi, meta in ABIS.items()}
        candidate_doc = json.loads(archive.read("docs/hc-candidate-reference-302.json"))
        for abi, meta in ABIS.items():
            data = native_bytes[abi]
            pinned = candidate_doc["pinned_sha256"].get(meta["source"])
            if digest(data) != meta["sha256"] or digest(data) != pinned:
                fail("Source native identity mismatch: " + abi)
            info = elf_info(data)
            if info["elf_class"] != meta["elf_class"] or info["machine"] != meta["machine"]:
                fail("Source ELF identity mismatch: " + abi)
            if not info["load_alignments"] or any(x != 16384 for x in info["load_alignments"]):
                fail("Source ELF PT_LOAD alignment mismatch: " + abi)
        input_candidate = archive.read("artifacts/android/horn-compact-gles2-fork-2d-dual.aar")
        input_candidate_members = read_members(input_candidate)
    with ZipFile(BytesIO(input_candidate)) as candidate_archive:
        candidate_infos = {i.filename: i for i in candidate_archive.infolist() if not i.filename.startswith("jni/")}
    with ZipFile(BASE) as archive:
        if archive.testzip() is not None:
            fail("Base AAR CRC check failed")
        base_members = {i.filename: archive.read(i.filename) for i in archive.infolist() if not i.filename.startswith("jni/")}
        base_infos = {i.filename: i for i in archive.infolist() if not i.filename.startswith("jni/")}
    input_non_jni = {name: data for name, data in input_candidate_members.items() if not name.startswith("jni/")}
    if set(base_members) != set(input_non_jni) or any(base_members[n] != input_non_jni[n] for n in base_members):
        fail("Known local base AAR does not match candidate non-JNI members")
    new_bytes = assemble(base_members, base_infos, native_bytes)
    OUTPUT.write_bytes(new_bytes)
    final_members = read_members(new_bytes)
    verify_member_map(final_members, base_members, native_bytes)
    with ZipFile(BytesIO(new_bytes)) as built:
        output_infos = {i.filename: i for i in built.infolist()}
    metadata_fields = ("compress_type", "file_size", "CRC", "compress_size", "date_time", "external_attr", "internal_attr", "create_system", "flag_bits", "extra", "comment")
    metadata_differences = {
        field: sum(getattr(output_infos[name], field) != getattr(base_infos[name], field) for name in base_members)
        for field in metadata_fields
    }
    metadata_differences_vs_candidate = {
        field: sum(getattr(output_infos[name], field) != getattr(candidate_infos[name], field) for name in base_members)
        for field in metadata_fields
    }
    with ZipFile(BytesIO(new_bytes)) as built:
        member_inventory = [
            {"path": i.filename, "directory": i.is_dir(), "bytes": i.file_size,
             "compressed_bytes": i.compress_size, "compression_method": i.compress_type,
             "crc32": f"{i.CRC:08x}", "sha256": digest(built.read(i.filename))}
            for i in built.infolist()
        ]

    swapped = dict(final_members)
    a = "jni/arm64-v8a/libgodot_android.so"
    v = "jni/armeabi-v7a/libgodot_android.so"
    swapped[a], swapped[v] = swapped[v], swapped[a]
    negative_swap = reject("ABI swap", lambda: verify_member_map(swapped, base_members, native_bytes))

    mutated = dict(final_members)
    changed = bytearray(mutated[a])
    changed[len(changed) // 2] ^= 1
    mutated[a] = bytes(changed)
    negative_member = reject("one-byte native member mutation", lambda: verify_member_map(mutated, base_members, native_bytes))

    reports = {
        "format": "hc-os312-dual-aar-build-audit/1",
        "task_id": "HC-DUAL-ABI-AAR-CANDIDATE-312",
        "input_archive": {"path": str(INPUT), "bytes": INPUT.stat().st_size, "sha256": INPUT_SHA, "manifest_entries_verified": len(manifest["files"])},
        "base_aar": {"path": str(BASE), "bytes": BASE.stat().st_size, "sha256": BASE_SHA, "non_jni_members": len(base_members), "candidate_non_jni_byte_equal": True, "identity_as_build_helper_named_base_verified": False},
        "input_candidate_aar": {"sha256": digest(input_candidate), "bytes": len(input_candidate), "arm64_native_sha256": digest(input_candidate_members[a]), "armv7_native_sha256": digest(input_candidate_members[v]), "source_pair_matches": digest(input_candidate_members[a]) == digest(native_bytes["arm64-v8a"]) and digest(input_candidate_members[v]) == digest(native_bytes["armeabi-v7a"])},
        "source_pair": {abi: {"path": meta["source"], "bytes": len(native_bytes[abi]), "sha256": digest(native_bytes[abi]), **elf_info(native_bytes[abi])} for abi, meta in ABIS.items()},
        "output_aar": {"path": str(OUTPUT), "bytes": len(new_bytes), "sha256": digest(new_bytes), "non_jni_members_preserved": len(base_members), "native_sha256": {abi: digest(native_bytes[abi]) for abi in ABIS}},
        "non_jni_comparison": {"member_records": len(base_members), "byte_equal_to_input_candidate": True, "historical_build_base_sha256": None, "zip_metadata_differences_vs_os39": metadata_differences, "zip_metadata_differences_vs_input_candidate": metadata_differences_vs_candidate, "compress_size_delta_bytes_vs_os39": sum(output_infos[n].compress_size - base_infos[n].compress_size for n in base_members), "compress_size_delta_bytes_vs_input_candidate": sum(output_infos[n].compress_size - candidate_infos[n].compress_size for n in base_members)},
        "independent_qa": [
            {"agent": "Argos B", "task_id": "HC-OS312-B-OUTPUT-FINAL-QA", "report_sha256": "fdf1c6b0348b4d03ac2b20b45a29be24af0f7ef88a1a45d071f5a33d8315640c", "artifact_audit_sha256": "15380915c4eb12fced05591da6f6befe4c05705f50cf75988e42eb167d606d09", "finding": "49/49 non-JNI payloads match OS39 and input candidate; only compress_size differs, 11 records vs OS39 and 5 vs input candidate; historical BASE identity unverified."},
            {"agent": "Argos C", "task_id": "HC-OS312-C-OUTPUT-FINAL-QA", "report_sha256": "6c8c463e6807b42ddbc015bbf98f03435f04c94ff21b433b289381dc69becb8b", "artifact_audit_sha256": "6ab18baf78cfb659d5104ce3a62b8125f48140b908288d6e0ec4fb3113f99136", "finding": "Both JNI payloads match sources, ABI class/machine and all PT_LOAD alignments are correct; ABI swap and one-byte mutation rejected in memory."}
        ],
        "member_inventory": member_inventory,
        "comparison_with_input_candidate": {"size_delta_bytes": len(new_bytes) - len(input_candidate), "size_reduction_percent": round((len(input_candidate) - len(new_bytes)) * 100 / len(input_candidate), 4), "note": "Native payloads differ; this is an artifact-size comparison, not an isolated packaging-only benchmark."},
        "negative_cases": [negative_swap, negative_member],
        "limitations": ["No Gradle consumer assembly, Android installation, runtime, or device performance was performed.", "The build helper's named BASE AAR and its source-side native audit files are absent from the OS312 input ZIP; the local OS39 AAR was used only after byte-for-byte equality of all 49 non-JNI ZIP members (34 files and 15 directories) with the candidate AAR was verified.", "The existing OS312 AAR's native entries do not match the OS220/OS245 source pair; a new candidate was assembled from that source pair."],
        "actions": ["input and base ZIP CRC/hash verification", "in-memory source and non-JNI comparison", "AAR assembly in storage", "positive ABI/hash/alignment verification", "in-memory ABI-swap and one-byte-mutation negative cases"],
    }
    (OUT_DIR / "artifact-audit.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    report = f"""# HC-OS312 — candidato AAR experimental dual-ABI\n\n## Resultado\n\nMontei um AAR em [horn-compact-gles2-fork-2d-dual-os312.aar]({OUTPUT}) com os membros não-JNI do AAR local OS39 e os `.so` arm64/armv7 do input OS312. Todos os {len(base_members)} membros não-JNI do ZIP ({sum(not n.endswith('/') for n in base_members)} arquivos e {sum(n.endswith('/') for n in base_members)} diretórios) foram comparados byte a byte com o AAR candidato já incluído no input e são idênticos. Os dois membros JNI do AAR antigo não conferiam com os fontes OS220/OS245; foram substituídos.\n\nA saída contém {len(base_members)} membros não-JNI mais dois membros JNI. Tamanho: {len(new_bytes):,} bytes. SHA-256: `{digest(new_bytes)}`. Ela é {len(input_candidate) - len(new_bytes):,} bytes ({(len(input_candidate) - len(new_bytes)) * 100 / len(input_candidate):.4f}%) menor que o AAR do input; como os payloads nativos diferem, isso não isola o efeito da embalagem. O JSON discrimina as diferenças de metadados ZIP por campo; a recompressão pode alterar o tamanho comprimido mesmo com conteúdo idêntico. Os hashes por ABI, identidade ELF e todos os `PT_LOAD p_align` foram verificados pelo builder. Os casos negativos de troca de ABI e alteração de 1 byte foram rejeitados.\n\n## Inputs fixados e proveniência\n\n- ZIP GC OS312: `{INPUT}` — {INPUT.stat().st_size:,} bytes, SHA-256 `{INPUT_SHA}`; CRC e {len(manifest['files'])} entradas de `EVIDENCE-MANIFEST.json` conferem.\n- AAR base OS39: `{BASE}` — {BASE.stat().st_size:,} bytes, SHA-256 `{BASE_SHA}`.\n- O input OS312 já continha um AAR candidato de {len(input_candidate):,} bytes, SHA-256 `{digest(input_candidate)}`. Seus {len(input_non_jni)} membros não-JNI coincidem byte a byte com o AAR OS39. Os hashes JNI antigos eram arm64 `{digest(input_candidate_members[a])}` e armv7 `{digest(input_candidate_members[v])}`, diferentes do par-fonte esperado.\n- A igualdade dos atuais 49 membros não-JNI prova preservação do conteúdo que veio no candidato e está no OS39; não prova que o AAR OS39 seja historicamente o caminho-base nomeado pelo helper `tools/build-hc-fork-2d-aar.py`, que não está incluído com hash fixo.\n\n| ABI | Arquivo de fonte | bytes | SHA-256 | ELF class | e_machine | PT_LOAD p_align |\n|---|---|---:|---|---:|---:|---|\n| arm64-v8a | `{ABIS['arm64-v8a']['source']}` | {len(native_bytes['arm64-v8a']):,} | `{digest(native_bytes['arm64-v8a'])}` | {elf_info(native_bytes['arm64-v8a'])['elf_class']} | {elf_info(native_bytes['arm64-v8a'])['machine']} | {elf_info(native_bytes['arm64-v8a'])['load_alignments']} |\n| armeabi-v7a | `{ABIS['armeabi-v7a']['source']}` | {len(native_bytes['armeabi-v7a']):,} | `{digest(native_bytes['armeabi-v7a'])}` | {elf_info(native_bytes['armeabi-v7a'])['elf_class']} | {elf_info(native_bytes['armeabi-v7a'])['machine']} | {elf_info(native_bytes['armeabi-v7a'])['load_alignments']} |\n\n## Negativos\n\n- Troca de payload arm64 e armv7 mantendo os nomes de ABI: rejeitada pela verificação de hash/identidade ELF.\n- Um byte alterado em `jni/arm64-v8a/libgodot_android.so`: rejeitado pela verificação de hash.\n\n## QA independente\n\n- **Argos B** confirmou CRC e inventário de 51 membros, 49 não-JNI (34 arquivos e 15 diretórios). Os 49 payloads são iguais byte a byte ao OS39 e ao candidato original OS312. Só `compress_size` difere: 11 registros contra OS39 (delta total −140 bytes) e 5 contra o candidato de entrada (−148 bytes); os demais campos ZIP comparados coincidem. Reporte: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS312-B-OUTPUT-FINAL-QA/Report.md`, SHA-256 `fdf1c6b0348b4d03ac2b20b45a29be24af0f7ef88a1a45d071f5a33d8315640c`.\n- **Argos C** confirmou os hashes JNI finais, ELF class/machine, quatro `PT_LOAD p_align=16384` por ABI e rejeição em memória de troca de ABI e alteração de byte. Reporte: `/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-OS312-C-OUTPUT-FINAL-QA/Report.md`, SHA-256 `6c8c463e6807b42ddbc015bbf98f03435f04c94ff21b433b289381dc69becb8b`.\n\n## Limites\n\nEste é um AAR experimental montado localmente; não foi compilado, integrado a app Android, instalado nem executado. O helper de build do pacote nomeia um AAR-base e arquivos de auditoria nativa que não estão no ZIP OS312. Usei o AAR OS39 somente após verificar igualdade byte a byte dos {len(base_members)} membros não-JNI do ZIP com o candidato do OS312. A verificação de consumidores Gradle e runtime continua pendente.\n\nSem Git, rede, downloads, AVD ou serviços comerciais. Os inputs permaneceram intactos.\n"""
    (OUT_DIR / "Report.md").write_text(report, encoding="utf-8")
    cleanup = {
        "format": "horn-compact-cleanup/v1",
        "task_id": "HC-DUAL-ABI-AAR-CANDIDATE-312",
        "created_by": "Argos",
        "temporary_paths": [],
        "retained_deliverables": [str(OUTPUT), str(OUT_DIR / "build_dual_aar_os312.py"), str(OUT_DIR / "Report.md"), str(OUT_DIR / "artifact-audit.json"), str(OUT_DIR / "cleanup.yaml"), str(OUT_DIR / "SHA256SUMS")],
        "note": "Nenhum temporário foi criado; inputs privados foram preservados.",
    }
    (OUT_DIR / "cleanup.yaml").write_text(__import__("yaml").safe_dump(cleanup, allow_unicode=True, sort_keys=False), encoding="utf-8")
    names = ["build_dual_aar_os312.py", "horn-compact-gles2-fork-2d-dual-os312.aar", "Report.md", "artifact-audit.json", "cleanup.yaml"]
    (OUT_DIR / "SHA256SUMS").write_text("".join(f"{digest((OUT_DIR / n).read_bytes())}  {n}\n" for n in names), encoding="utf-8")
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
