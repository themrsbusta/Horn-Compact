# Horn Compact RC build instructions

The Android profile targets 2D with GLES2. Use SCons 4.7.0, Android NDK 23.2.8568313 and the Android SDK. ARMv7 requires NEON.

```sh
scons platform=android android_arch=arm64v8 android_neon=no ndk_platform=android-21 target=release tools=no profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
scons platform=android android_arch=armv7 android_neon=yes ndk_platform=android-19 target=release tools=no profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
```

The libraries are generated under `platform/android/java/lib/libs/release` for the corresponding ABI. Select GLES2 explicitly in exported projects and inspect the Android manifest: an implicit renderer selection can cause a desktop exporter to declare a GLES3 requirement.

## Windows editor

From the repository root, use the x64 Visual Studio C++ toolchain and SCons:

```sh
scons platform=windows tools=yes target=debug debug_symbols=no optimize=none lto=none
```

Desktop builds for Windows, X11, macOS and UWP require `tools=yes`; standalone runtime builds for those platforms are disabled. Do not apply the Android export profile to the editor. Dedicated 3D modules and their APIs are absent in this source revision. These commands are build instructions. OS11 device validation remains deferred; runtime and performance have not been verified for this RC.
