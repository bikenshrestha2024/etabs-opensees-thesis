"""L130-L148 (2026-12-09): Nepal hazard, tall-building SSI, outrigger-soil and collapse-risk literature helpers. Reference only; no model default is touched."""
import math
import unittest

from components.sections import hazard_risk_ssi_literature as hl
from components.sections import verified_source_values as v

NEW = ("parajuli2021.", "ram2013.", "shen2022.", "basu2022.", "kubo2016.", "varum2018.", "budak2022.", "odabasi2021.", "azzam2026.", "hasan2024.",
       "dorrinia2025.", "lyu2023.", "li2020.", "cantagallo2024.", "donaire2026.", "koketsu2024.")


class NepalHazard(unittest.TestCase):
    def test_parajuli_ranges_and_spectral_peaks(self):
        for soil in ("hard", "medium", "soft"):
            lo, hi = hl.parajuli2021_pga_range_g(soil)
            self.assertLess(lo, hi)
        self.assertLess(hl.parajuli2021_pga_range_g("hard")[1], hl.parajuli2021_pga_range_g("soft")[1])
        self.assertGreater(hl.parajuli2021_sa_max_g("soft"), hl.parajuli2021_sa_max_g("medium"))
        self.assertGreater(hl.parajuli2021_sa_max_g("medium"), hl.parajuli2021_sa_max_g("hard"))
        with self.assertRaises(ValueError):
            hl.parajuli2021_pga_range_g("rock")

    def test_ram_pga_grows_with_rarity(self):
        r = [hl.ram2013_bedrock_pga_range_g(p) for p in (63, 10, 2)]
        self.assertEqual(r[0], (0.07, 0.16))
        self.assertTrue(r[0][1] < r[1][1] < r[2][1] and r[0][0] < r[1][0] < r[2][0])
        with self.assertRaises(ValueError):
            hl.ram2013_bedrock_pga_range_g(5)

    def test_kathmandu_basin_band_matches_observed_long_period_motion(self):
        t_min, t_max = hl.shen2022_basin_period_band_s()
        self.assertAlmostEqual(t_min, 2.5)
        self.assertAlmostEqual(t_max, 5.0)
        o_min, o_max = hl.kubo2016_observed_period_band_s()
        self.assertTrue(t_min <= o_min and o_max <= t_max)

    def test_kubo_moment_magnitude_consistent(self):
        self.assertAlmostEqual(hl.moment_magnitude_from_m0_Nm(7.5e20), 7.85, delta=0.01)
        self.assertAlmostEqual(hl.moment_magnitude_from_m0_Nm(7.5e20), v.value("kubo2016.mw"), delta=0.1)
        self.assertEqual(v.get("kubo2016.m0").unit, "kN*m")

    def test_gorkha_magnitude_differs_between_papers(self):
        self.assertNotEqual(v.value("shen2022.event.mw"), v.value("kubo2016.mw"))
        self.assertEqual(v.value("varum2018.event.mw"), v.value("shen2022.event.mw"))

    def test_damage_share(self):
        self.assertAlmostEqual(hl.varum2018_collapsed_share(), 0.6606, places=3)
        self.assertAlmostEqual(hl.varum2018_collapsed_share(), v.value("varum2018.loss.collapsed_share"), places=12)


class CollapseRisk(unittest.TestCase):
    def test_budak_rates_vs_return_periods(self):
        self.assertAlmostEqual(hl.annual_rate_from_return_period(12000.0), 8.33e-5, delta=1e-7)
        self.assertAlmostEqual(hl.annual_rate_from_return_period(12000.0), v.value("budak2022.collapse.partial_rate"), delta=0.05 * 8e-5)
        self.assertAlmostEqual(hl.annual_rate_from_return_period(27000.0), v.value("budak2022.collapse.near_rate"), delta=0.1 * 4e-5)
        self.assertAlmostEqual(hl.annual_rate_from_return_period(2475.0), v.value("budak2022.collapse.mce_rate"), delta=0.02 * 4e-4)

    def test_budak_overstrength_and_abstract_label(self):
        self.assertGreater(v.value("budak2022.overstrength.x"), v.value("budak2022.overstrength.y"))
        self.assertTrue(v.get("budak2022.abstract.collapse_rate").meaning.startswith("DOCUMENTED_DISCREPANCY"))
        self.assertEqual(hl.budak2022_margin_over_mce(), v.value("budak2022.collapse.partial_rp") / v.value("budak2022.rp.mce"))

    def test_odabasi_mean_below_tolerable_yet_many_cases_above(self):
        self.assertTrue(hl.odabasi2021_mean_below_tolerable())
        self.assertGreater(v.value("odabasi2021.share_above_tolerable"), 0.3)
        self.assertEqual(v.value("odabasi2021.cases"), 25.0)
        self.assertTrue(v.value("odabasi2021.mafc_min") < v.value("odabasi2021.mafc_mean") < v.value("odabasi2021.mafc_max"))


