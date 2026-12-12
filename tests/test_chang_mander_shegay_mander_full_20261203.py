"""Self-consistency of the L060 damage/dynamic/cyclic/shear relations and the L073, L032 data additions. [REF L060, L073, L032] Comparison only."""
import pytest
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


from components.sections import steel_cyclic_chang_mander_1994 as SC


class ChangManderSteelCyclic(unittest.TestCase):
    def test_mp_solver_hits_start_target_and_slopes(self):
        e0, f0, E0 = 0.0, 0.0, 200000.0
        for r in (2.0, 5.0, 15.0):
            q, fch, ru = SC.mp_parameters(e0, f0, E0, 0.01, 350.0, 2000.0, r)
            self.assertAlmostEqual(SC.mp_stress(0.01, e0, f0, E0, q, ru, fch), 350.0, places=6)
            self.assertAlmostEqual(SC.mp_tangent(0.01, e0, f0, E0, q, ru, fch), 2000.0, places=4)
            self.assertAlmostEqual(SC.mp_tangent(1e-10, e0, f0, E0, q, ru, fch), E0, delta=E0 * 1e-4)

    def test_mp_r_below_rmin_is_raised(self):
        _, _, ru = SC.mp_parameters(0.0, 0.0, 200000.0, 0.01, 350.0, 2000.0, 0.05)
        self.assertAlmostEqual(ru, (2000.0 - 35000.0) / (35000.0 - 200000.0) + 0.01)

    def test_limiting_case_hits_target(self):
        f = lambda x: SC.limiting_case_stress(x, 0.0, 0.0, 200000.0, 0.01, 350.0, 2000.0)
        self.assertAlmostEqual(f(0.01), 350.0, places=9)

    def test_envelope_and_monotonic_agree(self):
        es, fy, esh, esu, fsu, Esh = 200000.0, 420.0, 0.01, 0.1, 620.0, 5000.0
        for eps in (0.001, 0.0015, 0.005, 0.03, 0.08, 0.1):
            m = SC.monotonic_stress(eps, es, fy, esh, esu, fsu, Esh)
            e = SC.envelope_stress(eps, es, fy, esh, esu, fsu, Esh)
            self.assertAlmostEqual(m, e, delta=max(1.0, 0.01 * m), msg=eps)
        self.assertAlmostEqual(SC.envelope_stress(esu, es, fy, esh, esu, fsu, Esh), fsu, places=6)

    def test_envelope_tangent_matches_numerical_slope(self):
        es, fy, esh, esu, fsu, Esh = 200000.0, 420.0, 0.01, 0.1, 620.0, 5000.0
        for eps in (0.0005, 0.03, 0.07):
            h = 1e-7
            num = (SC.envelope_stress(eps + h, es, fy, esh, esu, fsu, Esh) - SC.envelope_stress(eps - h, es, fy, esh, esu, fsu, Esh)) / (2 * h)
            self.assertAlmostEqual(SC.envelope_tangent(eps, es, fy, esh, esu, fsu, Esh), num, delta=0.01 * abs(num) + 1.0)

    def test_amplitude_relations(self):
        self.assertAlmostEqual(SC.initial_modulus_unloading(200000.0, 0.01), 0.97 * 200000.0)
        self.assertAlmostEqual(SC.initial_modulus_loading(200000.0, 0.01), 0.99 * 200000.0)
        self.assertAlmostEqual(SC.r_unloading(420.0, 200000.0, 0.01), 16 * (420.0 / 200000.0) ** (1 / 3) * 0.9)
        self.assertAlmostEqual(SC.r_loading(420.0, 200000.0, 0.01), 20 * (420.0 / 200000.0) ** (1 / 3) * 0.8)

    def test_reversal_helpers(self):
        self.assertAlmostEqual(SC.k_rev(0.0, 0.002), 1.0)
        self.assertLess(SC.k_rev(0.05, 0.002), 1.0)
        pr, emin = SC.plateau_reversal_min_strain(0.002, 0.01, 0.006)
        self.assertAlmostEqual(pr, 0.5)
        self.assertAlmostEqual(emin, 0.006)
        self.assertAlmostEqual(SC.plateau_reversal_target_slope(200000.0, 5000.0, 0.0), 200000.0)
        self.assertAlmostEqual(SC.plateau_reversal_target_slope(200000.0, 5000.0, 1.0), 5000.0)
        self.assertEqual(SC.returning_strain_increment(0.01, 0.0, 420.0, 200000.0), 420.0 / (3 * 200000.0))
        self.assertEqual(SC.returning_strain_increment(0.001, 0.0, 420.0, 200000.0), 0.0)

    def test_modified_start_strain_extremes(self):
        self.assertAlmostEqual(SC.modified_start_strain(0.002, 0.002, 0.01, 0.008), 0.008)   # reversal at start of return: unchanged
        self.assertAlmostEqual(SC.modified_start_strain(0.01, 0.002, 0.01, 0.008), 0.01)     # at the end: target strain

    def test_degradation(self):
        self.assertAlmostEqual(SC.degradation_m(1.0), 2.0)
        self.assertGreater(SC.degradation_m(0.8), 1.0)
        k = SC.degradation_k(1.0, 420.0, 200000.0, 0.02, 420.0)
        self.assertLess(k, 1.0)
        self.assertAlmostEqual(SC.degradation_k(1.0, 420.0, 200000.0, 0.0021, 420.0), 1.0)
        self.assertAlmostEqual(SC.update_scale(0.9, 0.95), 0.855)


