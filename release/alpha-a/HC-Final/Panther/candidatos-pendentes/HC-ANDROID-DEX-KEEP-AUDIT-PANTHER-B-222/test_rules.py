import copy
import json
import unittest

from check_rules import check, covered
from derive_rules import ROOT, NATIVE_RULE, GODOT_RULE, APP_RULE, ATTR_RULE


class RuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = (ROOT/"keep-opt-in.pro").read_text(encoding="utf-8")
        cls.contract = json.loads((ROOT/"contract.json").read_text(encoding="utf-8"))

    def test_current_contract(self):
        self.assertEqual(check(self.rules, self.contract), [])
        self.assertEqual(set(self.contract["apks"]), {"stock.apk", "v17.apk"})
        for data in self.contract["apks"].values():
            self.assertEqual(len(data["jni_bindings"]), 36)
            self.assertEqual(len(data["manifest_classes_in_dex"]), 8)

    def test_missing_native_rule(self):
        self.assertTrue(check(self.rules.replace(NATIVE_RULE, ""), self.contract))

    def test_missing_godot_callbacks(self):
        self.assertTrue(check(self.rules.replace(GODOT_RULE, ""), self.contract))

    def test_missing_app_callbacks(self):
        self.assertTrue(check(self.rules.replace(APP_RULE, ""), self.contract))

    def test_missing_manifest_component(self):
        line = "-keep class androidx.core.content.FileProvider { *; }"
        self.assertTrue(check(self.rules.replace(line, ""), self.contract))

    def test_missing_attributes(self):
        self.assertTrue(check(self.rules.replace(ATTR_RULE, ""), self.contract))

    def test_unmatched_jni(self):
        contract = copy.deepcopy(self.contract)
        contract["apks"]["stock.apk"]["jni_bindings"][0]["export_matches"] = []
        self.assertTrue(check(self.rules, contract))

    def test_uncovered_reflection_hint(self):
        contract = copy.deepcopy(self.contract)
        contract["apks"]["stock.apk"]["native_class_hints_in_dex"].append("example.UnknownCallback")
        self.assertTrue(check(self.rules, contract))

    def test_package_boundary(self):
        self.assertTrue(covered("org.godotengine.godot.Godot", self.rules))
        self.assertFalse(covered("org.godotengine.godotother.Godot", self.rules))


if __name__ == "__main__":
    unittest.main()
