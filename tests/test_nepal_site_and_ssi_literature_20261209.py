"""L118-L121 (2026-12-09): site, hazard and SSI literature helpers. Reference only; no model default is touched."""
import math
import unittest

from components.sections import nepal_site_and_ssi_literature as nl
from components.sections import verified_source_values as v


class Bhandary2021(unittest.TestCase):
    def test_table_has_33_buildings_and_printed_0p1N_column_is_kramer(self):
        rows = nl.bhandary2021_table1()
        self.assertEqual(len(rows), 33)
        self.assertEqual(sum(r["N"] for r in rows), 400)  # sum of the 33 transcribed storey counts (regression guard on the Table 1 transcription)
        for r in rows:
            self.assertAlmostEqual(nl.bhandary2021_kramer_period_s(r["N"]), 0.1 * r["N"], places=9)

    def test_measured_periods_span_printed_range(self):
        rows = nl.bhandary2021_table1()
        t = [max(r["TBX"], r["TBY"]) for r in rows]
        self.assertAlmostEqual(min(min(r["TBX"], r["TBY"]) for r in rows), v.value("bhandary2021.result.building_period_min"))
        self.assertAlmostEqual(max(t), v.value("bhandary2021.result.building_period_max"))

    def test_classes_match_printed_shares(self):
        c = nl.bhandary2021_class_counts()
        self.assertEqual((c["almost_equal"], c["close"], c["far"]), (12, 8, 13))
        self.assertAlmostEqual(c["almost_equal"] / 33, v.value("bhandary2021.result.fraction_almost_equal"), delta=0.02)
        self.assertAlmostEqual(c["close"] / 33, v.value("bhandary2021.result.fraction_close"), delta=0.02)

    def test_class_boundaries(self):
        self.assertEqual(nl.bhandary2021_resonance_class(0.16), "almost_equal")
        self.assertEqual(nl.bhandary2021_resonance_class(0.17), "close")
        self.assertEqual(nl.bhandary2021_resonance_class(0.32), "close")
        self.assertEqual(nl.bhandary2021_resonance_class(0.33), "far")

    def test_documented_header_mismatch_is_21_of_33_at_rounding_tolerance(self):
        self.assertEqual(nl.bhandary2021_header_definition_fit_count(0.01), 21)

    def test_label_counts_contradict_printed_dudbc_tags(self):
        c = nl.bhandary2021_label_counts()
        self.assertEqual((c["green"], c["yellow"], c["red"]), (24, 7, 2))
        self.assertGreater(c["green"], v.value("bhandary2021.dudbc.green"))


class Lamichhane2025(unittest.TestCase):
    def test_kathmandu_statistics(self):
        s = nl.lamichhane2025_pga("kathmandu", 475)
        self.assertEqual((s["mean"], s["std"], s["min"], s["max"]), (0.47, 0.10, 0.33, 0.61))
        self.assertEqual(nl.lamichhane2025_pga("kathmandu", 2475)["mean"], 0.82)

    def test_every_city_has_ordered_stats(self):
        for city in nl.LAMICHHANE_CITIES:
            for rp in (475, 2475):
                s = nl.lamichhane2025_pga(city, rp)
                self.assertLessEqual(s["min"], s["mean"])
                self.assertLessEqual(s["mean"], s["max"])

    def test_return_period_check(self):
        with self.assertRaises(ValueError):
            nl.lamichhane2025_pga("kathmandu", 1000)

    def test_nbc2020_values_are_flagged_not_2025(self):
        note = v.get("lamichhane2025.nbc2020.pga475.kathmandu").meaning
        self.assertTrue(note.startswith("NBC2020_AS_QUOTED"))
        self.assertIn("NOT an NBC 105:2025", note)