from components.sections import concrete_cyclic_rules_chang_mander_1994 as CR


class ChangManderConcreteRules(unittest.TestCase):
    def setUp(self):
        self.ec = C.initial_modulus(30.0)
        self.e0 = C.strain_at_peak(30.0)
        self.r = C.tsai_r(30.0)
        self.n = self.ec * self.e0 / 30.0

    def test_tsai_functions_at_peak(self):
        self.assertAlmostEqual(CR.tsai_y(1.0, self.n, self.r), 1.0)
        self.assertAlmostEqual(CR.tsai_z(1.0, self.n, self.r), 0.0)
        self.assertAlmostEqual(CR.tsai_D(1.0, self.n, 1.0 + 1e-13), CR.tsai_D(1.0, self.n, 1.0), places=6)
        # z is the derivative of y/n... dy/dx = n z
        h = 1e-6
        x = 0.4
        self.assertAlmostEqual((CR.tsai_y(x + h, self.n, self.r) - CR.tsai_y(x - h, self.n, self.r)) / (2 * h), self.n * CR.tsai_z(x, self.n, self.r), places=5)

    def test_envelope_matches_tsai_stress_and_is_continuous_at_spall_line(self):
        f, e = CR.compression_envelope(-0.0015, self.ec, -self.e0, -30.0, self.r, 2.0)
        self.assertAlmostEqual(f, C.tsai_stress(0.0015, 30.0), delta=1e-6)
        x_cr = 2.0
        x_sp = CR.spalling_strain_ratio(x_cr, self.n, self.r)
        self.assertGreater(x_sp, x_cr)
        a = CR.compression_envelope(-(x_cr - 1e-9) * self.e0, self.ec, -self.e0, -30.0, self.r, x_cr)
        b = CR.compression_envelope(-(x_cr + 1e-9) * self.e0, self.ec, -self.e0, -30.0, self.r, x_cr)
        self.assertAlmostEqual(a[0], b[0], places=4)
        self.assertAlmostEqual(a[1], b[1], places=1)
        self.assertEqual(CR.compression_envelope(-(x_sp + 0.01) * self.e0, self.ec, -self.e0, -30.0, self.r, x_cr), (0.0, 0.0))
        self.assertAlmostEqual(CR.compression_envelope(-(x_sp - 1e-9) * self.e0, self.ec, -self.e0, -30.0, self.r, x_cr)[0], 0.0, places=3)

    def test_tension_envelope_shift(self):
        ft, et = 2.5, 0.0001
        f0, _ = CR.tension_envelope(0.00005, 0.0, self.ec, et, ft, self.r, 2.0)
        f1, _ = CR.tension_envelope(0.00105, 0.001, self.ec, et, ft, self.r, 2.0)
        self.assertAlmostEqual(f0, f1, places=9)

    def test_segments_pass_through_end_points_and_connect(self):
        un = (-0.004, -30.0)
        u = C.compression_unloading(0.004, 30.0, 0.002, self.ec)
        pl = (-u["e_pl"], u["E_pl"])
        s3 = CR.rule_3(un, pl, self.ec)
        self.assertAlmostEqual(s3.stress(un[0]), un[1])
        self.assertAlmostEqual(s3.stress(pl[0]), 0.0, places=9)
        new_t = (0.0002, 2.0, 15000.0)
        s9 = CR.rule_9(pl, new_t)
        self.assertAlmostEqual(s9.stress(new_t[0]), 2.0, places=9)
        self.assertEqual((s3.e_f, s3.f_f, s3.E_f), (s9.e_i, s9.f_i, s9.E_i))
        s8 = CR.rule_8(new_t, (0.0004, 1.5, 9000.0))
        self.assertAlmostEqual(s8.stress(0.0004), 1.5, places=9)
        s14 = CR.rule_14(0.0002, 0.0, self.ec, CR.rule_14_target(0.0005, 3.0, 20000.0))
        self.assertEqual(s14.f_f, 0.0)
        s13 = CR.rule_13(0.0003, (-0.004, -27.0, 18000.0))
        self.assertAlmostEqual(s13.stress(-0.004), -27.0, places=9)

    def test_modified_new_point_extremes(self):
        c = CR.modified_rule_new_point(-0.004, -30.0, -2.0, -0.002, -0.0025, -0.0008, -10.0)
        ratio = 0.002 / 0.0015
        self.assertAlmostEqual(c["f_new"], -30.0 + 2.0 * ratio)
        self.assertAlmostEqual(c["e_re"], -0.004 - 0.0008 * ratio)
        # reversal at the plastic strain itself (e_ro = e_pl): ratio 1 gives the unmodified f_new and e_re
        d = CR.modified_rule_new_point(-0.004, -30.0, -2.0, -0.0025, -0.0025, -0.0008, 0.0)
        self.assertAlmostEqual(d["f_new"], -28.0)
        self.assertAlmostEqual(d["e_re"], -0.0048)

    def test_rule_11_point_b_proportion(self):
        eb = CR.rule_11_target(0.0, -0.002, 0.002, -0.004, 0.0005)
        self.assertAlmostEqual(eb, -0.004 + 0.5 * (0.004 + 0.0005))

    def test_tension_origin_shift(self):
        e_o, e_un, d = CR.tension_origin_shift(-0.002, 20000.0, 4000.0, 2.0, 1.2, 0.0001)
        self.assertAlmostEqual(d, 2 * 2.0 / 24000.0)
        self.assertAlmostEqual(e_un, 1.2 * 0.0001 + e_o)
        self.assertAlmostEqual(CR.tension_ductility(e_un, e_o, 0.0001), 1.2)


