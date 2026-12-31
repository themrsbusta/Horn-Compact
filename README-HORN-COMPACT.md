# Horn Compact

**Developer label:** Matte Horn Studios  
**Project owner:** Panthera Research  
**Base:** Godot Engine 3.6-stable  
**Distribution:** Public Beta source snapshot ([beta](https://github.com/themrsbusta/Horn-Compact/tree/beta))

Horn Compact is a lightweight, 2D-focused fork. The included profile disables 3D and dedicated 3D modules while retaining the native 2D APIs. GLES2 is the Android renderer. See `LICENSE.txt`, `COPYRIGHT.txt`, `AUTHORS.md`, and `thirdparty/` notices for upstream terms; `LICENSE-HORN-COMPACT.txt` covers only original Horn Compact contributions.

Candidate Android build commands recorded for this snapshot:

```sh
scons platform=android android_arch=arm64v8 android_neon=no ndk_platform=android-21 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
scons platform=android android_arch=armv7 android_neon=yes ndk_platform=android-19 profile=horn-compact-profile.py lto=thin LINKFLAGS=-Wl,--icf=safe
```

ARMv7 requires NEON. These commands are candidate instructions; this Beta publication has no integrated performance benchmark. Build outputs are Android export template libraries.

## Beta behavior and limitations

Android defaults to GLES2 when the project does not explicitly select a driver. Other platforms retain the GLES3 default and include the GLES3 driver in graphics builds. The Android initializer requires GLES2; configure projects explicitly when exporting. Check the exported Android manifest because its default requirements may still advertise GLES3.

OS11 device validation is deferred and was not run for this Beta. Integrated performance, real audio output and physical ARM compatibility remain to be validated. The source snapshot does not include APKs, native libraries or build outputs.
