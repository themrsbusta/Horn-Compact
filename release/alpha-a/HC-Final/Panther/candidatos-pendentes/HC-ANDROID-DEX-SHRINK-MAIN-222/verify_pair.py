"""Verify the signed pair and independently check AndroidX profile associations."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile
import zlib

from profile import dex_index_tables

ROOT = Path(__file__).resolve().parent
PROF = "assets/dexopt/baseline.prof"
META = "assets/dexopt/baseline.profm"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unpack_profile(data, dex):
    check(data[:9] == b"pro\0" + b"010\0\x01", "Profile version")
    size, compressed = struct.unpack_from("<II", data, 9)
    check(compressed == len(data) - 17, "Profile compressed length")
    raw = bytearray(zlib.decompress(data[17:]))
    check(len(raw) == size, "Profile size")
    key_len, count, hot, crc, methods = struct.unpack_from("<HHIII", raw)
    check(raw[16:16 + key_len] == b"classes.dex", "Profile key")
    check(crc == zlib.crc32(dex) & 0xffffffff, "Profile DEX CRC")
    check(methods == struct.unpack_from("<I", dex, 88)[0], "Profile method count")
    start = 16 + key_len + hot
    check(start + 2 * count <= len(raw), "Profile class region")
    types, value = [], 0
    for i in range(count):
        value += struct.unpack_from("<H", raw, start + 2 * i)[0]
        types.append(value)
    struct.pack_into("<I", raw, 8, 0)
    return bytes(raw), types


def unpack_metadata(data, tables):
    check(data[:8] == b"prm\0" + b"002\0", "Metadata version")
    count, size, compressed = struct.unpack_from("<HII", data, 8)
    check(count == 1 and compressed == len(data) - 18, "Metadata header")
    raw = bytearray(zlib.decompress(data[18:]))
    check(len(raw) == size, "Metadata size")
    index, key_len = struct.unpack_from("<HH", raw)
    check(index == 0 and raw[4:4 + key_len] == b"classes.dex", "Metadata key")
    start = 4 + key_len
    type_count, count = struct.unpack_from("<IH", raw, start)
    start += 6
    check(type_count == len(tables[0]) and start + 2 * count == len(raw), "Metadata counts")
    names, value = [], 0
    for i in range(count):
        value += struct.unpack_from("<H", raw, start + 2 * i)[0]
        check(value < len(tables[4]), "Metadata class index")
        names.append(tables[4][value])
    return bytes(raw[:start]), names


def main():
    p = argparse.ArgumentParser()
    p.add_argument("control", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--java", required=True)
    p.add_argument("--cert-sha256", required=True)
    a = p.parse_args()
    cmd = [sys.executable, "-B", str(ROOT / "verify_apk_c.py"), str(a.control), str(a.candidate),
           "--java", a.java, "--cert-sha256", a.cert_sha256, "--require-shrink"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    result = json.loads(r.stdout)
    allowed_problem = "non-DEX entries changed (manifest/resources/assets or ZIP compression)"
    check(r.returncode == 1 and result["problems"] == [allowed_problem], "APK verification failed")
    left, right = result["artifacts"]
    la, ra = left["inventory"], right["inventory"]
    check(la["other"].keys() == ra["other"].keys(), "Resource inventory changed")
    changed = {k for k in la["other"] if la["other"][k] != ra["other"][k]}
    check(changed == {PROF, META}, "Unexpected resource changes")
    for k in changed:
        check(la["other"][k]["compression"] == ra["other"][k]["compression"], "Compression changed")
    with zipfile.ZipFile(a.control) as x, zipfile.ZipFile(a.candidate) as y:
        dx, dy = x.read("classes.dex"), y.read("classes.dex")
        tx, ty = dex_index_tables(dx), dex_index_tables(dy)
        check(tx[:4] == ty[:4] and set(tx[4]) == set(ty[4]), "DEX index mapping")
        px, ix = unpack_profile(x.read(PROF), dx)
        py, iy = unpack_profile(y.read(PROF), dy)
        check(px == py and ix == iy, "Profile content changed beyond CRC")
        mx, nx = unpack_metadata(x.read(META), tx)
        my, ny = unpack_metadata(y.read(META), ty)
        check(mx == my and sorted(nx) == sorted(ny), "Metadata class identities changed")
        check(set(nx) == {tx[0][i] for i in ix}, "Profile and metadata disagree")
    print(json.dumps({"passed": True, "dex_bytes": result["dex_bytes"],
                      "certificate_sha256": left["certificates"][0],
                      "changed_resources": sorted(changed), "profile_classes": len(ix),
                      "native_libraries": len(la["native"]),
                      "manifest_signature_alignment_verified": True}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, struct.error, zlib.error, zipfile.BadZipFile) as e:
        print(json.dumps({"passed": False, "error": str(e)}))
        sys.exit(1)
