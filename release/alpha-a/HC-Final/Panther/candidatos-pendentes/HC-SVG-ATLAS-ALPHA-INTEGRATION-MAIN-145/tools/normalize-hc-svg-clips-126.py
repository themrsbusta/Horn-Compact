"""Flatten rectangular SVG group clips for the Horn Compact asset pipeline.

Only direct, untransformed rectangles inside a clip group are supported.
Unsupported clip usage is rejected rather than silently changing artwork.
"""
import argparse
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path

NS = "http://www.w3.org/2000/svg"
Q = "{" + NS + "}"
ET.register_namespace("", NS)


def number(value):
    if not re.fullmatch(r"-?(?:\d+(?:\.\d*)?|\.\d+)", value):
        raise ValueError("Expected a finite decimal coordinate")
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Invalid coordinate") from exc


def bounds(element):
    x, y, w, h = (number(element.get(k, "0")) for k in ("x", "y", "width", "height"))
    if w <= 0 or h <= 0:
        raise ValueError("Rectangle must have positive size")
    return x, y, x + w, y + h


def decimal_text(value):
    return format(value, "f")


def normalize(data):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("DTD and entities are unsupported")
    root = ET.fromstring(data)
    if root.tag != Q + "svg":
        raise ValueError("Expected SVG")
    ids = {}
    clips = {}
    for element in root.iter():
        if element.tag == Q + "style" or "style" in element.attrib or "class" in element.attrib:
            raise ValueError("CSS is unsupported in clip normalization")
        key = element.get("id")
        if key:
            if key in ids:
                raise ValueError("Duplicate SVG id")
            ids[key] = element
        if element.tag == Q + "clipPath":
            if (not key or set(element.attrib) != {"id", "clipPathUnits"}
                    or element.get("clipPathUnits") != "userSpaceOnUse" or len(element) != 1
                    or element[0].tag != Q + "rect" or len(element[0])
                    or set(element[0].attrib) - {"x", "y", "width", "height"}):
                raise ValueError("Only user-space rectangular clip paths are supported")
            clips[key] = bounds(element[0])
    used = set()
    for element in root.iter():
        if "clip-path" not in element.attrib:
            continue
        match = re.fullmatch(r"url\(#([A-Za-z_][A-Za-z0-9_-]*)\)", element.get("clip-path"))
        if (element.tag != Q + "g" or set(element.attrib) - {"clip-path", "transform"}
                or not match or match[1] not in clips):
            raise ValueError("Only rectangular clips on groups are supported")
        left, top, right, bottom = clips[match[1]]
        for child in list(element):
            if (child.tag != Q + "rect" or len(child)
                    or set(child.attrib) - {"x", "y", "width", "height", "fill", "fill-opacity"}):
                raise ValueError("Clip groups must contain direct, untransformed rectangles")
            x0, y0, x1, y1 = bounds(child)
            x0, y0, x1, y1 = max(x0, left), max(y0, top), min(x1, right), min(y1, bottom)
            if x0 >= x1 or y0 >= y1:
                element.remove(child)
            else:
                for key, value in zip(("x", "y", "width", "height"), (x0, y0, x1-x0, y1-y0)):
                    child.set(key, decimal_text(value))
        del element.attrib["clip-path"]
        used.add(match[1])
    # Remove only definitions that were actually flattened. Reject other references.
    for element in root.iter():
        for value in element.attrib.values():
            if any(re.search(r"#" + re.escape(key) + r"(?:\)|\s|$)", value) for key in used):
                raise ValueError("Clip definition has another reference")
    for parent in root.iter():
        for child in list(parent):
            if child.tag == Q + "clipPath" and child.get("id") in used:
                if parent.tag != Q + "defs":
                    raise ValueError("Clip path must be in defs")
                parent.remove(child)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = normalize(args.input.read_bytes())
    with args.output.open("xb") as output:
        output.write(result)


if __name__ == "__main__":
    main()
