"""Testes inteiramente em memoria."""
import unittest
from compare import W,H,validate_manifest,compare,compare_case

def image():
    return bytes(c for y in range(H) for x in range(W) for c in (x,y,(x*7+y*3)%256,255))

def case():
    return {"id":"rotate_nearest","width":W,"height":H,"roi":[8,8,100,70],
            "filter":"nearest","elapsed_us":100}

def capture(data=None,entry=None):
    c=case() if entry is None else entry
    return validate_manifest({"cases":[c]}),{c["id"]:image() if data is None else data}

class Tests(unittest.TestCase):
    def test_equal(self):
        r=compare(capture(),capture())
        self.assertTrue(r["passed"])
        self.assertEqual(r["rows"][0]["max_error"],0)
    def test_shift_negative(self):
        r=compare(capture(),capture(),shift_x=1)
        self.assertFalse(r["passed"])
        self.assertTrue(r["negative_detected"])
        self.assertEqual(r["rows"][0]["divergent_pixels"],7000)
    def test_uniform_negative_inconclusive(self):
        a=bytes(W*H*4)
        r=compare(capture(a),capture(a),shift_x=1)
        self.assertFalse(r["passed"])
        self.assertEqual(r["status"],"negative_inconclusive")
    def test_pixel_tolerance(self):
        a=image();b=bytearray(a);b[(8*W+8)*4]=18
        self.assertEqual(compare_case(a,b,[8,8,1,1])["divergent_pixels"],1)
        self.assertEqual(compare_case(a,b,[8,8,1,1],10)["divergent_pixels"],0)
    def test_alpha(self):
        a=image();b=bytearray(a);b[(8*W+8)*4+3]=0
        self.assertEqual(compare_case(a,b,[8,8,1,1])["max_error"],255)
    def test_names(self):
        for name in ("../x","a/b","","a.b"):
            c=case();c["id"]=name
            with self.assertRaises(ValueError):validate_manifest({"cases":[c]})
        with self.assertRaises(ValueError):validate_manifest({"cases":[case(),case()]})
    def test_dimensions(self):
        c=case();c["width"]=127
        with self.assertRaises(ValueError):validate_manifest({"cases":[c]})
        with self.assertRaises(ValueError):compare_case(b"",image(),[0,0,1,1])
    def test_roi(self):
        c=case();c["roi"]=[127,0,2,1]
        with self.assertRaises(ValueError):validate_manifest({"cases":[c]})
        with self.assertRaises(ValueError):compare_case(image(),image(),[127,0,1,1],shift_x=1)
    def test_filter_and_time(self):
        for key,value in (("filter","bad"),("elapsed_us",-1),("elapsed_us",float("nan")),("width",True)):
            c=case();c[key]=value
            with self.assertRaises(ValueError):validate_manifest({"cases":[c]})
        c=case();c["filter"]="linear"
        with self.assertRaises(ValueError):compare(capture(),capture(entry=c))
    def test_timing(self):
        c=case();c["elapsed_us"]=125
        self.assertEqual(compare(capture(),capture(entry=c))["rows"][0]["time_us"]["delta"],25)

if __name__=="__main__": unittest.main(verbosity=2)
