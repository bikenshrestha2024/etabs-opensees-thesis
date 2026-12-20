"""FVD lot 2 candidate and sign-off mechanics. The reviewer name used here is a test string, not a project sign-off.

[REF docs/source/components/sections/fvd_lot2_setup.py.md]
"""
import json
import os
import unittest

from components.sections import fvd_lot2_setup as setup

MODEL = os.path.join(os.path.dirname(__file__), "..", "Worked_Example_V138", "XY_StartUp", "isolated_model", "OpenSees_Complete_Model_Data_V118.json")


@unittest.skipUnless(os.path.exists(MODEL), "V138 model data not in this checkout")
class Lot2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lot = setup.candidate_lot2(json.load(open(MODEL, encoding="utf-8")), 1.8214)

    def test_candidate_is_inactive_unreviewed_with_one_group_each(self):
        self.assertFalse(self.lot["active"])
        self.assertEqual(len(self.lot["assignments"]), 20)
        for a in self.lot["assignments"].values():
            p = a["parameters"]
            self.assertIs(p["weight_reviewed"], False)
            self.assertEqual(p["alpha"], 1.0)
            self.assertEqual(len(p["source_provenance"]["groups"]), 1)

    def test_candidate_cannot_activate_before_review(self):
        from components.sections import mapping_audit
        with self.assertRaises(ValueError):
            mapping_audit.validate_device(next(iter(self.lot["assignments"].values())))

    def test_sign_off_needs_real_name_note_and_date(self):
        for args in (("a", "reviewed the sizing report", "2026-12-10"), ("Claude", "reviewed the sizing report", "2026-12-10"),
                     ("Test Person", "short", "2026-12-10"), ("Test Person", "reviewed the sizing report", "not-a-date")):
            with self.assertRaises(ValueError):
                setup.sign_off_lot2(self.lot, *args)

    def test_sign_off_returns_activated_copy_and_leaves_input(self):
        out = setup.sign_off_lot2(self.lot, "Test Person", "reviewed the sizing report", "2026-12-10")
        self.assertTrue(out["active"])
        self.assertFalse(self.lot["active"])
        self.assertTrue(all(a["parameters"]["weight_reviewed"] for a in out["assignments"].values()))

@unittest.skipUnless(os.path.exists(MODEL), "V138 model data not in this checkout")
class MatchedStiffness(unittest.TestCase):
    def test_default_unchanged_and_matched_lowers_zeta(self):
        from components.sections import fvd_screening_from_model as fs
        m = json.load(open(MODEL, encoding="utf-8"))
        base = fs.screen_linear_fvd(m, period_s=1.8214)
        same = fs.screen_linear_fvd(m, period_s=1.8214, matched_periods_s=None)
        self.assertEqual(base["directions"]["X"]["Cd_per_diagonal_kN_s_m"], same["directions"]["X"]["Cd_per_diagonal_kN_s_m"])
        self.assertEqual(base["directions"]["X"]["ei_scale"], 1.0)
        matched = fs.screen_linear_fvd(m, period_s=1.8214, matched_periods_s={"X": 1.5})
        d = matched["directions"]["X"]
        self.assertGreater(d["ei_scale"], 1.0)
        self.assertAlmostEqual(d["analytic_cantilever_T1_s"] / 1.5, d["ei_scale"] ** 0.5, places=6)
        self.assertLess(d["zeta_max_first_mode"], base["directions"]["X"]["zeta_max_first_mode"])
        self.assertEqual(matched["directions"]["Y"]["ei_scale"], 1.0)
        with self.assertRaises(ValueError):
            fs.screen_linear_fvd(m, period_s=1.8214, matched_periods_s={"X": -1.0})

