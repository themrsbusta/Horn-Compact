import unittest
from run_native import unpack
from analyze_native import calculate
from pathlib import Path
class NativeTests(unittest.TestCase):
    def test_short(self):
        with self.assertRaises(ValueError):unpack(b"GDST")
    def test_bad_format(self):
        with self.assertRaises(ValueError):unpack(b"BAD!"*8)
    def test_real_and_truncated(self):
        p=Path(__file__).parent/"results/run02/native-stex/tile-100.stex"
        b=p.read_bytes();im,h=unpack(b)
        self.assertEqual(im.size,(96,128))
        with self.assertRaises(ValueError):unpack(b[:-1])
    def test_real_inventory(self):
        result,_=calculate()
        self.assertEqual(len(result["rows"]),12)
        self.assertTrue(all(r["alpha_changed_by_import"]==0 for r in result["rows"]))
if __name__=="__main__":unittest.main()
