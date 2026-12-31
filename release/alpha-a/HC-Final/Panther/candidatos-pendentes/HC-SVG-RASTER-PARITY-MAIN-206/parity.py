"""OS206: compare source and normalized SVG pixels using the existing CPU rasterizer."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
NS = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", NS[1:-1])


def digest(data):
    return hashlib.sha256(data).hexdigest()

def raster_input(data):
    # The normalizer emits an XML declaration, which the cache input rejects.
    return re.sub(br"^<\?xml[^?]*\?>\s*", b"", data, count=1)


def load_dependencies():
    deps = json.loads((ROOT / "dependencies.json").read_text(encoding="utf8"))
    for name, item in deps.items():
        if digest(Path(item["path"]).read_bytes()) != item["sha256"]:
            raise ValueError("Dependency changed: " + name)
    spec = importlib.util.spec_from_file_location("hc188", deps["cache"]["path"])
    cache = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cache)
    pre, _ = cache.load_tools()
    return cache, pre, Path(deps["source"]["path"]).read_bytes()


def variant(source, name, mutation=None):
    if name == "plain" and mutation is None:
        return source
    root = ET.fromstring(source)
    rects = list(root)
    if not rects or any(r.tag != NS + "rect" for r in rects):
        raise ValueError("Expected the supplied rectangle fixture")
    for r in rects:
        root.remove(r)
    if name == "alpha":
        for i, r in enumerate(rects):
            r.set("fill-opacity", "0.5" if i == 0 else "0.75")
    parent = root
    if "clip" in name:
        defs = ET.SubElement(root, NS + "defs")
        clip = ET.SubElement(defs, NS + "clipPath", id="mask", clipPathUnits="userSpaceOnUse")
        ET.SubElement(clip, NS + "rect", x="2", y="2", width="6", height="4")
        if mutation == "clip":
            clip[0].set("width", "3")
        parent = ET.SubElement(root, NS + "g", {"clip-path": "url(#mask)"})
    if "transform" in name:
        transform = "translate(2 1) scale(0.75)" if mutation == "transform" else "translate(1 1) scale(0.75)"
        parent.set("transform", transform) if parent is not root else None
        if parent is root:
            parent = ET.SubElement(root, NS + "g", transform=transform)
    if mutation == "color":
        rects[0].set("fill", "#00ff00")
    if mutation == "alpha":
        rects[0].set("fill-opacity", "0.25")
    for r in rects:
        parent.append(r)
    return ET.tostring(root, encoding="utf-8")


def metrics(a, b, width, height):
    if len(a) != len(b) or len(a) != width * height * 4:
        raise ValueError("Invalid RGBA dimensions")
    maxima = [0] * 4
    counts = [0] * 4
    different = 0
    points = []
    for i in range(0, len(a), 4):
        delta = [abs(a[i + c] - b[i + c]) for c in range(4)]
        for c, d in enumerate(delta):
            maxima[c] = max(maxima[c], d)
            counts[c] += int(d != 0)
        if any(delta):
            different += 1
            points.append(((i // 4) % width, (i // 4) // width))
    box = None if not points else [
        min(x for x, _ in points), min(y for _, y in points),
        max(x for x, _ in points) + 1, max(y for _, y in points) + 1]
    return dict(max_abs_rgba=maxima, changed_by_channel=counts,
                changed_pixels=different, bbox_xyxy=box)


def panel(cache, a, b, w, h):
    pixels = bytearray()
    for y in range(h):
        pixels.extend(a[y*w*4:(y+1)*w*4])
        pixels.extend(b[y*w*4:(y+1)*w*4])
        for x in range(w):
            i = (y*w+x)*4
            d = max(abs(a[i+c]-b[i+c]) for c in range(4))
            pixels.extend((d, 0, 0, 255))
    return cache.png(bytes(pixels), w*3, h)


def calculate():
    cache, pre, source = load_dependencies()
    records, images = [], {}
    for name in ("plain", "alpha", "transform", "clip", "clip-transform"):
        original = variant(source, name)
        normalized = pre.normalizer.normalize(original)
        canon_a, w, h = cache.canonical(original)
        canon_b, wb, hb = cache.canonical(raster_input(normalized))
        if (w, h) != (wb, hb):
            raise ValueError("Viewport changed")
        pre.validate(canon_a)
        pre.validate(canon_b)
        mutations = ["color", "alpha"]
        if "transform" in name:
            mutations.append("transform")
        if "clip" in name:
            mutations.append("clip")
        for scale in (1, 2, 4):
            for mode in ("straight", "opaque"):
                a = cache.raster(pre, canon_a, w, h, scale, mode, (20, 25, 36))
                b = cache.raster(pre, canon_b, w, h, scale, mode, (20, 25, 36))
                width, height = w * scale, h * scale
                parity = metrics(a, b, width, height)
                if parity["changed_pixels"]:
                    raise ValueError("Normalization changed pixels: " + name)
                negatives = {}
                for mutation in mutations:
                    altered = pre.normalizer.normalize(variant(source, name, mutation))
                    canon, _, _ = cache.canonical(raster_input(altered))
                    pixels = cache.raster(pre, canon, w, h, scale, mode, (20, 25, 36))
                    result = metrics(b, pixels, width, height)
                    if not result["changed_pixels"]:
                        raise ValueError("Negative control was not detected: " + mutation)
                    negatives[mutation] = result
                filename = f"{name}-{scale}x-{mode}.png"
                images[filename] = panel(cache, a, b, width, height)
                records.append(dict(case=name, scale=scale, alpha=mode,
                    source_sha256=digest(original), normalized_sha256=digest(normalized),
                    source_rgba_sha256=digest(a), normalized_rgba_sha256=digest(b),
                    image=filename, image_sha256=digest(images[filename]),
                    parity=parity, negatives=negatives))
    return dict(format="hc-svg-parity/1", renderer="OS188 CPU raster / OS128 compiler",
                sampling="pixel-center, RGBA8 straight, top-down, half-up",
                background_rgb=[20, 25, 36], cases=records), images


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    report, images = calculate()
    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    if args.build:
        for name, data in images.items():
            with (ROOT / "images" / name).open("xb") as out:
                out.write(data)
        with (ROOT / "evidence.json").open("xb") as out:
            out.write(encoded)
    else:
        if (ROOT / "evidence.json").read_bytes() != encoded:
            raise ValueError("Evidence differs")
        for name, data in images.items():
            if (ROOT / "images" / name).read_bytes() != data:
                raise ValueError("Image differs: " + name)
    print(json.dumps(dict(cases=len(report["cases"]), images=len(images),
          negatives=sum(len(r["negatives"]) for r in report["cases"]),
          evidence_sha256=digest(encoded))))


if __name__ == "__main__":
    main()
