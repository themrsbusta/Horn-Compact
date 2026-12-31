"""Functions used to generate source files during build time

All such functions are invoked in a subprocess on Windows to prevent build flakiness.

"""
import os
import base64
import struct
import xml.etree.ElementTree as ET
from platform_methods import subprocess_main
from compat import StringIO


def _default_project_icon_png(fname):
    # The bundled SVG contains one PNG because NanoSVG cannot render embedded images.
    image = ET.parse(fname).getroot().find("{http://www.w3.org/2000/svg}image")
    if image is None:
        raise ValueError("Default project icon must contain a PNG image")
    uri = image.get("{http://www.w3.org/1999/xlink}href", image.get("href", ""))
    prefix = "data:image/png;base64,"
    if not uri.startswith(prefix):
        raise ValueError("Default project icon must embed a PNG")
    png = base64.b64decode(uri[len(prefix):], validate=True)
    if (len(png) < 24 or png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR"
            or struct.unpack(">II", png[16:24]) != (256, 256)):
        raise ValueError("Default project icon PNG must be 256x256")
    return png


def make_editor_icons_action(target, source, env):

    dst = target[0]
    svg_icons = source

    icons_string = StringIO()
    default_project_png = None

    for f in svg_icons:

        fname = str(f)

        icons_string.write('\t"')

        if os.path.basename(fname) == "icon_default_project_icon.svg":
            if default_project_png is not None:
                raise ValueError("Duplicate default project icon")
            default_project_png = _default_project_icon_png(fname)
        else:
            with open(fname, "rb") as svgf:
                b = svgf.read(1)
                while len(b) == 1:
                    icons_string.write("\\" + str(hex(ord(b)))[1:])
                    b = svgf.read(1)

        icons_string.write('"')
        if fname != svg_icons[-1]:
            icons_string.write(",")
        icons_string.write("\n")

    s = StringIO()
    s.write("/* THIS FILE IS GENERATED DO NOT EDIT */\n")
    s.write("#ifndef _EDITOR_ICONS_H\n")
    s.write("#define _EDITOR_ICONS_H\n")
    s.write("static const int editor_icons_count = {};\n".format(len(svg_icons)))
    s.write("static const char *editor_icons_sources[] = {\n")
    s.write(icons_string.getvalue())
    s.write("};\n\n")
    s.write("static const char *editor_icons_names[] = {\n")

    # this is used to store the indices of thumbnail icons
    thumb_medium_indices = []
    thumb_big_indices = []
    index = 0
    for f in svg_icons:

        fname = str(f)

        icon_name = os.path.basename(fname)[5:-4].title().replace("_", "")
        # some special cases
        if icon_name in ["Int", "Bool", "Float"]:
            icon_name = icon_name.lower()
        if icon_name.endswith("MediumThumb"):  # don't know a better way to handle this
            thumb_medium_indices.append(str(index))
        if icon_name.endswith("BigThumb"):  # don't know a better way to handle this
            thumb_big_indices.append(str(index))

        s.write('\t"{0}"'.format(icon_name))

        if fname != svg_icons[-1]:
            s.write(",")
        s.write("\n")

        index += 1

    s.write("};\n")

    if thumb_medium_indices:
        s.write("\n\n")
        s.write("static const int editor_md_thumbs_count = {};\n".format(len(thumb_medium_indices)))
        s.write("static const int editor_md_thumbs_indices[] = {")
        s.write(", ".join(thumb_medium_indices))
        s.write("};\n")
    if thumb_big_indices:
        s.write("\n\n")
        s.write("static const int editor_bg_thumbs_count = {};\n".format(len(thumb_big_indices)))
        s.write("static const int editor_bg_thumbs_indices[] = {")
        s.write(", ".join(thumb_big_indices))
        s.write("};\n")

    if default_project_png is None:
        raise ValueError("Missing default project icon")
    s.write("static const unsigned char editor_default_project_icon_png[] = {\n")
    for offset in range(0, len(default_project_png), 16):
        s.write("\t" + ", ".join("0x%02x" % v for v in default_project_png[offset:offset + 16]) + ",\n")
    s.write("};\n")

    s.write("#endif\n")

    with open(dst, "w") as f:
        f.write(s.getvalue())

    s.close()
    icons_string.close()


if __name__ == "__main__":
    subprocess_main(globals())
