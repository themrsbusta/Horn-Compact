"""Read-only DEX and ELF metadata inventory for the local Android templates."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
INPUT = Path("G:/Horn-Compact/HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148/inputs")
AAPT = Path("C:/Users/Busta/AppData/Local/Android/Sdk/build-tools/27.0.3/aapt.exe")
PINS = {"stock.apk": "f936884b93ad4277f3ccb49cf3632de9c2e2d7b484b33a7e268a5159be9e6275",
        "v17.apk": "827dc1d6601a36f048f667378c9be404d6da85c04976dabe68b97208988faa3d"}
REFLECTION = {"Ljava/lang/Class;": {"forName", "getMethod", "getDeclaredMethod", "getField",
                                    "getDeclaredField", "getConstructor", "getDeclaredConstructor"},
              "Ljava/lang/ClassLoader;": {"loadClass"},
              "Ljava/lang/reflect/Method;": {"invoke"},
              "Ljava/lang/reflect/Constructor;": {"newInstance"}}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dex(data):
    if data[:4] != b"dex\n" or data[7] != 0:
        raise ValueError("Expected standard DEX")
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    u32 = lambda p: struct.unpack_from("<I", data, p)[0]
    if u32(40) != 0x12345678 or u32(32) != len(data):
        raise ValueError("Unsupported DEX layout")
    def leb(p):
        value = 0
        for shift in range(0, 35, 7):
            b = data[p]
            p += 1
            value |= (b & 127) << shift
            if not b & 128:
                return value, p
        raise ValueError("Invalid ULEB128")
    strings = []
    for i in range(u32(56)):
        _, p = leb(u32(u32(60) + 4*i))
        end = data.index(0, p)
        strings.append(data[p:end].decode("utf-8", "replace"))
    types = [strings[u32(u32(68)+4*i)] for i in range(u32(64))]
    protos = []
    for i in range(u32(72)):
        p = u32(76) + 12*i
        off = u32(p+8)
        params = [types[u16(off+4+2*j)] for j in range(u32(off))] if off else []
        protos.append("(" + "".join(params) + ")" + types[u32(p+4)])
    methods = []
    for i in range(u32(88)):
        p = u32(92) + 8*i
        methods.append((types[u16(p)], strings[u32(p+4)], protos[u16(p+2)]))
    classes, natives = [], []
    for i in range(u32(96)):
        p = u32(100) + 32*i
        cls, off = types[u32(p)], u32(p+24)
        classes.append(cls)
        if not off:
            continue
        counts = []
        for _ in range(4):
            n, off = leb(off)
            counts.append(n)
        for _ in range(counts[0]+counts[1]):
            _, off = leb(off)
            _, off = leb(off)
        for count in counts[2:]:
            idx = 0
            for _ in range(count):
                delta, off = leb(off)
                idx += delta
                flags, off = leb(off)
                _, off = leb(off)
                if flags & 0x100:
                    owner, name, signature = methods[idx]
                    if owner != cls:
                        raise ValueError("Native owner mismatch")
                    natives.append({"class": owner, "method": name, "signature": signature})
    refs = [{"class": c, "method": n, "signature": s} for c, n, s in methods
            if n in REFLECTION.get(c, set())]
    return {"version": data[4:7].decode(), "class_count": len(classes),
            "classes": sorted(classes), "native_methods": natives, "reflection_api_refs": refs}


def elf(data):
    if data[:4] != b"\x7fELF" or data[5] != 1 or data[4] not in (1, 2):
        raise ValueError("Expected little-endian ELF")
    wide = data[4] == 2
    unpack = lambda fmt, p: struct.unpack_from("<"+fmt, data, p)
    shoff = unpack("Q" if wide else "I", 40 if wide else 32)[0]
    entsize, count = unpack("HH", 58 if wide else 46)
    sections = [unpack("IIQQQQIIQQ" if wide else "IIIIIIIIII", shoff+i*entsize)
                for i in range(count)]
    exports = []
    for s in sections:
        if s[1] != 11:
            continue
        strings = sections[s[6]]
        start, end = strings[4], strings[4]+strings[5]
        for p in range(s[4], s[4]+s[5], s[9]):
            if wide:
                name, info, _, section, _, _ = unpack("IBBHQQ", p)
            else:
                name, _, _, info, _, section = unpack("IIIBBH", p)
            if section and info >> 4 in (1, 2) and start+name < end:
                stop = data.index(0, start+name, end)
                n = data[start+name:stop].decode("ascii", "replace")
                if n.startswith("Java_") or n in ("JNI_OnLoad", "JNI_OnUnload"):
                    exports.append(n)
    hints = sorted(set(x.decode("ascii") for x in re.findall(
        rb"(?:org/godotengine/godot|com/panthera/hc/sdkconsumer)/[A-Za-z0-9_$/]+", data)))
    return {"bits": 64 if wide else 32, "jni_exports": sorted(exports),
            "class_string_hints": hints}


def manifest(apk):
    p = subprocess.run([str(AAPT), "dump", "xmltree", str(apk), "AndroidManifest.xml"],
                       capture_output=True, check=True)
    text = p.stdout.decode("utf-8", "replace")
    components, current = [], None
    for line in text.splitlines():
        m = re.search(r"E: (application|activity|activity-alias|service|receiver|provider|instrumentation)\s", line)
        if m:
            current = m[1]
        elif "E: " in line:
            current = None
        m = re.search(r'A: android:name\([^)]*\)="([^"]+)"', line)
        if current and m:
            components.append({"element": current, "name": m[1]})
    return {"dump_sha256": sha(p.stdout), "components": components}, text


def inspect():
    result, dumps = {}, {}
    for name, expected in PINS.items():
        apk = INPUT / name
        if sha(apk.read_bytes()) != expected:
            raise ValueError("APK hash mismatch: " + name)
        mf, dumps[name] = manifest(apk)
        with zipfile.ZipFile(apk) as z:
            dexes, libs = {}, {}
            for n in sorted(z.namelist()):
                if re.fullmatch(r"classes(?:[0-9]+)?\.dex", n):
                    data = z.read(n)
                    dexes[n] = {"sha256": sha(data), **dex(data)}
                elif re.fullmatch(r"lib/[^/]+/[^/]+\.so", n):
                    data = z.read(n)
                    libs[n] = {"sha256": sha(data), **elf(data)}
            result[name] = {"sha256": expected, "manifest_sha256": sha(z.read("AndroidManifest.xml")),
                            "manifest": mf, "dex": dexes, "native_libraries": libs}
    return {"format": "hc222-dex-inventory/1", "aapt_sha256": sha(AAPT.read_bytes()),
            "apks": result}, dumps


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if a.output.resolve().parent != ROOT:
        p.error("Output must be in this project")
    report, _ = inspect()
    encoded = json.dumps(report, indent=2) + "\n"
    if a.verify:
        if a.output.read_text(encoding="utf-8") != encoded:
            raise ValueError("Inventory differs")
    else:
        with a.output.open("x", encoding="utf-8") as f:
            f.write(encoded)
    print(json.dumps({n: {"dex": len(v["dex"]), "libraries": len(v["native_libraries"]),
                         "native_methods": sum(len(d["native_methods"]) for d in v["dex"].values())}
                      for n, v in report["apks"].items()}))


if __name__ == "__main__":
    main()
