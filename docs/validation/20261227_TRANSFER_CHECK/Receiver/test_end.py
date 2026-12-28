"""Receiver trial regression. Run from this folder with python -m unittest."""
import unittest
import math
import end_trial as e


class TestEnd(unittest.TestCase):
    def test_issue(self):
        self.assertGreater(e.T / (4*20*613.11*.2025), 1)
        self.assertAlmostEqual(e.T, 11516.984, 2)
        self.assertLess(e.fit(625, 70, 665)['margin_mm'], 0)
        self.assertGreater(e.fit(625, 0, 665)['margin_mm'], 0)

    def test_eye(self):
        self.assertLess(e.lug(125, .6)['strength_index'], 1)
        self.assertLess(e.lug(220, 1)['strength_index'], 1)
        self.assertGreater(e.lug(125, .7)['strength_index'], 1)
        self.assertLess(e.lug(125, .5, 270)['extension_mm'], 0)
        self.assertAlmostEqual(e.lug(125, .6)['rupture_kN'], .75*.45*125*177)
        self.assertAlmostEqual(e.lug(125, .6)['shear_kN'], .75*.6*.45*250*299.5)

    def test_equilibrium(self):
        for a,b in [(e.T, -e.C), (-e.C, -e.C), (e.T, e.T)]:
            h,v=e.pair(a,b)
            r,t=e.ends(h,v)
            self.assertAlmostEqual(r+t,v)
            self.assertAlmostEqual(3*(r-t),e.ARM*h)
            self.assertAlmostEqual(v,-(a+b)*e.S)

    def test_ring(self):
        self.assertGreater(e.ring(1100,70,1000,1234,500,0)['area_mm2'],
                           e.ring(1100,70,1000,1234,500,4)['area_mm2'])
