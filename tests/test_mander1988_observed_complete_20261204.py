"""Complete-read checks of Mander, Priestley and Park (1988b, L032) against its own tables and the L031 equations it tests.

Expected values come from the paper's printed Tables 1-4 and Figs. 1, 4, 9-11 (page images read 2026-12-04), not from the code under test.
Comparison only: nothing here feeds the building model. [REF L032 Tables 1-4, Figs. 1-12; L031 Eqs. 3-8, 14-19, 29, 64]
"""
import math
import statistics as st
import unittest

from components.sections import concrete_chang_mander_1994 as C
from components.sections import mander1988_observed_behavior as M
from components.sections import mander_confinement as MC
from components.sections import verified_source_values as V


def _circ():
    return [r for r in M.load_circular_columns() if not str(r["unit"]).startswith("Cyl")]


def _walls():
    return [w for w in M.load_rectangular_walls() if isinstance(w["ke"], float)]


class CircularTable1FromFig1(unittest.TestCase):
    """Eq. 15 (spirals) with Fig. 1 pitch and bar size reproduces the printed ke of all 15 spiral columns."""

    def test_ke_equals_printed_three_digits(self):
        for r in _circ():
            got = M.circular_unit_from_detailing(r["unit"], r)["ke"]
            self.assertAlmostEqual(got, r["ke"], delta=0.0006, msg=f"unit {r['unit']}")

    def test_worked_example_unit_a(self):
        # ds = 438, s = 52, 12 mm round bar -> s' = 40, rho_cc = 0.016: ke = (1 - 40/876)/(1 - 0.016) = 0.9569/0.984... hand value
        self.assertAlmostEqual(MC.confinement_effectiveness_circular(438.0, 40.0, 0.016), (1 - 40.0 / 876.0) / 0.984, places=12)
        self.assertAlmostEqual(MC.confinement_effectiveness_circular(438.0, 40.0, 0.016), 0.970, delta=0.0006)

    def test_circular_hoops_are_the_square_of_spirals(self):
        s = MC.confinement_effectiveness_circular(438.0, 40.0, 0.016, spiral=True)
        h = MC.confinement_effectiveness_circular(438.0, 40.0, 0.016, spiral=False)
        self.assertAlmostEqual(h, (1 - 40.0 / 876.0) ** 2 / 0.984, places=12)
        self.assertLess(h, s)

    def test_ke_may_exceed_one_when_rho_cc_high(self):
        """Table 1 note e: unit 11 (rho_cc 0.048) prints ke 1.002."""
        r = next(r for r in _circ() if r["unit"] == "11")
        self.assertGreater(M.circular_unit_from_detailing("11", r)["ke"], 1.0)
        self.assertEqual(r["ke"], 1.002)

    def test_rho_s_and_rho_cc_and_fl_from_geometry(self):
        for r in _circ():
            d = M.circular_unit_from_detailing(r["unit"], r)
            self.assertLess(abs(d["rho_s"] / r["rho_s"] - 1.0), 0.015, r["unit"])           # 4 Asp/(ds s), printed to 2-3 digits
            self.assertLess(abs(d["rho_cc_from_bars"] / r["rho_cc"] - 1.0), 0.01, r["unit"])
            self.assertLess(abs(d["fl_MPa"] / r["fl_MPa"] - 1.0), 0.015, r["unit"])           # Eq. 19 vs Table 1 col. 10

    def test_ke_range_of_conclusion_2(self):
        ke = [r["ke"] for r in _circ()]
        self.assertAlmostEqual(min(ke), V.value("mander1988b.ke.circular_min"))
        self.assertGreaterEqual(max(ke), V.value("mander1988b.ke.circular_max"))   # 1.002 > 1.0: the conclusion's 'up to 1.0' is rounded (Table 1 note e)

    def test_eq19_pressure_function(self):
        self.assertAlmostEqual(MC.effective_lateral_pressure_circular(0.983, 0.025, 340.0), 0.5 * 0.983 * 0.025 * 340.0, places=12)
        self.assertAlmostEqual(MC.effective_lateral_pressure_circular(0.983, 0.025, 340.0), 4.18, delta=0.01)   # Table 1 unit 1


