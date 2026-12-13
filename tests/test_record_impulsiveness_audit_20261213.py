"""Record impulsiveness audit: synthetic reversal and the Kobe pair in the repository.

[REF docs/source/components/inputs/record_impulsiveness_audit.py.md]
"""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.inputs import record_impulsiveness_audit as m


class T(unittest.TestCase):
    def test_synthetic_reversal_found(self):
        acc = [0.0] * 100
        acc[40], acc[41], acc[42], acc[43] = 0.2, 0.25, -0.1, -0.2
        r = m.swing_report(acc, 0.01, window_s=0.05, top=3)
        self.assertAlmostEqual(r["largest_step_jumps_g"][0][0], 0.35, places=3)
        self.assertTrue(0.38 <= r["largest_window_swings_g"][0][1] <= 0.43)

    def test_failure_pairing(self):
        acc = [0.0] * 100
        acc[40], acc[41] = 0.3, -0.3
        r = m.swing_report(acc, 0.01)
        p = m.failures_after_impulses(r, [0.6, 5.0])
        self.assertIsNotNone(p[0]["preceding_swing"])
        self.assertIsNone(p[1]["preceding_swing"])

    def test_kobe_y_largest_swing_near_2_27_s(self):
        d = ROOT / "Saved_Project_V156" / "Input_Records_V141" / "RSN1120_KOBE_TAK000"
        acc, dt = m.read_at2(d / "Y.txt")
        r = m.swing_report(acc, dt)
        v, t = r["largest_window_swings_g"][0]
        self.assertAlmostEqual(t, 2.27, delta=0.02)
        self.assertGreater(v, 0.45)


if __name__ == "__main__":
    unittest.main()
