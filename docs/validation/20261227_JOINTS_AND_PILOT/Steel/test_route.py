"""Reproduce old deficiencies before checking the proposed alternate routes."""
import math
import unittest
import route as m


class RouteTest(unittest.TestCase):
    def test_match_previous(self):
        self.assertAlmostEqual(m.AG / m.area(750, 42, 0), 1.09833463, 6)
        self.assertAlmostEqual(7.452 / m.fillet(19, 1), 1.25775384, 6)
        self.assertAlmostEqual(m.box(0, 18078.965, 1350, 225, 65, 35, .5)['pair_kN'], 105.9366)
        self.assertGreater(m.box(0, 18078.965, 1350, 225, 65, 35, .5)['index'], 1)

    def test_saddle(self):
        self.assertGreater(m.area(720, 52, 106), m.AG)
        self.assertLess(m.area(720, 52, 0), m.AG)
        self.assertLess(m.fillet(12, 180), 106*16*.345*1.25)
        self.assertGreater(m.fillet(14, 180), 106*16*.345*1.25)

    def test_balance(self):
        for H in (0, 970, -970):
            for V in (-1300, 0, 1300):
                a,b=m.reactions(H,V,105)
                self.assertAlmostEqual(a+b,V-105)
                self.assertAlmostEqual((b-a)*3,-H*.890)
                self.assertLess(m.box(H,V)['index'],1)

    def test_apex_signs(self):
        self.assertAlmostEqual(m.action(m.T,-m.C)[0],13624.10054,4)
        self.assertAlmostEqual(m.action(m.T,m.T)[1],-18078.96516,4)
        self.assertLess(max(m.box(*m.action(a,b))['index'] for a in [m.T,-m.C] for b in [m.T,-m.C]),1)
        self.assertGreater(m.box(0,18078.965,q=.70)['index'],1)


if __name__ == '__main__':
    unittest.main()