class TheoryColumnsReproduced(unittest.TestCase):
    def test_eq29_closed_form_matches_printed_theoretical_fcc(self):
        for r in _circ():
            fcc = MC.confined_peak_strength(r["fco_MPa"], r["fl_MPa"])
            self.assertLess(abs(fcc / r["fcc_theo_MPa"] - 1.0), 0.01, r["unit"])

    def test_L060_symmetric_K_constants_are_the_L031_eq29_coefficients(self):
        """Cross-source key audit: Chang-Mander Eq. 3-73 constants equal Mander Eq. 29 coefficients."""
        self.assertEqual(V.value("chang_mander1994.confinement.mander_K_const"), -V.value("mander1988.fcc_c1"))
        self.assertEqual(V.value("chang_mander1994.confinement.mander_K_a"), V.value("mander1988.fcc_c2"))
        self.assertEqual(V.value("chang_mander1994.confinement.mander_K_b"), V.value("mander1988.fcc_c3"))

    def test_eq5_reproduces_printed_theoretical_eps_cc(self):
        for r in _circ() + _walls():
            ecc = MC.confined_peak_strain(r["eco"], r["fco_MPa"], r["fcc_theo_MPa"])
            self.assertLess(abs(ecc / r["ecc_theo"] - 1.0), 0.04, r.get("unit", r.get("wall")))

    def test_eq5_hand_value_unit_1(self):
        # f'co 29, f'cc 51.0, eco 0.0015: 0.0015 (1 + 5 (51/29 - 1)) = 0.0071897 (printed 0.0072)
        self.assertAlmostEqual(MC.confined_peak_strain(0.0015, 29.0, 51.0), 0.0015 * (1 + 5 * (51.0 / 29.0 - 1)), places=12)
        self.assertAlmostEqual(MC.confined_peak_strain(0.0015, 29.0, 51.0), 0.0072, delta=0.00002)

    def test_ec_against_eq7(self):
        ratios = [r["Ec_GPa"] * 1000.0 / (V.value("mander1988.Ec_coeff") * math.sqrt(r["fco_MPa"])) for r in _circ()]
        self.assertTrue(0.95 < min(ratios) and max(ratios) < 1.15, (min(ratios), max(ratios)))
        wr = [r["Ec_GPa"] * 1000.0 / (V.value("mander1988.Ec_coeff") * math.sqrt(r["fco_MPa"])) for r in _walls()]
        self.assertTrue(0.85 < min(wr) and max(wr) < 0.98, (min(wr), max(wr)))   # walls measured softer than Eq. 7 (DOCUMENTED, mean 0.92)

    def test_popovics_curve_properties(self):
        fcc, ecc, ec = 40.0, 0.005, 30000.0
        self.assertAlmostEqual(MC.popovics_confined_stress(ecc, fcc, ecc, ec), fcc, places=10)       # peak at x = 1
        self.assertEqual(MC.popovics_confined_stress(0.0, fcc, ecc, ec), 0.0)
        e = 1e-7
        self.assertAlmostEqual(MC.popovics_confined_stress(e, fcc, ecc, ec) / e, ec, delta=ec * 1e-3)  # initial slope = Ec
        self.assertLess(MC.popovics_confined_stress(0.02, fcc, ecc, ec), fcc)
        with self.assertRaises(ValueError):
            MC.popovics_confined_stress(0.001, fcc, ecc, 8000.0)   # Ec = Esec

    def test_energy_balance_eq64_circular_columns(self):
        """Eq. 64 with printed inputs gives 1.01-1.15 x the printed theoretical eps_cu (mean 1.08): DOCUMENTED, not exact."""
        q = []
        for r in _circ():
            got = M.energy_balance_ecu_from_row(r)
            self.assertIsNotNone(got)
            q.append(got / r["ecu_theo"])
        self.assertTrue(1.0 <= min(q) and max(q) <= 1.16, (min(q), max(q)))
        self.assertAlmostEqual(st.mean(q), 1.08, delta=0.02)

    def test_energy_balance_eq64_hand_balance(self):
        """The returned strain satisfies Eq. 64 itself (independent trapezoid with a finer step)."""
        rho_s, fco, fcc, ecc, ec = 0.02, 24.0, 40.3, 0.0088, 24000.0
        ecu = MC.ultimate_strain_numerical_energy_balance(rho_s, fco, fcc, ecc, ec, 0.016, 295.0)
        n = 20000
        h = ecu / n
        area = sum(0.5 * (MC.popovics_confined_stress((i - 1) * h, fcc, ecc, ec) + MC.popovics_confined_stress(i * h, fcc, ecc, ec)) * h for i in range(1, n + 1))
        ey = 295.0 / 200000.0
        steel = 0.5 * 200000.0 * ey ** 2 + 295.0 * (ecu - ey)
        lhs = 110.0 * rho_s + 0.017 * math.sqrt(fco)
        self.assertAlmostEqual(area + 0.016 * steel, lhs, delta=2e-4 * lhs)

    def test_energy_balance_walls_documented_factor_two(self):
        """DIFFERS_DOCUMENTED: with the printed rho_s = rho_x + rho_y Eq. 64 gives about 2 x the printed theoretical wall eps_cu; rho_s/2 reproduces 9 of 12."""
        full = {w["wall"]: M.energy_balance_ecu_from_row(w) / w["ecu_theo"] for w in _walls()}
        half = {w["wall"]: M.energy_balance_ecu_from_row(w, 0.5) / w["ecu_theo"] for w in _walls()}
        self.assertTrue(all(v > 1.9 for v in full.values()), full)
        for k in ("1", "2", "4", "5", "6", "9", "10", "11", "12"):
            self.assertTrue(0.93 <= half[k] <= 1.08, (k, half[k]))
        for k in ("3", "13", "14"):    # overlapping hoops / cross ties: not reproduced
            self.assertGreater(half[k], 1.2, k)


