"""Offline profile controls using the reference APK and the built candidate."""
import argparse
import json
from pathlib import Path
import zipfile
import zlib
from profile import rebind
from verify_pair import unpack_profile, unpack_metadata, dex_index_tables


def require(value, message):
    if not value:
        raise AssertionError(message)


def rejected(call):
    try:
        call()
    except (ValueError, zlib.error):
        return
    raise AssertionError("Invalid profile accepted")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    with zipfile.ZipFile(a.reference) as z, zipfile.ZipFile(a.candidate) as c:
        d, e = z.read("classes.dex"), c.read("classes.dex")
        f, m = z.read("assets/dexopt/baseline.prof"), z.read("assets/dexopt/baseline.profm")
        g, n = c.read("assets/dexopt/baseline.prof"), c.read("assets/dexopt/baseline.profm")
    f2, m2, _ = rebind(f, m, d, e)
    require((f2, m2) == (g, n), "Built profile differs from transformation")
    back, back_m, _ = rebind(g, n, e, d)
    require(zlib.decompress(back[17:]) == zlib.decompress(f[17:]), "Profile round-trip")
    require(zlib.decompress(back_m[18:]) == zlib.decompress(m[18:]), "Metadata round-trip")
    rejected(lambda: rebind(g, m, d, e))  # candidate CRC with original DEX
    rejected(lambda: rebind(b"invalid", m, d, e))
    rejected(lambda: rebind(f, b"invalid", d, e))
    rejected(lambda: unpack_profile(f, e))  # stale profile
    _, names = unpack_metadata(n, dex_index_tables(e))
    require(len(names) == 91 and len(set(names)) == 91, "Class mapping")
    print(json.dumps({"passed": True, "checks": 7, "profile_classes": len(names)}))


if __name__ == "__main__":
    main()