class ChangManderFlexureShear(unittest.TestCase):
    def test_discrete_flexure_matches_linear_closed_form(self):
        ei, L = 5.0e4, 3.0
        ms = [10.0 * j for j in range(1, 11)]
        ph = [m / ei for m in ms]
        self.assertAlmostEqual(H.flexural_deflection_discrete(ms, ph, L), ms[-1] * L ** 2 / (3 * ei), places=9)

    def test_effective_stiffness_roundtrip(self):
        ei = H.effective_flexural_stiffness(100.0, 3.0, 0.004)
        self.assertAlmostEqual(H.elastic_flexural_deflection(100.0, 3.0, ei), 0.004)

    def test_plastic_chain(self):
        lpc = H.plastic_curvature_length(3.0, 100.0, 125.0)
        self.assertAlmostEqual(lpc, 0.6)
        th = H.plastic_rotation(0.01, lpc, H.yield_penetration_length_mm(20.0) / 1000.0)
        self.assertAlmostEqual(th, 0.01 * (0.2 + 32.0 * math.sqrt(20.0) / 1000.0))
        self.assertAlmostEqual(H.plastic_deflection(th, 3.0, lpc), th * (3.0 - 0.15))

    def test_park_paulay_forms_agree_at_90_degrees(self):
        for th in (math.radians(30), math.radians(45), math.radians(60)):
            a = H.cracked_shear_stiffness_park_paulay(0.004, th, 200000.0, 25000.0, 300.0, 500.0)
            b = H.cracked_shear_stiffness_90(0.004, th, 200000.0, 25000.0, 300.0, 500.0)
            self.assertAlmostEqual(a / b, 1.0, places=10)
        self.assertAlmostEqual(H.hoop_volumetric_ratio(157.0, 100.0, 300.0), 157.0 / 30000.0)

    def test_zone_sums_reduce_to_uniform_stiffness(self):
        k = 1.0e5
        v, L = 50.0, 2.0
        self.assertAlmostEqual(H.elastic_shear_deflection_cracked_in_hinge(v, L, 30.0, 100.0, k, k), v * L / k)
        self.assertAlmostEqual(H.elastic_shear_deflection_cracked_beyond_hinge(v, L, 0.5, 30.0, 100.0, k, k, k), v * L / k)
        self.assertAlmostEqual(H.uncracked_zone_length(L, 30.0, 100.0) + H.cracked_zone_length(L, H.uncracked_zone_length(L, 30.0, 100.0)), L)


