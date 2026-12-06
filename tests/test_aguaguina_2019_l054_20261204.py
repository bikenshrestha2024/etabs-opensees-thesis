"""Aguaguina, Zhou and Zhou 2019, Eng. Struct. 189, 440-457 (L054): hand-derivable checks of the printed equations, tables, protocols and counts.
[REF docs/source/components/sections/brb_literature.py.md]
[REF L054 doi:10.1016/j.engstruct.2019.03.094 Eqs. 1.2-7, Tables 1-7, Figs. 3, 9, 10, 11]
Registry values, definitions and a tie of the existing GLP turning-point function to the register; no model behaviour is changed and no NLTHA or native acceptance is implied."""
import math
import statistics as st
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import brb_literature as B  # noqa: E402
from components.sections import devices as D  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402
from components.sections.aguaguina2020_results import RESULTS  # noqa: E402

P = "aguaguina2019."
CLASSES = ("DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")


def v(key, unit=None):
    return vsv.value(P + key, unit)


def _group(g):
    lo, hi = {"g1": (0.226, 0.257), "g2": (0.263, 0.303), "g3": (0.334, 0.419)}[g]
    return [r[0] for r in B.AGUAGUINA2020_TABLE2 if lo <= r[1] <= hi]


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(P)
        self.assertEqual(len(ks), 476)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L054", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_discrepancy_and_derived_keys_carry_their_class(self):
        self.assertEqual(len(vsv.keys(P + "discrepancy.")), 6)
        for k in vsv.keys(P + "discrepancy."):
            self.assertTrue(vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)
        self.assertEqual(len(vsv.keys(P + "derived.")), 4)
        for k in vsv.keys(P + "derived."):
            self.assertTrue(vsv.get(k).meaning.startswith("DERIVED_FROM_PUBLISHED: "), k)

    def test_unit_conversion_and_no_collision_with_the_data_article_keys(self):
        self.assertAlmostEqual(v("eq3.Es"), 200000.0)            # printed 200 kN/mm2 = 200 GPa
        self.assertAlmostEqual(v("db.g3_fysc_max"), 419.0)       # 0.419 kN/mm2 in MPa
        self.assertAlmostEqual(v("db.ly_small_max", "m"), 3.45)
        self.assertTrue(all(vsv.get(k).source == "L055" for k in vsv.keys("aguaguina2020.")))
        self.assertTrue(all(vsv.get(k).source == "L013" for k in vsv.keys("cao2024.")))

    def test_cpd_minimum_agrees_across_the_registered_papers(self):
        self.assertEqual(v("cid.aisc341_min_cpd"), vsv.value("cao2024.CPD_min_code"))
        self.assertEqual(v("cid.aisc341_min_cpd"), vsv.value("aguaguina2020.CPD_min_code"))
        self.assertEqual(v("cid.aisc341_min_cpd"), 200.0)


