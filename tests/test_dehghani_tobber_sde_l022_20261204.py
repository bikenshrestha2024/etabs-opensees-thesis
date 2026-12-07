"""Dehghani and Tobber 2026, Soil Dyn. Earthq. Eng. 210, 110576 (L022): hand-derivable checks of the printed equations, tables and figure annotations.
[REF docs/source/components/sections/dehghani_tobber_2026.py.md]
[REF L022 doi:10.1016/j.soildyn.2026.110576 Eqs. 1-10, Tables 1-6, Figs. 4, 6, 9, 14]
Registry values and definitions only; no model behaviour is changed and no NLTHA or native acceptance is implied."""
import collections
import csv
import itertools
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import dehghani_tobber_2026 as dt  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

S = "dehghanisde2026."
CLASSES = ("DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DIGITIZED: ", "DOCUMENTED_DISCREPANCY: ")


def v(key):
    return vsv.value(S + key)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(S)
        self.assertGreater(len(ks), 370)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L022", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)
        # the sibling block of the other paper is untouched and separate
        self.assertTrue(all(vsv.get(k).source == "L020" for k in vsv.keys("dehghani2026.")))

    def test_discrepancy_keys_carry_the_discrepancy_class(self):
        ks = vsv.keys(S + "discrepancy.")
        self.assertEqual(len(ks), 11)
        for k in ks:
            self.assertTrue(vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)

    def test_unit_conversions(self):
        self.assertAlmostEqual(v("spec.damper.post_yield_stiffness"), 15000.0)  # 15 kN/mm in kN/m
        self.assertAlmostEqual(vsv.get(S + "table1.Ec").value, 35734.7)  # MPa stays MPa
        self.assertAlmostEqual(v("spec.core.web_length"), 1.42)  # 1420 mm in m is printed in m


class SpecimenAndScaling(unittest.TestCase):
    def test_scale_factors_follow_from_the_geometric_scale(self):
        lam = v("spec.geometric_scale_inverse")
        self.assertAlmostEqual(lam ** 2, v("spec.force_scale_inverse"), delta=0.02 * v("spec.force_scale_inverse"))  # 42.25 against 43
        self.assertAlmostEqual(lam ** 3, v("spec.moment_scale_inverse"), delta=0.01 * v("spec.moment_scale_inverse"))  # 274.6 against 275
        mass_inv = v("spec.prototype_mass_tonne") / v("spec.mass_tonne")
        self.assertAlmostEqual(mass_inv, v("spec.mass_scale_inverse"), delta=0.5)  # 183.6 against 184
        acc = v("spec.mass_scale_inverse") / lam ** 2  # force scale over mass scale
        self.assertAlmostEqual(acc, v("spec.acceleration_scale"), delta=0.01)
        t = math.sqrt((1.0 / lam) / v("spec.acceleration_scale"))
        self.assertAlmostEqual(t, v("spec.time_scale"), delta=0.003)

    def test_levels_post_tensioning_and_outrigger_plan(self):
        z = [v(f"spec.level.{i}.elevation") for i in range(1, 9)]
        self.assertTrue(all(abs((b - a) - 1.875) < 1e-9 for a, b in zip([0.0] + z[:-1], z)))
        self.assertAlmostEqual(8 * 1.875, z[-1])
        self.assertAlmostEqual(v("spec.height") - z[-1], 0.4)
        self.assertAlmostEqual(v("spec.strand.count") * v("spec.strand.force_kN"), 1000.0)  # total initial prestress, kN
        self.assertAlmostEqual(2 * v("spec.outrigger.plan_arm") + v("spec.core.plan_side"), v("spec.outrigger.support_spacing"))  # 1270 + 1420 + 1270 = 3960
        self.assertGreater(v("spec.outrigger.length_overall"), v("spec.outrigger.support_spacing"))
        self.assertAlmostEqual(v("spec.core.web_length"), v("spec.core.plan_side"))

    def test_flange_thickness_text_against_figure(self):
        d = (v("spec.core.flange_thickness_text") - v("spec.core.flange_thickness_fig")) * 1000.0
        self.assertAlmostEqual(d, v("discrepancy.flange_thickness_text_minus_fig_mm"))


