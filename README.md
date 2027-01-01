<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="logo-horn-inverted.png">
    <img src="logo-horn.png" alt="Horn Compact" width="512">
  </picture>
</div>

# Horn Compact RC

Horn Compact is a 2D-focused fork of [Godot Engine 3.6](https://github.com/godotengine/godot/tree/3.6-stable), developed by Matte Horn Studios, a Panthera Research brand.

## RC scope

The Android profile targets 2D with GLES2, with ARMv7 and ARM64 export templates. The source retains the 2D engine and editor infrastructure while omitting dedicated 3D modules and their bundled dependencies.

The RC introduces a logic engine interface and a default adapter for the existing main loop. The host routes lifecycle and input events through the selected engine, with leases that protect the loop during dispatch and shutdown. Android export preserves provider authority suffixes when replacing the package name.

Desktop builds for Windows, X11, macOS and UWP require `tools=yes`; standalone runtime builds for those platforms are disabled. Projects requiring the removed 3D modules need the upstream engine or a different build.

## Build

See [build instructions](README-HORN-COMPACT.md) for Android and Windows commands and limitations.

## Validation

OS11 device validation remains deferred. The source includes logic engine test code; tests were not run for this publication. Runtime behavior, audio output, device compatibility and integrated performance remain unverified for this RC. No performance improvement is claimed. This repository contains source; no APK, editor executable or export library is included in this publication.

## License and credits

Godot and retained third-party components keep their original notices. See [LICENSE.txt](LICENSE.txt), [COPYRIGHT.txt](COPYRIGHT.txt), [AUTHORS.md](AUTHORS.md), [credits](CREDITS-HORN-COMPACT.md) and the notices in `thirdparty/`. [LICENSE-HORN-COMPACT.txt](LICENSE-HORN-COMPACT.txt) covers original Horn Compact contributions under MIT.