class EquationsByHand(unittest.TestCase):
    def test_eq2_at_the_code_drift_limit(self):
        # theta 0.02, alpha 45 degrees: sqrt(1 + 0.02 + 0.5 x 0.0004) = sqrt(1.0202) = 1.0100995
        r = math.sqrt(1.0202)
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.02, 0.5), (r - 1) / 0.5, places=12)
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.02, 0.5) * 100, v("eps_bd.ylr050_pct"), delta=0.011)   # 2.010 against 2.0
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.01, 0.5), (math.sqrt(1.0101 + 0.0) - 1) / 0.5 if False else (math.sqrt(1 + 0.01 + 0.5 * 0.0001) - 1) / 0.5)
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.02, 0.4) / B.aguaguina2019_core_strain_from_drift(0.02, 0.8), 2.0)   # inversely proportional to YLR
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.0, 0.5), 0.0)
        # Eq. 1.2 with another inclination: horizontal brace (alpha 0) has no axial deformation at first order
        self.assertAlmostEqual(B.aguaguina2019_core_strain_from_drift(0.02, 0.5, alpha_deg=0.0), 0.0, places=12)
        with self.assertRaises(ValueError):
            B.aguaguina2019_core_strain_from_drift(0.02, 0.0)

    def test_eq2_against_the_printed_ylr060_value_is_a_documented_discrepancy(self):
        eq2 = B.aguaguina2019_core_strain_from_drift(0.02, 0.6) * 100
        self.assertAlmostEqual(eq2, v("discrepancy.eq2_ylr060_vs_printed_165"), places=3)    # 1.675
        self.assertGreater(eq2 - v("eps_bd.ylr060_pct"), 0.02)                              # the printed 1.65 is lower
        self.assertLess(eq2 - v("eps_bd.ylr060_pct"), 0.04)

    def test_eq3_ductility(self):
        # eps_sc 2.0 percent, Fysc 280 MPa, Es 200000 MPa -> eps_y 0.14 percent -> mu = 14.29
        self.assertAlmostEqual(B.aguaguina2019_ductility_from_core_strain(0.02, 280.0), 0.02 / (280.0 / 200000.0))
        self.assertAlmostEqual(B.aguaguina2019_ductility_from_core_strain(0.02, 280.0), 14.285714, places=5)
        # the JP maximum 3.0 percent over the printed G2 yield strain range gives the printed mu_max of Table 5 within the group spread
        mu = B.aguaguina2019_ductility_from_core_strain(0.03, 0.1416 * 2000.0)    # G2 mean eps_y 0.1416 percent -> Fysc 283.2 MPa
        self.assertAlmostEqual(mu, v("table5.jp.g2.mu_max"), delta=0.15)

    def test_eq4_and_eq5_cycle_arithmetic(self):
        # symmetric cycle at mu: CPD 4 (mu - 1); CPS = eps_y CPD
        self.assertEqual(B.aguaguina2020_cpd([(1, 3.0)]), 8.0)
        self.assertAlmostEqual(B.aguaguina2019_cps_percent(200.0, 0.186), 37.2)       # the text's CPD 200 = CPS 37.2 percent
        self.assertAlmostEqual(B.aguaguina2019_cps_percent(355.0, 0.186), 66.03, places=2)   # CPS 66 = CPD 355 at eps_y 0.186
        self.assertEqual(v("eq4.cpd_offset"), 4.0)

    def test_eq7_cumulative_energy_distribution(self):
        self.assertEqual(B.aguaguina2019_cumulative_energy_distribution([1, 1, 2]), [0.25, 0.5, 1.0])
        out = B.aguaguina2019_cumulative_energy_distribution([0.0, 3.0, 1.0])
        self.assertEqual((out[0], out[-1]), (0.0, 1.0))
        with self.assertRaises(ValueError):
            B.aguaguina2019_cumulative_energy_distribution([0.0, 0.0])


