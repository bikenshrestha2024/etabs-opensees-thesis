"""Self-consistency of the L060 damage/dynamic/cyclic/shear relations and the L073, L032 data additions. [REF L060, L073, L032] Comparison only."""
import math
import statistics as st
import unittest

from components.sections import verified_source_values as V
from components.sections import wall_deformation_capacity as W
from components.sections import concrete_chang_mander_1994 as C
from components.sections import steel_damage_chang_mander_1994 as S
from components.sections import shear_cist_chang_mander_1994 as H
from components.sections import mander1988_observed_behavior as M


class ShegayAdditions(unittest.TestCase):
    def test_kd_max_equation_vs_printed(self):
        for sdb, key in ((4, "sdb4"), (5, "sdb5"), (6, "sdb6")):
            printed = V.value("shegay2019.buckling.Kd_max_printed_" + key)
            self.assertLess(abs(W.buckling_kd_max(sdb) / printed - 1.0), 0.02, sdb)

    def test_database_size_and_matching_table2_columns(self):
        db = W.load_database_A1()
        self.assertEqual(len(db), 71)
        for col, key, sc in (("P_over_Agfc", "P", 1), ("M_over_VLw", "M_over_VLw", 1)):
            x = [r[col] * sc for r in db]
            self.assertAlmostEqual(min(x), V.value(f"shegay2019.table2.{key}.min"), delta=0.01)
            self.assertAlmostEqual(st.mean(x), V.value(f"shegay2019.table2.{key}.mean"), delta=0.05)  # printed to one decimal
            self.assertAlmostEqual(max(x), V.value(f"shegay2019.table2.{key}.max"), delta=0.02)

    def test_documented_table2_differences(self):
        """DIFFERS_DOCUMENTED: Lw/tw mean and s/db min/mean of the transcribed table differ from printed Table 2; the table is kept as transcribed."""
        db = W.load_database_A1()
        self.assertGreater(abs(st.mean(r["Lw_over_tw"] for r in db) - V.value("shegay2019.table2.Lw_over_tw.mean")), 0.5)
        self.assertGreater(abs(min(r["s_over_db"] for r in db) - V.value("shegay2019.table2.s_over_db.min")), 0.5)

    def test_plastic_rotation_eq9(self):
        self.assertAlmostEqual(W.plastic_rotation_from_kd(10.0, 0.5, 0.004), 0.5 * 0.004 * 9.0)

    def test_asce41_and_aci_and_crowe(self):
        self.assertAlmostEqual(W.asce41_plastic_rotation(0.10, True), 0.02)
        self.assertAlmostEqual(W.asce41_plastic_rotation(0.50, True), 0.012)
        self.assertAlmostEqual(W.asce41_plastic_rotation(0.10, False), 0.015)
        self.assertAlmostEqual(W.asce41_plastic_rotation(0.50, False), 0.005)
        mid = W.asce41_plastic_rotation(0.315, True)
        self.assertAlmostEqual(mid, 0.016, places=6)
        self.assertAlmostEqual(W.crowe_kd(0.2), 11.0)
        self.assertAlmostEqual(W.aci318_drift_limit(0.2), 1.0 / (600 * 1.5 * 0.2))

    def test_table3_classes(self):
        self.assertEqual(W.classify_plastic_hinge(6.0), "ductile")
        self.assertEqual(W.classify_plastic_hinge(10.0), "limited")
        self.assertEqual(W.classify_plastic_hinge(11.0), "nominal")


class ManderObserved(unittest.TestCase):
    def test_circular_means_equal_reported(self):
        got, rep = M.mean_ratios(M.load_circular_columns()), M.reported_circular_means()
        for k in rep:
            self.assertAlmostEqual(got[k], rep[k], delta=0.002, msg=k)

    def test_theoretical_fcc_reproduced_from_ke_rho_fyh(self):
        n = 0
        for r in M.load_circular_columns():
            if str(r["unit"]).startswith("Cyl"):
                continue
            fl = 0.5 * r["ke"] * r["rho_s"] * r["fyh_MPa"]
            fcc = r["fco_MPa"] * C.mander_K_symmetric(fl / r["fco_MPa"])
            self.assertLess(abs(fcc / r["fcc_theo_MPa"] - 1.0), 0.01)
            n += 1
        self.assertGreaterEqual(n, 14)

    def test_wall_confining_stress_relation_and_ke_range(self):
        rows = [w for w in M.load_rectangular_walls() if isinstance(w["ke"], float)]
        self.assertEqual(len(rows), 12)
        for w in rows:
            self.assertLess(abs(w["ke"] * w["rho_y"] * w["fyh_MPa"] / w["fly_MPa"] - 1.0), 0.015)
            self.assertLess(abs(w["ke"] * w["rho_x"] * w["fyh_MPa"] / w["flx_MPa"] - 1.0), 0.015)
            self.assertTrue(M.ke_in_reported_range(w["ke"], False) or abs(w["ke"] - 0.397) < 0.01)


