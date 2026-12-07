"""Literature parameter sets read the register and are internally consistent with their papers' printed relations. [REF L013 L012 L010 L056 L001 L058]"""
import unittest

from components.sections import literature_parameter_sets as P
from components.sections import verified_source_values as V


class ParameterSets(unittest.TestCase):
    def test_family_matches_register(self):
        f = P.family("lin2018.example")
        self.assertEqual(f["h"], V.value("lin2018.example.h"))
        with self.assertRaises(KeyError):
            P.family("no_such_family")

    def test_every_register_family_is_reachable(self):
        fams = sorted({k.split(".")[0] for k in V.keys()})
        self.assertGreaterEqual(len(fams), 25)
        n = 0
        for f in fams:
            d = P.family(f)
            self.assertTrue(d, f)
            n += len(d)
        self.assertEqual(n, len(V.keys()))

    def test_cao_design_and_specimens(self):
        c = P.cao2024_brb_calibration()
        self.assertAlmostEqual(c["design"]["Fy"] / c["design"]["dy"], c["design"]["K"], delta=0.01 * c["design"]["K"])
        for n in ("BRB0", "BRB30"):
            s = c[n]
            self.assertAlmostEqual(s["Fy"] / s["dy"], s["K"], delta=0.02 * s["K"], msg=n)
        self.assertAlmostEqual(c["steel"]["E"], 205000.0)
        self.assertAlmostEqual(c["abaqus"]["sigma0"], 231.6)

    def test_guerrero_steel02_opt_in_set(self):
        g = P.guerrero2025_brb_steel02()["steel02"]
        self.assertEqual((g["Fy"], g["E0"], g["R0"]), (300.0, 200000.0, 25.0))
        self.assertAlmostEqual(g["a2"], 1.0)
        card = P.guerrero2025_brb_steel02()
        self.assertTrue(card["reference_only"])
        for stories, area in (("stories_1_5", 0.00886), ("stories_6_10", 0.00709), ("stories_11_15", 0.00443)):
            self.assertAlmostEqual(card["numerical_brb_area_m2"][stories], area)
        b = card["brb"]
        self.assertAlmostEqual(b["K_theory"] * b["uy"], 200.0, delta=2.0)  # Py = K uy, printed 200 kN

    def test_korkmaz_catalog(self):
        k = P.korkmaz2026_fvd_catalog()
        self.assertEqual(sorted(k["sizes"]), ["F100", "F250", "F500", "F750"])
        self.assertEqual([k["sizes"][n]["rated_force"] for n in sorted(k["sizes"])], [100.0, 250.0, 500.0, 750.0])
        self.assertLess(k["alpha_nonlinear"], k["alpha_linear"])
        self.assertAlmostEqual(k["sdr_economic"]["max"], k["sdr_limited_damage"]["min"])

    def test_lin_example_reproduces_table4(self):
        from components.sections import damped_outrigger_analysis as A
        e = P.lin2018_example()["inputs"]
        from components.sections import damped_outrigger_literature as L
        kgv = L.lin2018_kg(0.7, e["kt"], e["kc"], e["kd"], e["lt"])
        r = A.lin2018_um_modes(e["EI"], e["h"], e["mass_per_height"], 0.7, kgv, 4)
        t4 = P.lin2018_example()["table4_UM_periods"]
        for md, key in zip(r["modes"], ("T1", "T2", "T3", "T4")):
            self.assertAlmostEqual(md["T"], t4[key], delta=0.02 * t4[key], msg=key)

    def test_attard_peak_strain(self):
        # L070 Table 3, mix eH: 60 MPa, 45100 MPa, measured 0.0021.
        self.assertAlmostEqual(P.attard1996_peak_compressive_strain(60, 45100, "crushed"),
                               0.0021, delta=0.0001)
        self.assertAlmostEqual(P.attard1996_peak_compressive_strain(30, 30000, "gravel"),
                               0.0016151448841777646, delta=1e-12)
        for fc, ec, aggregate in [(19, 30000, "crushed"), (131, 30000, "crushed"),
                                  (30, 0, "crushed"), (float("nan"), 30000, "crushed"),
                                  (30, float("inf"), "gravel"), (30, 30000, "unknown")]:
            with self.subTest(fc=fc, ec=ec, aggregate=aggregate):
                with self.assertRaises(ValueError):
                    P.attard1996_peak_compressive_strain(fc, ec, aggregate)

    def test_smith_and_saxena_sets(self):
        self.assertAlmostEqual(P.smith2007_example()["alpha_min"], 0.4)
        s = P.saxena2022_device_parameters()
        self.assertLess(s["pfd.slip_load_best"], s["pfd.slip_load_alt"])


    def test_batch2_friction_reference(self):
        # L025: two friction surfaces, normal force in kN, not FVD calibration.
        for normal, slip in ((5, 4.9), (10, 9.8), (20, 19.6), (0, 0)):
            self.assertAlmostEqual(P.lin2023_friction_yield_force(normal), slip)
        self.assertEqual(V.value("lin2023.model.OP_stiffness"), 194000)
        for bad in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                P.lin2023_friction_yield_force(bad)

    def test_batch2_fvd_reference(self):
        # L011: same paper's absolute response, not adopted thesis model inputs.
        r = P.ozkaya2026_reference_comparison("ESS7")
        self.assertEqual(r["count"], 663)
        self.assertAlmostEqual(r["roof_disp"], 0.221)
        self.assertAlmostEqual(r["drift"], 0.004)
        self.assertAlmostEqual(r["reduction"]["base_shear"], (280338 - 141687) / 280338)
        self.assertEqual(V.get("ozkaya2026.fvd.C_printed_kN_per_mps_alpha").unit, "kN/(m/s)^a")
        self.assertAlmostEqual(V.damping_coefficient(V.value("ozkaya2026.fvd.C_printed_kN_per_mps_alpha"),
                               "kN/(m/s)^a", "kN/(mm/s)^a", V.value("ozkaya2026.fvd.alpha")),
                               2639 / 1000**0.4)
        with self.assertRaises(ValueError):
            P.ozkaya2026_reference_comparison("M6")

    def test_batch2_wall_reference(self):
        # L015 mode frequencies, L016 LFSAFE parameters, L072 reported specimen data.
        r = P.rezapour2026_frequency_comparison("ASW")
        self.assertAlmostEqual(r["micro_hz"]["f1"], 5.12)
        self.assertAlmostEqual(r["macro_hz"]["f1"], 4.95)
        self.assertAlmostEqual(r["relative_difference"]["f1"], (4.95 - 5.12) / 5.12)
        self.assertEqual(V.get("tura2025ii.fsam.interlock_friction").source, "L016")
        self.assertEqual(V.value("niroomandi2016.eps_su_uls"), 0.06)
        self.assertEqual(V.value("niroomandi2016.table2.WD2D.fc"), 32.1)
        with self.assertRaises(ValueError):
            P.rezapour2026_frequency_comparison("project")

    def test_zhou2013_reference_comparison(self):
        # L024 Tables 7-8: printed magnitudes retained; compute independent sign.
        for case, expected in (("p035", 0.0060), ("p100", 0.1444),
                               ("p220", 0.2788), ("p400", 0.3853)):
            d = P.zhou2013_reference_comparison(case)
            self.assertAlmostEqual(d["base_shear_reduction"], expected, delta=0.0001)
            self.assertAlmostEqual(d["reported_effect"], expected)
        self.assertIsNone(P.zhou2013_reference_comparison("p035")["extra_damping"])
        self.assertIsNone(P.zhou2013_reference_comparison("p100")["extra_damping"])
        self.assertAlmostEqual(P.zhou2013_reference_comparison("p220")["extra_damping"], 0.0262)
        self.assertAlmostEqual(P.zhou2013_reference_comparison("p400")["extra_damping"], 0.0369)
        self.assertAlmostEqual(P.zhou2013_reference_comparison("p400")["base_with"], 22.0278)
        with self.assertRaises(ValueError):
            P.zhou2013_reference_comparison("M6")

    def test_zhou2013_units_and_periods(self):
        # L024 Sec. 2.1 and Table 1; SI velocity basis retained.
        self.assertEqual(V.get("zhou2013.damper.C_printed_N_per_mps_alpha").printed_value, 10000)
        self.assertEqual(V.get("zhou2013.damper.C_printed_N_per_mps_alpha").printed_unit, "N/(m/s)^a")
        self.assertEqual(V.value("zhou2013.damper.C_printed_N_per_mps_alpha"), 10)
        self.assertEqual(V.value("zhou2013.damper.alpha"), 0.2)
        self.assertEqual(P.zhou2013_reference_periods()["mode1"], {"without": 0.485, "with": 0.667})
        self.assertAlmostEqual(V.damping_coefficient(10, "kN/(m/s)^a",
                               "kN/(mm/s)^a", 0.2), 10 / 1000**0.2)

    def test_batch4_confinement_references(self):
        # [REF L062 L063 L064] Compare printed model inputs and independently derived targets.
        self.assertEqual(V.value("heo2008.model.core_fibre_size", "mm"), 10)
        self.assertEqual({f"case{i + 1}": V.value(f"pham2026.model.n_{i}") for i in range(4)}, {"case1": 0, "case2": .1, "case3": .4, "case4": .7})
        for frame, target in ((1, .448), (2, .784)):
            for variant in range(1, 5):
                d = P.bilgin2024_confinement_case(frame, variant)
                self.assertAlmostEqual(d["target_displacement"], target)
                self.assertAlmostEqual(d["derived_target_displacement"], target)
                self.assertFalse(d["project_transfer_approved"])
        self.assertEqual(P.bilgin2024_confinement_case(1, 4)["stirrup_spacing"], .1)
        self.assertEqual(P.bilgin2024_confinement_case(2, 4)["fc"], 10)
        with self.assertRaises(ValueError):
            P.bilgin2024_confinement_case(3, 1)

    def test_batch4_rebar_reference_screen(self):
        # [REF L077] At fy=550 MPa, Fe500D minimum fu is max(565,605).
        d = P.is1786_reference_coupon_screen("Fe500D", 550, 600, .16)
        self.assertAlmostEqual(d["required_fu_mpa"], 605)
        self.assertFalse(d["three_checks_pass"])
        self.assertTrue(P.is1786_reference_coupon_screen("Fe500", 500, 545, .12)["three_checks_pass"])
        self.assertFalse(P.is1786_reference_coupon_screen("Fe500D", 500, 565, .12)["three_checks_pass"])
        self.assertFalse(P.is1786_reference_coupon_screen("Fe500D", 500, 565, .16)["project_transfer_approved"])
        with self.assertRaises(ValueError):
            P.is1786_reference_coupon_screen("Fe500", 500, 545, 12)

    def test_batch4_wall_detailing_screen(self):
        # [REF L104] Strict compression thresholds; two-curtain thickness inclusive.
        for stress, high, low in ((4.49, False, True), (4.5, False, False),
                                  (6.0, False, False), (6.01, True, False)):
            d = P.is13920_2016_wall_stress_screen(30, stress, .2, 0)
            self.assertEqual(d["edge_trigger_exceeded"], high)
            self.assertEqual(d["below_discontinuation_threshold"], low)
            self.assertTrue(d["two_curtain_trigger"])
            self.assertFalse(d["project_transfer_approved"])
        self.assertFalse(P.is13920_2016_wall_stress_screen(25, 0, .199, 1.25)["two_curtain_trigger"])
        self.assertTrue(P.is13920_2016_wall_stress_screen(25, 0, .199, 1.26)["two_curtain_trigger"])
        with self.assertRaises(ValueError):
            P.is13920_2016_wall_stress_screen(30, float("nan"), .2, 0)

    def test_is13920_amended_seismic_steel_reference(self):
        # [REF L104 Amendment No. 2, Cl. 5.3.1] Original PDF p. 31.
        for fu in (575.0, 625.0):
            result = P.is13920_2016_seismic_steel_screen(500, 500, fu, .145)
            self.assertTrue(result["selected_checks_pass"])
            self.assertFalse(result["project_transfer_approved"])
            self.assertEqual(result["is1786_conformity"], "NOT_ASSESSED")
        for inputs in ((500, 500, 574.99, .145), (500, 500, 625.01, .145),
                       (500, 500, 600, .1449), (600, 600, 720, .16),
                       (550, 500, 600, .16)):
            self.assertFalse(P.is13920_2016_seismic_steel_screen(*inputs)["selected_checks_pass"])
        self.assertTrue(P.is13920_2016_seismic_steel_screen(415, 420, 504, .16)["selected_checks_pass"])
        self.assertTrue(P.is13920_2016_seismic_steel_screen(550, 550, 660, .16)["selected_checks_pass"])
        self.assertEqual(V.get("is13920_2016.amd2.cl5_3_1.elong_min").source, "L078")  # merge 2026-12-06: L104 duplicate reconciled onto L078
        self.assertEqual(V.get("is13920_2016.amd2.cl5_3_1.grade_500").source, "L078")
        for invalid in ((500, 0, 600, .16), (500, 500, float("nan"), .16),
                        (500, 500, 600, 16)):
            with self.assertRaises(ValueError):
                P.is13920_2016_seismic_steel_screen(*invalid)


if __name__ == "__main__":
    unittest.main()
