"""Offline comparison of locally supplied OS239 APKs. No extraction to disk."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
from PIL import Image, ImageDraw, features, __version__ as pillow_version

APK = {
    "os196.apk": "cde90b7f6ed91d4a04fe7626e94bf3805fd57a085bf02e7e4b6c01531dc469a3",
    "os220.apk": "312c1bcbe7077cfb066df8289a297d83a330179828339c517f27d9a613594d02",
}
STEX = {
    "png": ("assets/.import/color.png-8d1faf43719192dc613b9c85ecbda131.stex",
            "db670218ef1549d4bedba97442d374bd6eabf78a2261d44618fed8696780b7db"),
    "jpeg": ("assets/.import/color.jpg-c4b2bd175f6b2a62cc83c97ee1c44a26.stex",
             "29150280ffa7dd5d6633f3eefe0abf2e93c8903ad6b7ac5340876ad5cd2f9ad1"),
}
JPEG = "77981df980288d2ae11a87792d22b623122674266e2a6b8ef370f8e7462e20d1"
PNG = "2a479a03a70b65f8ff029b846a891a1a68a57ceca78758825c1e61e1c362bba2"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def decode(b):
    with Image.open(io.BytesIO(b)) as im:
        im.load()
        return im.convert("RGBA")

def stex_png(b):
    require(b[:4] == b"GDST" and b[28:32] == b"PNG ", "STEX inesperado")
    size = struct.unpack_from("<I", b, 24)[0]
    require(28 + size == len(b), "Comprimento STEX")
    png = b[32:]
    require(png[:8] == b"\x89PNG\r\n\x1a\n", "PNG ausente")
    return png

def load(path):
    data = path.read_bytes()
    require(sha(data) == APK[path.name], "Hash APK: " + path.name)
    result = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        raw = z.read("assets/raw/color-jpeg.bin")
        require(sha(raw) == JPEG, "Hash JPEG")
        result["raw_jpeg"] = decode(raw)
        for kind, (name, expected) in STEX.items():
            b = z.read(name)
            require(sha(b) == expected, "Hash STEX " + kind)
            result[kind] = decode(stex_png(b))
    require(all(im.size == (16, 16) for im in result.values()), "Dimensoes")
    return result

def metrics(a, b):
    require(a.size == b.size, "Dimensoes diferentes")
    aa, bb = list(a.getdata()), list(b.getdata())
    diffs = [tuple(abs(x-y) for x,y in zip(p,q)) for p,q in zip(aa,bb)]
    w,h = a.size
    edges = set()
    for i,p in enumerate(aa):
        for j in (i+1 if i%w+1 < w else -1, i+w if i+w < w*h else -1):
            if j >= 0 and max(abs(x-y) for x,y in zip(p,aa[j])) >= 32:
                edges.update((i,j))
    return {"different_pixels": sum(any(d) for d in diffs),
            "alpha_different": sum(d[3] != 0 for d in diffs),
            "max_channel_error": max(max(d) for d in diffs),
            "mean_absolute_channel_error": sum(sum(d) for d in diffs)/(4*len(diffs)),
            "reference_edge_pixels": len(edges),
            "different_reference_edge_pixels": sum(any(diffs[i]) for i in edges)}

def sheet(rows, path, replace=False):
    cell, height = 160, 188
    canvas = Image.new("RGB", (cell*max(len(ims) for _,ims in rows), height*len(rows)), "#252a32")
    draw = ImageDraw.Draw(canvas)
    for y,(label,ims) in enumerate(rows):
        for x,(title,im) in enumerate(ims):
            draw.text((x*cell+5,y*height+4), title, fill="white")
            bg = Image.new("RGBA", (128,128), "#555b64")
            d = ImageDraw.Draw(bg)
            for yy in range(0,128,8):
                for xx in range(0,128,8):
                    if (xx//8+yy//8)%2:
                        d.rectangle((xx,yy,xx+7,yy+7), fill="#747b84")
            bg.alpha_composite(im.resize((128,128),Image.Resampling.NEAREST))
            canvas.paste(bg.convert("RGB"),(x*cell+5,y*height+28))
        draw.text((5,y*height+160),label,fill="white")
    with path.open("wb" if replace else "xb") as f:
        canvas.save(f,format="PNG")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True, help="Pasta local com os196.apk e os220.apk")
    p.add_argument("--source-png", type=Path, help="PNG original OS231 opcional")
    p.add_argument("--output", type=Path, required=True, help="Diretorio novo")
    a = p.parse_args()
    require(features.check_codec("jpg") and features.check_codec("zlib"), "Pillow sem JPEG/zlib")
    first, second = (load(a.inputs / n) for n in APK)
    report = {"pillow": pillow_version, "cross_profile": {
        k: metrics(first[k], second[k]) for k in first},
        "jpeg_reference_vs_import": metrics(first["raw_jpeg"], first["jpeg"])}
    rows = [("JPEG", [("JPEG original",first["raw_jpeg"]),("OS196 STEX",first["jpeg"]),
                      ("OS220 STEX",second["jpeg"])]),
            ("PNG", [("OS196 STEX",first["png"]),("OS220 STEX",second["png"])])]
    if a.source_png:
        data = a.source_png.read_bytes()
        require(sha(data) == PNG, "Hash PNG original")
        original = decode(data)
        report["png_reference_vs_import"] = metrics(original, first["png"])
        rows[1][1].insert(0,("PNG original",original))
    report["scale_diagnostics"] = {}
    for name in ("png","jpeg"):
        for method, mode in (("nearest",Image.Resampling.NEAREST),("bilinear",Image.Resampling.BILINEAR)):
            x = first[name].resize((32,32),mode)
            y = second[name].resize((32,32),mode)
            report["scale_diagnostics"][name+"_"+method] = metrics(x,y)
    a.output.mkdir(parents=True, exist_ok=False)
    sheet(rows, a.output / "comparison.png")
    with (a.output / "metrics.json").open("x",encoding="utf8") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print(json.dumps(report))

if __name__ == "__main__":
    main()
