"""Literature device register stays consistent with its source tables and the repo Cd conversion."""
import json
import math
import unittest
from pathlib import Path

from components.sections.devices import convert_fvd_cd_mm_to_m

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "docs" / "validation" / "20261202_LITERATURE_DEVICE_REGISTER.json").read_text(encoding="utf-8"))


class LiteratureDeviceRegisterTests(unittest.TestCase):
    def test_fvd_table4_rows_are_monotonic_and_transcribed(self):
        rows = REG["fvd"]["devices"]
        self.assertEqual([r["rated_force_kN"] for r in rows], [100, 250, 500, 750])
        self.assertEqual([r["C_kN_s_per_m_alpha"] for r in rows], [150, 369, 738, 981])
        self.assertEqual([r["k_db_NL_kN_per_m"] for r in rows], [33095, 58300, 83320, 126455])

    def test_repo_c700_device_is_not_a_table4_device(self):
        c_m = convert_fvd_cd_mm_to_m(700.0, 0.3)
        self.assertAlmostEqual(c_m, 700.0 * 1000.0 ** 0.3, places=9)
        self.assertGreater(c_m / 981.0, 5.0)

    def test_brb_steel02_set_matches_table5(self):
        s = REG["brb"]["steel02"]
        self.assertEqual((s["fye_MPa"], s["R0"], s["cR1"], s["cR2"]), (300, 25.0, 0.925, 0.15))
        self.assertEqual((s["a1"], s["a2"], s["a3"], s["a4"]), (0.05, 1.0, 0.05, 1.0))
        self.assertTrue(math.isclose(s["Ep_percent_of_Es"] / 100.0, 0.02))

    def test_status_is_not_an_acceptance_label(self):
        self.assertEqual(REG["status"], "LITERATURE_PARAMETERS_TRANSCRIBED_NOT_CALIBRATED_NOT_VALIDATED")


if __name__ == "__main__":
    unittest.main()