class ValidationTables(unittest.TestCase):
    def test_table2_differences_are_recomputed(self):
        for tag in ("M_DBE60", "M_DBE100", "M_MCE200"):
            e, n = v(f"table2.exp.{tag}"), v(f"table2.num.{tag}")
            self.assertAlmostEqual(100.0 * abs(n - e) / e, v(f"table2.diff.{tag}"), delta=0.05, msg=tag)
        self.assertEqual(v("table2.exp.Tn"), v("table2.num.Tn"))
        self.assertEqual(v("table2.diff.Tn"), 0.0)

    def test_table2_drift_difference_is_truncated_in_the_paper(self):
        r = 100.0 * (v("table2.exp.drift") - v("table2.num.drift")) / v("table2.exp.drift")
        self.assertAlmostEqual(r, v("discrepancy.table2_drift_difference_recomputed_pct"), places=3)
        self.assertGreater(r, v("table2.diff.drift"))
        self.assertLess(r - v("table2.diff.drift"), 0.1)

    def test_table1_alpha_f_needs_ko_in_n_m_per_rad(self):
        ec_kn_m2 = v("table1.Ec") * 1000.0  # MPa to kN/m2, once
        iw, h = v("table1.Iw"), v("spec.height")
        printed = dt.alpha_f(ec_kn_m2, iw, v("table1.Ko_as_printed"), 1.0, h)
        self.assertGreater(printed, 0.999)  # nowhere near the printed 0.61
        ko = v("discrepancy.table1_ko_unit_reading")
        self.assertAlmostEqual(ko, v("table1.Ko_as_printed") / 1000.0)
        reading = dt.alpha_f(ec_kn_m2, iw, ko, 1.0, h)
        self.assertAlmostEqual(reading, 0.624, places=3)
        self.assertLess(abs(reading - v("table1.alpha_f")), 0.02)
        # the outrigger lever height that would give exactly the printed alpha_f is not a stated dimension of the specimen
        ah = ec_kn_m2 * iw / (ko * (1.0 / v("table1.alpha_f") - 1.0))
        self.assertAlmostEqual(ah, 14.5, delta=0.05)
        self.assertAlmostEqual(dt.ko_from_alpha_f(v("table1.alpha_f"), ec_kn_m2, iw, 1.0, ah), ko, delta=1e-6 * ko)

    def test_table1_beta_is_outside_the_parametric_range(self):
        betas = [v(f"table3.beta.{i}") for i in range(2)]
        self.assertNotIn(v("table1.beta"), betas)
        self.assertGreater(v("table1.beta"), max(betas))


class Equations(unittest.TestCase):
    def test_eq1_series(self):
        self.assertAlmostEqual(dt.series_axial_stiffness(4.0, 4.0), 2.0)
        self.assertAlmostEqual(dt.series_axial_stiffness(3.0, 6.0), 2.0)
        self.assertAlmostEqual(dt.series_axial_stiffness(5.0, 1e12), 5.0, places=6)
        with self.assertRaises(ValueError):
            dt.series_axial_stiffness(0.0, 1.0)

    @staticmethod
    def _cantilever_ko(ls, eo, io, av, go, kcom):
        """Independent derivation for Lo = 2 Ls: each half-beam is a cantilever from the rotating wall with a column spring at the tip.
        Rigid-rotation tip displacement theta Ls equals bending + shear + column deflection under tip force F; moment M = 2 F Ls."""
        delta_per_force = ls ** 3 / (3.0 * eo * io) + ls / (go * av) + 1.0 / kcom
        return 2.0 * ls ** 2 / delta_per_force

    def test_eq2_matches_timoshenko_cantilever_for_lo_equals_2ls(self):
        for ls, eo, io, av, go, kcom in ((1.0, 1.0, 1.0, 1.0, 1.0, 1.0), (3.0, 2.0e8, 0.004, 0.02, 7.7e7, 5.0e5), (1.27, 2.0e8, 5.7e-4, 0.0191, 7.7e7, 9.0e4)):
            ref = self._cantilever_ko(ls, eo, io, av, go, kcom)
            self.assertAlmostEqual(dt.outrigger_rotational_stiffness(ls, 2 * ls, eo, io, av, go, kcom) / ref, 1.0, places=12)

    def test_eq2_limits(self):
        big = 1e30
        # only the column and damper series spring flexible: ko = kcom Lo^2 / 2
        self.assertAlmostEqual(dt.outrigger_rotational_stiffness(2.0, 4.0, big, big, 1.0, big, 7.0) / (7.0 * 16.0 / 2.0), 1.0, places=9)
        # a rigid assembly gives an unbounded stiffness
        self.assertGreater(dt.outrigger_rotational_stiffness(2.0, 4.0, big, big, big, big, big), 1e20)
        with self.assertRaises(ValueError):
            dt.outrigger_rotational_stiffness(2.0, 4.0, 1.0, 1.0, 1.0, 1.0, 1.0, shear_term_lo_power=3)

    def test_eq2_printed_shear_term_is_not_unit_consistent(self):
        # Express the same outrigger in kN, m and in kN, mm; the stiffness must scale by 1000 (kN m/rad to kN mm/rad).
        si = dict(ls=1.27, lo=2.54, eo=2.0e8, io=5.7e-4, av=0.019, go=7.7e7, kcom=9.0e4)
        mm = dict(ls=1270.0, lo=2540.0, eo=2.0e8 / 1e6, io=5.7e-4 * 1e12, av=0.019 * 1e6, go=7.7e7 / 1e6, kcom=9.0e4 / 1000.0)
        for p, consistent in ((2, True), (1, False)):
            k_si = dt.outrigger_rotational_stiffness(shear_term_lo_power=p, **si)
            k_mm = dt.outrigger_rotational_stiffness(shear_term_lo_power=p, **mm)
            self.assertEqual(abs(k_mm / (1000.0 * k_si) - 1.0) < 1e-9, consistent, p)
        self.assertEqual(v("discrepancy.eq2_shear_term_lo_power"), 1.0)

    def test_shear_area(self):
        self.assertAlmostEqual(dt.rectangular_shear_area(6.0), 5.0)
        self.assertAlmostEqual(v("eq2.av_fraction"), 5.0 / 6.0)

    def test_yield_moment_definitions_reuse_the_existing_l020_functions(self):
        self.assertAlmostEqual(dt.outrigger_yield_moment(900.0, 3.0), 300.0)
        self.assertAlmostEqual(dt.wall_base_yield_moment(1800.0, 4.5), 400.0)
        self.assertAlmostEqual(dt.outrigger_yield_moment_from_damper(120.0, 2.0), 240.0)

    def test_moment_ratio_post_processing(self):
        self.assertEqual(dt.max_to_base_moment_ratio([1000.0, 1200.0, 1900.0, 1500.0]), (1.9, 2))
        r, i = dt.max_to_base_moment_ratio([-500.0, 300.0, -450.0])
        self.assertEqual((r, i), (1.0, 0))
        r, i = dt.max_to_base_moment_ratio([400.0, -1000.0])
        self.assertEqual((r, i), (2.5, 1))
        with self.assertRaises(ValueError):
            dt.max_to_base_moment_ratio([0.0, 10.0])
        self.assertAlmostEqual(dt.response_ratio_to_baseline(0.38, 1.0), 0.38)
        with self.assertRaises(ValueError):
            dt.response_ratio_to_baseline(1.0, 0.0)


