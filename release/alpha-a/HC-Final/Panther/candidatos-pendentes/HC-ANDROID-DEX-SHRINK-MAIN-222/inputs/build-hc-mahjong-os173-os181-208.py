"""Package the existing OS173/181 ARMv7 libraries into the matched Mahjong APK."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".cleanup/HC-MAHJONG-PAIR-208/work"
OUT = ROOT / "artifacts/experiments/hc-mahjong-os173-os181-208"
DOC = ROOT / "docs/agents/gc-b-208-mahjong-pair"
BASE = ROOT / "artifacts/experiments/hc-stock-v17-mahjong-100/v17.apk"
REF = ROOT / "artifacts/experiments/armv7-hc-canvas-no-freetype-173/libgodot_android.so"
CAND = ROOT / "artifacts/experiments/armv7-hc-canvas-no-regex-181/libgodot_android.so"
PINS = {
    BASE: "827dc1d6601a36f048f667378c9be404d6da85c04976dabe68b97208988faa3d",
    REF: "c3626256ed6e773733e92126d87562efef5544eb5d099ead4f56bb1b41d844e4",
    CAND: "3e911144b6a56a68f83aa965d01f0411f9e68f61fd8417a322d61169be7a9421",
}
TEXT_PINS = {
    "tools/build-hc-mahjong-os61-os167-159.py": "44af1702cbb8111f6f6c037956bf9777c12ed3d846971b0b3bd5dcd75ff4b39f",
    "tools/build-hc-canvas-no-webp-android-168.py": "ca6a4e08e904baaa3588c22bff8932d44287a57734b25101d215bcb4c3b8a09d",
    "profiles/godot36-hc-canvas-no-freetype-173.py": "93441a709180c5519a840e1ca6c3f593db7ba000122c34e531dfc3c0f783e821",
    "profiles/godot36-hc-canvas-no-regex-181.py": "b413709e5f8726bf1c80dec5dda0bbed5b978fff82677cf600d2a4e4a46f9f7e",
    "docs/hc-canvas-no-freetype-native-173.json": "94befb12bf594ebfc108285ece45bff45e6b612e7c46875ec07ed9e9dd1842a1",
    "docs/hc-canvas-no-regex-native-181.json": "ad1c64a0233b8c2030f6cd69b524080d02267d7c15fc29b09857ef1f50396a2c",
    "docs/agents/gc-b-173-native/evidence.json": "b93dfbf8666098ed8606ec883bf5690acbc291ed1b5907c517fd73fee1ef7128",
    "docs/hc-no-regex-profile-181.json": "a3cbe9e243c33d3e4f98a23c841860f3fe084f7a982bfbd4e6511171b48b7c0a",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(ok, message):
    if not ok:
        raise ValueError(message)


def modules():
    return (load_module("pair159", ROOT / "tools/build-hc-mahjong-os61-os167-159.py"),
            load_module("elf168", ROOT / "tools/build-hc-canvas-no-webp-android-168.py"))


def preflight():
    for path, expected in [*PINS.items(), *((ROOT / n, h) for n, h in TEXT_PINS.items())]:
        require(sha(path.read_bytes()) == expected, "Input changed: " + str(path))
    pair, elf = modules()
    for path, expected in pair.TOOL_PINS.items():
        require(sha(path.read_bytes()) == expected, "Tool changed: " + str(path))
    base = pair.inventory(BASE)
    require(len(base["textures"]) == 6, "Expected six PNG STEX assets")
    ref, cand = REF.read_bytes(), CAND.read_bytes()
    info = {"os173": elf.elf_info(ref), "os181": elf.elf_info(cand)}
    require(info["os173"]["needed"] == info["os181"]["needed"], "ELF dependencies differ")
    for label, path in (("os173", ROOT / "docs/hc-canvas-no-freetype-native-173.json"),
                        ("os181", ROOT / "docs/hc-canvas-no-regex-native-181.json")):
        report = json.loads(path.read_text(encoding="utf-8"))["candidate"]
        require(report["sha256"] == PINS[REF if label == "os173" else CAND]
                and sorted(report["needed"]) == info[label]["needed"]
                and report["load_alignments"] == info[label]["load_alignments"], "ELF report differs: " + label)
    require(base["native_method"] in (0, 8), "Unexpected native ZIP method")
    return pair, base, ref, cand, info


def negative_checks(pair, base, ref_inv, cand_inv):
    results = {}
    for case in ("payload", "method", "native"):
        mutated = copy.deepcopy(cand_inv)
        if case == "payload":
            name = next(iter(mutated["members"]))
            mutated["members"][name]["sha256"] = "0" * 64
        elif case == "method":
            name = next(n for n, v in mutated["members"].items() if v["method"] in (0, 8))
            mutated["members"][name]["method"] = 8 if mutated["members"][name]["method"] == 0 else 0
        else:
            mutated["native"] = ref_inv["native"]
        try:
            pair.check_pair(base, ref_inv, mutated, PINS[REF], PINS[CAND])
        except ValueError:
            results[case] = "rejected"
        else:
            raise ValueError("Negative control accepted: " + case)
    return results


def execute(pair, base, ref, cand, info):
    for path in (WORK, OUT, DOC / "pair-result.json"):
        require(not os.path.lexists(path), "Preserving existing output: " + str(path))
        for parent in path.parents:
            if parent == ROOT:
                break
            if parent.exists():
                require(not parent.is_symlink() and not getattr(parent.lstat(), "st_file_attributes", 0) & 0x400,
                        "Reparse point in output path")
    require((WORK.parent / "cleanup.yaml").is_file(), "Missing cleanup manifest")
    WORK.mkdir(parents=True)
    OUT.mkdir(parents=True)
    DOC.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, JAVA_HOME=str(pair.JAVA), HC_TEST_STOREPASS=secrets.token_urlsafe(32))
    for key in ("TEMP", "TMP", "APPDATA", "LOCALAPPDATA"):
        folder = WORK / key
        folder.mkdir()
        env[key] = str(folder)
    logs = {}

    def run(args, label):
        cp = subprocess.run([str(x) for x in args], cwd=WORK, env=env, capture_output=True,
                            timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raw = cp.stdout + cp.stderr
        logs[label] = {"exit_code": cp.returncode, "sha256": sha(raw)}
        (WORK / (label + ".log")).write_bytes(raw)
        require(cp.returncode == 0, label + ": " + raw.decode(errors="replace")[-1200:])
        return raw.decode(errors="replace")

    key = WORK / "test.p12"
    run([pair.JAVA / "bin/keytool.exe", "-genkeypair", "-keystore", key, "-storetype", "PKCS12",
         "-storepass:env", "HC_TEST_STOREPASS", "-keypass:env", "HC_TEST_STOREPASS", "-alias", "hc-test",
         "-keyalg", "RSA", "-keysize", "2048", "-validity", "30", "-dname", "CN=Horn Compact Local Test"], "keytool")
    results, inventories = {}, {}
    for label, native in (("reference-os173", ref), ("candidate-os181", cand)):
        unsigned, aligned, signed = WORK / (label + "-unsigned.apk"), WORK / (label + "-aligned.apk"), OUT / (label + ".apk")
        with ZipFile(BASE) as src, ZipFile(unsigned, "x") as dst:
            for item in src.infolist():
                if not pair.signature(item.filename):
                    dst.writestr(item, native if item.filename == pair.NATIVE else src.read(item))
        run([pair.BT / "zipalign.exe", "-P", "16", "-f", "4", unsigned, aligned], label + "-align")
        run([pair.BT / "apksigner.bat", "sign", "--ks", key, "--ks-key-alias", "hc-test",
             "--ks-pass", "env:HC_TEST_STOREPASS", "--key-pass", "env:HC_TEST_STOREPASS",
             "--min-sdk-version", "19", "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
             "--v3-signing-enabled", "true", "--v4-signing-enabled", "false", "--out", signed, aligned], label + "-sign")
        verification = run([pair.BT / "apksigner.bat", "verify", "--verbose", "--print-certs",
                            "--min-sdk-version", "19", signed], label + "-verify")
        run([pair.BT / "zipalign.exe", "-c", "-P", "16", "4", signed], label + "-check-align")
        cert = re.search(r"Signer #1 certificate SHA-256 digest:\s*([0-9a-fA-F]+)", verification)
        schemes = {v: bool(re.search(r"Verified using " + v + r" scheme[^\n]*:\s*true", verification, re.I))
                   for v in ("v1", "v2", "v3")}
        require(cert and all(schemes.values()), "Signature verification failed")
        inv = pair.inventory(signed)
        inventories[label] = inv
        results[label] = {"apk_sha256": sha(signed.read_bytes()), "apk_bytes": signed.stat().st_size,
                          "native_sha256": sha(inv["native"]), "native_zip_method": inv["native_method"],
                          "certificate_sha256": cert[1].lower(), "signature_schemes": schemes,
                          "zipalign_16k_check": True, "signature_entries": inv["signatures"]}
    a, b = inventories["reference-os173"], inventories["candidate-os181"]
    pair.check_pair(base, a, b, PINS[REF], PINS[CAND])
    require(results["reference-os173"]["certificate_sha256"] == results["candidate-os181"]["certificate_sha256"],
            "Certificate differs")
    negatives = negative_checks(pair, base, a, b)
    report = {"format": "hc-mahjong-pair-208/1", "status": "verified_static", "results": results,
              "base_sha256": PINS[BASE], "elf": info, "textures": base["textures"],
              "non_native_members": len(base["members"]),
              "non_native_payload_sha256": sha(json.dumps(base["members"], sort_keys=True).encode()),
              "input_sha256": {p.relative_to(ROOT).as_posix(): h for p, h in PINS.items()} | TEXT_PINS,
              "negative_controls": negatives, "commands": logs,
              "limits": ["No Android execution or native build.",
                         "Bitmap fonts without FreeType and missing RegEx/RegExMatch in OS181 require runtime checks.",
                         "Local disposable test certificate; no production signing or publication."]}
    with (DOC / "pair-result.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(DOC / "pair-result.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="Create and sign the isolated test pair")
    args = parser.parse_args()
    pair, base, ref, cand, info = preflight()
    if args.execute:
        execute(pair, base, ref, cand, info)
    else:
        print(json.dumps({"status": "preflight_passed", "elf": info, "textures": len(base["textures"]),
                          "non_native_members": len(base["members"])}))


if __name__ == "__main__":
    main()
