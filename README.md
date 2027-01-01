<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="logo-horn-inverted.png">
    <img src="logo-horn.png" alt="Horn Compact" width="512">
  </picture>
</div>

# Horn Compact RC

Horn Compact is a 2D-focused fork of [Godot Engine 3.6](https://github.com/godotengine/godot/tree/3.6-stable), developed by Matte Horn Studios, a Panthera Research brand.

## RC scope

The Android profile targets 2D with GLES2. The source retains the 2D engine and editor infrastructure while omitting dedicated 3D modules and their bundled dependencies.

The RC introduces a logic engine interface and a default adapter for the existing main loop. The host routes lifecycle and input events through the selected engine, with leases that protect the loop during dispatch and shutdown. Android export preserves provider authority suffixes when replacing the package name.

Desktop builds for Windows, X11, macOS and UWP require `tools=yes`; standalone runtime builds for those platforms are disabled. Projects requiring the removed 3D modules need the upstream engine or a different build.

## Validation and delivered artifacts

The RC's four ABI-only Android test APKs passed scene rendering and touch checks in an Android emulator:

| ABI | Observed result |
| --- | --- |
| x86_64 | Scene and touch passed |
| x86 | Scene and touch passed |
| arm64-v8a | Scene and touch passed via the emulator's native bridge |
| armeabi-v7a | Scene and touch passed via the emulator's native bridge |

These checks do not establish physical Android device compatibility or validate a universal multi-ABI APK. The APKs use test signing. Multitouch idempotence was not verified. The corrected icon and splash were visually checked on x86_64; the splash capture was taken during a transition.

The Windows editor was delivered in the local RC package. Its native OpenGL initialization on an RX 6600 and legacy export were checked. The isolated initialization check did not benchmark rendering. iOS remains untested.

Production signing and the final review of third-party rights and notices remain pending for commercial distribution. No integrated performance improvement is claimed. This repository contains source; the test APKs and Windows executable are not included here.

## Build

See [build instructions](README-HORN-COMPACT.md) for Android and Windows commands and limitations.

## License and credits

Godot and retained third-party components keep their original notices. See [LICENSE.txt](LICENSE.txt), [COPYRIGHT.txt](COPYRIGHT.txt), [AUTHORS.md](AUTHORS.md), [credits](CREDITS-HORN-COMPACT.md) and the notices in `thirdparty/`. [LICENSE-HORN-COMPACT.txt](LICENSE-HORN-COMPACT.txt) covers original Horn Compact contributions under MIT.
