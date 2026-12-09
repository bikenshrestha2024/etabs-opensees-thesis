"""Tan et al. 2014 (L116) analytical optimum damping: Eq. 29 solver checked against the paper's Table 2; Cd tuning helpers.
SOURCE_CHECKED / numerical-math checks only; no native ETABS or OpenSees run."""
import math
import unittest

from components.sections import verified_source_values as v
from components.sections import damped_outrigger_analysis as da

P_ROWS = (0, 0.5, 1, 2, 4)


class TanTable2(unittest.TestCase):
    def test_bare_cantilever_limit(self):
        self.assertAlmostEqual(da.tan2014_mode(1e-8, 0.0, 0.51)["lam"].real, 1.8751, places=3)

    def test_optimum_reproduces_printed_table2(self):
        for p in P_ROWS:
            key = str(p).replace(".", "_")
            r = da.tan2014_optimum(p, 0.51)
            # the printed c values are read to two decimals from a coarse scan, so allow one printed step
            self.assertAlmostEqual(r["c_opt"], v.value(f"tan2014.table2.p{key}.c_opt"), delta=0.0101, msg=p)
            self.assertEqual(round(r["zeta_max"], 2), v.value(f"tan2014.table2.p{key}.zeta_max"), p)

    def test_optimum_falls_as_column_flexibility_grows(self):
        c = [da.tan2014_optimum(p, 0.51)["c_opt"] for p in P_ROWS]
        self.assertEqual(c, sorted(c, reverse=True))

    def test_position_example_is_a_position_not_an_exponent(self):
        self.assertEqual(v.value("tan2014.position.example"), 0.51)
        with self.assertRaises(KeyError):
            v.get("tan2014.alpha.example")


class DimensionalTuning(unittest.TestCase):
    def test_p_and_c_definitions(self):
        self.assertAlmostEqual(da.tan2014_p(EI=4.0, Ec=2.0, Ac=0.5, r=2.0), 4.0 / (2 * 2.0 * 0.5 * 4.0))
        cd = da.tan2014_cd_from_c(0.3, L=100.0, m=50.0, EI=2.0e9, r=10.0)
        self.assertAlmostEqual(cd, 0.3 * 100.0 * math.sqrt(50.0 * 2.0e9) / 100.0)
        self.assertAlmostEqual(da.tan2014_c_from_cd(cd, L=100.0, m=50.0, EI=2.0e9, r=10.0), 0.3)

    def test_unit_system_reduces_to_dimensionless_optimum(self):
        out = da.tan2014_tune_cd(L=1.0, m=1.0, EI=1.0, Ec=1.0, Ac=0.5, r=1.0, alpha_pos=0.51)
        self.assertAlmostEqual(out["p"], 1.0)
        self.assertAlmostEqual(out["Cd_opt"], out["c_opt"], places=9)
        self.assertAlmostEqual(out["c_opt"], 0.16, delta=0.0101)

    def test_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            da.tan2014_tune_cd(L=0, m=1, EI=1, Ec=1, Ac=1, r=1, alpha_pos=0.5)
        with self.assertRaises(ValueError):
            da.tan2014_optimum(0.5, 1.2)


class EquivalentLinear(unittest.TestCase):
    def test_linear_damper_is_unchanged(self):
        self.assertAlmostEqual(da.equivalent_linear_cd(1234.0, 1.0, omega=2.0, u0=0.05), 1234.0)

    def test_matches_numerical_cycle_energy(self):
        Cd, a, w, u0 = 800.0, 0.5, 2.5, 0.04
        n = 20000
        e = 0.0
        for i in range(n):
            t = (i + 0.5) * 2 * math.pi / w / n
            vel = u0 * w * math.cos(w * t)
            e += Cd * abs(vel) ** (a + 1) * (2 * math.pi / w / n)
        ceq = da.equivalent_linear_cd(Cd, a, omega=w, u0=u0)
        self.assertAlmostEqual(math.pi * ceq * w * u0 ** 2, e, delta=1e-3 * e)


if __name__ == "__main__":
    unittest.main()