class RectangularWallsFromFig9(unittest.TestCase):
    def test_rho_s_is_rho_x_plus_rho_y_for_all_walls(self):
        for w in _walls():
            self.assertAlmostEqual(w["rho_x"] + w["rho_y"], w["rho_s"], delta=0.00011, msg=w["wall"])   # Table 3 col. 8 definition

    def test_rho_l_and_rho_cc_from_bars(self):
        for w in _walls():
            d = M.wall_reinforcement_ratios(int(w["wall"]))
            self.assertLess(abs(d["rho_l_gross"] / w["rho_l_gross"] - 1.0), 0.01, w["wall"])
            self.assertLess(abs(d["rho_cc"] / w["rho_cc"] - 1.0), 0.02, w["wall"])   # core to hoop centreline = 700 - 2 x 25 - dh by 150 - 50 - dh

    def test_confining_stress_flx_fly(self):
        for w in _walls():
            self.assertLess(abs(w["ke"] * w["rho_y"] * w["fyh_MPa"] / w["fly_MPa"] - 1.0), 0.015, w["wall"])
            self.assertLess(abs(w["ke"] * w["rho_x"] * w["fyh_MPa"] / w["flx_MPa"] - 1.0), 0.015, w["wall"])

    def test_fig11_wall12_pressure_is_mean_of_directions(self):
        w12 = next(w for w in _walls() if w["wall"] == "12")
        self.assertAlmostEqual(0.5 * (w12["fly_MPa"] + w12["flx_MPa"]), V.value("mander1988b.wall.fig11.wall12.flat_printed"), delta=0.006)

    def test_rectangular_ke_assumed_layout_is_close_but_not_exact(self):
        """DIFFERS_DOCUMENTED: equally spaced bars in two face rows (an ASSUMED layout, Fig. 9 is schematic) give ke 3-7 percent above the printed 0.650/0.700.

        Walls 3 (overlapping hoops) and 13, 14 (cross ties) depend on which bars are restrained and are not reproduced.
        """
        for wall, printed in ((1, 0.650), (2, 0.650), (9, 0.650), (10, 0.700)):
            g = lambda k, u="mm": V.value(f"mander1988b.fig9.wall{wall}.{k}", u)
            n, db, dh, s = int(g("n_long_bars", None)), g("long_bar_diameter"), g("hoop_bar_diameter"), g("hoop_pitch")
            geo = M.wall_reinforcement_ratios(wall)
            inset = V.value("mander1988b.wall.cover_to_hoop", "mm") + dh + db / 2.0
            per_row = n // 2
            gap_w = (700.0 - 2 * inset) / (per_row - 1) - db
            gap_t = 150.0 - 2 * inset - db
            gaps = [gap_w] * (2 * (per_row - 1)) + [gap_t] * 2
            ke = MC.confinement_effectiveness_rectangular(geo["core_width_mm"], geo["core_depth_mm"], s - dh, gaps, geo["rho_cc"])
            self.assertTrue(1.02 <= ke / printed <= 1.07, (wall, ke, printed))


