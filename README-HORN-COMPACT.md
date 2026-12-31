# Horn Compact

**Developer label:** Matte Horn Studios  
**Project owner:** Panthera Research  
**Base:** Godot Engine 3.6-stable  
**Distribution:** Public Alpha source snapshot ([alpha](https://github.com/themrsbusta/Horn-Compact/tree/alpha))

Horn Compact is a lightweight, 2D-focused fork. The included profile disables 3D and dedicated 3D modules while retaining the native 2D APIs. GLES2 is the Android renderer. See `LICENSE.txt`, `COPYRIGHT.txt`, `AUTHORS.md`, and `thirdparty/` notices for upstream terms; `LICENSE-HORN-COMPACT.txt` covers only original Horn Compact contributions.

Candidate Android build commands recorded for this snapshot:

```sh
scons platform=android android_arch=arm64v8 android_neon=no ndk_platform=android-21 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
scons platform=android android_arch=armv7 android_neon=yes ndk_platform=android-19 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
```

ARMv7 requires NEON. These commands are candidate instructions; this Alpha publication was not compiled or benchmarked. Build outputs are Android export template libraries.
