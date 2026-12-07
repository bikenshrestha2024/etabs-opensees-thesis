"""Checks for the L052 full read (Kaveh and Zakian 2014, KSCE J. Civ. Eng. 18(7) 2181-2190) of 2026-12-05. [REF L052]

Table 1 rows are printed values; the other expected values are hand-worked from the printed equations. Each test names the wrong
implementation it catches. Context only (cost optimisation of an ACI dual system); a passing test is not engineering acceptance.
"""
import math
import unittest

from components.sections import kaveh_zakian_2014_dual_optimisation as K
from components.sections import verified_source_values as V
from components.sections.verified_source_values import KAVEH2014_TABLE1 as T1

FC = V.value("kaveh2014.example.fc")
FY = V.value("kaveh2014.example.fy")
BAR25 = math.pi * 25.0 ** 2 / 4.0


class Table1FromEq17(unittest.TestCase):
    def test_phiP0_and_tension_rows(self):
        # Eq. 17 forms with f'c 23.5 and fy 392 reproduce phiP0 and phiP0' of all eight printed Table 1 rows to 0.05 kN, and
        # phiP0(max) = 0.80 phiP0. Wrong: Ag in place of Ag - As (row 432 +216.7 kN), phi_c 0.70, or fy = 420 MPa; all miss by > 1 kN.
        for no, (w, d, n, p0, p0max, p0t) in T1.items():
            as_ = n * BAR25
            self.assertAlmostEqual(K.flange_compression_capacity(w * d, as_, FC, FY) / 1000.0, p0, delta=0.05, msg=no)
            self.assertAlmostEqual(K.flange_tension_capacity(as_, FY) / 1000.0, p0t, delta=0.05, msg=no)
            self.assertAlmostEqual(V.value("kaveh2014.derived.phiP0_max_over_phiP0") * p0, p0max, delta=0.06, msg=no)

    def test_steel_label_discrepancy(self):
        # Sec. 5 prints 'fc = 392 MPa' for steel. Against the paper's printed Table 1 row 1 (phiP0 1643.3 kN, phiP0' 692.7 kN): the
        # discrepancy value used as fy reproduces them; reading 392 literally as a concrete strength (with fy 420) does not.
        fy = V.value("kaveh2014.discrepancy.steel_fy_label")
        as_ = 4 * BAR25
        self.assertAlmostEqual(K.flange_compression_capacity(90000.0, as_, 23.5, fy) / 1000.0, 1643.3, delta=0.05)
        self.assertAlmostEqual(K.flange_tension_capacity(as_, fy) / 1000.0, 692.7, delta=0.05)
        self.assertGreater(abs(K.flange_compression_capacity(90000.0, as_, 392.0, 420.0) / 1000.0 - 1643.3), 1000.0)