class AzzamOutriggerSoil(unittest.TestCase):
    def test_printed_reductions_reproduce(self):
        for n, printed in ((1, "red_1_level"), (2, "red_2_levels"), (3, "red_3_levels")):
            self.assertAlmostEqual(hl.azzam2026_drift_reduction(n), v.value(f"azzam2026.drift.{printed}"), delta=0.005)

    def test_more_levels_reduce_more_with_diminishing_gain(self):
        r = [hl.azzam2026_drift_reduction(n) for n in (1, 2, 3)]
        self.assertTrue(r[0] < r[1] < r[2])
        self.assertLess(r[2] - r[1], r[1] - r[0])

    def test_single_level_position_ordering(self):
        r = hl.azzam2026_single_level_reductions()
        self.assertTrue(r["one_third"] > r["two_thirds"] > r["top"])

    def test_foundation_penalties_are_increases(self):
        for k in ("settlement_increase", "horizontal_increase", "pile_normal_increase", "pile_shear_increase"):
            self.assertGreater(v.value(f"azzam2026.found.{k}"), 0.0)

    def test_static_load_flag_and_unit_slip(self):
        self.assertEqual(v.value("azzam2026.load.base_shear_coeff"), 0.0985)
        self.assertEqual(v.get("azzam2026.soil.gamma_stiff").unit, "kN/m3")
        self.assertEqual(v.get("azzam2026.concrete.E").unit, "MPa")
        self.assertEqual(v.value("azzam2026.concrete.E"), 30000.0)

    def test_derived_checks_match_printed(self):
        for n in ("1_level", "2_levels", "3_levels"):
            self.assertAlmostEqual(v.value(f"azzam2026.drift.check_{n}"), v.value(f"azzam2026.drift.red_{n}"), delta=0.005)


class KathmanduScenario(unittest.TestCase):
    def test_scenario_magnitude_from_printed_moment(self):
        self.assertAlmostEqual(hl.moment_magnitude_from_m0_Nm(15.9e20), v.value("koketsu2024.scenario.mw"), delta=0.06)

    def test_scaling_formula_reproduces_printed_moment(self):
        self.assertAlmostEqual(hl.koketsu2024_m0_from_area_Nm(14080.0) / 1e20, 15.9, delta=0.3)
        with self.assertRaises(ValueError):
            hl.koketsu2024_m0_from_area_Nm(0.0)

    def test_gorkha_source_discrepancy_documented(self):
        self.assertNotEqual(v.value("koketsu2024.gorkha.mw"), v.value("kubo2016.mw"))
        self.assertTrue(v.get("koketsu2024.gorkha.m0_vs_kubo").meaning.startswith("DOCUMENTED_DISCREPANCY"))

    def test_rupture_area_consistent(self):
        self.assertAlmostEqual(v.value("koketsu2024.scenario.length") * v.value("koketsu2024.scenario.width"), v.value("koketsu2024.scenario.area"), delta=1.0)


class RegisterHygiene(unittest.TestCase):
    def test_provenance_and_sources(self):
        known = {"DIRECT_PUBLISHED", "SECONDARY_CITED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY", "NBC2020_AS_QUOTED"}
        keys = [k for k in v._TABLE if k.startswith(NEW)]
        self.assertGreaterEqual(len(keys), 110)
        want = {"parajuli2021": "L131", "ram2013": "L133", "shen2022": "L130", "basu2022": "L132", "kubo2016": "L148", "varum2018": "L143", "budak2022": "L139",
                "odabasi2021": "L140", "azzam2026": "L142", "hasan2024": "L141", "dorrinia2025": "L144", "lyu2023": "L134", "li2020": "L135", "cantagallo2024": "L146", "donaire2026": "L145", "koketsu2024": "L149"}
        for k in keys:
            self.assertIn(v.get(k).meaning.split(":")[0], known, k)
            self.assertEqual(v.get(k).source, want[k.split(".")[0]], k)


if __name__ == "__main__":
    unittest.main()
