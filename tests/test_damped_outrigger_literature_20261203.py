"""Seven read papers: printed numbers, limiting cases and source resolution. [REF docs/source/components/sections/damped_outrigger_literature.py.md]"""
import csv
import math
import runpy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import damped_outrigger_literature as d  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class DampedOutriggerLiteratureTests(unittest.TestCase):
    def test_comparison_launcher_keeps_registered_studies_as_reference_evidence(self):
        launcher = runpy.run_path(str(ROOT / "33_COMPARE_OUTRIGGERS.py"))
        context = launcher["literature_context"]()
        self.assertEqual(context["status"], "REFERENCE_ONLY_NOT_PROJECT_ACCEPTANCE")
        self.assertFalse(context["project_transfer_approved"])
        ozkaya, zhou, rezapour = context["studies"]
        self.assertEqual(ozkaya["device"]["C_si"], vsv.value("ozkaya2026.fvd.C_printed_kN_per_mps_alpha"))
        self.assertEqual(zhou["device"]["C"], vsv.value("zhou2013.damper.C_printed_N_per_mps_alpha"))
        self.assertEqual(rezapour["source"], "L015")
        self.assertEqual(len(rezapour["cases"]), 2)

    def test_sources_resolve_and_blocks_present(self):
        ids = {r["ID"] for r in csv.DictReader(open(ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv", encoding="utf-8"))}
        for pre, src in (("chen2010", "L033"), ("smith2007", "L001"), ("malik2023", "L017"), ("lin2018", "L056"),
                         ("saxena2022", "L058"), ("korkmaz2026", "L010"), ("guerrero2025", "L012")):
            ks = vsv.keys(pre)
            self.assertTrue(ks, pre)
            for k in ks:
                self.assertEqual(vsv.get(k).source, src, k)
                self.assertIn(src, ids)

    def test_linear_limits(self):
        self.assertAlmostEqual(d.malik2023_beta_alpha(1.0), 1.0, places=12)
        self.assertAlmostEqual(d.korkmaz2026_lambda(1.0), math.pi, places=12)
        self.assertAlmostEqual(d.malik2023_energy_equivalent_C(5.0, 1.0, 3.0, 0.1), 5.0, places=12)
        self.assertAlmostEqual(d.korkmaz2026_fvd_force(10.0, 1.0, -2.0), -20.0)
        self.assertAlmostEqual(d.korkmaz2026_fvd_force(369.0, 0.3, 1.0), 369.0)

    def test_energy_equivalence_per_cycle(self):
        # linear damper: E = pi C w u^2; nonlinear: E = lambda C_a (w u)^(a) u ... equal when C_a is Eq. 5a
        C1, a, w, u = 800.0, 0.4, 2.0, 0.05
        Ca = d.malik2023_energy_equivalent_C(C1, a, w, u)
        e_lin = math.pi * C1 * w * u * u
        e_non = d.korkmaz2026_lambda(a) * Ca * (w * u) ** a * u
        self.assertAlmostEqual(e_lin / e_non, 1.0, places=9)

    def test_maxwell_equivalents(self):
        Kd, C1 = 1000.0, 50.0
        k, c, tau = d.malik2023_maxwell_equivalent(Kd, C1, 0.0001)
        self.assertAlmostEqual(c, C1, places=3)
        self.assertLess(k, 1e-3 * Kd)
        k, c, _ = d.malik2023_maxwell_equivalent(Kd, C1, 1e6)
        self.assertAlmostEqual(k, Kd, places=3)
        self.assertLess(c, 1e-6 * C1)
        self.assertAlmostEqual(vsv.value("malik2023.delta_for_Kd_10Kc"), 10 / 11, places=2)

    def test_chen_fits_shape(self):
        self.assertAlmostEqual(d.chen2010_xi_max(0.5), 0.924, places=2)
        a = max((x / 1000.0 for x in range(50, 950)), key=d.chen2010_xi_max)
        self.assertTrue(0.45 <= a <= 0.57, a)
        self.assertAlmostEqual(d.chen2010_c_opt(1.0), 0.1352 - 0.2272 + 0.2787, places=12)
        self.assertGreater(d.chen2010_c_opt(0.1), d.chen2010_c_opt(0.9))

    def test_lin_printed_example(self):
        kc, kd, kt = vsv.value("lin2018.example.kc"), vsv.value("lin2018.example.kd"), vsv.value("lin2018.example.kt")
        R = d.lin2018_R(0.7, kd, kt, kc)
        self.assertAlmostEqual(R["Rdt"], 0.1, places=12)
        self.assertAlmostEqual(R["Rdc"], 5.0, places=12)
        self.assertAlmostEqual(R["Rdb"], 3.6, places=12)
        # Eq. 15 identity and Eq. 16 round trip
        self.assertAlmostEqual(R["Rdb"], kd / d.lin2018_kb(0.7, kt, kc), places=9)
        th = d.lin2018_yield_rotation(0.7, kd, kt, kc, 16.0, 0.0052)
        self.assertAlmostEqual(d.lin2018_ud_y_from_theta(0.7, kd, kt, kc, 16.0, th), 0.0052, places=12)
        # printed inconsistency is documented, not hidden: kd * ud_y differs from printed Ny by about 2 %
        diff = kd * vsv.value("lin2018.example.ud_y", "m") / vsv.value("lin2018.example.Ny") - 1.0
        self.assertAlmostEqual(diff, 0.0217, places=2)
        # column demand printed 44190 kN: gravity 0.8 tonf x 104 m2 x 32 with g = 9.80665 plus 1.1 x 1.3 x Ny
        g = 0.8 * 9.80665 * 104.0 * 32.0
        self.assertAlmostEqual(d.lin2018_column_design_force(g, 12368.0), 44190.0, delta=0.01 * 44190.0)

    def test_lin_equivalent_damping_and_ranges(self):
        r = d.lin2018_equivalent(1.0, 0.3, 1.0, 2.0)
        self.assertAlmostEqual(r["heq"], vsv.value("lin2018.h0"), places=9)   # mu = 1 -> no extra damping
        self.assertAlmostEqual(r["Teq"], 2.0, places=9)
        self.assertGreater(d.lin2018_equivalent(1.0, 0.3, 4.0, 2.0)["heq"], 0.05)
        with self.assertRaises(ValueError):
            d.lin2018_equivalent(1.0, 0.3, 0.5, 2.0)
        self.assertAlmostEqual(d.lin2018_Dh(vsv.value("lin2018.h0")), 1.0)
        self.assertLess(d.lin2018_Dh(0.085), 1.0)
        self.assertEqual([d.lin2018_Rdb_target(s) for s in (3.0, 1.38, 0.66)], [1.0, 3.0, 4.0])
        with self.assertRaises(ValueError):
            d.lin2018_Rdb_target(6.0)

    def test_guerrero_formulas(self):
        Py, uy = 200.0, 2.9
        F = [0, Py, Py, -Py, 0]
        U = [0, uy, 5 * uy, 5 * uy, 0]
        # segments: 0.5 Py uy + 4 Py uy + 0 (vertical unload) + 0.5 Py 5 uy
        mu = d.guerrero2025_cumulative_ductility(F, U, Py, uy)
        self.assertAlmostEqual(mu, 0.5 + 4.0 + 2.5, places=9)
        for m in ("M1", "M2", "M3", "M4"):
            n = d.guerrero2025_fatigue_capacity(0.03, m)
            self.assertGreater(n, 1.0)
        self.assertLess(d.guerrero2025_fatigue_capacity(0.03, "M3"), d.guerrero2025_fatigue_capacity(0.03, "M1"))
        self.assertLess(d.guerrero2025_fatigue_capacity(0.03, "M4"), d.guerrero2025_fatigue_capacity(0.03, "M2"))
        # M1 solves its own equation
        n = d.guerrero2025_fatigue_capacity(0.03, "M1")
        self.assertAlmostEqual(0.0066 * n ** -0.1279 + 0.1965 * n ** -0.5463, 0.03, places=9)
        self.assertAlmostEqual(d.guerrero2025_miner_damage([0.03], [0.03], "M2"), 1.5 / d.guerrero2025_fatigue_capacity(0.03, "M2"))
        b = d.guerrero2025_adjustment_factor_bounds(0.028)
        self.assertLess(b["omega"][0], 1.6 + 0.05)
        self.assertLess(1.6 - 0.2, b["omega"][1])   # paper: tested omega reached 1.6 at 2.8 % strain
        Ptu, Pcu = d.guerrero2025_Ptu_Pcu(1.2, 300.0, 635e-6, 1.1)
        self.assertAlmostEqual(Pcu / Ptu, 1.1)
        self.assertAlmostEqual(vsv.value("guerrero2025.brb.Py_test_compression") / vsv.value("guerrero2025.brb.Py_test_tension"), 1.224, places=2)

    def test_korkmaz_table4_and_braced_damping(self):
        self.assertEqual(vsv.value("korkmaz2026.table4.F250.brace_k"), 58300.0)
        self.assertAlmostEqual(vsv.value("korkmaz2026.table4.F500.stroke", "m"), 0.102)
        xi = d.korkmaz2026_xi_linear_braced(1.0, [(2, 100.0, 0.5, 0.01)], [10.0, 10.0], [0.5, 1.0])
        self.assertGreater(xi, 0.0)
        # nonlinear row reduces to the linear row at alpha = 1 with A = 1
        xl = d.korkmaz2026_xi_linear_braced(1.2, [(1, 90.0, 0.6, 0.02)], [5.0, 7.0], [0.4, 1.0])
        xn = d.korkmaz2026_xi_nonlinear_braced(1.2, 1.0, [(1, 90.0, 0.6, 0.02)], [5.0, 7.0], [0.4, 1.0])
        self.assertAlmostEqual(xl, xn, places=12)
        self.assertAlmostEqual(d.korkmaz2026_supplemental(0.3272), 0.2772, places=12)
        self.assertAlmostEqual(d.korkmaz2026_xi_eq(10.0499, 2.4441), 0.3272, places=3)   # Figure 7 printed values

    def test_smith_and_saxena(self):
        self.assertEqual(d.smith2007_force(10.0, 1.0, 3.0), 30.0)
        with self.assertRaises(ValueError):
            d.smith2007_force(10.0, 0.05, 1.0)
        self.assertTrue(d.smith2007_failure_check(0.6, 1.0))
        self.assertFalse(d.smith2007_failure_check(0.4, 1.0))
        self.assertEqual(d.saxena2022_outrigger_heights(3, 300.0), [75.0, 150.0, 225.0])
        f = d.saxena2022_factors(260.482, 200.878, 410.0, 1609.944, 0.98)
        self.assertAlmostEqual(f["displacement_factor"], 1.30, places=2)   # Appendix B, M_PFD
        self.assertAlmostEqual(f["CERF"], 0.33, places=2)
        self.assertAlmostEqual(f["OEF"], 0.34, places=2)


    def test_saxena_cost_rates(self):
        self.assertEqual(d.saxena2022_cost(100, 10, n_fvd=2, n_pfd=4, n_brb=5), 65000 + 8500 + 860 + 1000 + 1000)


if __name__ == "__main__":
    unittest.main()
