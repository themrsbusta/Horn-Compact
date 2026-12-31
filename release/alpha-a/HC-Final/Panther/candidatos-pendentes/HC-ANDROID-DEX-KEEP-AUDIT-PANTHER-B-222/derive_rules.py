"""Derive a conservative opt-in keep proposal from the inspected local APKs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from dex_inventory import ROOT, INPUT, AAPT, PINS, sha

SDK = Path("C:/Users/Busta/AppData/Local/Android/Sdk")
PG = Path("C:/Users/Busta/.gradle/caches/modules-2/files-2.1/net.sf.proguard/proguard-base/5.3.3/"
          "988b6b0636ce343d4962b3b37f6319dcc6e99a61/proguard-base-5.3.3.jar")
NATIVE_RULE = "-keepclasseswithmembers,includedescriptorclasses class * { native <methods>; }"
GODOT_RULE = "-keep class org.godotengine.godot.** { *; }"
APP_RULE = "-keep class com.panthera.hc.sdkconsumer.** { *; }"
ATTR_RULE = "-keepattributes *Annotation*,Signature,InnerClasses,EnclosingMethod"


def jni_escape(s):
    return "".join({"_": "_1", "/": "_", ";": "_2", "[": "_3",
                    "$": "_00024"}.get(c, c if c.isalnum() else "_0%04x" % ord(c)) for c in s)


def derive(inventory):
    reports = {}
    all_manifest_classes = set()
    for name, apk in inventory["apks"].items():
        p = subprocess.run([str(AAPT), "dump", "xmltree", str(INPUT/name), "AndroidManifest.xml"],
                           capture_output=True, check=True)
        text = p.stdout.decode("utf-8", "replace")
        classes = {c[1:-1].replace("/", ".") for d in apk["dex"].values()
                   for c in d["classes"] if c.startswith("L") and c.endswith(";")}
        mentions = set(re.findall(r'"([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+)"', text))
        manifest_classes = sorted(mentions & classes)
        all_manifest_classes.update(manifest_classes)
        exports = {s for lib in apk["native_libraries"].values() for s in lib["jni_exports"]}
        natives = [m for d in apk["dex"].values() for m in d["native_methods"]]
        hints = {s.replace("/", ".") for lib in apk["native_libraries"].values()
                 for s in lib["class_string_hints"]}
        bindings = []
        for m in natives:
            symbol = "Java_" + jni_escape(m["class"][1:-1]) + "_" + jni_escape(m["method"])
            matches = sorted(s for s in exports if s == symbol or s.startswith(symbol + "__"))
            bindings.append({**m, "export_matches": matches})
        reports[name] = {"manifest_classes_in_dex": manifest_classes,
                         "native_class_hints_in_dex": sorted(hints & classes),
                         "native_class_hints_unresolved": sorted(hints - classes),
                         "manifest_class_mentions_not_in_dex": sorted(
                             x for x in mentions - classes if x[0].isupper()),
                         "jni_bindings": bindings,
                         "reflection_api_reference_count": sum(len(d["reflection_api_refs"])
                             for d in apk["dex"].values())}
    lines = ["# Proposta conservadora opt-in. Revisar junto ao template fonte.",
             ATTR_RULE, NATIVE_RULE, GODOT_RULE, APP_RULE]
    for name in sorted(all_manifest_classes):
        if not name.startswith(("org.godotengine.godot.", "com.panthera.hc.sdkconsumer.")):
            lines.append("-keep class " + name + " { *; }")
    return reports, "\n".join(lines) + "\n"


def tool_inventory():
    sdk_pg = SDK/"tools/proguard/lib/proguard.jar"
    files = [PG, sdk_pg, SDK/"tools/proguard/proguard-android.txt", SDK/"tools/proguard/proguard-android-optimize.txt",
             SDK/"tools/proguard/proguard-project.txt", SDK/"build-tools/27.0.3/mainDexClasses.rules",
             SDK/"build-tools/27.0.3/mainDexClassesNoAapt.rules"]
    result = []
    for p in files:
        result.append({"path": str(p), "present": p.is_file(),
                       "sha256": sha(p.read_bytes()) if p.is_file() else None})
    with zipfile.ZipFile(PG) as z:
        version = z.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
    versions = {}
    for p in (PG, sdk_pg):
        with zipfile.ZipFile(p) as z:
            match = re.search(rb"ProGuard, version [0-9.]+", z.read("proguard/ProGuard.class"))
            versions[str(p)] = match[0].decode("ascii") if match else "unidentified"
    return {"files": result, "proguard_versions": versions, "proguard_jar_manifest": version,
            "r8": "No standalone R8 JAR found in inspected Gradle cache and SDK paths"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args()
    inventory = json.loads((ROOT/"inventory.json").read_text(encoding="utf-8"))
    reports, rules = derive(inventory)
    report = {"format": "hc222-keep-contract/1", "apks": reports, "tools": tool_inventory()}
    for name, text in (("keep-opt-in.pro", rules), ("contract.json", json.dumps(report, indent=2)+"\n")):
        path = ROOT/name
        if a.verify:
            if path.read_text(encoding="utf-8") != text:
                raise ValueError("Derived output differs: " + name)
        else:
            if a.refresh and not path.is_file():
                raise ValueError("Refresh requires existing audit output")
            with path.open("w" if a.refresh else "x", encoding="utf-8") as f:
                f.write(text)
    print(json.dumps({n: {"manifest_classes": len(v["manifest_classes_in_dex"]),
                          "jni_methods": len(v["jni_bindings"]),
                          "without_named_export": sum(not x["export_matches"] for x in v["jni_bindings"])}
                      for n, v in reports.items()}))


if __name__ == "__main__":
    main()