class TsaiRegression(unittest.TestCase):
    def test_limit_at_r_equal_one_matches_report_and_unloading_helper(self):
        fc = 15.08
        self.assertAlmostEqual(C.tsai_r(fc), 1.0)
        eps_c, n = C.strain_at_peak(fc), C.tsai_n(fc)
        for x in (.3, 1.0, 2.5):
            expected = fc * n * x / (1.0 + x * (n - 1.0 + math.log(x)))
            for r in (None, 1.0, 1.0 - 1e-10, 1.0 + 1e-10):
                self.assertAlmostEqual(C.tsai_stress(x * eps_c, fc, r=r), expected, places=8)
            self.assertAlmostEqual(fc * CR.tsai_y(x, n, 1.0), expected)
        self.assertEqual(C.tsai_stress(0.0, fc, r=1.0), 0.0)
        self.assertEqual(CR.tsai_z(0.0, n, 1.0), 1.0)

    def test_tsai_never_exceeds_peak_and_has_zero_slope_there(self):
        for fc in (20.0, 30.0, 50.0):
            e0 = C.strain_at_peak(fc)
            vals = [C.tsai_stress(e0 * x / 100.0, fc) for x in range(1, 400)]
            self.assertLessEqual(max(vals), fc + 1e-9)
            h = 1e-6 * e0
            self.assertAlmostEqual((C.tsai_stress(e0 + h, fc) - C.tsai_stress(e0 - h, fc)) / (2 * h), 0.0, delta=1e-3 * C.initial_modulus(fc))
            # initial slope equals Ec (Eq. 3-17 / 3-128)
            self.assertAlmostEqual(C.tsai_stress(1e-8, fc) / 1e-8, C.initial_modulus(fc), delta=1e-3 * C.initial_modulus(fc))


class ChangManderCistProcedure(unittest.TestCase):
    def test_shear_with_pdelta_reduces_to_simple_and_closes(self):
        self.assertAlmostEqual(H.shear_force_with_pdelta(100.0, 2.0, 0.0, 0.01), 50.0)
        self.assertAlmostEqual(H.shear_force_no_pdelta(100.0, 2.0), 50.0)
        v = H.shear_force_with_pdelta(100.0, 2.0, -300.0, 0.02, 1.0, 0.5)
        m = H.moment_with_pdelta(v, 2.0, -300.0, 0.02)
        self.assertAlmostEqual(H.shear_force_with_pdelta(m, 2.0, -300.0, 0.02, 1.0, 0.0), (m + (-300.0) * 0.02) / 2.0)

    def test_average_strain_profile_is_continuous(self):
        l_cr, l_y, e_o, e_oy, e_ocr = 1.0, 0.4, 0.004, 0.002, 0.0005
        a = H.average_longitudinal_strain_yielded(e_o, e_oy, e_ocr, l_y - 1e-12, l_y, l_cr)
        b = H.average_longitudinal_strain_yielded(e_o, e_oy, e_ocr, l_y + 1e-12, l_y, l_cr)
        self.assertAlmostEqual(a, b, places=9)
        self.assertAlmostEqual(H.average_longitudinal_strain_yielded(e_o, e_oy, e_ocr, 0.0, l_y, l_cr), e_o)
        self.assertAlmostEqual(H.average_longitudinal_strain_yielded(e_o, e_oy, e_ocr, l_cr, l_y, l_cr), e_ocr)
        self.assertAlmostEqual(H.average_longitudinal_strain_elastic(e_o, e_ocr, l_cr, l_cr), e_ocr)
        self.assertAlmostEqual(H.yield_zone_length(3.0, 100.0, 125.0), 0.6)
        self.assertAlmostEqual(H.average_strain_distance(1.0, 0.4, math.radians(45)), 0.2)

    def test_equilibrium_and_shear_from_struts(self):
        th = math.radians(40)
        ft = H.strut_force(1.5, 400.0, 250.0, th)
        fc = H.strut_force(-12.0, 400.0, 250.0, th)
        fv = -(ft + fc) * math.sin(th) * 1.0
        self.assertAlmostEqual(H.cist_equilibrium_residual(fv, ft / 2, ft / 2, fc / 2, fc / 2, th), 0.0, places=9)
        self.assertAlmostEqual(H.cist_shear_from_struts(ft / 2, ft / 2, fc / 2, fc / 2, th), (ft - fc) * math.sin(th))
        self.assertAlmostEqual(H.hoop_force(100.0, 300.0, 400.0, 100.0, math.radians(45)), 100.0 * 300.0 * 4.0)

    def test_crack_angle_modes(self):
        # balanced steels, light: mode 1 at 45 degrees
        r = H.crack_angle_limit_analysis(0.02, 400.0, 0.02, 400.0, 30.0, 400.0, 800.0)
        self.assertEqual(r["mode"], 1)
        self.assertAlmostEqual(r["theta"], math.radians(45))
        self.assertAlmostEqual(r["tau_u"], 0.02 * 400.0)
        # heavy transverse steel: concrete crushes in the weak direction (mode 2), tau_u = sqrt((f'c - rho fyv) rho fyv) <= f'c/2
        r2 = H.crack_angle_limit_analysis(0.05, 400.0, 0.05, 400.0, 30.0, 400.0, 800.0)
        self.assertEqual(r2["mode"], 2)
        self.assertAlmostEqual(r2["tau_u"], math.sqrt(10.0 * 20.0))
        self.assertAlmostEqual(r2["theta"], max(math.asin(math.sqrt(20.0 / 30.0)), math.atan(400.0 / 1600.0)))
        self.assertLessEqual(r2["tau_u"], 15.0)
        # minimum angle from the rocking limit
        r3 = H.crack_angle_limit_analysis(0.04, 400.0, 0.001, 300.0, 30.0, 400.0, 800.0)
        self.assertGreaterEqual(r3["theta"], math.atan(400.0 / 1600.0))
        self.assertAlmostEqual(H.total_deflection(1.0, 2.0, 3.0, 4.0), 10.0)


