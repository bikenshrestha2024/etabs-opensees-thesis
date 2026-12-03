"""Chen exact/Taylor, Lin UM model and spectral analysis, Smith damper laws against printed numbers. [REF docs/source/components/sections/damped_outrigger_analysis.py.md]"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import damped_outrigger_analysis as A  # noqa: E402
from components.sections import damped_outrigger_literature as L  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class ChenTests(unittest.TestCase):
    def test_c0_gives_cantilever_table1(self):
        for j, x in enumerate((1.875, 4.694, 7.855, 10.996, 14.137), start=1):
            self.assertAlmostEqual(A.chen2010_mode(0.4, 0.0, j)["lam"].real, x, places=3)
        self.assertAlmostEqual(abs(A.chen2010_f(1.8751040687, 0.4, 0.0)), 0.0, places=6)

    def test_series_matches_eq43(self):
        a, c = 0.37, 0.21
        a1 = A._chen_a(a)[0]
        for lam in (0.05, 0.1 + 0.05j):
            lam = complex(lam)
            ser = -8 - 16j * c * a * lam ** 2 + 2 / 3 * lam ** 4 + 4j / 15 * a1 * a * c * lam ** 6
            self.assertAlmostEqual(abs(A.chen2010_f(lam, a, c) - ser) / abs(ser), 0.0, delta=5e-6)

    def test_taylor_equals_truncated_cubic_and_near_exact(self):
        for a, c in ((0.5, 0.4), (0.3, 0.2), (0.7, 0.1)):
            a1 = A._chen_a(a)[0]
            roots = np.roots([4j / 15 * a1 * a * c, 2 / 3, -16j * c * a, -8])
            tw = [(abs(x), x.imag / abs(x)) for x in roots if abs(x.imag) < abs(x) * 0.999999 and x.real > 0]
            t = A.chen2010_taylor_first_mode(a, c)
            self.assertAlmostEqual(t["w_ratio"], tw[0][0], places=9)
            self.assertAlmostEqual(t["xi"], tw[0][1], places=9)
            ex = A.chen2010_mode(a, c, 1)
            self.assertLess(abs(t["w_ratio"] / ex["w_ratio"] - 1), 0.06)
            self.assertLess(abs(t["xi"] - ex["xi"]), 0.05)

    def test_exact_optimum_vs_fits(self):
        for a in (0.3, 0.5):
            o = A.chen2010_optimum_exact(a)
            self.assertLess(abs(o["xi_max"] - L.chen2010_xi_max(a)), 0.01)
            self.assertLess(abs(o["c_opt"] / L.chen2010_c_opt(a) - 1), 0.12)   # c is flat near the optimum
        self.assertAlmostEqual(A.chen2010_optimum_exact(0.5)["xi_max"], 0.92, delta=0.02)   # Fig. 11 peak


class LinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        v = vsv.value
        cls.kt, cls.kc, cls.kd = v("lin2018.example.kt"), v("lin2018.example.kc"), v("lin2018.example.kd")
        cls.EI, cls.h, cls.m, cls.lt = v("lin2018.example.EI"), v("lin2018.example.h"), v("lin2018.example.mass_per_height"), v("lin2018.example.lt")
        cls.kg = L.lin2018_kg(0.7, cls.kt, cls.kc, cls.kd, cls.lt)
        cls.r = A.lin2018_um_modes(cls.EI, cls.h, cls.m, 0.7, cls.kg)

    def test_no_outrigger_is_cantilever(self):
        r0 = A.lin2018_um_modes(self.EI, self.h, self.m, 0.7, 1e-9)
        self.assertAlmostEqual(r0["modes"][0]["lam"], 1.8751040687, places=4)
        self.assertAlmostEqual(r0["modes"][0]["effective_mass_ratio"], 0.6131, places=3)   # classical clamped-free first mode

    def test_periods_match_table4_um(self):
        for md, key, tol in zip(self.r["modes"], ("T1", "T2", "T3", "T4"), (0.006, 0.012, 0.002, 0.002)):
            self.assertLess(abs(md["T"] / vsv.value(f"lin2018.table4.UM.{key}") - 1), tol, key)

    def test_mass_participation_matches_table6_after_four_mode_normalisation(self):
        e = [md["effective_mass_ratio"] for md in self.r["modes"]]
        tot = sum(e)
        for x, key in zip(e, ("m1", "m2", "m3", "m4")):
            self.assertAlmostEqual(x / tot, vsv.value(f"lin2018.table6.mass_participation.{key}"), delta=0.005, msg=key)

    def test_yield_roof_drift_table6(self):
        y = A.lin2018_yield_roof_displacements(self.r["modes"], vsv.value("lin2018.theta_r.min"), self.h)
        self.assertAlmostEqual(y[0] / self.h, vsv.value("lin2018.table6.ytop_drift.m1"), places=5)
        self.assertLess(abs(y[1] / self.h / vsv.value("lin2018.table6.ytop_drift.m2") - 1), 0.08)
        # modes 3 and 4 of the paper (0.281 %, 0.021 %) are NOT reproduced; they stay elastic in the paper (mu < 1)
        self.assertGreater(y[2] / self.h, 0.002)

    def test_post_yield_periods_longer(self):
        Tp = A.lin2018_post_yield_periods(self.EI, self.h, self.m, 0.7, self.kt, self.kc, self.kd, self.lt)
        for md, t in zip(self.r["modes"], Tp):
            self.assertGreaterEqual(t, md["T"] * 0.999)
        self.assertGreater(Tp[0], self.r["modes"][0]["T"] * 1.05)

    def test_spectral_analysis_limits(self):
        modes = self.r["modes"]
        yt = A.lin2018_yield_roof_displacements(modes, 1 / 750, self.h)
        Tp = A.lin2018_post_yield_periods(self.EI, self.h, self.m, 0.7, self.kt, self.kc, self.kd, self.lt)
        weak = lambda T, h0: 0.01          # tiny demand: everything stays elastic, mu < 1
        sa = A.lin2018_spectral_analysis(modes, Tp, yt, self.h, weak)
        for o in sa["modes"]:
            self.assertLessEqual(o["mu"], 1.0)
            self.assertAlmostEqual(o["heq"], vsv.value("lin2018.h0"))
        strong = lambda T, h0: 2.0         # constant pseudo-velocity, m/s: yields
        sb = A.lin2018_spectral_analysis(modes, Tp, yt, self.h, strong)
        self.assertGreater(sb["modes"][0]["mu"], 1.0)
        self.assertGreater(sb["modes"][0]["heq"], vsv.value("lin2018.h0"))
        self.assertAlmostEqual(sb["theta_max"], math.sqrt(sum(o["drift"] ** 2 for o in sb["modes"])), places=12)
        # more damping must reduce the elastic-equivalent demand relative to the elastic-only response
        elastic = modes[0]["Gamma"] * modes[0]["T"] / (2 * math.pi) * 2.0
        self.assertLess(sb["modes"][0]["y_max"], elastic)

    def test_srss_matches_paper_arithmetic(self):
        tab = [0.586, 0.052, 0.005, 0.001]    # Table 6 theta_max column, % rad
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in tab)), 0.588, places=3)

    def test_reduction_factors_reciprocal_structure(self):
        S = lambda T, h0: 1.0
        r = A.lin2018_reduction_factors(2.5, 3.5, 0.085, S)
        self.assertAlmostEqual(r["Rd"] * r["Rpa"], L.lin2018_Dh(0.085) ** 2, places=12)


class SmithTests(unittest.TestCase):
    def test_two_regime(self):
        C1, F1, vt = 5000.0, 800.0, 0.2
        C2 = A.smith2007_continuity_C2(C1, F1, vt)
        self.assertAlmostEqual(A.smith2007_two_regime_force(vt * 0.999999, C1, F1, C2, vt), A.smith2007_two_regime_force(vt * 1.000001, C1, F1, C2, vt), delta=0.01)
        self.assertEqual(A.smith2007_two_regime_force(-0.1, C1, F1, C2, vt), -A.smith2007_two_regime_force(0.1, C1, F1, C2, vt))
        # above threshold the force is nearly flat (v^0.1): a 10x velocity changes it by far less than 2x
        self.assertLess(A.smith2007_two_regime_force(2.0, C1, F1, C2, vt) / A.smith2007_two_regime_force(0.2001, C1, F1, C2, vt), 1.3)

    def test_total_response_srss(self):
        up, lo = A.smith2007_total_response(10.0, 3.0, 4.0)
        self.assertEqual((up, lo), (15.0, 5.0))

    def test_both_alpha_ranges_recorded(self):
        self.assertEqual((vsv.value("smith2007.alpha_min"), vsv.value("smith2007.alpha_min_sec5_9")), (0.4, 0.1))


if __name__ == "__main__":
    unittest.main()