class PrintedTableConsistency(unittest.TestCase):
    def test_circular_means_reproduce_printed_averages(self):
        got = M.mean_ratios(M.load_circular_columns())
        self.assertAlmostEqual(got["fcc_ratio"], 1.017, delta=0.001)
        self.assertAlmostEqual(got["ecc_ratio"], 0.987, delta=0.001)
        self.assertAlmostEqual(got["ecu_ratio"], 1.095, delta=0.001)

    def test_only_documented_printed_ratio_inconsistency(self):
        """Every printed ratio equals its quotient to rounding except Table 4 wall 14 eps_cc (1.70 printed, 1.07 from the printed 0.0046/0.0043)."""
        self.assertEqual(M.printed_ratio_mismatches(M.load_circular_columns()), [])
        bad = M.printed_ratio_mismatches(M.load_rectangular_walls())
        self.assertEqual([(b[0], b[1]) for b in bad], [("14", "ecc_ratio")])
        self.assertAlmostEqual(bad[0][2], 0.0046 / 0.0043)
        self.assertEqual(bad[0][3], V.value("mander1988b.wall.table4.wall14.ecc_ratio_printed"))

    def test_wall_means_registered_as_derived(self):
        got = M.mean_ratios(_walls())
        self.assertAlmostEqual(got["fcc_ratio"], V.value("mander1988b.wall.mean_fcc_ratio"), places=8)
        self.assertAlmostEqual(got["ecc_ratio"], V.value("mander1988b.wall.mean_ecc_ratio"), places=8)
        self.assertAlmostEqual(got["ecu_ratio"], V.value("mander1988b.wall.mean_ecu_ratio"), places=8)
        fixed = (got["ecc_ratio"] * 12 - 1.70 + 0.0046 / 0.0043) / 12
        self.assertAlmostEqual(fixed, V.value("mander1988b.wall.mean_ecc_ratio_wall14_recomputed"), places=8)

    def test_table4_plain_columns_are_the_fig10_walls(self):
        for w in _walls():
            p = M.plain_wall_data(M.plain_wall_for_table4(int(w["wall"])))
            self.assertEqual(w["fco_MPa"], p["fco_MPa"], w["wall"])
            self.assertEqual(w["eco"], p["eco"], w["wall"])
            self.assertEqual(w["Ec_GPa"] * 1000.0, p["Ec_MPa"], w["wall"])

    def test_plain_rows_in_csv_match_fig10_and_rates(self):
        rows = {w["wall"]: w for w in M.load_rectangular_walls()}
        for n, rate in (("7", 0.0133), ("8", 1e-5), ("15", 0.0133), ("16", 1e-5)):
            p = M.plain_wall_data(int(n))
            self.assertEqual(rows[n]["fco_MPa"], p["fco_MPa"])
            self.assertEqual(rows[n]["strain_rate_per_s"], rate)
        # wall 2 rate corrected 2026-12-04 (Table 3, Fig. 12c): high rate, as its f'co/eco/Ec of wall 7 imply
        self.assertEqual(rows["2"]["strain_rate_per_s"], V.value("mander1988b.wall.fast_rate"))
        self.assertEqual(rows["1"]["strain_rate_per_s"], V.value("mander1988b.wall.slow_rate"))

    def test_specimen_counts(self):
        self.assertEqual(len(_circ()), 15)
        self.assertEqual(len(M.load_rectangular_walls()), int(V.value("mander1988b.wall.n_units")))
        self.assertEqual(len(_walls()) + int(V.value("mander1988b.wall.n_unreinforced")), 16)
        # 15 spiral columns + 16 walls = 31 = abstract; the 5 square age-study columns are additional (abstract's 'square' type is then not counted)
        self.assertEqual(len(_circ()) + 16, int(V.value("mander1988b.tests.columns")))
        self.assertEqual(int(V.value("mander1988b.circ.n_pilot") + V.value("mander1988b.circ.n_series1") + V.value("mander1988b.circ.n_series2")), 15)

    def test_wall_ke_range_conclusion_2(self):
        ke = [w["ke"] for w in _walls()]
        self.assertAlmostEqual(min(ke), 0.397)                                  # wall 14; wall 13 = 0.399 ('0.40')
        self.assertAlmostEqual(max(ke), V.value("mander1988b.ke.rect_wall_max"))

    def test_text_values_against_tables(self):
        w = {r["wall"]: r for r in _walls()}
        self.assertAlmostEqual(w["12"]["ke"], V.value("mander1988b.ke.wall12"), delta=0.006)
        self.assertAlmostEqual(w["13"]["ke"], V.value("mander1988b.ke.wall13"), delta=0.002)
        self.assertEqual(w["3"]["ecu_exp"], 0.028)                               # text: wall 3 first hoop fracture at 0.028
        # DOCUMENTED: text and Fig. 12(d) print rho_s of wall 13 as 0.0786, Table 3 prints 0.0787
        self.assertEqual(w["13"]["rho_s"], 0.0787)
        self.assertNotEqual(V.value("mander1988b.wall.text.wall13.rho_s_printed"), w["13"]["rho_s"])
        self.assertAlmostEqual(V.value("mander1988b.wall.text.wall13.rho_s_printed"), w["13"]["rho_s"], delta=0.0002)

    def test_documented_figure_versus_table_discrepancies(self):
        u = {r["unit"]: r for r in _circ()}
        self.assertEqual(u["4"]["fy_MPa"], 295.0)
        self.assertEqual(V.value("mander1988b.fig4.column4.fy_printed"), 310.0)
        self.assertEqual(u["7"]["fy_MPa"], 296.0)
        self.assertEqual(V.value("mander1988b.fig4.column7.fy_printed"), 300.0)
        self.assertEqual(_walls()[-3]["fy_MPa"], 290.0)                          # wall 12
        self.assertEqual(V.value("mander1988b.wall.fig11.wall12.fy_printed"), 320.0)
        # Fig. 5(a) prints bar tag 12-109 for column 3; Fig. 1 prints 12-103 and Table 1 (rho_s 0.010, ke 0.911) reproduce 103
        self.assertEqual(V.value("mander1988b.fig1.unit3.spiral_pitch", "mm"), 103.0)
        self.assertEqual(V.value("mander1988b.fig5.column3.pitch_printed", "mm"), 109.0)
        # captions of Figs. 2(b), 3(b) vs Table 2: 0.036/0.035 and 0.061/0.060
        self.assertEqual(u["4"]["ecu_exp"], 0.035)
        self.assertEqual(u["7"]["ecu_exp"], 0.060)
        self.assertAlmostEqual(V.value("mander1988b.column4.eps_hoop_fracture") / u["4"]["ecu_exp"], V.value("mander1988b.column4.ecu_fig2b_over_table2"))
        self.assertAlmostEqual(V.value("mander1988b.column7.eps_hoop_fracture") / u["7"]["ecu_exp"], V.value("mander1988b.column7.ecu_fig3b_over_table2"))

    def test_fig4_inset_matches_table2(self):
        u = {r["unit"]: r for r in M.load_circular_columns()}
        self.assertEqual((u["4"]["fcc_exp_MPa"], u["4"]["fl_MPa"], u["4"]["ecc_exp"], u["4"]["ecu_exp"], u["4"]["Ec_GPa"]), (36.0, 0.85, 0.0033, 0.035, 26.0))
        self.assertEqual((u["7"]["fcc_exp_MPa"], u["7"]["fl_MPa"], u["7"]["ecc_exp"], u["7"]["ecu_exp"], u["7"]["Ec_GPa"]), (52.0, 3.35, 0.0057, 0.060, 28.0))
        self.assertEqual((u["Cyl 1"]["fco_MPa"], u["Cyl 1"]["eco"]), (29.0, 0.0015))
        self.assertEqual((u["Cyl 2"]["fco_MPa"], u["Cyl 2"]["eco"]), (32.0, 0.0014))
        self.assertLess(V.value("mander1988b.circ.cyl1.ecu"), V.value("mander1988b.column4.eps_hoop_fracture"))
        self.assertLess(V.value("mander1988b.circ.cyl2.ecu"), V.value("mander1988b.column7.eps_hoop_fracture"))

    def test_strain_rate_magnification_against_L060_df(self):
        """Measured f'co(fast)/f'co(slow) of the plain walls vs the Chang-Mander Eq. 3-90 factor (L060): within 0.08."""
        for fast, slow, fc in ((7, 8, 26.0), (15, 16, 38.0)):
            meas = M.strain_rate_magnification(V.value(f"mander1988b.plainwall{fast}.fco"), V.value(f"mander1988b.plainwall{slow}.fco"))
            df = C.dynamic_strength_factor(fc, V.value("mander1988b.wall.fast_rate")) / C.dynamic_strength_factor(fc, V.value("mander1988b.wall.slow_rate"))
            self.assertLess(abs(meas - df), 0.08, (fast, meas, df))
            self.assertGreater(meas, 1.05)

    def test_hoop_grade_scaling(self):
        self.assertAlmostEqual(M.hoop_grade_ecu_ratio(), 275.0 / 380.0, places=12)
        self.assertAlmostEqual(M.hoop_grade_ecu_ratio(), V.value("mander1988b.steel.ecu_ratio_grade380_over_275"), delta=0.005)   # 0.7237 printed rounded to 0.72
        self.assertAlmostEqual(V.value("mander1988b.steel.ecu_ratio_grade_check"), 275.0 / 380.0, places=12)
        self.assertAlmostEqual(1.0 - V.value("mander1988b.steel.grade380_fracture_strain_reduction"), 0.6)   # fracture STRAIN of the steel is 40 % lower (a different quantity from eps_cu)

    def test_pitch_ratio_text(self):
        self.assertAlmostEqual(93.0 / 500.0, V.value("mander1988b.circ.spiral_pitch_over_diameter"), delta=0.005)

    def test_nzs_numbers_and_geometry(self):
        self.assertAlmostEqual(V.value("mander1988b.wall.height", "mm") / V.value("mander1988b.wall.thickness", "mm"), V.value("mander1988b.wall.aspect_ratio"))
        self.assertAlmostEqual(V.value("mander1988b.nzs3101.hoop_spacing_fraction") * V.value("mander1988b.wall.thickness", "mm"), V.value("mander1988b.nzs3101.model_max_hoop_spacing", "mm"))
        self.assertAlmostEqual(2.0 * V.value("mander1988b.nzs3101.model_max_hoop_spacing", "mm"), V.value("mander1988b.nzs3101.prototype_max_hoop_spacing", "mm"))
        self.assertAlmostEqual(V.value("mander1988b.wall.prototype_wall_thickness", "mm") / V.value("mander1988b.wall.thickness", "mm"), 2.0)   # one-half scale
        self.assertAlmostEqual(2.0 * V.value("mander1988b.wall.gauge_length", "mm") + 2.0 * V.value("mander1988b.wall.rod_offset_from_end", "mm"), 1150.0)
        self.assertAlmostEqual(2.0 * V.value("mander1988b.wall.end_zone_length", "mm") + V.value("mander1988b.wall.central_zone_length", "mm"), V.value("mander1988b.wall.height", "mm"))
        self.assertAlmostEqual(V.value("mander1988b.circ.end_zone_length", "mm") * 2 + 1000.0, 1500.0)

    def test_square_age_study_internal_consistency(self):
        self.assertGreater(V.value("mander1988b.square.fig7.age_col16"), V.value("mander1988b.age.long_age_days"))
        self.assertGreater(V.value("mander1988b.square.fig8.age_col10"), V.value("mander1988b.age.long_age_days"))
        self.assertGreater(V.value("mander1988b.square.fig7.fc_67d"), V.value("mander1988b.square.fig7.fc_28d"))
        self.assertGreater(V.value("mander1988b.square.fig8.fc_75d"), V.value("mander1988b.square.fig8.fc_28d"))
        self.assertAlmostEqual(V.value("mander1988b.square.fig7.rho_l"), 12 * math.pi * 20 ** 2 / 4 / 450 ** 2, delta=0.0006)    # 12-DH20 in 450 x 450
        self.assertAlmostEqual(V.value("mander1988b.square.fig8.rho_l"), 8 * math.pi * 24 ** 2 / 4 / 450 ** 2, delta=0.0006)     # 8-DH24 in 450 x 450
        self.assertEqual(V.value("mander1988b.square.fast_rate"), V.value("mander1988b.tests.max_strain_rate"))