class SteelRCap(unittest.TestCase):
    def test_r_is_capped_and_curve_still_hits_target(self):
        from components.sections import steel_cyclic_chang_mander_1994 as SC
        q, fch, r = SC.mp_parameters(0.0, 0.0, 200000.0, 0.01, 450.0, 2000.0, 60.0)
        self.assertLessEqual(r, 25.0 + 1e-9)
        self.assertTrue(0.0 <= q < 1.0)


class TestEq2111UnitSafety(unittest.TestCase):
    """L060 Eq. 2-111: the page prints 10^-6 coefficients and no unit for fy; only psi gives a non-negligible fy term."""

    def test_mpa_wrapper_matches_psi_form(self):
        from components.sections import steel_damage_chang_mander_1994 as S
        fy_mpa = 413.685  # 60 ksi
        a = S.yield_strength_rate_ratio_mpa(fy_mpa, 0.01)
        b = S.yield_strength_rate_ratio(fy_mpa * 145.0377, 0.01)
        self.assertAlmostEqual(a, b, places=9)

    def test_wrong_unit_would_be_negligible(self):
        from components.sections import steel_damage_chang_mander_1994 as S
        # feeding MPa directly removes the fy dependence: ratio is the fy-independent constant form
        raw = S.yield_strength_rate_ratio(413.685, 0.01)
        right = S.yield_strength_rate_ratio_mpa(413.685, 0.01)
        self.assertGreater(abs(raw - right), 0.01)


class TestShegayTable5Usage:
    def test_accuracy_statistics_are_read_from_the_register(self):
        from components.sections import wall_deformation_capacity as W
        a = W.shegay_prediction_accuracy("proposed_assessment", "ductile")
        assert a == {"mean_accuracy": 1.1, "cov_percent": 27.0, "under_predicted_percent": 41.0}
        assert W.shegay_prediction_accuracy("asce41", "nominally_limited")["mean_accuracy"] == 1.7

    def test_expected_experimental_ductility_scales_by_mean_accuracy(self):
        from components.sections import wall_deformation_capacity as W
        assert W.expected_experimental_kd(10.0, "nzs3101", "ductile") == pytest.approx(12.0)

    def test_unknown_method_or_detailing_is_refused(self):
        from components.sections import wall_deformation_capacity as W
        with pytest.raises(ValueError):
            W.shegay_prediction_accuracy("unknown", "ductile")
        with pytest.raises(ValueError):
            W.shegay_prediction_accuracy("asce41", "weird")

    def test_proposed_design_is_less_conservative_for_ductile_walls_than_nz_assessment(self):
        from components.sections import wall_deformation_capacity as W
        assert W.shegay_prediction_accuracy("proposed_design", "ductile")["mean_accuracy"] < W.shegay_prediction_accuracy("nz_assessment", "ductile")["mean_accuracy"]