class ParametricStudy(unittest.TestCase):
    def test_table3_levels(self):
        self.assertEqual([v(f"table3.a.{i}") for i in range(2)], [0.7, 1.0])
        self.assertEqual([v(f"table3.rw_eff.{i}") for i in range(3)], [3.0, 4.5, 6.0])
        self.assertEqual([v(f"table3.alpha_f.{i}") for i in range(5)], [0.0, 0.3, 0.5, 0.7, 0.9])
        self.assertEqual([v(f"table3.r_otg.{i}") for i in range(7)], [float(i) for i in range(1, 8)])
        self.assertEqual([v(f"table3.beta.{i}") for i in range(2)], [0.25, 1.0])
        # the L020 module sees the same a, Rw and alpha_f levels at 30 stories
        t = dt.table_1(30)
        self.assertEqual(t["a"], (0.7, 1.0))
        self.assertEqual(t["rw_eff"], (3.0, 4.5, 6.0))
        self.assertEqual(t["alpha_f"], (0.0, 0.3, 0.5, 0.7, 0.9))

    def test_990_prototypes_is_not_the_table3_product(self):
        full = dt.table3_full_factorial_count()
        self.assertEqual(full, 1260)
        self.assertEqual(full, int(v("discrepancy.table3_full_factorial_count")))
        n_a, n_rw, n_af, n_rotg, n_beta = 2, 3, 5, 7, 2
        collapse_af0_everywhere = 3 * (n_rw * n_beta + n_a * n_rw * (n_af - 1) * n_rotg * n_beta)
        collapse_af0_over_rotg = 3 * (n_a * n_rw * n_beta + n_a * n_rw * (n_af - 1) * n_rotg * n_beta)
        self.assertEqual((collapse_af0_everywhere, collapse_af0_over_rotg), (1026, 1044))
        self.assertNotIn(int(v("study.n_prototypes")), (full, collapse_af0_everywhere, collapse_af0_over_rotg))
        # without beta the three heights give 630, the figure that L020 reaches with its five heights and hysteresis types
        self.assertEqual(full // n_beta, 630)

    def test_counts_and_cross_paper_statement(self):
        self.assertEqual(v("study.n_prototypes") * v("study.n_ground_motions") * 2, 45540.0)
        self.assertGreater(45540.0, v("study.n_time_histories_min"))
        self.assertEqual(v("study.n_prototypes"), dt.reported_counts()["prototypes"])  # identical statement in L020 and L022
        self.assertEqual(v("study.n_ground_motions"), dt.reported_counts()["ground_motions"])
        self.assertEqual(dt.reported_counts()["story_range"], (30, 70))  # the other paper's design space differs

    def test_scaling_range_against_table5_and_the_other_paper(self):
        periods = [vsv.value(k) for k in vsv.keys(S + "table5.")]
        self.assertEqual(len(periods), 30)
        lo, hi = v("gm.scaling.tmin_factor") * min(periods), v("gm.scaling.tmax_factor") * max(periods)
        self.assertAlmostEqual(lo, 0.127, places=3)
        self.assertAlmostEqual(hi, 5.982, places=3)
        self.assertAlmostEqual(v("gm.scaling.t_low") / v("gm.scaling.tmin_factor"), v("discrepancy.scaling_range.implied_t_shortest"))
        self.assertAlmostEqual(v("gm.scaling.t_high") / v("gm.scaling.tmax_factor"), v("discrepancy.scaling_range.implied_t_tallest"))
        self.assertGreater(v("discrepancy.scaling_range.implied_t_shortest"), min(periods))
        self.assertLess(v("discrepancy.scaling_range.implied_t_tallest"), v("gm.scaling.t_high"))
        self.assertLess(v("discrepancy.scaling_range.implied_t_tallest"), max(periods) + 1.0)
        self.assertEqual(vsv.value("dehghani2026.tmax_factor"), 1.5)
        self.assertNotEqual(v("gm.scaling.tmax_factor"), vsv.value("dehghani2026.tmax_factor"))

    def test_table4_geometry(self):
        for s in (20, 30, 40):
            self.assertEqual(v(f"table4.s{s}.B") > v(f"table4.s{s}.Lcore"), True)
        igh = [v(f"table4.s{s}.Ig_over_h") for s in (20, 30, 40)]
        self.assertEqual(igh, sorted(igh))
        self.assertAlmostEqual(igh[2] / igh[0], 3.58 / 1.63)
        # Ig is not printed and the story height is not printed, so Ig/h cannot be re-derived: only the ordering is tested.
        self.assertEqual([v(f"table4.s{s}.Lcore") for s in (20, 30, 40)], [7.5, 9.0, 10.5])

    def test_table5_periods(self):
        for s in (20, 30, 40):
            for a in ("0.7", "1.0"):
                row = [vsv.value(f"{S}table5.s{s}.a{a}.af{af}") for af in ("0.0", "0.3", "0.5", "0.7", "0.9")]
                self.assertEqual(row, sorted(row, reverse=True), (s, a))
            for af in ("0.3", "0.5", "0.7", "0.9"):
                self.assertGreater(vsv.value(f"{S}table5.s{s}.a1.0.af{af}"), vsv.value(f"{S}table5.s{s}.a0.7.af{af}"), (s, af))
            self.assertEqual(vsv.value(f"{S}table5.s{s}.a0.7.af0.0"), vsv.value(f"{S}table5.s{s}.a1.0.af0.0"))
        self.assertEqual(dt.table5_period(40, 1.0, 0.9), 1.963)
        self.assertEqual(dt.table5_period(20, 0.7, 0.9), 0.635)
        # taller prototypes are longer, and an outrigger never lengthens the period
        t0 = [dt.table5_period(s, 0.7, 0.0) for s in (20, 30, 40)]
        self.assertEqual(t0, sorted(t0))
        with self.assertRaises(ValueError):
            dt.table5_period(25, 0.7, 0.0)
        with self.assertRaises(ValueError):
            dt.table5_period(20, 0.8, 0.0)
        with self.assertRaises(ValueError):
            dt.table5_period(20, 0.7, 0.4)


class GroundMotionSuite(unittest.TestCase):
    def setUp(self):
        self.recs = dt.table6_records()

    def test_suite_is_consistent_with_its_stated_selection(self):
        self.assertEqual(len(self.recs), int(v("study.n_ground_motions")))
        self.assertEqual(len({r["rsn"] for r in self.recs}), 23)
        self.assertNotIn(v("spec.record.rsn"), {r["rsn"] for r in self.recs})
        for r in self.recs:
            self.assertGreaterEqual(r["mw"], v("gm.mag_min"))
            self.assertLessEqual(r["mw"], v("gm.mag_max"))
            self.assertLessEqual(r["rjb"], r["rrup"])
            self.assertGreaterEqual(r["epid"], r["rrup"])
            self.assertGreater(r["scale"], 1.0)  # every record is scaled up
            self.assertGreater(r["vs30"], 180.0)
            self.assertLess(r["vs30"], 760.0)

    def test_printed_near_far_classes_follow_a_20_km_closest_distance_rule(self):
        near = [r["rrup"] for r in self.recs if r["near_fault"] == 1.0]
        far = [r["rrup"] for r in self.recs if r["near_fault"] == 0.0]
        self.assertEqual((len(near), len(far)), (9, 14))
        self.assertEqual(max(near), 20.0)
        self.assertEqual(min(far), 20.3)  # the paper states no threshold; this is only what the table implies

    def test_more_than_two_records_per_event(self):
        # events identified by (year, magnitude), which is unique per event in the table
        c = collections.Counter((r["year"], r["mw"]) for r in self.recs)
        self.assertEqual(max(c.values()), int(v("discrepancy.max_records_per_event_observed")))
        self.assertEqual(sorted(k for k, n in c.items() if n > v("gm.max_per_event")), [(1992, 7.28), (1999, 7.62)])
        chi = sorted(r["rsn"] for r in self.recs if (r["year"], r["mw"]) == (1999, 7.62))
        landers = sorted(r["rsn"] for r in self.recs if (r["year"], r["mw"]) == (1992, 7.28))
        self.assertEqual((chi, landers), ([1188, 1200, 1425], [838, 878, 900]))
        self.assertEqual(sum(1 for n in c.values() if n == 2), 4)


class ResultsAsPrinted(unittest.TestCase):
    def test_text_values_are_ordered_and_consistent(self):
        self.assertLess(v("res.drift_ratio_min_pct"), v("res.drift_ratio_max_pct"))
        self.assertLess(v("res.mmb_20story_noout_rw6"), v("res.mmb_40story_noout_rw6"))
        self.assertLess(v("res.optimal_rotg_drift_low"), v("res.optimal_rotg_drift_high"))
        self.assertEqual(v("res.rotg_fig13_representative"), v("res.base_rotation_best_rotg"))
        self.assertLess(v("res.fourier_peak_low_hz"), v("res.fourier_peak_high_hz"))
        # the printed R_OTG of about 4 lies in the studied set and above the L020 abstract range 2 to 4 only at its upper end
        self.assertIn(v("res.base_rotation_best_rotg"), [v(f"table3.r_otg.{i}") for i in range(7)])
        self.assertEqual(dt.recommended_rotg_range()[1], v("res.base_rotation_best_rotg"))

    def test_fig14_digitised_values_contradict_two_text_statements(self):
        d = [v(f"fig14.digitized.s20.a0.7.af0.9.rotg5.rw{rw}") for rw in ("3", "4.5", "6")]
        reduction = [100.0 * (1.0 - x) for x in d]
        self.assertGreater(min(reduction), 60.0)  # far beyond the printed 'up to about 50 percent'
        self.assertGreater(min(reduction), v("discrepancy.fig14_text_max_reduction_pct") + 10.0)
        self.assertEqual(d, sorted(d))  # the ratio rises with Rw, so the reduction falls
        self.assertEqual(v("discrepancy.fig14_text_higher_rw_larger_reduction"), 1.0)
        for x in d:
            self.assertGreater(x, 0.2)
            self.assertLess(x, 0.4)


class Bookkeeping(unittest.TestCase):
    def test_discrepancy_flag_for_the_figure_six_definition(self):
        self.assertEqual(v("discrepancy.fig6_beta_defined_as_moment_ratio"), 1.0)

    def test_no_model_module_uses_the_comparison_module(self):
        users = []
        for p in itertools.chain((ROOT / "components").rglob("*.py"), ROOT.glob("*.py")):
            if p.name == "dehghani_tobber_2026.py":
                continue
            if "dehghani_tobber_2026" in p.read_text(encoding="utf-8", errors="ignore"):
                users.append(p.name)
        self.assertEqual(users, [])

    def test_index_row(self):
        raw = (ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").read_bytes()
        self.assertNotIn(b"\r", raw)  # Canonical literature index uses LF.
        rows = {r["ID"]: r for r in csv.DictReader(raw.decode("utf-8").splitlines(), delimiter=",")}
        r = rows["L022"]
        self.assertEqual(r["DOI"], "10.1016/j.soildyn.2026.110576")
        self.assertIn("Dehghani", r["Authors"])
        self.assertIn("Tobber", r["Authors"])
        self.assertIn("READ_IN_FULL", r["PDF_inventory"])


if __name__ == "__main__":
    unittest.main()
