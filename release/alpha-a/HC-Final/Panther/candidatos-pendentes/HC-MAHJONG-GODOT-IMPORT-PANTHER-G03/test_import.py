import unittest
from extract import decode_stex
from analyze import diff,geometry
from PIL import Image
from pathlib import Path
class Tests(unittest.TestCase):
    def test_diff(self):
        a=Image.new("RGBA",(1,1),(0,0,0,0));b=Image.new("RGBA",(1,1),(1,2,3,4))
        self.assertEqual(diff(a,b)["max_rgba"],[1,2,3,4])
        self.assertEqual(diff(a,b)["pixels"],1)
    def test_incompatible(self):
        with self.assertRaises(ValueError):diff(Image.new("RGBA",(1,1)),Image.new("RGBA",(2,1)))
    def test_invalid_stex(self):
        with self.assertRaises(ValueError):decode_stex(b"BAD!"*10)
    def test_truncated_stex(self):
        p=Path(__file__).parent/"results/run02/stex/tile-100.stex"
        with self.assertRaises(ValueError):decode_stex(p.read_bytes()[:-1])
    def test_alpha(self):
        a=Image.new("RGBA",(2,1));a.putpixel((1,0),(9,8,7,128))
        self.assertEqual(geometry(a),dict(bbox=(1,0,2,1),alpha_sum=128))
if __name__=="__main__":unittest.main()
