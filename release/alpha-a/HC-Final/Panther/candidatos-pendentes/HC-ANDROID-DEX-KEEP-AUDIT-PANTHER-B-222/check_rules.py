"""Conservative static contract check, not a ProGuard/R8 parser."""
import json
from pathlib import Path
import re

from derive_rules import ROOT, NATIVE_RULE, GODOT_RULE, APP_RULE, ATTR_RULE


def covered(name, rules):
    for pattern in re.findall(r"(?m)^-keep class ([\w.$*]+)\s*\{\s*\*;\s*\}", rules):
        if pattern == name or (pattern.endswith(".**") and name.startswith(pattern[:-2])):
            return True
    return False


def check(rules, contract):
    errors = []
    for required in (NATIVE_RULE, GODOT_RULE, APP_RULE, ATTR_RULE):
        if required not in rules.splitlines():
            errors.append("Missing required rule: " + required)
    for apk, data in contract["apks"].items():
        for cls in data["manifest_classes_in_dex"] + data["native_class_hints_in_dex"]:
            if not covered(cls, rules):
                errors.append(apk + ": missing class " + cls)
        for method in data["jni_bindings"]:
            if not method["export_matches"]:
                errors.append(apk + ": no named JNI export for " + method["class"] + "." + method["method"])
    return errors


if __name__ == "__main__":
    errors = check((ROOT/"keep-opt-in.pro").read_text(encoding="utf-8"),
                   json.loads((ROOT/"contract.json").read_text(encoding="utf-8")))
    print(json.dumps({"passed": not errors, "errors": errors}))
    raise SystemExit(bool(errors))
