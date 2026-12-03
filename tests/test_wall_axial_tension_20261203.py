"""Ji 2018 (L014): register values against the paper's own tables, and the formulae against its Table 6. [REF L014]"""
import math
import unittest

from components.sections import verified_source_values as V
from components.sections import wall_axial_tension as W


def v(k):
    return V.value("ji2018." + k)


class JiRegister(unittest.TestCase):
    def test_table2_class_bands_and_failure_modes(self):
        modes = {1: "shear-sliding", 2: "shear-sliding", 3: "shear-sliding", 4: "sliding", 5: "sliding", 6: "diagonal tension"}
        for i, m in modes.items():
            self.assertEqual(W.tension_class(v(f"tension.nc.SW{i}"))["mode"], m, f"SW{i}")
        self.assertEqual(W.tension_class(v("tension.nc.SW3"))["degree"], "moderate")

    def test_nc_denominator_scales_with_ft(self):
        # Tn/nc = (Ac + As Es/Ec) ft: for SW1..SW5 the ratio must follow ft = 0.395 fcu^0.55 (nc printed to 2 decimals)
        den = {i: v(f"tension.Tn.SW{i}") / v(f"tension.nc.SW{i}") for i in range(1, 6)}
        ft = {i: W.concrete_properties_from_cube_strength(v(f"concrete.fcu.SW{i}"))["ft"] for i in range(1, 6)}
        for i in range(2, 6):
            self.assertAlmostEqual(den[i] / den[1], ft[i] / ft[1], delta=0.025, msg=f"SW{i}")  # nc printed to 2 decimals: SW1 alone carries +-1 percent

    def test_table3_internal_relations(self):
        for i in range(1, 7):
            self.assertGreater(v(f"table3.Vp.SW{i}"), v(f"table3.Vy.SW{i}"))
        # peak shear falls as tension rises over SW6 > SW1 > SW2 > SW3 (the paper's conclusion 2)
        vp = [v(f"table3.Vp.SW{i}") for i in (6, 1, 2, 3)]
        self.assertEqual(vp, sorted(vp, reverse=True))
        # sliding specimens retain 24-33 percent of the no-tension shear strength (printed peak loads, positive loading)
        for i in (4, 5):
            r = v(f"table3.Vp.SW{i}") / v("table3.Vp.SW6")
            self.assertTrue(0.20 < r < 0.33, f"SW{i} {r:.3f}")

    def test_table6_statistics(self):
        ratios_j = [v(f"table6.VTest.SW{i}") / v(f"table6.VJGJ.SW{i}") for i in (1, 2, 3, 6)]
        for r, printed in zip(ratios_j, (1.25, 1.17, 0.93, 1.40)):
            self.assertAlmostEqual(r, printed, delta=0.006)
        ratios_a = [v(f"table6.VTest.SW{i}") / v(f"table6.VACI.SW{i}") for i in (1, 2, 3, 6)]
        for r, printed in zip(ratios_a, (1.91, 2.16, 1.77, 1.75)):
            self.assertAlmostEqual(r, printed, delta=0.006)
        # printed means include Wang's four walls (Table 6 ratios 1.14 1.07 0.91 0.94 and 1.54 1.50 1.33 1.43)
        mj = (sum(ratios_j) + 1.14 + 1.07 + 0.91 + 0.94) / 8
        ma = (sum(ratios_a) + 1.54 + 1.50 + 1.33 + 1.43) / 8
        self.assertAlmostEqual(mj, v("table6.jgj_mean"), delta=0.01)
        self.assertAlmostEqual(ma, v("table6.aci_mean"), delta=0.01)


class JiFormulae(unittest.TestCase):
    bw, hw0, hw, Ash_s = 180.0, 1350.0, 1500.0, 2 * 50.27 / 150.0

    def jgj(self, i):
        fcu = v(f"concrete.fcu.SW{i}")
        fyh = v("steel.fy.D8.SW1_3") if i <= 3 else v("steel.fy.D8.SW4_6")
        ft = W.concrete_properties_from_cube_strength(fcu)["ft"]
        return W.jgj3_2010_shear(ft, self.bw, self.hw0, v(f"tension.Tn.SW{i}") * 1000.0, fyh, self.Ash_s, 1650.0 / self.hw0) / 1000.0

    def test_jgj_reproduces_table6_with_hw0_0p9hw(self):
        # hw0 = 1350 mm (0.9 hw) is inferred: the paper does not print hw0 for its own walls; it reproduces Table 6 within 0.3 percent
        for i in (1, 2, 3, 6):
            self.assertAlmostEqual(self.jgj(i), v(f"table6.VJGJ.SW{i}"), delta=0.004 * v(f"table6.VJGJ.SW{i}"), msg=f"SW{i}")

    def test_aci_form_is_monotone_in_tension_but_does_not_reproduce_table6(self):
        def aci(i):
            fc = W.concrete_properties_from_cube_strength(v(f"concrete.fcu.SW{i}"))["fc"]
            fyh = v("steel.fy.D8.SW1_3") if i <= 3 else v("steel.fy.D8.SW4_6")
            return W.aci318_14_shear(fc, self.bw, self.hw0, self.hw, v(f"tension.Tn.SW{i}") * 1000.0, fyh, self.Ash_s, 1650.0 / self.hw0)["V"] / 1000.0
        self.assertGreater(aci(6), aci(1))
        self.assertGreater(aci(1), aci(2))
        # recorded limitation: the printed Table 5 form with these inputs misses Table 6 by more than 5 percent for at least one specimen
        worst = max(abs(aci(i) - v(f"table6.VACI.SW{i}")) / v(f"table6.VACI.SW{i}") for i in (1, 2, 3, 6))
        self.assertGreater(worst, 0.05)

    def test_stiffness_and_tension_stiffening(self):
        self.assertAlmostEqual(W.stramandinoli_alpha(0.0), 0.17)
        self.assertAlmostEqual(W.stramandinoli_alpha(1.0), 0.17 + 0.255 - 0.106 + 0.016)
        self.assertAlmostEqual(W.sigma_ct_collins_mitchell(0.0, 3.0), 3.0)
        self.assertLess(W.sigma_ct_collins_mitchell(0.002, 3.0), 3.0 / 2.0 + 1e-9)
        self.assertAlmostEqual(W.sigma_ct_stramandinoli(0.0, 3.0, 1e-4, 0.1), 3.0)
        e = W.shrinkage_tensile_strain(0.0058, 6.0)
        self.assertGreater(e, 0.0)  # restrained shrinkage puts concrete in tension
        ga = W.cracked_shear_stiffness(6.0, 0.0037, 14000.0, 180.0 * 940.0)
        self.assertGreater(ga, 0.0)
        k0 = W.lateral_stiffness(1650.0, 35500.0 * 180.0 * 1500.0 ** 3 / 12.0, 14800.0 * 180.0 * 1500.0)
        kc = W.lateral_stiffness(1650.0, 0.35 * 35500.0 * 180.0 * 1500.0 ** 3 / 12.0, ga)
        self.assertLess(kc, k0)


if __name__ == "__main__":
    unittest.main()
