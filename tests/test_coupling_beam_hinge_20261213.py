"""Literature coupling-beam hinge: Table 5 interpolation, stiffness rules, backbone, probe pushover.

[REF docs/source/components/sections/coupling_beam_hinge.py.md]
"""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.sections import coupling_beam_hinge as H
try:
    import openseespy.opensees  # noqa: F401
    HAVE = True
except Exception:
    HAVE = False


class T(unittest.TestCase):
    def test_table5_rows_and_interpolation(self):
        lo = H.table5_parameters(5.0, 1.33)
        hi = H.table5_parameters(9.0, 1.33)
        mid = H.table5_parameters(7.0, 1.33)
        self.assertEqual((lo["a"], lo["b"], lo["c"]), (0.045, 0.065, 0.30))
        self.assertEqual((hi["a"], hi["b"], hi["c"]), (0.035, 0.055, 0.30))
        self.assertAlmostEqual(mid["a"], 0.040, places=6)
        with self.assertRaises(ValueError):
            H.table5_parameters(5.0, 2.5)

    def test_stiffness_rules(self):
        bf, sf = H.stiffness_factors(2.0 / 1.5, "TBI")
        self.assertAlmostEqual(bf, 0.07 * 2.0 / 1.5, places=9)
        self.assertEqual(sf, 0.4)
        self.assertEqual(H.stiffness_factors(5.0, "TBI")[0], 0.3)
        self.assertEqual(H.stiffness_factors(2.0, "NAISH")[0], 0.15)

    def test_backbone_shape(self):
        b = H.shear_hinge_backbone(vn_kN=1500, ln_m=2.0, depth_m=1.5, tw_m=0.6, fc_cylinder_mpa=55.8, k_beam_kN_per_m=7.0e5)
        (s1, f1), (s2, f2), (s3, f3) = b["points"]
        self.assertTrue(s1 < s2 < s3)
        self.assertEqual(f1, f2)
        self.assertAlmostEqual(f3 / f1, 0.30)
        self.assertAlmostEqual(s2 - s1, 0.045 * 2.0, places=6)

    @unittest.skipUnless(HAVE, "openseespy not installed")
    def test_probe_hinge_caps_force_then_drops_to_residual(self):
        from components.nonlinear_time_history import coupling_beam_probe as P
        r = P.run_hinge_pushover(1500, steps=300, target_drift=0.03)
        h = [q for q in r["history"] if "drift" in q]
        self.assertEqual(len(h), 300)
        self.assertLessEqual(max(q["hinge_force_kN"] for q in h), 1500 * 1.001)
        self.assertAlmostEqual(h[-1]["hinge_force_kN"], 0.30 * 1500, delta=5.0)


if __name__ == "__main__":
    unittest.main()