class ProtocolTablesAgainstThemselves(unittest.TestCase):
    def _steps(self, prefix, n):
        out = []
        for i in range(1, n + 1):
            c = v(f"{prefix}.step{i}.cycles")
            f = (vsv.get(P + f"{prefix}.step{i}.eps_pct").value if (P + f"{prefix}.step{i}.eps_pct") in vsv.keys(P) else None)
            out.append((c, f))
        return out

    def test_table4_cycle_totals_equal_the_printed_totals(self):
        for code, n in (("us", 5), ("eu", 3), ("cn", 6)):
            for y in ("050", "060"):
                total = sum(v(f"table4.{code}.ylr{y}.step{i}.cycles") for i in range(1, n + 1))
                self.assertEqual(total, v(f"table4.{code}.ylr{y}.total_cycles"), (code, y))
        self.assertEqual(sum(v(f"table2.jp.step{i}.cycles") for i in range(1, 6)), v("table2.jp.total_cycles_min"))
        self.assertEqual(sum(v(f"table3.ca.west_intra.step{i}.cycles") for i in range(1, 7)), v("table4.ca.total_cycles"))

    def test_table1_totals(self):
        self.assertEqual(sum(v(f"table1.us.step{i}.cycles") for i in range(1, 6)), v("table1.us.total_cycles"))   # 2 x 5 = 10, at least
        self.assertEqual(sum(v(f"table1.eu.step{i}.cycles") for i in range(1, 4)), v("table1.eu.total_cycles"))
        self.assertEqual(sum(v(f"table1.cn.step{i}.cycles") for i in range(1, 7)), v("table1.cn.total_cycles"))
        self.assertEqual(v("cn.jgt209.cycles_each") * 3, v("cn.jgt209.minimum_total_cycles"))

    def test_table4_amplitudes_are_table1_factors_times_the_design_strain(self):
        # Table 4 = Table 1 factor x eps_bd (2.0 percent at YLR 0.50, 1.65 percent at YLR 0.60), within the printed rounding
        ebd = {"050": v("eps_bd.ylr050_pct"), "060": v("eps_bd.ylr060_pct")}
        for code, n in (("us", 5), ("eu", 3), ("cn", 6)):
            for y in ("050", "060"):
                for i in range(1, n + 1):
                    kf, k4 = P + f"table1.{code}.step{i}.dbd_factor", P + f"table4.{code}.ylr{y}.step{i}.eps_pct"
                    if kf in vsv.keys(P):
                        self.assertAlmostEqual(vsv.value(kf) * ebd[y], vsv.value(k4), delta=0.0105, msg=(code, y, i))
                    else:
                        self.assertIn(P + f"table4.{code}.ylr{y}.step{i}.is_first_yield", vsv.keys(P))
        # the CN 0.33 and 0.67 entries are printed as 1/3 and 2/3 of Dbd: 0.67 (YLR 0.50), 1.33, 0.55 and 1.10 (YLR 0.60)
        self.assertAlmostEqual(v("table4.cn.ylr050.step2.eps_pct"), 2.0 / 3.0, delta=0.005)
        self.assertAlmostEqual(v("table4.cn.ylr060.step4.eps_pct"), 1.65 * 2.0 / 3.0, delta=0.005)

    def test_maximum_amplitudes_quoted_in_the_discussion(self):
        self.assertEqual((v("table4.us.ylr050.step5.eps_pct"), v("table4.us.ylr060.step5.eps_pct")), (4.0, 3.3))
        self.assertEqual((v("table4.cn.ylr050.step6.eps_pct"), v("table4.cn.ylr060.step6.eps_pct")), (2.4, 1.98))
        self.assertEqual((v("table4.eu.ylr050.step3.eps_pct"), v("table4.eu.ylr060.step3.eps_pct")), (2.0, 1.65))
        self.assertEqual(v("table2.jp.step5.eps_pct"), 3.0)

    def test_canadian_table3_cd_cpd_and_duration_reproduce(self):
        for name, steps in (("west_intra", 6), ("east_intra", 4), ("west_inter", 4)):
            cyc = [v(f"table3.ca.{name}.step{i}.cycles") for i in range(1, steps + 1)]
            mu = [v(f"table3.ca.{name}.step{i}.dby_factor") for i in range(1, steps + 1)]
            fr = [v(f"table3.ca.{name}.step{i}.frequency_hz") for i in range(1, steps + 1)]
            self.assertEqual(sum(cyc), v(f"table3.ca.{name}.total_cycles"), name)
            self.assertAlmostEqual(sum(c * 4 * m for c, m in zip(cyc, mu)), v(f"ca.{name}.cd"), msg=name)                  # CD = sum 4 n mu
            self.assertAlmostEqual(sum(c * 4 * (m - 1) for c, m in zip(cyc, mu)), v(f"ca.{name}.cpd"), msg=name)          # CPD = sum 4 n (mu - 1)
            self.assertAlmostEqual(sum(c / f for c, f in zip(cyc, fr)), v(f"ca.{name}.duration_s"), delta=0.35, msg=name)   # n / f summed
        self.assertEqual(v("ca.west_intra.cpd"), B.aguaguina2020_cpd(B.aguaguina2020_protocol("CA", None, 0.15)))


