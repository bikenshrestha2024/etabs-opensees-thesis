"""Cao 2024 BRB relations and Aguaguina 2020 protocol/data against numbers the papers print. [REF docs/source/components/sections/brb_literature.py.md]"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from components.sections import brb_literature as B  # noqa: E402
from components.sections import verified_source_values as V  # noqa: E402


class Cao2024(unittest.TestCase):
    def test_design_values_are_consistent(self):
        # Eq. 4 in N for mm2 and MPa; the area implied by the printed Fy is about 600 mm2 (the core width is not printed in the text)
        Ay = V.value("cao2024.design.Fy") * 1000.0 / V.value("cao2024.steel.fy")
        self.assertAlmostEqual(Ay, 600.0, delta=3.0)
        self.assertAlmostEqual(B.cao2024_yield_force(Ay, V.value("cao2024.steel.fy")) / 1000.0, V.value("cao2024.design.Fy"), places=9)
        self.assertAlmostEqual(B.cao2024_yield_displacement(V.value("cao2024.design.Fy"), V.value("cao2024.design.K", "kN/mm")),
                               V.value("cao2024.design.dy", "mm"), delta=0.01)   # kN / (kN/mm) = mm

    def test_measured_yield_displacements(self):
        for s, tol in (("BRB0", 0.01), ("BRB30", 0.05)):   # BRB30: 146/60.06 = 2.43 against the printed 2.39
            d = B.cao2024_yield_displacement(V.value(f"cao2024.{s}.Fy"), V.value(f"cao2024.{s}.K", "kN/mm"))
            self.assertAlmostEqual(d, V.value(f"cao2024.{s}.dy", "mm"), delta=tol)

    def test_eccentric_against_concentric(self):
        k0, k30 = V.value("cao2024.BRB0.K", "kN/mm"), V.value("cao2024.BRB30.K", "kN/mm")
        self.assertAlmostEqual(k30 / k0 - 1, -0.1938, places=3)
        # Table 3 prints -13.8 percent for CPD, which is BRB0 relative to BRB30 (371/326 - 1); BRB30 relative to BRB0 is -12.1 percent
        self.assertAlmostEqual(V.value("cao2024.BRB0.CPD") / V.value("cao2024.BRB30.CPD") - 1, 0.138, places=3)
        self.assertAlmostEqual(V.value("cao2024.energy.BRB30") / V.value("cao2024.energy.BRB0") - 1, -0.0297, places=3)
        self.assertGreater(V.value("cao2024.BRB0.CPD"), V.value("cao2024.CPD_min_code"))

    def test_series_stiffness_and_area(self):
        self.assertAlmostEqual(B.cao2024_initial_stiffness(10.0, 10.0, 10.0), 10.0 / 5.0)
        self.assertAlmostEqual(B.cao2024_transition_area(600.0, 600.0), 600.0)
        At = B.cao2024_transition_area(2000.0, 600.0)
        self.assertTrue(600.0 < At < 2000.0)
        self.assertAlmostEqual(B.cao2024_segment_stiffness(205000, 600, 1300) , 205000 * 600 / 1300)

    def test_cpd_equation(self):
        self.assertAlmostEqual(B.cao2024_cpd([(5.0, -5.0)], 1.0), 16.0)    # 2 (5 + 5) - 4
        self.assertAlmostEqual(B.cao2024_cpd([(1.0, -1.0)], 1.0), 0.0)
        self.assertAlmostEqual(B.cao2024_equivalent_damping(2 * math.pi, 1.0), 1.0)

    def test_restrainer_buckling_load(self):
        self.assertAlmostEqual(B.cao2024_restrainer_buckling_load(205000, 1.0, 1.0), math.pi ** 2 * 205000)
        with self.assertRaises(ValueError):
            B.cao2024_initial_stiffness(0.0, 1.0, 1.0)


class Aguaguina2020(unittest.TestCase):
    # Table 5 (printed): specimen -> {protocol: (mu_max, CPD)}; YLR 0.50 where applicable
    T5 = {"1D": {"US": (29.9, 566), "EU": (15.0, 742), "CN": (17.9, 604), "JP": (22.4, 535), "CA": (5.5, 130)},
          "99e3": {"US": (19.1, 350), "EU": (9.6, 446), "CN": (11.5, 364), "JP": (14.3, 325), "CA": (5.5, 130)},
          "TJI-2": {"US": (36.4, 697), "EU": (18.2, 922), "CN": (21.9, 749), "JP": (27.3, 662), "CA": (5.5, 130)}}

    def test_protocol_cpd_and_mu_match_table5(self):
        for spec, rows in self.T5.items():
            ey = B.aguaguina2020_specimen(spec)["eps_y_percent"]
            for proto, (mu, cpd) in rows.items():
                p = B.aguaguina2020_protocol(proto, None if proto in ("JP", "CA") else 0.5, ey)
                self.assertAlmostEqual(max(m for _, m in p), mu, delta=0.02 * mu, msg=f"{spec} {proto} mu")
                self.assertAlmostEqual(B.aguaguina2020_cpd(p), cpd, delta=max(0.015 * cpd, 1.0), msg=f"{spec} {proto} CPD")

    def test_cycle_counts_total(self):
        totals = {("US", .5): 10, ("EU", .5): 20, ("CN", .5): 18, ("JP", None): 15, ("CA", None): 25, ("GLP-1", .5): 14, ("GLP-2", .6): 14}
        for (n, y), t in totals.items():
            self.assertEqual(sum(c for c, _ in B.aguaguina2020_protocol(n, y, 0.14)), t, n)

    def test_table2(self):
        self.assertEqual(len(B.AGUAGUINA2020_TABLE2), 35)
        for n, fy, ey, A, L, P, D in B.AGUAGUINA2020_TABLE2:
            self.assertAlmostEqual(fy * A, P, delta=0.01 * P, msg=n)
            self.assertAlmostEqual(ey / 100 * L, D, delta=0.015 * D, msg=n)
        self.assertEqual(B.aguaguina2020_specimen("1D")["Fysc_MPa"], 268.0)
        with self.assertRaises(ValueError):
            B.aguaguina2020_protocol("XX", 0.5, 0.1)

    def test_ylr_range(self):
        self.assertEqual((V.value("aguaguina2020.ylr.typical_min"), V.value("aguaguina2020.ylr.typical_max")), (0.5, 0.7))


class PeerReport(unittest.TestCase):
    def test_fsam_examples_and_limits(self):
        for ex in ("example_column", "example_RW_A15_P10_S78", "example_wall_frame"):
            nu, ad = V.value(f"peer2015_12.fsam.{ex}.nu"), V.value(f"peer2015_12.fsam.{ex}.alfadow")
            self.assertTrue(0 < nu < V.value("peer2015_12.fsam.nu_range_max"))
            self.assertTrue(0 < ad < V.value("peer2015_12.fsam.alfadow_range_max"))
        self.assertEqual(V.value("peer2015_12.fsam.example_RW_A15_P10_S78.nu"), 0.8)   # PEER 2015/12 against 1.0 in L094 (DIFFERS_DOCUMENTED)


if __name__ == "__main__":
    unittest.main()


class Integration(unittest.TestCase):
    def test_devices_use_register_values(self):
        from components.sections import devices as D
        self.assertAlmostEqual(D.brb_cpd_from_cycle_peaks([(5.0, -5.0)], 1.0), 16.0)
        st = D.brb_cpd_threshold_status(371.0)
        self.assertTrue(st["meets_published_threshold"])
        self.assertIn("NOT PROJECT QUALIFICATION", st["status"])
        self.assertFalse(D.brb_cpd_threshold_status(150.0)["meets_published_threshold"])
        self.assertTrue(D.brb_ylr_in_published_range(0.55))
        self.assertFalse(D.brb_ylr_in_published_range(0.30))

    def test_glp_points_come_from_table4(self):
        from components.sections import devices as D
        pts = D.brb_glp_turning_points("GLP-1", yield_strain=0.002, yielding_length_m=1.0)["turning_points_m"]
        self.assertEqual(max(pts), 0.040)
        self.assertEqual(len(pts), 1 + 3 * 14)

    def test_fsam_range_notes(self):
        from components.sections.definitions import fsam_parameter_range_notes as N
        self.assertEqual(N(0.8, 0.01), [])
        self.assertEqual(N(1.0, 0.01), [])
        self.assertEqual(len(N(1.6, 0.01)), 1)
        self.assertEqual(len(N(0.8, 0.06)), 1)


class DataIntegration(unittest.TestCase):
    def test_all_350_results_reproduced_by_protocol_functions(self):
        from components.sections.aguaguina2020_results import RESULTS
        self.assertEqual((len(RESULTS), sum(len(v) for v in RESULTS.values())), (35, 350))
        for name, _fy, ey, *_ in B.AGUAGUINA2020_TABLE2:
            for (proto, ylr), (mu, cpd, cps, eh) in RESULTS[name].items():
                p = B.aguaguina2020_protocol(proto, ylr, ey)
                self.assertAlmostEqual(max(m for _, m in p), mu, delta=0.025 * mu, msg=f"{name} {proto} {ylr}")
                self.assertAlmostEqual(B.aguaguina2020_cpd(p), cpd, delta=max(0.02 * cpd, 2.0), msg=f"{name} {proto} {ylr}")

    def test_result_lookup(self):
        r = B.aguaguina2020_result("1D", "GLP-1", 0.5)
        self.assertEqual((r["mu_max"], r["CPD"]), (29.9, 716.0))
        self.assertEqual(B.aguaguina2020_result("TJI-2", "US", 0.6)["CPD"], 569.0)
        with self.assertRaises(KeyError):
            B.aguaguina2020_result("1D", "US")

    def test_kolozvari2018_specimens_and_wall_profile(self):
        from components.sections.definitions import WALL_REFERENCE_PROFILE as W
        g = W["specimen_geometry_in"]
        for ours, key in ((g["thickness"], "t"), (g["length"], "L"), (g["height"], "H")):
            self.assertAlmostEqual(ours * 25.4, V.value(f"kolozvari2018.RW_A15_P10_S78.{key}", "mm"), delta=0.01 * ours * 25.4)
        self.assertAlmostEqual(W["concrete_unconfined"]["fc_ksi"] * V.KSI_TO_MPA, V.value("kolozvari2018.RW_A15_P10_S78.fc"), delta=0.05)
        st = W["steel"]
        self.assertEqual((st["R0"], st["a1"], st["a2"]), (V.value("peer2015_12.steel02.R0"), V.value("peer2015_12.steel02.a1"), V.value("peer2015_12.steel02.a2_elmorsi")))
        self.assertEqual((W["fsam"]["nu"], W["fsam"]["alfadow"]), (V.value("peer2015_12.fsam.example_RW_A15_P10_S78.nu"), V.value("peer2015_12.fsam.example_RW_A15_P10_S78.alfadow")))

    def test_specimen_axial_ratios(self):
        for k, A in (("RW2", 1219 * 102), ("RW_A20_P10_S63", 1219 * 152), ("RW_A15_P10_S78", 1219 * 152), ("col2", 457 * 457)):
            n = V.value(f"kolozvari2018.{k}.N") * 1000 / (A * V.value(f"kolozvari2018.{k}.fc"))
            self.assertAlmostEqual(n, V.value(f"kolozvari2018.{k}.axial_ratio"), delta=0.002, msg=k)
        # column 1: circular D = 635 mm gives 0.0725 against the printed 0.070 (3.5 percent); recorded, not corrected
        import math
        n1 = V.value("kolozvari2018.col1.N") * 1000 / (math.pi / 4 * 635.0 ** 2 * V.value("kolozvari2018.col1.fc"))
        self.assertAlmostEqual(n1, 0.0725, places=3)
