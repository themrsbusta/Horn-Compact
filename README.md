# Horn Compact

Horn Compact is an open-source, lightweight 2D game engine based on Godot 3.6-stable, developed by Matte Horn Studios, a Panthera Research brand.

## Objectives

- Reduce memory, CPU and GPU requirements on low-end mobile devices.
- Preserve the 2D APIs and functionality needed by games.
- Reduce unnecessary engine components and distribution size.
- Prioritize stability and smooth gameplay.

## Development status

Beta is a 2D-focused source snapshot. The Android profile targets GLES2 and disables dedicated 3D modules. Android now defaults to GLES2; other platforms retain the GLES3 default. The source snapshot is tagged [beta](https://github.com/themrsbusta/Horn-Compact/tree/beta).

Integrated performance and physical device compatibility remain unverified. OS11 device validation is deferred and was not run for this Beta. No performance gain is claimed.

## Building

See [Android build instructions](README-HORN-COMPACT.md). The current focus is Android ARMv7 and ARM64 export templates.

## License and attribution

Horn Compact is a fork of [Godot Engine](https://github.com/godotengine/godot). Original Godot and third-party notices remain applicable. See [upstream license](LICENSE.txt), [copyright notices](COPYRIGHT.txt), [authors](AUTHORS.md), [credits](CREDITS-HORN-COMPACT.md) and [Horn Compact contributions license](LICENSE-HORN-COMPACT.txt).

Original Horn Compact contributions are licensed under MIT by Panthera Research.
