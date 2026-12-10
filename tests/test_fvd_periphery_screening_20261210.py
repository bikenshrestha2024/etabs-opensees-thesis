"""Local damper-brace screen of the BT periphery braces for lot 4. Screening only; no native run. [REF L158 Eq. 15; L172]"""
import json
import math
import os
import unittest

from components.sections import brace_lot_plan as bp
from components.sections import fvd_screening_from_model as fs

MODEL = os.path.join(os.path.dirname(__file__), "..", "Worked_Example_V138", "XY_StartUp", "isolated_model", "OpenSees_Complete_Model_Data_V118.json")
T1 = 1.8214199698281328


class LocalOptimumIdentity(unittest.TestCase):
    def test_series_maxwell_dissipation_peaks_at_cd_equal_kb_over_omega(self):
        kb, w = 5.0e5, 2 * math.pi / 1.8
        energy = lambda c: math.pi * w * c / (1 + (w * c / kb) ** 2)   # per unit amplitude^2, dashpot in series with spring kb
        grid = [kb / w * (0.2 + 0.01 * i) for i in range(200)]
        best = max(grid, key=energy)
        self.assertAlmostEqual(best / (kb / w), 1.0, delta=0.011)
        self.assertAlmostEqual(fs.series_optimum_cd(kb=kb, omega=w), kb / w)

    def test_bad_inputs_rejected(self):
        for kb, w in ((0, 1.0), (1.0, 0), (-1.0, 1.0)):
            with self.assertRaises(ValueError):
                fs.series_optimum_cd(kb=kb, omega=w)


@unittest.skipUnless(os.path.exists(MODEL), "V138 model data not in this checkout")
class PeripheryScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = json.load(open(MODEL, encoding="utf-8"))
        cls.r = fs.screen_bt_periphery(cls.m, period_s=T1)

    def test_thirty_six_bt_braces_and_no_cap_or_outrigger_brace(self):
        roles = bp.classify_model_brace_roles(self.m)
        self.assertEqual(sorted(self.r["braces"]), sorted(o for o, v in roles.items() if v["role"] == "BT"))
        self.assertEqual(len(self.r["braces"]), 36)

    def test_cd_is_kb_over_omega_and_k_is_rho_cd(self):
        w = 2 * math.pi / T1
        for b in self.r["braces"].values():
            self.assertAlmostEqual(b["Cd_kN_s_m"], b["kb_kN_m"] / w, places=6)
            self.assertAlmostEqual(b["K_kN_m"], b["rho"] * b["Cd_kN_s_m"], places=6)
            self.assertEqual(b["alpha"], 1.0)
            self.assertTrue(0 < b["K_kN_m"] < b["kb_kN_m"])

    def test_status_states_the_rigid_support_assumption(self):
        self.assertIn("rigid", self.r["status"])
        self.assertIn("upper", self.r["status"])

    def test_lot4_gets_co_and_bt_values_and_stays_inactive_and_gated(self):
        roles = bp.classify_model_brace_roles(self.m)
        lot = bp.build_periphery_fvd_lot(roles)
        co = fs.screen_linear_fvd(self.m, period_s=T1)
        out = fs.apply_screening_to_periphery_lot(lot, self.m, co, self.r)
        self.assertIs(out["active"], False)
        for key, a in out["assignments"].items():
            self.assertTrue({"K", "Cd", "alpha"} <= set(a["parameters"]), key)
            self.assertIs(a["parameters"]["weight_reviewed"], False)
        co_params = {a["parameters"]["Cd"] for a in out["assignments"].values() if a["study_role"] == "CO"}
        self.assertEqual(len(co_params), 2)   # one Cd per direction, as lot 2
        self.assertFalse(bp.readiness({"P": out})["P"]["ready"])  # still blocked on weight review
        self.assertEqual(bp.readiness({"P": out})["P"]["missing"], [])

    def test_input_lot_not_mutated_and_active_lot_rejected(self):
        roles = bp.classify_model_brace_roles(self.m)
        lot = bp.build_periphery_fvd_lot(roles)
        co = fs.screen_linear_fvd(self.m, period_s=T1)
        fs.apply_screening_to_periphery_lot(lot, self.m, co, self.r)
        self.assertNotIn("Cd", lot["assignments"]["FRAME:" + next(iter(self.r["braces"]))]["parameters"])
        lot["active"] = True
        with self.assertRaises(ValueError):
            fs.apply_screening_to_periphery_lot(lot, self.m, co, self.r)


if __name__ == "__main__":
    unittest.main()
