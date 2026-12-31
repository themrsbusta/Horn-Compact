"""Compare rendered atlas pixels against isolated textures and archive the evidence."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
SIZE = 20
TOLERANCE = 3
CONFIGS = ("reference-nearest", "reference-linear", "nearest", "linear", "extruded", "clipped")
PATTERNS = ("solid", "os138", "os102")
SCALES = (1, 1.5, 2, 2.5, 3)
PHASES = (0, .25, .5, .75)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def compare(reference, candidate, scale, phase):
    if len(reference) != SIZE*SIZE*4 or len(candidate) != len(reference):
        raise ValueError("Invalid RGBA readback")
    areas = {name: dict(max_abs_rgba=[0]*4, changed_by_channel=[0]*4,
                        changed_pixels=0, sampled_pixels=0) for name in ("edge", "interior", "outside")}
    for y in range(SIZE):
        for x in range(SIZE):
            u, v = (x+.5-3-phase)/scale, (y+.5-3-phase)/scale
            area = "outside"
            if 0 <= u < 4 and 0 <= v < 2:
                area = "interior" if 1 <= u < 3 and .5 <= v < 1.5 else "edge"
            a = areas[area]
            a["sampled_pixels"] += 1
            i = (y*SIZE+x)*4
            delta = [abs(reference[i+c]-candidate[i+c]) for c in range(4)]
            for c, d in enumerate(delta):
                a["max_abs_rgba"][c] = max(a["max_abs_rgba"][c], d)
                a["changed_by_channel"][c] += int(d > TOLERANCE)
            a["changed_pixels"] += int(max(delta) > TOLERANCE)
    return areas


def png(rgba, width, height):
    def chunk(tag, data):
        return struct.pack(">I", len(data))+tag+data+struct.pack(">I", zlib.crc32(tag+data)&0xffffffff)
    raw = b"".join(b"\0"+rgba[y*width*4:(y+1)*width*4] for y in range(height))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", width,height,8,6,0,0,0))
            +chunk(b"IDAT", zlib.compress(raw))+chunk(b"IEND", b""))


def panel(a, b, zoom=3):
    row = []
    for y in range(SIZE):
        pixels = bytearray()
        pixels.extend(a[y*SIZE*4:(y+1)*SIZE*4])
        pixels.extend(b[y*SIZE*4:(y+1)*SIZE*4])
        for x in range(SIZE):
            i = (y*SIZE+x)*4
            d = max(abs(a[i+c]-b[i+c]) for c in range(4))
            pixels.extend((d, 0, 0, 255))
        expanded = b"".join(bytes(pixels[i:i+4])*zoom for i in range(0,len(pixels),4))
        row.extend([expanded]*zoom)
    return b"".join(row)


def calculate(files):
    capture = json.loads(files["capture.json"])
    log = files["capture.log"].decode(errors="replace")
    if (capture.get("format") != "hc216-capture/1" or capture["error"]
        or "OpenGL ES 2.0" not in log or "SCRIPT ERROR:" in log or "ERROR:" in log):
        raise ValueError("Incomplete GLES2 capture")
    records = capture["records"]
    lookup = {(r["pattern"],r["scale"],r["phase"],r["config"]):r for r in records}
    expected = {(p,s,h,c) for p in PATTERNS for s in SCALES for h in PHASES for c in CONFIGS}
    if set(lookup) != expected or len(records) != len(expected):
        raise ValueError("Incomplete or duplicate capture matrix")
    names = [r["file"] for r in records]
    expected_names = [f"{i:03d}.rgba" for i in range(len(records))]
    if names != expected_names or set(files) != set(names) | {"capture.json","capture.log"}:
        raise ValueError("Capture file inventory differs")
    if any(len(files[n]) != SIZE*SIZE*4 for n in names):
        raise ValueError("Invalid readback dimensions")
    for r in records:
        if r["region_filter_clip"] != (r["config"] == "clipped"):
            raise ValueError("Region clipping state differs")
    result, panels, index = [], [], []
    for p in PATTERNS:
        for s in SCALES:
            for h in PHASES:
                for config in CONFIGS[2:]:
                    r = lookup[p,s,h,config]
                    ref = lookup[p,s,h,"reference-nearest" if config == "nearest" else "reference-linear"]
                    a,b = files[ref["file"]],files[r["file"]]
                    if p == "solid" and not any(a[i] > 200 and a[i+3] > 200
                                                 for i in range(0,len(a),4)):
                        raise ValueError("Empty solid reference")
                    m = compare(a,b,s,h)
                    result.append(dict(pattern=p,scale=s,phase=h,config=config,metrics=m,
                                       reference_sha256=sha(a),candidate_sha256=sha(b)))
                    if s == 1.5 and h == .25:
                        panels.append(panel(a,b))
                        index.append(dict(row=len(index),pattern=p,config=config,scale=s,phase=h))
    # A deliberately unpadded linear atlas is the negative control.
    detected = any(r["pattern"] == "solid" and r["config"] == "linear"
                   and r["metrics"]["edge"]["changed_pixels"] for r in result)
    if not detected:
        raise ValueError("Unpadded linear negative control did not diverge")
    # Confirm the comparator independently detects all four channel changes.
    base = bytes(SIZE*SIZE*4)
    for channel in range(4):
        changed = bytearray(base)
        changed[(4*SIZE+5)*4+channel] = 255
        m = compare(base,bytes(changed),1,0)
        if sum(a["changed_by_channel"][channel] for a in m.values()) != 1:
            raise ValueError("Channel sensitivity check failed")
    summary = dict(format="hc216-metrics/1",tolerance=TOLERANCE,
        coordinate_rule="pixel centers relative to (3+phase,3+phase), source region 4x2",
        interior_rule="1 <= u < 3 and 0.5 <= v < 1.5",
        renderer=capture["engine"],adapter=capture["adapter"],vendor=capture["vendor"],
        negative_unpadded_detected=detected,channel_controls=4,cases=result)
    sheet = png(b"".join(panels), SIZE*3*3, SIZE*3*len(panels))
    return summary, sheet, dict(format="hc216-contact-index/1",
        columns=["isolated reference","atlas candidate","absolute max-channel difference in red"],
        row_height=SIZE*3,rows=index)


def pack(stage, target):
    capture = stage/"capture"
    files = {"capture.json":(capture/"capture.json").read_bytes(),
             "capture.log":(stage/"capture.log").read_bytes()}
    for p in capture.glob("*.rgba"):
        files[p.name] = p.read_bytes()
    summary, sheet, index = calculate(files)
    target.mkdir(exist_ok=False)
    with zipfile.ZipFile(target/"captures.zip","x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data,compresslevel=9)
    (target/"metrics.json").write_bytes(encoded(summary))
    (target/"comparison.png").write_bytes(sheet)
    (target/"contact-index.json").write_bytes(encoded(index))
    print(json.dumps(dict(cases=len(summary["cases"]),archive_bytes=(target/"captures.zip").stat().st_size)))


def verify(target):
    with zipfile.ZipFile(target/"captures.zip") as z:
        files={name:z.read(name) for name in z.namelist()}
    summary,sheet,index=calculate(files)
    for name,expected in (("metrics.json",encoded(summary)),("comparison.png",sheet),
                          ("contact-index.json",encoded(index))):
        if (target/name).read_bytes()!=expected:
            raise ValueError("Evidence differs: "+name)
    print("Verified",len(summary["cases"]),"comparisons")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",type=Path)
    parser.add_argument("--verify",action="store_true")
    a=parser.parse_args()
    if a.verify:
        verify(ROOT/"results")
    elif a.stage:
        pack(a.stage.resolve(),ROOT/"results")
    else:
        parser.error("--stage or --verify required")
