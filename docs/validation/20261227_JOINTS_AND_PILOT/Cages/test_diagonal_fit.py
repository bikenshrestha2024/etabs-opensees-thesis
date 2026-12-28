"""Isolated fit regressions for the 235303 trial. No physical model is edited."""
import unittest
import diagonal_fit as fit

class TestFit(unittest.TestCase):
    def test_paired_bound(self):
        for source, target in ((26,21),(26,29),(32.25,10.25)):
            for n,v in ((0,300),(2000,0),(2000,300)):
                self.assertGreaterEqual(fit.demand(v,n,source)*fit.bound(source,target)+1e-8, fit.demand(v,n,target))
    def test_missing_second_gap(self):
        self.assertLess(fit.side_gap(92,157),25)
        self.assertEqual(fit.side_gap(92,126),32)
    def test_roof(self):
        self.assertLess(fit.cover(32.25,128,1728),0)
        self.assertGreater(fit.cover(10.25,394,1728),40)
    def test_stud_mask(self):
        self.assertTrue(fit.barrier(0,0,0,0,1000,1,0,100))
        self.assertFalse(fit.barrier(2000,0,0,0,1000,1,0,100))
    def test_lengths(self):
        self.assertEqual(fit.cage(32,9,12)[:2],(126,574))
        self.assertEqual(fit.cage(32,6,16)[:2],(138,394))

if __name__=='__main__':
    unittest.main()