class ChangManderSteel(unittest.TestCase):
    def test_constant_amplitude_equivalents(self):
        # triangular strain history of amplitude a: strain-domain std is a/sqrt(3) (Eq. 2-97) so eps_ae = a (Eq. 2-94)
        a = 0.02
        hist = [0.0]
        for _ in range(4):
            hist += [a, -a]
        hist.append(0.0)
        dense = []
        for p, q in zip(hist[:-1], hist[1:]):
            dense += [p + (q - p) * i / 400.0 for i in range(400)]
        dense.append(0.0)
        self.assertAlmostEqual(S.equivalent_amplitude_strain_domain(dense), a, delta=0.02 * a)
        self.assertAlmostEqual(S.equivalent_amplitude_miner([a] * 7), a, places=12)

    def test_miner_and_cycles(self):
        n = S.cycles_to_failure(0.04, 0.3, -0.5)
        self.assertAlmostEqual(S.miner_cycle_damage(0.04, 0.3, -0.5), 1.0 / n)
        self.assertAlmostEqual(0.04 / 2.0, 0.3 * (2.0 * n) ** -0.5, places=12)

    def test_fracture_factor_limits(self):
        self.assertAlmostEqual(S.fracture_factor(0.0), 0.5)
        self.assertGreater(S.fracture_factor(-10.0), 0.99)
        self.assertLess(S.fracture_factor(10.0), 0.01)
        self.assertAlmostEqual(S.fracture_factor(1.3) + S.fracture_factor(-1.3), 1.0, places=12)
        self.assertAlmostEqual(S.fracture_u(S.mean_damage(True), True), 0.0)
        self.assertAlmostEqual(S.mean_damage(False, True), 1.2 + 0.2)

    def test_AB_table_and_equations_are_distinct_fits(self):
        self.assertEqual(S.panthaki_AB("reinforcing"), (1.22, -1.06))
        self.assertEqual(S.panthaki_AB("prestressing"), (1.09, -1.4))
        self.assertAlmostEqual(S.damage_B(0.0021), -5.7 * 0.0021 ** 0.25)
        self.assertAlmostEqual(S.damage_A(29000.0, 0.0021), 29000.0 / 13400.0 * 0.0021 ** 0.15)

    def test_strain_rate_factors(self):
        self.assertAlmostEqual(S.strain_rate_ds(0.0), 0.966)
        self.assertAlmostEqual(S.strain_rate_ds(5000.0), 0.966 * 2.0)
        self.assertGreater(S.yield_strength_rate_ratio(60000.0, 1.0), 1.0)


class ChangManderConcreteAndShear(unittest.TestCase):
    def test_dynamic_factor(self):
        self.assertAlmostEqual(C.dynamic_strength_factor(30.0, 1e-5), 1.0, places=12)
        self.assertGreater(C.dynamic_strength_factor(30.0, 0.01), C.dynamic_strength_factor(30.0, 0.001))

    def test_compression_unloading_consistency(self):
        r = C.compression_unloading(0.004, 30.0, 0.002, C.initial_modulus(30.0))
        self.assertAlmostEqual(r["e_pl"], 0.004 - 30.0 / r["E_sec"])
        self.assertAlmostEqual(r["f_new"], 30.0 - r["df"])
        self.assertAlmostEqual(r["f_new"], r["E_new"] * (0.004 - r["e_pl"]))
        self.assertGreater(r["e_re"], 0.004)

    def test_tension_unloading_consistency(self):
        r = C.tension_unloading(0.0003, 2.5, 0.0, 0.0001, C.initial_modulus(30.0))
        self.assertAlmostEqual(r["f_new"], 2.5 * 0.85)
        self.assertAlmostEqual(r["e_re"], 0.0003 * 1.22)

    def test_transition_curve_hits_end_points(self):
        f = lambda e: C.transition_curve_stress(e, 0.0, 0.0, 0.002, 10.0, 8000.0, 2000.0)
        self.assertAlmostEqual(f(0.0), 0.0)
        self.assertAlmostEqual(f(0.002), 10.0, places=9)

    def test_shear_relations(self):
        self.assertAlmostEqual(H.yield_penetration_length_mm(25.4), H.yield_penetration_length_in(1.0) * 25.4, delta=0.5)
        self.assertAlmostEqual(H.uncracked_shear_stiffness(25000.0, 1.2), 0.4 * 25000.0)
        self.assertAlmostEqual(H.cist_mcft_tension_ratio(math.radians(45)), 1.0)
        self.assertAlmostEqual(1.0 - H.cist_mcft_tension_ratio(math.radians(30)), 0.5)

    def test_cist_equilibrium_matches_strut_forces(self):
        th, jd, bw, ft, av, fsv = math.radians(35), 600.0, 300.0, 1.5, 0.2, 400.0
        fv = av * fsv * jd / math.tan(th)
        ftie = ft * jd * bw * math.cos(th)
        # Eq. 4-126, 4-127: Fc - Ft = Fv/sin(th) so Fc = Ft + Fv/sin(th); V = (Fc + Ft) sin(th)
        v_direct = (ftie + (ftie + fv / math.sin(th))) * math.sin(th)
        self.assertAlmostEqual(H.cist_shear_force(av, fsv, jd, bw, ft, th), v_direct, places=6)

    def test_strut_strain_transformation(self):
        e1, e2 = H.strut_strains(0.001, 0.002, 0.004, math.radians(30))
        self.assertAlmostEqual(e1 + e2, 2 * (0.001 * 0.75 + 0.002 * 0.25))
        self.assertGreater(e1, e2)


if __name__ == "__main__":
    unittest.main()
