"""Testes CPU independentes da geracao de imagens."""
import json
from fractions import Fraction
from pathlib import Path
import unittest
from reference import rounded,flood,compose,view,bbox
from verify import verify

ROOT=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=json.loads((ROOT/"fixture.json").read_text(encoding="utf8"))
        cls.labels=(ROOT/"labels.bin").read_bytes()
        cls.coverage=(ROOT/"coverage.bin").read_bytes()
    def test_buffers(self):
        self.assertEqual(len(self.labels),3072)
        self.assertEqual(len(self.coverage),3072)
        self.assertEqual(set(self.labels),{0,1,2,3})
        self.assertTrue(any(0<v<255 for v in self.coverage))
    def test_seeds_and_connected_regions(self):
        for label in (1,2,3):
            seed=self.cfg["seeds"][str(label)]
            filled=flood(self.labels,64,48,seed)
            self.assertEqual(filled.count(label),self.labels.count(label))
            self.assertTrue(all(not f or f==l for f,l in zip(filled,self.labels)))
    def test_cumulative(self):
        filled=None
        for label in (1,2,3):
            filled=flood(self.labels,64,48,self.cfg["seeds"][str(label)],filled)
            for n in range(1,label+1):
                self.assertEqual(filled.count(n),self.labels.count(n))
    def test_negative_leak(self):
        seed=self.cfg["seeds"]["1"]
        correct=flood(self.labels,64,48,seed)
        mutant=flood(self.labels,64,48,seed,respect_label=False)
        self.assertEqual(correct[24*64+32],0)
        self.assertEqual(mutant[24*64+32],1)
        self.assertGreater(sum(a!=b for a,b in zip(correct,mutant)),0)
        self.assertTrue(all(not f for f,l in zip(mutant,self.labels) if l==0))
    def test_round_half_up(self):
        self.assertEqual([rounded(n,2) for n in range(5)],[0,1,1,2,2])
    def test_composition(self):
        ink=self.cfg["ink_rgb"];pal=self.cfg["palette"]
        def half(v): return (v.numerator*2+v.denominator)//(2*v.denominator)
        for ia in (0,1,64,128,200,254,255):
            for label in (0,1,2,3):
                fill=pal[str(label)] if label else [0,0,0,0]
                fa=fill[3]
                a=ia+half(Fraction(fa*(255-ia),255))
                rgb=[half(Fraction(ink[c]*ia*255+fill[c]*fa*(255-ia),a*255))
                     for c in range(3)] if a else [0,0,0]
                self.assertEqual(compose([label],[ia],ink,pal),bytes([*rgb,a]))
    def test_blank_and_scale(self):
        paint=compose(bytes(3072),self.coverage,self.cfg["ink_rgb"],self.cfg["palette"])
        self.assertEqual(paint,(ROOT/"paint-0.rgba").read_bytes())
        s1=view(paint,64,48,self.cfg["bg_rgb"],1)
        s2=view(paint,64,48,self.cfg["bg_rgb"],2)
        self.assertEqual(s1[(95*128+127)*4:(95*128+128)*4],bytes([20,25,36,255]))
        for y in range(48):
            for x in range(64):
                p=(2*y*128+2*x)*4
                self.assertEqual(s2[p:p+4],s2[p+4:p+8])
                self.assertEqual(s2[p:p+4],s2[p+128*4:p+128*4+4])
        self.assertTrue(all(v==255 for v in s1[3::4]))
        self.assertTrue(all(v==255 for v in s2[3::4]))
    def test_invalid_seeds(self):
        for seed in ((-1,0),(64,0),(0,0)):
            with self.assertRaises(ValueError): flood(self.labels,64,48,seed)
    def test_bbox(self):
        a=bytes(16);b=bytearray(a);b[12]=1
        self.assertEqual(bbox(a,b,2,2),[1,1,1,1])
        self.assertIsNone(bbox(a,a,2,2))
    def test_published(self):
        r=verify()
        self.assertTrue(r["passed"])
        self.assertEqual(len(r["rows"]),8)
        self.assertGreater(r["negative"]["leaked_pixels"],0)

if __name__=="__main__":unittest.main(verbosity=2)
