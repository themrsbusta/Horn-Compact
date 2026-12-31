<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="logo-horn-inverted.png">
    <img src="logo-horn.png" alt="Horn Compact" width="512">
  </picture>
</div>

# Horn Compact Beta

Horn Compact is a 2D-focused fork of [Godot Engine 3.6](https://github.com/godotengine/godot/tree/3.6-stable), developed by Matte Horn Studios, a Panthera Research brand.

## Beta scope

The source removes dedicated 3D modules and their bundled dependencies, and retains the 2D engine and editor infrastructure. The Android profile disables 3D and targets GLES2. Android export templates are intended for ARMv7 and ARM64; the Windows editor uses the tools-enabled build.

Removing 3D modules also removes their associated APIs and importers. Projects requiring these features need the upstream engine or a different build.

## Build

See [build instructions](README-HORN-COMPACT.md) for Android and Windows commands and limitations.

## Validation

OS11 device validation is deferred. Runtime behavior, audio output, device compatibility and integrated performance have not been validated for this revision. No performance improvement is claimed. This repository contains source; no APK, editor executable or export library is included in this publication.

## License and credits

Godot and retained third-party components keep their original notices. See [LICENSE.txt](LICENSE.txt), [COPYRIGHT.txt](COPYRIGHT.txt), [AUTHORS.md](AUTHORS.md), [credits](CREDITS-HORN-COMPACT.md) and the notices in `thirdparty/`. [LICENSE-HORN-COMPACT.txt](LICENSE-HORN-COMPACT.txt) covers original Horn Compact contributions under MIT.