class ResultTablesAgainstTheDataArticle(unittest.TestCase):
    def _means(self, code, ylr, g):
        vals = [RESULTS[n][(code, ylr)] for n in _group(g)]
        return [st.mean(x[i] for x in vals) for i in range(4)]

    def test_group_sizes_match_the_printed_material_counts(self):
        self.assertEqual((len(_group("g1")), len(_group("g2")), len(_group("g3"))), (int(v("db.core_low_yield")), int(v("db.core_mild")), int(v("db.core_high_strength"))))
        self.assertEqual(v("db.core_low_yield") + v("db.core_mild") + v("db.core_high_strength"), v("db.specimens"))
        self.assertEqual(v("db.type_typical") + v("db.type_all_steel") + v("db.type_steel_mortar_planks"), v("db.specimens"))
        self.assertEqual(sum(v(f"db.country_{c}") for c in ("us", "hungary", "turkey", "china", "taiwan", "japan", "canada")), v("db.studies"))
        self.assertEqual(v("db.small_normal_size") + v("db.jumbo"), v("db.specimens"))
        self.assertEqual(len(B.AGUAGUINA2020_TABLE2), v("db.specimens"))

    def test_group_yield_strain_and_strength_ranges_hold_for_the_listed_specimens(self):
        for g in ("g1", "g2", "g3"):
            rows = [r for r in B.AGUAGUINA2020_TABLE2 if r[0] in _group(g)]
            self.assertEqual(min(r[1] for r in rows) * 1000, v(f"db.{g}_fysc_min"))
            self.assertEqual(max(r[1] for r in rows) * 1000, v(f"db.{g}_fysc_max"))
            self.assertAlmostEqual(min(r[2] for r in rows), v(f"db.{g}_eps_y_min_pct"), delta=0.0011)   # paper prints two decimals (G2: 0.13 against 0.131)
            self.assertAlmostEqual(max(r[2] for r in rows), v(f"db.{g}_eps_y_max_pct"), delta=0.0011)
        ly = [r[4] / 1000.0 for r in B.AGUAGUINA2020_TABLE2]      # Table 2 lists Ly in mm; the register keeps m
        small = [x for x in ly if x < 8.0]
        self.assertAlmostEqual(min(small), v("db.ly_small_min"), places=9)
        self.assertAlmostEqual(max(small), v("db.ly_small_max"), places=9)
        self.assertEqual(sorted(x for x in ly if x >= 8.0), [v("db.ly_jumbo_1"), v("db.ly_jumbo_2")])

    def test_table5_group_averages_reproduce_from_the_data_article(self):
        # L055 holds the 35 per-specimen results; their group means give the printed group averages of Table 5 (mu_max within 0.15, CPD within 1, CPS within 0.1, Eh within 0.1)
        for code in ("us", "eu", "cn"):
            for y, ys in ((0.5, "050"), (0.6, "060")):
                for g in ("g1", "g2", "g3"):
                    m = self._means(code.upper(), y, g)
                    ref = [v(f"table5.{code}.{g}.ylr{ys}.{n}") for n in ("mu_max", "cpd", "cps_pct", "eh")]
                    for a, b, tol in zip(m, ref, (0.15, 1.0, 0.1, 0.1)):
                        self.assertAlmostEqual(a, b, delta=tol + 1e-9, msg=(code, y, g))
        for code in ("jp", "ca"):
            for g in ("g1", "g2", "g3"):
                m = self._means(code.upper(), None, g)
                ref = [v(f"table5.{code}.{g}.{n}") for n in ("mu_max", "cpd", "cps_pct", "eh")]
                for a, b, tol in zip(m, ref, (0.15, 1.0, 0.1, 0.1)):
                    self.assertAlmostEqual(a, b, delta=tol + 1e-9, msg=(code, g))

    def test_table7_group_averages_reproduce_except_one_documented_value(self):
        for glp, y, key in (("GLP-1", 0.5, "glp1"), ("GLP-2", 0.6, "glp2")):
            for g in ("g1", "g2", "g3"):
                m = self._means(glp, y, g)
                ref = [v(f"table7.{key}.{g}.{n}") for n in ("mu_max", "cpd", "cps_pct", "eh")]
                for i, (a, b, tol) in enumerate(zip(m, ref, (0.15, 1.0, 0.1, 0.1))):
                    if (key, g, i) == ("glp2", "g2", 3):
                        self.assertAlmostEqual(b, v("discrepancy.table7_glp2_g2_eh_vs_l055_group_mean"))
                        self.assertAlmostEqual(a, 664.1, delta=0.05)          # the data article's own mean
                        self.assertGreater(b - a, 5.0)
                    else:
                        self.assertAlmostEqual(a, b, delta=tol + 1e-9, msg=(key, g, i))

    def test_specimen_s11_figure_numbers_equal_the_data_article_row(self):
        for code, y in (("us", 0.6), ("eu", 0.6), ("cn", 0.6), ("jp", None), ("ca", None)):
            mu, cpd, cps, eh = RESULTS["S11"][(code.upper(), y)]
            self.assertEqual((v(f"fig9.s11.{code}.cpd"), v(f"fig9.s11.{code}.cps_pct"), v(f"fig9.s11.{code}.eh_total")), (cpd, cps, eh), code)
        self.assertEqual([v(f"fig10.s11.{c}.nc_total") for c in ("us", "eu", "cn", "jp", "ca")], [10, 20, 18, 15, 25])

    def test_implied_group_yield_strain_from_the_us_cpd_matches_the_table2_means(self):
        # US YLR 0.50: CPD = 8 (1.0 + 2.0 + 3.0 + 4.0) / eps_y - 32 (eps_y in percent) -> eps_y = 80 / (CPD + 32)
        for g in ("g1", "g2", "g3"):
            implied = 80.0 / (v(f"table5.us.{g}.ylr050.cpd") + 32.0)
            mean_ey = st.mean(r[2] for r in B.AGUAGUINA2020_TABLE2 if r[0] in _group(g))
            self.assertAlmostEqual(implied, mean_ey, delta=0.0007, msg=g)
        self.assertAlmostEqual(v("derived.group_eps_y_g3_from_us_ylr050_pct"), 80.0 / 431.0)
        # YLR 0.60 gives the same yield strain (amplitudes 0.83, 1.65, 2.48, 3.3 sum to 8.26): CPD = 66.08 / eps_y - 32
        self.assertAlmostEqual(66.08 / (v("table5.us.g3.ylr060.cpd") + 32.0), 80.0 / (v("table5.us.g3.ylr050.cpd") + 32.0), delta=0.0006)

    def test_ca_and_jp_columns_follow_from_the_group_yield_strain(self):
        for g in ("g1", "g2", "g3"):
            ey = 80.0 / (v(f"table5.us.{g}.ylr050.cpd") + 32.0)
            self.assertAlmostEqual(B.aguaguina2019_cps_percent(v(f"table5.ca.{g}.cpd"), ey), v(f"table5.ca.{g}.cps_pct"), delta=0.25, msg=g)   # CA CPD 130 x eps_y
            self.assertAlmostEqual(3.0 / ey, v(f"table5.jp.{g}.mu_max"), delta=0.35, msg=g)                                                      # JP peak 3.0 percent over eps_y

    def test_eu_has_the_largest_cumulative_demand_as_the_paper_concludes(self):
        for y in ("050", "060"):
            for g in ("g1", "g2", "g3"):
                eu = v(f"table5.eu.{g}.ylr{y}.cpd")
                self.assertTrue(all(eu > v(f"table5.{c}.{g}.ylr{y}.cpd") for c in ("us", "cn")), (y, g))
                self.assertGreater(eu, v(f"table5.jp.{g}.cpd") if y == "060" else 0.0)

    def test_text_percentages_of_sec_6_against_the_tables(self):
        def pct(a, b):
            return (a / b - 1.0) * 100.0
        # EU over JP at YLR 0.60, CPD and CPS: 10 to 12 percent (computed 9.8 to 12.3)
        eu_jp = [pct(v(f"table5.eu.{g}.ylr060.{n}"), v(f"table5.jp.{g}.{n}")) for g in ("g1", "g2", "g3") for n in ("cpd", "cps_pct")]
        self.assertTrue(9.5 < min(eu_jp) and max(eu_jp) < 12.5, eu_jp)
        # EU over CN at YLR 0.50: 22 to 23 percent (computed 22.5 to 23.1)
        eu_cn = [pct(v(f"table5.eu.{g}.ylr050.{n}"), v(f"table5.cn.{g}.ylr050.{n}")) for g in ("g1", "g2", "g3") for n in ("cpd", "cps_pct")]
        self.assertTrue(v("sec6.eu_vs_cn_ylr050_min_pct") - 0.5 < min(eu_cn) and max(eu_cn) < v("sec6.eu_vs_cn_ylr050_max_pct") + 0.5, eu_cn)
        # GLP-1 over GLP-2 CID: 22 to 23 percent
        g12 = [pct(v(f"table7.glp1.{g}.{n}"), v(f"table7.glp2.{g}.{n}")) for g in ("g1", "g2", "g3") for n in ("cpd",)]
        self.assertTrue(21.9 < min(g12) and max(g12) < 23.5, g12)
        # CPD of mild and LYP steel over HS, same protocol: 34 to 38 and 58 to 64 percent
        for code in ("us", "eu", "cn"):
            mild = pct(v(f"table5.{code}.g2.ylr050.cpd"), v(f"table5.{code}.g3.ylr050.cpd"))
            lyp = pct(v(f"table5.{code}.g1.ylr050.cpd"), v(f"table5.{code}.g3.ylr050.cpd"))
            self.assertTrue(v("sec6.cpd_hs_vs_mild_min_pct") - 0.5 < mild < v("sec6.cpd_hs_vs_mild_max_pct") + 0.5, (code, mild))
            self.assertTrue(v("sec6.cpd_hs_vs_lyp_min_pct") - 0.5 < lyp < v("sec6.cpd_hs_vs_lyp_max_pct") + 0.5, (code, lyp))
        # GLP CPS ranges and the approximate CPD, mu_max values of Sec. 6.3
        self.assertTrue(all(v("sec6.glp2_cps_min_pct") - 0.5 < v(f"table7.glp2.{g}.cps_pct") < v("sec6.glp2_cps_max_pct") + 0.5 for g in ("g1", "g2", "g3")))
        self.assertTrue(all(v("sec6.glp1_cps_min_pct") - 0.5 < v(f"table7.glp1.{g}.cps_pct") < v("sec6.glp1_cps_max_pct") + 0.5 for g in ("g1", "g2", "g3")))
        for g, hs in (("g3", "hs"), ("g2", "mild"), ("g1", "lyp")):
            self.assertAlmostEqual(v(f"table7.glp1.{g}.mu_max"), v(f"sec6.glp1_mu_{hs}"), delta=0.55)
            self.assertAlmostEqual(v(f"table7.glp2.{g}.mu_max"), v(f"sec6.glp2_mu_{hs}"), delta=0.45)
            self.assertAlmostEqual(v(f"table7.glp1.{g}.cpd"), v(f"sec6.glp1_cpd_{hs}"), delta=10.0)
            self.assertAlmostEqual(v(f"table7.glp2.{g}.cpd"), v(f"sec6.glp2_cpd_{hs}"), delta=10.0)

    def test_documented_discrepancies_in_sec_6_conclusions(self):
        def pct(a, b):
            return (a / b - 1.0) * 100.0
        cid = [pct(v(f"table7.glp{k}.{g}.cpd"), v(f"table5.eu.{g}.ylr0{y}.cpd")) for k, y in ((1, "50"), (2, "60")) for g in ("g1", "g2", "g3")]
        self.assertAlmostEqual(max(cid), -0.24, delta=0.01)        # GLP-2 G3: 408 against 409
        self.assertAlmostEqual(min(cid), -4.09, delta=0.02)        # text: 2 to 4 percent smaller
        eh = [pct(v(f"table7.glp{k}.{g}.eh"), v(f"table5.eu.{g}.ylr0{y}.eh")) for k, y in ((1, "50"), (2, "60")) for g in ("g1", "g2", "g3")]
        self.assertAlmostEqual(min(eh), v("discrepancy.glp_vs_eu_eh_text_vs_tables"), delta=0.05)      # 10.0 (GLP-1 G3)
        self.assertAlmostEqual(max(eh), 12.5, delta=0.05)
        self.assertLess(min(eh), v("sec6.glp_vs_eu_eh_min_pct"))
        self.assertEqual(v("discrepancy.cn_ylr060_g1_cps_reaches_jp_minimum"), v("table5.cn.g1.ylr060.cps_pct"))
        self.assertEqual(v("table5.cn.g1.ylr060.cps_pct"), v("cid.jp_min_cps_pct"))

    def test_cid_equivalence_text_against_fig9a(self):
        self.assertAlmostEqual(v("cid.jp_min_cps_pct") / v("cid.jp_min_cps_as_cpd_text"), 0.1859, places=4)          # eps_y 0.186 percent
        self.assertAlmostEqual(v("cid.us_min_cps_as_cps_text_pct") if False else v("cid.us_min_cpd_as_cps_text_pct") / v("cid.aisc341_min_cpd"), 0.186)
        self.assertAlmostEqual(v("cid.jp_min_cps_pct") / v("cid.jp_min_cpd_fig9"), v("cid.us_min_cps_fig9_pct") / v("cid.aisc341_min_cpd"), delta=0.0005)   # Fig. 9a: S11 eps_y 0.1835
        self.assertNotAlmostEqual(v("discrepancy.cid_equivalence_text_vs_fig9a"), v("cid.jp_min_cpd_fig9"))


