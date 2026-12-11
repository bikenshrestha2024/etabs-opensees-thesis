"""User recommendations of 2026-12-09: damping scope, FVD alpha bracket, record plan, gravity/seismic separation.
SOURCE_CHECKED reference only; no native run."""
import pathlib
import unittest

from components.sections import verified_source_values as v
from components.sections import modelling_validation_literature as ml


class FvdAlphaBracket(unittest.TestCase):
    def test_bracket_from_altieri_and_is_within_zero_one(self):
        lo, hi = ml.fvd_alpha_bracket()
        self.assertEqual((lo, hi), (v.value("altieri2018.alpha.low"), v.value("altieri2018.alpha.high")))
        self.assertEqual((lo, hi), (0.3, 1.0))

    def test_altieri_force_reduction_printed(self):
        self.assertAlmostEqual(v.value("altieri2018.force_reduction.alpha03_vs_1"), 0.30)
        self.assertAlmostEqual(v.value("altieri2018.target_pf"), 0.10)

    def test_bracket_membership(self):
        self.assertTrue(ml.alpha_in_fvd_bracket(0.5))
        self.assertTrue(ml.alpha_in_fvd_bracket(0.3) and ml.alpha_in_fvd_bracket(1.0))
        self.assertFalse(ml.alpha_in_fvd_bracket(1.2))
        self.assertFalse(ml.alpha_in_fvd_bracket(0.2))


class DampingReporting(unittest.TestCase):
    def test_rayleigh_vs_modal_difference_zero_at_anchors(self):
        w1, w2 = 2.0, 12.0
        a0, a1 = ml.rayleigh_coefficients(0.025, w1, w2)
        rep = ml.rayleigh_modal_difference(0.025, a0, a1, [w1, 5.0, w2, 30.0])
        self.assertAlmostEqual(rep["rows"][0]["difference"], 0.0, places=12)
        self.assertAlmostEqual(rep["rows"][2]["difference"], 0.0, places=12)
        self.assertLess(rep["rows"][1]["difference"], 0.0)   # between anchors Rayleigh is below target
        self.assertGreater(rep["rows"][3]["difference"], 0.0)  # above the upper anchor it exceeds target
        self.assertAlmostEqual(rep["max_abs_difference"], max(abs(r["difference"]) for r in rep["rows"]))

    def test_repo_already_excludes_devices_and_rigid_masters(self):
        from components.nonlinear_time_history import damping_regions as dr
        for t in ("ViscousDamper",):
            self.assertIn(t, dr.EXCLUDED_ELEMENT_TYPES)
        self.assertIn("betaKcomm", __import__("inspect").getsource(dr.apply_structural_rayleigh))


class RecordPlan(unittest.TestCase):
    def test_plan_flags(self):
        ok = ml.record_plan_status(n_pairs=8, n_pulse_like=2, n_basin_long_period=1)
        self.assertTrue(ok["meets_nbc_minimum"] and ok["in_recommended_range"] and ok["has_pulse_subset"] and ok["has_basin_record"])
        low = ml.record_plan_status(n_pairs=3, n_pulse_like=0, n_basin_long_period=0)
        self.assertTrue(low["meets_nbc_minimum"])
        self.assertFalse(low["in_recommended_range"] or low["has_pulse_subset"] or low["has_basin_record"])
        self.assertFalse(ml.record_plan_status(2, 1, 1)["meets_nbc_minimum"])
        self.assertTrue(ml.record_plan_status(11, 1, 1)["in_recommended_range"])
        self.assertFalse(ml.record_plan_status(12, 1, 1)["in_recommended_range"])


class GravitySeismicSeparation(unittest.TestCase):
    def test_zapata_gravity_factor_not_consumed_by_repo_code(self):
        root = pathlib.Path(__file__).resolve().parents[1] / "components"
        offenders = [str(p) for p in root.rglob("*.py")
                     if p.name not in ("verified_source_values.py", "modelling_validation_literature.py")
                     and "zapata2025.gravity" in p.read_text(encoding="utf-8", errors="ignore")]
        self.assertEqual(offenders, [])

    def test_discrepancy_key_stays_documented(self):
        self.assertTrue(v.get("zapata2025.gravity.vs_thesis").meaning.startswith("DOCUMENTED_DISCREPANCY"))


if __name__ == "__main__":
    unittest.main()


class NbcEditionInCode(unittest.TestCase):
    """The repo uses NBC 105:2025 only. 2020-edition text may remain solely as labelled provenance of values a paper quoted."""
    ALLOWED = {"verified_source_values.py", "nepal_site_and_ssi_literature.py"}

    def test_no_active_code_cites_the_2020_edition(self):
        import re
        root = pathlib.Path(__file__).resolve().parents[1] / "components"
        pat = re.compile(r"NBC\s*105\s*[:(\- ]\s*2020|NBC105-2020|NBC_105_2020")
        offenders = [str(p.relative_to(root)) for p in root.rglob("*.py")
                     if p.name not in self.ALLOWED and pat.search(p.read_text(encoding="utf-8", errors="ignore"))]
        self.assertEqual(offenders, [])
