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
        b = P.guerrero2025_brb_steel02()["brb"]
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
        self.assertEqual(V.value("lin2023_friction.connector_K"), 194000)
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
        self.assertEqual(V.get("ozkaya2026.device.C_si").unit, "kN/(m/s)^a")
        self.assertAlmostEqual(V.damping_coefficient(V.value("ozkaya2026.device.C_si"),
                               "kN/(m/s)^a", "kN/(mm/s)^a", V.value("ozkaya2026.device.alpha")),
                               2639 / 1000**0.4)
        with self.assertRaises(ValueError):
            P.ozkaya2026_reference_comparison("M6")

    def test_batch2_wall_reference(self):
        # L015 mode frequencies, L016 LFSAFE parameters, L072 reported specimen data.
        r = P.rezapour2026_frequency_comparison("ASW")
        self.assertAlmostEqual(r["micro_hz"]["f1"], 5.12)
        self.assertAlmostEqual(r["macro_hz"]["f1"], 4.95)
        self.assertAlmostEqual(r["relative_difference"]["f1"], (4.95 - 5.12) / 5.12)
        self.assertEqual(V.get("tura2026.interlock.mu").source, "L016")
        self.assertEqual(V.value("niroomandi2016.steel.eps_su_assumed"), 0.06)
        self.assertEqual(V.value("niroomandi2016.WD2D.fc"), 32.1)
        with self.assertRaises(ValueError):
            P.rezapour2026_frequency_comparison("project")


if __name__ == "__main__":
    unittest.main()