class GlpTieAndAisc(unittest.TestCase):
    def test_table6_rows_as_printed_and_total_cycles(self):
        glp1 = [(v(f"table6.glp1.step{i}.cycles"), v(f"table6.glp1.step{i}.eps_pct") if i > 1 else None) for i in range(1, 7)]
        glp2 = [(v(f"table6.glp2.step{i}.cycles"), v(f"table6.glp2.step{i}.eps_pct") if i > 1 else None) for i in range(1, 7)]
        self.assertEqual(glp1, [(3, None), (3, 1.0), (2, 1.8), (2, 2.4), (2, 3.0), (2, 4.0)])
        self.assertEqual(glp2, [(3, None), (3, 0.8), (2, 1.5), (2, 2.0), (2, 2.5), (2, 3.3)])
        self.assertEqual(sum(c for c, _ in glp1), v("table6.glp1.total_cycles"))
        self.assertEqual(sum(c for c, _ in glp2), v("table6.glp2.total_cycles"))
        self.assertEqual(v("derived.glp_total_cycles"), 14.0)
        self.assertAlmostEqual(v("derived.glp_elastic_cycle_fraction"), 3.0 / 14.0)

    def test_amplitude_growth_rule_reproduces_table6_to_one_decimal(self):
        for key, amax in (("glp1", 4.0), ("glp2", 3.3)):
            rule = B.aguaguina2019_glp_amplitudes_pct(amax)
            for i, a in enumerate(rule, 2):
                self.assertAlmostEqual(a, v(f"table6.{key}.step{i}.eps_pct"), delta=0.0501, msg=(key, i))
            self.assertEqual(rule[-1], amax)
        self.assertEqual((v("table6.glp1.amax_pct"), v("table6.glp2.amax_pct")), (4.0, 3.3))
        self.assertEqual(v("table6.glp1.amax_pct"), v("table4.us.ylr050.step5.eps_pct"))     # a_max is the US peak strain at the same YLR
        self.assertEqual(v("table6.glp2.amax_pct"), v("table4.us.ylr060.step5.eps_pct"))
        self.assertEqual((v("table6.glp1.ylr"), v("table6.glp2.ylr")), (0.5, 0.6))

    def test_protocol_table_is_unchanged_by_the_register_tie(self):
        # literals as they were hard-coded before the tie (L055 Tables 3-4 and L054 Table 6)
        self.assertEqual(B._PROTOCOLS[("GLP-1", 0.50)], [(3, "y"), (3, 1.0), (2, 1.8), (2, 2.4), (2, 3.0), (2, 4.0)])
        self.assertEqual(B._PROTOCOLS[("GLP-2", 0.60)], [(3, "y"), (3, 0.8), (2, 1.5), (2, 2.0), (2, 2.5), (2, 3.3)])
        self.assertTrue(all(isinstance(n, int) for rows in B._PROTOCOLS.values() for n, _ in rows))

    def test_all_five_code_histories_equal_the_l054_table4_keys(self):
        for (code, y), rows in B._PROTOCOLS.items():
            if code not in ("US", "EU", "CN"):
                continue
            ys = "050" if y == 0.5 else "060"
            for i, (n, a) in enumerate(rows, 1):
                self.assertEqual(n, v(f"table4.{code.lower()}.ylr{ys}.step{i}.cycles"))
                if a == "y":
                    self.assertIn(P + f"table4.{code.lower()}.ylr{ys}.step{i}.is_first_yield", vsv.keys(P))
                else:
                    self.assertEqual(a, v(f"table4.{code.lower()}.ylr{ys}.step{i}.eps_pct"))
        self.assertEqual(B._PROTOCOLS[("JP", None)][1:], [(int(v(f"table2.jp.step{i}.cycles")), v(f"table2.jp.step{i}.eps_pct")) for i in range(2, 6)])
        for i, (n, a) in enumerate(B._PROTOCOLS[("CA", None)], 1):
            self.assertEqual((n, a[1]), (v(f"table3.ca.west_intra.step{i}.cycles"), v(f"table3.ca.west_intra.step{i}.dby_factor")))

    def test_glp_turning_points_have_the_same_values_as_before(self):
        out = D.brb_glp_turning_points("GLP-1", yield_strain=0.002, yielding_length_m=1.0)
        self.assertEqual((out["reference_ylr"], out["cycles"]), (0.5, 14))
        pts = out["turning_points_m"]
        self.assertEqual(pts[:10], [0.0, 0.002, -0.002, 0.0, 0.002, -0.002, 0.0, 0.002, -0.002, 0.0])
        self.assertEqual(max(pts), 0.04)
        self.assertEqual(len(pts), 1 + 3 * 14)
        out2 = D.brb_glp_turning_points("GLP-2", yield_strain=0.0015, yielding_length_m=2.0)
        self.assertEqual((out2["reference_ylr"], out2["cycles"]), (0.6, 14))
        self.assertAlmostEqual(max(out2["turning_points_m"]), 0.033 * 2.0)
        amps = sorted({round(abs(p), 9) for p in out2["turning_points_m"] if p})
        self.assertEqual(amps, sorted(round(x * 2.0, 9) for x in (0.0015, 0.008, 0.015, 0.02, 0.025, 0.033)))
        with self.assertRaises(ValueError):
            D.brb_glp_turning_points("US", yield_strain=0.002, yielding_length_m=1.0)

    def test_aisc_protocol_as_reported_by_hand(self):
        # Dbd = 3 Dby: mu = 1, 1.5, 3, 4.5, 6 with two cycles each -> CPD = 2 x (0 + 2 + 8 + 14 + 20) = 88; 1.5 Dbd = 4.5 Dby adds 4 x 3.5 = 14 per cycle -> 112 / 14 = 8 cycles
        out = D._brb_lit.aisc341_16_brb_protocol_as_reported(3.0)
        self.assertEqual(out["cycles"], [(2, 1.0), (2, 1.5), (2, 3.0), (2, 4.5), (2, 6.0), (8, 4.5)])
        self.assertEqual((out["standard_cpd"], out["additional_cycles"], out["total_cycles"], out["total_cpd"]), (88.0, 8, 18, 200.0))
        # Dbd = 10 Dby: standard part 2 x (0 + 16 + 36 + 56 + 76) = 368 already above 200
        big = B.aisc341_16_brb_protocol_as_reported(10.0)
        self.assertEqual((big["standard_cpd"], big["additional_cycles"], big["total_cycles"]), (368.0, 0, 10))
        self.assertIn("NOT PROJECT QUALIFICATION", big["status"])
        # the 10-cycle minimum is the 5 steps of 2 cycles; extra cycles only add
        self.assertGreaterEqual(out["total_cycles"], v("table1.us.total_cycles"))
        # Dbd = 1.5 Dby: step 6 at 1.5 Dbd = 2.25 Dby adds 5 per cycle; standard 2 x (0 + 0 + 0.. ) check by the function itself against the formula
        small = B.aisc341_16_brb_protocol_as_reported(1.5)
        expect_std = sum(n * 4.0 * max(mu - 1.0, 0.0) for n, mu in small["cycles"][:5])
        self.assertAlmostEqual(small["standard_cpd"], expect_std)
        self.assertGreaterEqual(small["total_cpd"], 200.0)
        self.assertLess(small["total_cpd"] - 200.0, 4.0 * (2.25 - 1.0))   # overshoot smaller than one extra cycle
        with self.assertRaises(ValueError):
            B.aisc341_16_brb_protocol_as_reported(0.5)           # 1.5 Dbd below Dby: the target cannot be reached