class RegistryKeyAudit(unittest.TestCase):
    def test_L031_and_L032_keys_are_not_mixed(self):
        """mander1988.* are the L031 theory values, mander1988b.* the L032 experimental ones (the observed-behaviour module is L032 and reads only mander1988b.*)."""
        for k in V.keys("mander1988."):
            self.assertEqual(V.get(k).source, "L031", k)
        for k in V.keys("mander1988b."):
            self.assertEqual(V.get(k).source, "L032", k)
        self.assertGreater(len(V.keys("mander1988.")), 5)
        self.assertGreater(len(V.keys("mander1988b.")), 200)

    def test_every_mander1988b_key_has_one_provenance_class(self):
        allowed = ("DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")
        for k in V.keys("mander1988b."):
            v = V.get(k)
            self.assertEqual(sum(v.meaning.startswith(a) for a in allowed), 1, k)
            self.assertTrue(v.locator, k)

    def test_eq64_constants_are_read_from_the_L031_keys(self):
        a = MC.ultimate_strain_numerical_energy_balance(0.02, 24.0, 40.3, 0.0088, 24000.0, 0.016, 295.0)
        b = MC.ultimate_strain_numerical_energy_balance(0.02, 24.0, 40.3, 0.0088, 24000.0, 0.016, 295.0, hoop_fracture_energy=110.0, unconfined_energy_coefficient=0.017)
        self.assertEqual(a, b)
        self.assertNotEqual(a, MC.ultimate_strain_numerical_energy_balance(0.02, 24.0, 40.3, 0.0088, 24000.0, 0.016, 295.0, hoop_fracture_energy=90.0))


if __name__ == "__main__":
    unittest.main()
