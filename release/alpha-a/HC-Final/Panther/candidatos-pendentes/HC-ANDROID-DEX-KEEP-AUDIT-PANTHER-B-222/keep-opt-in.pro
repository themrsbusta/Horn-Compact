# Proposta conservadora opt-in. Revisar junto ao template fonte.
-keepattributes *Annotation*,Signature,InnerClasses,EnclosingMethod
-keepclasseswithmembers,includedescriptorclasses class * { native <methods>; }
-keep class org.godotengine.godot.** { *; }
-keep class com.panthera.hc.sdkconsumer.** { *; }
-keep class androidx.core.app.CoreComponentFactory { *; }
-keep class androidx.core.content.FileProvider { *; }
-keep class androidx.profileinstaller.ProfileInstallReceiver { *; }
-keep class androidx.profileinstaller.ProfileInstallerInitializer { *; }
-keep class androidx.startup.InitializationProvider { *; }