class Chaulagain2015(unittest.TestCase):
    def test_fragility_means_increase_with_state(self):
        for typ in ("ccp", "nbc", "nbc_plus", "wds"):
            f = nl.chaulagain2015_fragility(typ)
            self.assertLess(f["moderate"][0], f["extensive"][0])
            self.assertLess(f["extensive"][0], f["collapse"][0])

    def test_mean_damage_ratio_uses_consequence_table(self):
        self.assertAlmostEqual(nl.chaulagain2015_mean_damage_ratio(0.0, 0.0, 0.0), 0.0)
        self.assertAlmostEqual(nl.chaulagain2015_mean_damage_ratio(0.0, 0.0, 1.0), 1.0)
        self.assertAlmostEqual(nl.chaulagain2015_mean_damage_ratio(1.0, 0.0, 0.0), 0.3)

    def test_23_source_zones(self):
        self.assertEqual(len(nl.chaulagain2015_zone_mmax()), 23)
        self.assertEqual(max(nl.chaulagain2015_zone_mmax().values()), 8.5)


class Amini2026(unittest.TestCase):
    def test_foundation_radii_and_springs_reproduce_table2(self):
        r = nl.amini2026_foundation_radii(40.0, 40.0)
        self.assertAlmostEqual(r["ra"], v.value("amini2026.ssi.ra"), delta=0.01)
        self.assertAlmostEqual(r["rm"], v.value("amini2026.ssi.rm"), delta=0.01)
        k = nl.amini2026_spring_stiffness()
        self.assertAlmostEqual(k["k_long"] / 1e3 / v.value("amini2026.table2.k_long"), 1.0, delta=0.02)
        self.assertAlmostEqual(k["k_rot"] / 1e3 / v.value("amini2026.table2.k_rot"), 1.0, delta=0.02)

    def test_effective_period_algebra(self):
        # ASCE 7 form: Te = T sqrt(1 + kbar/Ky (1 + Ky h^2 / Ktheta)); infinitely stiff springs give back T
        self.assertAlmostEqual(nl.amini2026_effective_period(4.0, 1.0e8, 1e30, 1e30, 100.0), 4.0, places=6)
        self.assertGreater(nl.amini2026_effective_period(4.0, 1.0e8, 7.4e10, 3.2e13, 140.0), 4.0)

    def test_printed_effective_period_is_not_reproduced_from_printed_inputs(self):
        # documented discrepancy: the printed inputs give about 5.04 s, the table prints 4.71 s (50 storeys)
        te = nl.amini2026_effective_period_from_printed_inputs(50)
        self.assertGreater(abs(te - v.value("amini2026.table2.Te_50")) / v.value("amini2026.table2.Te_50"), 0.03)

    def test_effective_damping_reproduces_table2_except_flagged_row(self):
        self.assertAlmostEqual(nl.amini2026_effective_damping(50), 0.0312, delta=0.0005)
        self.assertAlmostEqual(nl.amini2026_effective_damping(70), 0.032, delta=0.0005)
        self.assertGreater(abs(nl.amini2026_effective_damping(60) - 0.036), 0.004)  # printed 0.036 does not reproduce (0.0305)

    def test_table4_percentages_use_ssi_period_as_denominator(self):
        for n, printed in ((50, 14.5), (60, 14.1), (70, 12.1)):
            fixed = v.value(f"amini2026.table2.T_fixed_{n}")
            self.assertGreater(nl.amini2026_period_increase_over_fixed_pct(n), printed)
            self.assertAlmostEqual(nl.amini2026_period_increase_over_fixed_pct(n),
                                   100 * (v.value(f"amini2026.table2.T_fe_ssi_{n}") - fixed) / fixed, places=6)

    def test_validation_difference(self):
        self.assertAlmostEqual(nl.amini2026_validation_difference_pct() / 100.0, v.value("amini2026.table3.validation_difference"), delta=0.0001)

    def test_I_theta_discrepancy_ratio(self):
        self.assertAlmostEqual(nl.amini2026_I_theta_printed_over_recomputed(), 9.81, delta=0.02)


class ProvenanceGate(unittest.TestCase):
    def test_new_keys_have_known_provenance_class(self):
        ok = {"DIRECT_PUBLISHED", "SECONDARY_CITED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY", "NBC2020_AS_QUOTED"}
        for k in v.keys():
            if k.startswith(("bhandary2021.", "lamichhane2025.", "chaulagain2015.", "amini2026.")):
                self.assertIn(v.get(k).meaning.split(":")[0], ok, k)


if __name__ == "__main__":
    unittest.main()
