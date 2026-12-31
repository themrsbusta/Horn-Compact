import unittest
import oracle as o


class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = o.render(o.ROOT / 'atlas.svg')

    def pixel(self, x, y):
        i = (y * o.W + x) * 4
        return list(self.atlas[i:i+4])

    def test_border(self):
        for y in range(o.H):
            for x in range(o.W):
                if x < 4 or x >= 60 or y < 4 or y >= 44:
                    self.assertEqual(self.pixel(x,y), [0,0,0,0])

    def test_adjacent(self):
        self.assertEqual(self.pixel(17,4), [232,92,72,64])
        self.assertEqual(self.pixel(18,4), [54,154,212,128])
        self.assertEqual(self.pixel(32,4), [114,201,88,191])

    def test_over_background(self):
        for bg, expected in [([20,25,36],[73,42,45,255]),
                             ([238,231,213],[236,196,178,255])]:
            self.assertEqual(list(o.composite(bytes([232,92,72,64]),bg)),expected)
            self.assertEqual(list(o.composite(bytes(4),bg)),bg+[255])

    def test_transparent_rgb(self):
        self.assertEqual(o.compare(bytes([255,0,0,0]),bytes(4),1,1)['divergent_pixels'],0)

    def test_negative_alpha(self):
        mutant=o.render(o.ROOT/'atlas-alpha-mutant.svg')
        m=o.compare(self.atlas,mutant)
        self.assertEqual(m['bbox_xyxy'],[32,4,46,24])
        self.assertEqual(m['divergent_pixels'],280)

    def test_swap_and_regions(self):
        cfg=o.config(); a,b=[t['rect'] for t in cfg['tiles'][:2]]
        swapped=o.swap(self.atlas,a,b)
        self.assertEqual(o.crop(swapped,a),o.crop(self.atlas,b))
        self.assertEqual(o.compare(self.atlas,swapped)['bbox_xyxy'],[4,4,32,24])
        self.assertEqual(o.swap(swapped,a,b),self.atlas)

    def test_invalid_input(self):
        with self.assertRaises(ValueError): o.compare(b'',b'',1,1)
        with self.assertRaises(ValueError): o.compare(bytes(4),bytes(4),1,1,'opaque')
        with self.assertRaises(ValueError): o.crop(self.atlas,[63,0,2,1])


if __name__=='__main__':
    unittest.main()
