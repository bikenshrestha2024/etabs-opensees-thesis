"""Distinguish terminal travel from the L158 piston stroke reference. [REF L158 Sect. 2.2]"""
import unittest

from components.nonlinear_time_history.device_recording import summarize_device_demands


def _rows(kind, amp, tag=1):
    return [dict(element_tag=tag, source_frame="1385", device_kind=kind, time_s=0.1 * i,
                 signed_force_kN=10.0 * i, relative_velocity_m_s=0.01 * i, relative_displacement_m=amp * i / 3.0) for i in range(4)]


class StrokeReference(unittest.TestCase):
    def test_fvd_terminal_comparison_keeps_physical_stroke_unavailable(self):
        r = summarize_device_demands(_rows("FVD", 0.45))[0]
        self.assertAlmostEqual(r["peak_displacement_m"], 0.45)
        self.assertAlmostEqual(r["l158_terminal_travel_ratio"], 0.5)
        self.assertIsNone(r["l158_stroke_ratio"])
        self.assertIn("PISTON TRAVEL UNAVAILABLE", r["l158_stroke_status"])

    def test_large_fvd_terminal_travel_cannot_classify_piston_stroke(self):
        r = summarize_device_demands(_rows("FVD", 1.2))[0]
        self.assertGreater(r["l158_terminal_travel_ratio"], 1.0)
        self.assertIsNone(r["l158_stroke_ratio"])
        self.assertIn("PISTON TRAVEL UNAVAILABLE", r["l158_stroke_status"])

    def test_brb_gets_no_fvd_stroke_reference(self):
        r = summarize_device_demands(_rows("BRB", 0.1))[0]
        self.assertIsNone(r["l158_stroke_ratio"])
        self.assertEqual(r["l158_stroke_status"], "NOT APPLICABLE")


if __name__ == "__main__":
    unittest.main()