class CodeProvisionsAsPrinted(unittest.TestCase):
    def test_chinese_dbj_levels_are_fractions_of_the_design_deformation(self):
        # Dbd = l/100 at drift 1/50: l/300, l/200, l/150, l/80 are 1/3, 1/2, 2/3 and 1.25 of Dbd (drift 1/150, 1/100, 1/75, 1/40)
        d = [v(f"cn.dbj.level_denominator_{i}") for i in range(1, 6)]
        self.assertEqual(d, [300.0, 200.0, 150.0, 100.0, 80.0])
        self.assertAlmostEqual(d[3] / d[0], 1.0 / 3.0)
        self.assertAlmostEqual(d[3] / d[1], 0.5)
        self.assertAlmostEqual(d[3] / d[2], 2.0 / 3.0)
        self.assertAlmostEqual(d[3] / d[4], 1.25)
        self.assertEqual(v("drift.cn_major_eq_limit"), 1.0 / 50.0)

    def test_ylr_ranges_nest(self):
        self.assertLessEqual(v("ylr.fullscale_min"), v("ylr.typical_min"))
        self.assertEqual((v("ylr.majority_min"), v("ylr.majority_max")), (v("ylr.analysis_low"), v("ylr.analysis_high")))
        self.assertEqual((v("ylr.fullscale_min"), v("ylr.fullscale_max")), (vsv.value("aguaguina2020.ylr.table1_min"), vsv.value("aguaguina2020.ylr.table1_max")))
        self.assertEqual((v("ylr.typical_min"), v("ylr.typical_max")), (vsv.value("aguaguina2020.ylr.typical_min"), vsv.value("aguaguina2020.ylr.typical_max")))

    def test_average_of_total_cycles_is_the_printed_18_and_reference_15(self):
        tot = [v("table4.us.ylr050.total_cycles"), v("table4.eu.ylr050.total_cycles"), v("table4.cn.ylr050.total_cycles"), v("table4.jp.total_cycles"), v("table4.ca.total_cycles")]
        self.assertAlmostEqual(st.mean(tot), 17.6)
        self.assertEqual(round(st.mean(tot)), v("sec5.average_total_cycles_text"))
        self.assertEqual(v("sec5.reference_total_cycles"), 15.0)

    def test_building_model_defaults_are_untouched(self):
        # reference only: no module of the building model reads the aguaguina2019 keys except the BRB literature tie and the GLP turning-point function
        import re
        pat = re.compile(r"aguaguina2019\.")
        readers = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "components").rglob("*.py") if pat.search(p.read_text(encoding="utf-8", errors="ignore"))
                         and p.name != "verified_source_values.py")
        self.assertEqual(readers, ["components/sections/brb_literature.py", "components/sections/devices.py"])


if __name__ == "__main__":
    unittest.main()
