"""Linear FVD screening of the Storey 3 CO diagonals from the exported V138 model data. No native run; screening only."""
import json
import math
import os
import unittest

from components.sections import damped_outrigger_analysis as da
from components.sections import fvd_screening_from_model as fs

MODEL = os.path.join(os.path.dirname(__file__), "..", "Worked_Example_V138", "XY_StartUp", "isolated_model", "OpenSees_Complete_Model_Data_V118.json")
T1 = 1.8214199698281328   # exploratory V138 modal run, XY_StartUp/XY/Initial_Modal_Damping.json


@unittest.skipUnless(os.path.exists(MODEL), "V138 model data not in this checkout")
class Screening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = json.load(open(MODEL, encoding="utf-8"))
        cls.r = fs.screen_linear_fvd(cls.m, period_s=T1)

    def test_default_search_bound_would_clip_this_building(self):
        d = self.r["directions"]["X"]
        L = self.r["height_m"]
        clipped = da.tan2014_tune_cd(L=L, m=self.r["seismic_mass"]["mass"] / L, EI=d["EI_kN_m2"], Ec=d["column_E_kN_m2"], Ac=d["column_A_m2"],
                                     r=d["arm_m"], alpha_pos=d["alpha_pos"])
        self.assertAlmostEqual(clipped["c_opt"], 1.0)
        wide = da.tan2014_tune_cd(L=L, m=self.r["seismic_mass"]["mass"] / L, EI=d["EI_kN_m2"], Ec=d["column_E_kN_m2"], Ac=d["column_A_m2"],
                                  r=d["arm_m"], alpha_pos=d["alpha_pos"], c_max=10.0)
        self.assertGreater(wide["c_opt"], 1.05)
        self.assertAlmostEqual(d["Cd_vertical_per_tip_kN_s_m"], wide["Cd_opt"])

    def test_mass_is_table_5_1_not_gravity(self):
        ms = self.r["seismic_mass"]
        self.assertAlmostEqual(ms["seismic_weight_kN"], ms["dead_kN"] + 0.3 * ms["live_kN"])
        self.assertLess(ms["mass"], ms["gravity_mass_for_comparison"])

    def test_twenty_co_diagonals_split_by_direction(self):
        self.assertEqual({k: v["n_diagonals"] for k, v in self.r["directions"].items()}, {"X": 8, "Y": 12})

    def test_cd_per_diagonal_restores_vertical_coefficient(self):
        for d in self.r["directions"].values():
            self.assertAlmostEqual(d["Cd_per_diagonal_kN_s_m"] * d["sum_sin2"], 2 * d["Cd_vertical_per_tip_kN_s_m"], places=6)

    def test_k_is_rho_times_cd_and_alpha_is_linear(self):
        for d in self.r["directions"].values():
            self.assertAlmostEqual(d["K_kN_m"], d["rho"] * d["Cd_per_diagonal_kN_s_m"], places=6)
            self.assertEqual(d["alpha"], 1.0)
            self.assertTrue(math.isfinite(d["K_kN_m"]) and d["K_kN_m"] > 0)

    def test_position_is_storey_3_and_status_is_screen(self):
        for d in self.r["directions"].values():
            self.assertAlmostEqual(d["alpha_pos"], 0.1, places=6)
        self.assertIn("LITERATURE_PROCEDURE_SCREEN", self.r["status"])

    def test_bad_period_rejected(self):
        with self.assertRaises(ValueError):
            fs.screen_linear_fvd(self.m, period_s=0.0)

    def test_lot2_gets_screened_values_but_stays_inactive_and_gated(self):
        from components.sections import brace_lot_plan as b
        from components.sections import mapping_audit as ma
        lot = b.build_lot_scenarios(b.classify_model_brace_roles(self.m))["FVD"]
        new = fs.apply_screening_to_lot2(lot, self.m, self.r)
        self.assertFalse(new["active"])
        self.assertEqual(len(new["assignments"]), 20)
        for a in new["assignments"].values():
            p = a["parameters"]
            self.assertGreater(p["K"], 0)
            self.assertGreater(p["Cd"], 0)
            self.assertEqual(p["alpha"], 1.0)
            self.assertIs(p["weight_reviewed"], False)
        first = next(iter(new["assignments"].values()))
        with self.assertRaises(ValueError):
            ma.validate_device({"target": first["target"], "parameters": first["parameters"], "citation": first["citation"]})

    def test_active_lot_rejected(self):
        with self.assertRaises(ValueError):
            fs.apply_screening_to_lot2({"active": True, "assignments": {}}, self.m, self.r)


if __name__ == "__main__":
    unittest.main()