class ConstraintsAndPenalty(unittest.TestCase):
    def test_penalty(self):
        # Eq. 7, kappa1 = 1, kappa2 = 2: g = (0.1, -0.5, 0.2) -> nu = 0.3, f = 1.69. Wrong: satisfied (negative) g summed (nu = -0.2,
        # f = 0.64) or kappa2 = 1 (1.3).
        self.assertAlmostEqual(K.penalty_factor([0.1, -0.5, 0.2]), 1.69, places=12)
        self.assertEqual(K.penalty_factor([-1.0, -2.0]), 1.0)

    def test_table4_violation_sum(self):
        # Table 4: sum of violations 0.0018 -> penalty (1.0018)^2 = 1.00360324.
        self.assertAlmostEqual(K.penalty_factor([V.value("kaveh2014.result.violation_sum")]), 1.00360324, places=10)

    def test_column_strength_ray(self):
        # Eqs. 8-9: demand (1000 kN, 200 kN m), capacity point on the same ray at (1500, 300): g1 = 1/1.5 - 1 = -1/3.
        # Wrong: the literal printed eq. 8 (OA from phi Pu, phi Mu) would give 1/phi - 1 for any load; a point off the ray is rejected.
        self.assertAlmostEqual(K.column_strength_constraint(1000.0, 200.0, 1500.0, 300.0), -1.0 / 3.0, places=12)
        with self.assertRaises(ValueError):
            K.column_strength_constraint(1000.0, 200.0, 1500.0, 400.0)

    def test_column_capacity_requires_the_same_ray(self):
        with self.assertRaisesRegex(ValueError, "ray"):
            K.column_strength_constraint(1000.0, 200.0, -1500.0, -300.0)
        self.assertAlmostEqual(K.column_strength_constraint(-1000.0, -200.0, -1500.0, -300.0), -1.0 / 3.0)
        self.assertEqual(K.column_strength_constraint(0.0, 0.0, -1500.0, -300.0), -1.0)

    def test_penalty_composes_maximum_and_minimum_constraints(self):
        column = K.column_strength_constraint(1000.0, 200.0, 800.0, 160.0)
        strong_column = K.strong_column_constraint(1200.0, 800.0)
        beam = K.positive_moment_constraint(0.004, 0.01)
        self.assertAlmostEqual(K.penalty_factor([column], minimum_constraints=[strong_column, beam]), 1.45**2)

    def test_flange_demands_and_other_constraints(self):
        # Eq. 16: Mu 12,000 kN m, Pu 5,000 kN, z 5.1 m (lw 6.0 - tf 0.9): Tu = 2352.9, Cu = 7352.9 kN. Wrong: Cu = Pu/2 + Mu/z.
        tu, cu = K.flange_demands(12000.0, 5000.0, 5.1)
        self.assertAlmostEqual(tu, 2352.941, places=3)
        self.assertAlmostEqual(cu, 7352.941, places=3)
        # Eq. 20: sum Mnc 1200, sum Mnb 800 -> 1200/960 - 1 = 0.25; eq. 13: rho' 0.006, rho 0.01 -> 0.2. Wrong: factor 1.2 on the columns.
        self.assertAlmostEqual(K.strong_column_constraint(1200.0, 800.0), 0.25, places=12)
        self.assertAlmostEqual(K.positive_moment_constraint(0.006, 0.01), 0.2, places=12)

    def test_wall_geometry_table4(self):
        # Sec. 3.3: lw = hw + 2 tf = 6.0 m; Table 4 tf = 900 mm -> hw = 4.2 m. Wrong: lw = hw + tf (5.1 m).
        self.assertAlmostEqual(K.wall_web_length(V.value("kaveh2014.result.wall.tf")), 4.2, places=12)

    def test_shear_wall_cost_hand(self):
        # Eq. 3 with m1 = 14 bars phi 30, m2 = 20 bars phi 16 (one area for vertical and horizontal), Hw 60 m, Ssh 0.4 m (m3 = 150),
        # bf 0.8, tf 0.9, hw 4.2, tw 0.4 (hand): steel 1.79071 m3 x 7850 kg/m3 x 0.9 USD/kg = 12,651.35 USD; concrete 185.7712 m3 x 60
        # = 11,146.27 USD; total 23,797.62 USD. Wrong: the 2 lw m3 Asw horizontal-bar term omitted (-2,556.90 USD).
        asf, asw = math.pi * 0.03 ** 2 / 4, math.pi * 0.016 ** 2 / 4
        kw = dict(m1=14, m2=20, asf=asf, asw=asw, hw=4.2, tw=0.4, bf=0.8, tf=0.9, height=60.0)
        self.assertAlmostEqual(K.shear_wall_cost(ssh=0.4, **kw), 23797.62, delta=0.01)
        # m3 = Int(Hw/Ssh): Ssh 0.45 gives 133 (not 133.33). Wrong: no truncation adds 0.333 x 2 x 6.0 x Asw x 7065 = 5.68 USD.
        self.assertAlmostEqual(K.shear_wall_cost(ssh=0.45, **kw) - K.shear_wall_cost(ssh=0.4, **kw), -(150 - 133) * 2 * 6.0 * asw * 7850 * 0.9, places=6)


class Registered(unittest.TestCase):
    def test_table4_and_constants(self):
        self.assertEqual(V.value("kaveh2014.result.cost"), 116012.35)
        self.assertEqual(V.value("kaveh2014.result.Cg1.bars_d25"), 32.0)
        self.assertEqual(V.value("kaveh2014.result.Bg5.depth", "mm"), 900.0)
        self.assertEqual(V.value("kaveh2014.example.drift_allowable"), 0.0045)
        self.assertEqual(V.value("kaveh2014.cost.concrete"), 60.0)
        self.assertEqual(V.get("kaveh2014.steel.density").unit, "kg/m3")
        self.assertTrue(V.get("kaveh2014.result.max_drift_fig11").meaning.startswith("DIGITIZED"))


if __name__ == "__main__":
    unittest.main()
