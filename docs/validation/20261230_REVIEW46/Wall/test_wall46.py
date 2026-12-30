"""Offline numeric tests. No solver or trial files needed."""
import math
import unittest
import wall46 as w


def original(s):
    return dict(pier="Y12_stub", plate_mm=55 if s <= 5 else 36,
                net_mm=545 if s <= 5 else 564, fck_MPa=45, length_mm=6000,
                web_bars=[12., 125.], horizontal_bars=[20., 125.], end_bars=None,
                vertical_steel_mm2=math.pi * 12**2 * 6000 / 250)


class TestWall(unittest.TestCase):
    def test_conservation(self):
        for s in range(1, 26):
            old = original(s)
            a = w.section(old, s, "Wall46")
            self.assertEqual(a["net_mm"] + a["plate_mm"], 800 if s <= 13 else 650)
            self.assertGreaterEqual(a["vertical_mm2"], old["vertical_steel_mm2"])
            self.assertEqual(a["web_spacing_mm"], 100 if s <= 13 else 125)
            self.assertEqual(a["plate_mm"], 80 if s < 4 else old["plate_mm"])

    def test_plate_only_removes_net_rc(self):
        sec = original(1)
        a = w.net_rc(w.section(sec, 1, "L5R40"), 8500)
        b = w.net_rc(w.section(sec, 1, "PlateOnly"), 8500)
        self.assertAlmostEqual(b["RC"] / a["RC"], 545 / 520)

    def test_rounding_does_not_clear_s13(self):
        q = w.net_rc(w.section(original(13), 13, "M55Check"), 14657.489972583942)
        self.assertEqual(f"{q['RC']:.3f}", "1.000")
        self.assertGreater(q["RC"], 1.)
        self.assertTrue(q["RC_flag"])
        self.assertIsNone(q["mesh_ratio"])

    def test_same_step_no_cross_peak(self):
        x = w.np.zeros((3, 24))
        T, L = 55., 2000.
        fy = .9 * 345
        x[0, 7] = -.9 * fy * T * L / 1000
        x[1, 8] = -.9 * fy * T * L**2 / 4e6
        x[2, 6] = -.3 * .6 * fy * T * L / 1000
        result = w.interaction(x, T, L)
        self.assertEqual(result["NMV_step"], 1)
        self.assertAlmostEqual(result["NMV"], .9)
        self.assertAlmostEqual(result["plate_V_ratio"], .3)

    def test_no_credit_for_invalid_surface(self):
        x = w.np.zeros((1, 24))
        x[0, 6] = 1e6
        with self.assertRaises(AssertionError):
            w.interaction(x, 55, 2000)

    def test_no_rebar_reduction(self):
        wall = original(3)
        wall["horizontal_bars"] = [25., 100.]
        with self.assertRaises(AssertionError):
            w.section(wall, 3, "Wall46")


if __name__ == "__main__":
    unittest.main()
