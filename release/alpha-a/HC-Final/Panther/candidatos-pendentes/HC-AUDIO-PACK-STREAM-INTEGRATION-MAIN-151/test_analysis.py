import copy,hashlib,importlib.util,json,unittest
from pathlib import Path
from analysis_core import analyze
ROOT=Path(__file__).resolve().parent
class IntegrationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.contract=json.loads((ROOT/"app/contract.json").read_text(encoding="utf8"))
 def test_pack_identity(self):
  spec=importlib.util.spec_from_file_location("pack",ROOT/"source/pack.py")
  pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
  raw=(ROOT/"app/fixtures.pck").read_bytes()
  self.assertEqual(hashlib.sha256(raw).hexdigest(),self.contract["pack_sha256"])
  entries=pack.read_pack(raw)
  for c in self.contract["cases"]:
   self.assertEqual(hashlib.sha256(entries[c["path"]]).hexdigest(),c["sha256"])
 def test_real_profiles(self):
  for profile in ("control","lean"):
   with self.subTest(profile=profile):
    report=json.loads((ROOT/"results/android"/profile/"report.json").read_text(encoding="utf8"))
    self.assertTrue(analyze(report,self.contract)["passed"])
 def test_missing_and_release_negative(self):
  report=json.loads((ROOT/"results/android/control/report.json").read_text(encoding="utf8"))
  bad=copy.deepcopy(report);bad["missing_detected"]=False
  self.assertFalse(analyze(bad,self.contract)["passed"])
  bad=copy.deepcopy(report);bad["cases"][0]["released"]=False
  self.assertFalse(analyze(bad,self.contract)["passed"])
if __name__=="__main__":unittest.main()

