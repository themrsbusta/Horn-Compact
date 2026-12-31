import unittest
from PIL import Image
import visual

class VisualTests(unittest.TestCase):
    def test_pixels_and_channels(self):
        a=Image.new("RGBA",(2,1),(0,0,0,0))
        b=a.copy(); b.putpixel((1,0),(2,4,6,8))
        m=visual.metrics(a,b)
        self.assertEqual(m["different_pixels"],1)
        self.assertEqual(m["max_abs_rgba"],[2,4,6,8])
        self.assertEqual(m["mae_rgba"],[1,2,3,4])
    def test_incompatible_images(self):
        with self.assertRaises(ValueError):
            visual.metrics(Image.new("RGBA",(1,1)),Image.new("RGBA",(2,1)))
    def test_components_are_four_connected(self):
        self.assertEqual(visual.components({(0,0),(1,0),(2,1),(2,2),(3,3)},4,4),[2,2])
    def test_alpha_threshold_and_palette(self):
        a=Image.new("RGBA",(3,1))
        a.putpixel((0,0),(255,0,0,255));a.putpixel((1,0),(255,0,0,128))
        a.putpixel((2,0),(255,0,0,127))
        g=visual.geometry(a,["#ff0000"])
        self.assertEqual(g["alpha_bbox"],(0,0,3,1))
        self.assertEqual(g["colors"]["#ff0000"],{"pixels":2,"components_ge2":[2]})
    def test_reference_size(self):
        a=Image.new("RGBA",(8,8),(50,90,120,255))
        self.assertEqual(visual.qresize(a,(4,4)).size,(4,4))

if __name__=="__main__":unittest.main()
