"""Build a matched, locally signed control and opt-in debug-stripped APK.

No network, emulator, installation, or production signing. All intermediates
stay in a caller-owned .tempd directory with a stage.json ownership marker.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import zlib
import zipfile

from dex_info import parse
from profile import rebind

ROOT = Path(__file__).resolve().parent
APK_SHA = "3204f9e012f3fdd764f7a17ce0243cd10afb44f14e57765a5fc1152638e55a31"
SIG = re.compile(r"^META-INF/(?:[^/]+\.(?:SF|RSA|DSA|EC)|MANIFEST\.MF)$", re.I)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf8")


def repack(source, dest, dex, overrides=None):
    overrides = overrides or {}
    seen = set()
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(dest, "x") as out:
        for item in src.infolist():
            name = item.filename
            if name in seen or name.startswith("/") or "\\" in name or ".." in name.split("/"):
                raise ValueError("Unsafe or duplicate ZIP entry")
            seen.add(name)
            if SIG.fullmatch(name):
                continue
            data = dex if name == "classes.dex" else overrides.get(name, src.read(item))
            out.writestr(item, data)
    if "classes.dex" not in seen:
        raise ValueError("Missing classes.dex")


def inventory(path):
    result = {}
    with zipfile.ZipFile(path) as z:
        for item in z.infolist():
            name = item.filename
            if SIG.fullmatch(name):
                continue
            if name in result:
                raise ValueError("Duplicate ZIP entry")
            data = z.read(item)
            result[name] = [sha(data), len(data), item.compress_type]
    return result


def negative_dex(data):
    """Change one return-void instruction in an offline-only negative control."""
    b = bytearray(data)
    u32 = lambda o: struct.unpack_from("<I", b, o)[0]
    def leb(o):
        n = 0
        for shift in range(0, 35, 7):
            x = b[o]; o += 1; n |= (x & 127) << shift
            if x < 128:
                return n, o
        raise ValueError("Invalid ULEB128")
    for i in range(u32(96)):
        off = u32(u32(100) + 32 * i + 24)
        if not off:
            continue
        counts = []
        for _ in range(4):
            n, off = leb(off); counts.append(n)
        for _ in range(counts[0] + counts[1]):
            _, off = leb(off); _, off = leb(off)
        for _ in range(counts[2] + counts[3]):
            _, off = leb(off); _, off = leb(off); code, off = leb(off)
            if code:
                count = u32(code + 12)
                last = code + 16 + 2 * (count - 1)
                if count and b[last:last + 2] == b"\x0e\x00":
                    b[last:last + 2] = b"\x00\x00"
                    b[12:32] = hashlib.sha1(b[32:]).digest()
                    struct.pack_into("<I", b, 8, zlib.adler32(b[12:]) & 0xffffffff)
                    return bytes(b)
    raise ValueError("No return-void negative control found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--enable", action="store_true", help="Enable the opt-in candidate")
    ap.add_argument("--run-name", default="repro-build")
    args = ap.parse_args()
    stage = args.stage.resolve()
    marker = json.loads((stage / "stage.json").read_text(encoding="utf8"))
    if not stage.name.endswith(".tempd") or marker != {
        "owner": "Panther", "task": "HC-ANDROID-DEX-SHRINK-222"
    }:
        raise ValueError("Stage ownership mismatch")
    source = stage / "reference.apk"
    if sha(source.read_bytes()) != APK_SHA:
        raise ValueError("Reference APK hash mismatch")
    config = json.loads((ROOT / "dex-minify.json").read_text(encoding="utf8"))
    if config != {"enabled": False, "mode": "strip-debug", "preserve_names": True, "preserve_native": True}:
        raise ValueError("Unsupported configuration")
    tools = json.loads((ROOT / "toolchain.json").read_text(encoding="utf8"))
    paths = {}
    for name, spec in tools.items():
        p = Path(spec["path"])
        if sha(p.read_bytes()) != spec["sha256"]:
            raise ValueError("Tool hash mismatch: " + name)
        paths[name] = p
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,40}", args.run_name):
        raise ValueError("Invalid run name")
    work = stage / args.run_name
    work.mkdir(exist_ok=False)
    classes = work / "classes"; classes.mkdir()
    env = os.environ.copy()
    env.update(TEMP=str(work), TMP=str(work), TMPDIR=str(work))
    log = []

    def run(argv, expected=0):
        argv = list(map(str, argv))
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace",
                           stdin=subprocess.DEVNULL, env=env, timeout=240)
        log.append({"command": argv, "exit": r.returncode,
                    "stdout": r.stdout, "stderr": r.stderr})
        if (expected == 0 and r.returncode != 0) or (expected != 0 and r.returncode == 0):
            write_json(work / "commands.json", log)
            raise RuntimeError("Command failed: " + argv[0] + " " + r.stderr[-1200:])
        return r

    java = [paths["java"], "-Xmx1g", "-Djava.io.tmpdir=" + str(work)]
    cp = os.pathsep.join(map(str, [classes] + [paths[n] for n in
                         ("dexlib", "util", "baksmali", "guava", "failureaccess")]))
    run([paths["javac"], "-cp", cp, "-d", classes, ROOT / "StripDebug.java", ROOT / "CompareDex.java"])
    with zipfile.ZipFile(source) as z:
        original = z.read("classes.dex")
    original_path = work / "original.dex"; original_path.write_bytes(original)
    before = parse(original)
    dexes = [("control", original)]
    profile_assets = {}
    report = {"format": "hc222-dex/1", "opt_in": args.enable, "mode": "strip-debug",
              "source_apk_sha256": APK_SHA, "original": before["stats"],
              "scope": "Debug metadata only. No class removal or renaming."}
    if args.enable:
        stripped = work / "stripped.dex"
        run(java + ["-cp", cp, "StripDebug", original_path, stripped])
        after = parse(stripped.read_bytes())
        if before["classes"] != after["classes"] or after["stats"]["debug_items"] != 0:
            raise ValueError("Class contract or debug metadata mismatch")
        same = run(java + ["-cp", cp, "CompareDex", original_path, stripped])
        if not re.search(r"classes=3723 mismatches=0\b", same.stdout):
            raise ValueError("Unexpected positive comparator result")
        neg = work / "negative.dex"; neg.write_bytes(negative_dex(stripped.read_bytes()))
        parse(neg.read_bytes())
        failed = run(java + ["-cp", cp, "CompareDex", original_path, neg], expected=1)
        if (failed.returncode != 1 or failed.stderr.strip() or
            not re.search(r"(?m)^DIFF L", failed.stdout) or
            not re.search(r"classes=3723 mismatches=[1-9][0-9]*\b", failed.stdout)):
            raise ValueError("Negative comparator did not report an instruction difference")
        with zipfile.ZipFile(source) as z:
            profile_name = "assets/dexopt/baseline.prof"
            metadata_name = "assets/dexopt/baseline.profm"
            prof, meta = z.read(profile_name), z.read(metadata_name)
        new_prof, new_meta, proof = rebind(prof, meta, original, stripped.read_bytes())
        back_prof, back_meta, _ = rebind(new_prof, new_meta, stripped.read_bytes(), original)
        if (zlib.decompress(back_prof[17:]) != zlib.decompress(prof[17:]) or
            zlib.decompress(back_meta[18:]) != zlib.decompress(meta[18:])):
            raise ValueError("Profile round-trip failed")
        profile_assets = {profile_name: new_prof, metadata_name: new_meta}
        report.update(candidate=after["stats"], class_contract_identical=True,
                      canonical_disassembly_identical=True, modified_instruction_rejected=True,
                      profile_rebound=proof, profile_round_trip=True)
        dexes.append(("opt-in", stripped.read_bytes()))
    # This key is generated for this experiment only, never for production.
    env["HC222_KS_PASS"] = secrets.token_hex(24)
    ks = work / "test-only.jks"
    run([paths["keytool"], "-genkeypair", "-keystore", ks, "-storetype", "JKS",
         "-alias", "hc222", "-keyalg", "RSA", "-keysize", "2048", "-validity", "2",
         "-dname", "CN=HC-222-Local-Test", "-storepass:env", "HC222_KS_PASS",
         "-keypass:env", "HC222_KS_PASS", "-noprompt"])
    ref = inventory(source)
    artifacts = {}
    certificates = set()
    for name, dex in dexes:
        unsigned = work / (name + "-unsigned.apk")
        aligned = work / (name + "-aligned.apk")
        signed = work / (name + ".apk")
        overrides = profile_assets if name == "opt-in" else {}
        repack(source, unsigned, dex, overrides)
        run([paths["zipalign"], "-p", "4", unsigned, aligned])
        run(java + ["-jar", paths["apksigner"], "sign", "--ks", ks, "--ks-key-alias", "hc222",
                    "--ks-pass", "env:HC222_KS_PASS", "--key-pass", "env:HC222_KS_PASS",
                    "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
                    "--out", signed, aligned])
        sig = run(java + ["-jar", paths["apksigner"], "verify", "--verbose", "--print-certs", signed])
        cert = re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F]{64})", sig.stdout)
        if len(cert) != 1:
            raise ValueError("Expected one verified signer")
        certificates.add(cert[0].lower())
        run([paths["zipalign"], "-c", "-p", "4", signed])
        manifest = run([paths["aapt"], "dump", "xmltree", signed, "AndroidManifest.xml"])
        if not manifest.stdout.strip():
            raise ValueError("Manifest decode failed")
        inv = inventory(signed)
        expected = dict(ref); expected["classes.dex"] = [sha(dex), len(dex), ref["classes.dex"][2]]
        for entry, data in overrides.items():
            expected[entry] = [sha(data), len(data), ref[entry][2]]
        if inv != expected:
            raise ValueError("Non-DEX content or compression changed")
        artifacts[name] = {"bytes": signed.stat().st_size, "sha256": sha(signed.read_bytes()),
                           "dex_bytes": len(dex), "certificate_sha256": cert[0].lower(),
                           "signature_verified": True, "alignment_verified": True,
                           "manifest_decoded": True, "other_entries_identical_except_profile": True}
    if len(certificates) != 1:
        raise ValueError("Control and candidate signer mismatch")
    report["artifacts"] = artifacts
    report["limitations"] = ["Test certificate differs from the original signer.",
        "No Android device or emulator runtime validation.",
        "Full class shrinking and obfuscation require original Java classfiles or sources."]
    write_json(work / "report.json", report)
    write_json(work / "commands.json", log)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
