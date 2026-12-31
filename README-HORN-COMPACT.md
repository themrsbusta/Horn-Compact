# Horn Compact Godot 3.6 Android 2D fork

The source is based on Godot 3.6 stable. The included profile disables 3D
and dedicated 3D modules. The native 2D APIs remain enabled. GLES2 is the
Android renderer. See LICENSE.txt and COPYRIGHT.txt for upstream terms.

Build with Python, SCons, Android SDK and NDK 23.2.8568313.
Set ANDROID_SDK_ROOT to the installed SDK and HC_ANDROID_16K=1.
From this source directory run one of the following commands:

    scons platform=android android_arch=arm64v8 android_neon=no ndk_platform=android-21 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
    scons platform=android android_arch=armv7 android_neon=yes ndk_platform=android-19 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe

ARMv7 requires NEON. Build outputs are Android export template libraries.
This source package is for internal use. Retain upstream notices.
