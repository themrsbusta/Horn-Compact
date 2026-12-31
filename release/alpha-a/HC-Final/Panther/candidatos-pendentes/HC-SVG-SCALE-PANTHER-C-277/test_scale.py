import hashlib, json, unittest
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from scale import inspect_svg, scale_svg, require
from prepare import ASSETS, FACTORS

P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def source(name):return (P/"scales"/name/"native.svg").read_bytes()
def contents(e):
    return (e.tag,dict(e.attrib),e.text,e.tail,[contents(c) for c in e])
class ScaleTests(unittest.TestCase):
    def test_sources(self):
        for name,(_,h) in ASSETS.items():
            with self.subTest(name=name):self.assertEqual(sha(source(name)),h)
    def test_all_derivatives(self):
        m=json.loads((P/"assets.json").read_bytes())
        for name in ASSETS:
            raw=source(name)
            for label,f in FACTORS.items():
                with self.subTest(name=name,scale=label):
                    b=(P/"scales"/name/(label+".svg")).read_bytes()
                    self.assertEqual(b,scale_svg(raw,f))
                    self.assertEqual(sha(b),m["assets"][name]["derivatives"][label]["sha256"])
                    x,y=ET.fromstring(raw),ET.fromstring(b)
                    self.assertEqual([contents(c) for c in x],[contents(c) for c in y])
                    dx,vx=inspect_svg(raw);dy,vy=inspect_svg(b)
                    self.assertEqual([v*Decimal(f) for v,u in dx],[v for v,u in dy])
                    if vx is not None:self.assertEqual(vx,vy)
                    elif f!="1":self.assertEqual(vy,(Decimal(0),Decimal(0),dx[0][0],dx[1][0]))
                    else:self.assertIsNone(vy)
                    for k in ("width","height","viewBox"):
                        x.attrib.pop(k,None);y.attrib.pop(k,None)
                    self.assertEqual(x.attrib,y.attrib)
    def test_identity(self):
        for n in ASSETS:self.assertEqual(scale_svg(source(n),1),source(n))
    def test_prefix_bom_and_units(self):
        b=b'\xef\xbb\xbf<?xml version="1.0" encoding="UTF-8"?><s:svg xmlns:s="http://www.w3.org/2000/svg" width="12px" height="8px"><s:rect width="12" height="8"/></s:svg>'
        out=scale_svg(b,"0.5")
        self.assertIn(b'width="6px"',out)
        self.assertIn(b'viewBox="0 0 12 8"',out)
        self.assertTrue(out.endswith(b'<s:rect width="12" height="8"/></s:svg>'))
        self.assertTrue(out.startswith(b'\xef\xbb\xbf'))
    def test_invalid_factors(self):
        for f in (0,-1,True,float("nan"),float("inf"),"1e100"):
            with self.subTest(f=f),self.assertRaises(ValueError):scale_svg(source("badge"),f)
    def test_invalid_svg(self):
        pre=b'<svg xmlns="http://www.w3.org/2000/svg" '
        for b in (pre+b'width="50%" height="8"/>',pre+b'width="8"/>',
          pre+b'width="8" height="8" viewBox="0 0 0 8"/>',
          pre+b'width="8" height="8" style="width:4px"/>',
          b'<!DOCTYPE svg [<!ENTITY a "8">]>'+pre+b'width="&a;" height="8"/>',
          pre+b'width="8" height="8"><style>svg{width:4px}</style></svg>',
          pre+b'width="8" height="8"><animate attributeName="width"/></svg>',
          pre+b'width="8" height="8">'):
            with self.subTest(b=b),self.assertRaises(ValueError):scale_svg(b,2)
    def test_tampered_source_hash(self):
        b=source("badge").replace(b"#203e4a",b"#203e4b")
        self.assertNotEqual(sha(b),ASSETS["badge"][1])
    def test_pixel_budget(self):
        m=json.loads((P/"assets.json").read_bytes())
        for n in ASSETS:
            base=m["assets"][n]["derivatives"]["native"]["rgba8_payload_bytes"]
            for label,mult in (("half",Decimal(".25")),("double",Decimal(4))):
                self.assertEqual(m["assets"][n]["derivatives"][label]["rgba8_payload_bytes"],base*mult)
if __name__=="__main__":unittest.main()
