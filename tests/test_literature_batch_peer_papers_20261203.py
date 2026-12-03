"""Tests for the 2026-12-03 integration batch: fib MC2010, Murugesan 2009, Dehghani-Tobber 2026, Naseri 2024, Kolozvari specimens, NIST TN 2254, Charney 2008.
[REF docs/source/components/sections/fib_mc2010_concrete.py.md]"""
import math

import numpy as np
import pytest

from components.sections import concrete_grade as cg
from components.sections import concrete_murugesan2009 as mu
from components.sections import dehghani_tobber_2026 as dt
from components.sections import fib_mc2010_concrete as fib
from components.sections import kolozvari_validation_specimens as kv
from components.sections import naseri_amini_2024_pnvd as na
from components.sections import rayleigh_damping_charney2008 as ch
from components.sections import sensitivity_nist2254 as ns
from components.sections import verified_source_values as vsv


class TestFibMC2010:
    def test_table_has_17_grades_and_printed_spot_values(self):
        t = fib.table_5_1_8()
        assert len(t) == 17
        assert t["C30"]["Eci"] == pytest.approx(33600.0) and t["C30"]["Ec1"] == pytest.approx(16500.0)
        assert t["C50"]["eps_c1"] == pytest.approx(0.0026) and t["C50"]["eps_c_lim"] == pytest.approx(0.0034)
        assert t["C120"]["k"] == pytest.approx(1.18) and t["C120"]["Eci"] == pytest.approx(50300.0)

    def test_table_internal_consistency_catches_transcription_errors(self):
        for g, r in fib.table_5_1_8().items():
            fcm = fib.fcm_from_fck(r["fck"])
            assert r["k"] == pytest.approx(r["Eci"] / r["Ec1"], abs=0.02), g          # k = Eci/Ec1 (printed to 2 decimals)
            # Ec1 is the secant modulus to the peak: fcm/Ec1 must equal the printed eps_c1 to within about one rounding step of the printed table (0.1 per mille; C60 deviates by 0.105).
            assert abs(fcm / r["Ec1"] - r["eps_c1"]) <= 0.11e-3, g
            assert fib.eci_from_fck(r["fck"]) == pytest.approx(r["Eci"], rel=0.012), g  # Eq. 5.1-20 reproduces the printed Eci

    def test_stress_strain_peak_and_initial_slope(self):
        for g, r in fib.table_5_1_8().items():
            fcm = fib.fcm_from_fck(r["fck"])
            assert fib.grade_stress_strain(g, r["eps_c1"]) == pytest.approx(fcm)
            h = 1e-9
            slope = fib.grade_stress_strain(g, h) / h
            assert slope == pytest.approx(fcm * r["k"] / r["eps_c1"], rel=1e-6)

    def test_eq_5126_not_defined_beyond_limit(self):
        with pytest.raises(ValueError):
            fib.grade_stress_strain("C30", 0.0036)

    def test_fctm_branches_and_continuity(self):
        assert fib.fctm(30.0) == pytest.approx(0.3 * 30.0 ** (2 / 3))
        assert fib.fctm(60.0) == pytest.approx(2.12 * math.log(1 + 0.1 * 68.0))
        assert fib.fctm(50.0) == pytest.approx(fib.fctm(50.0001), rel=2e-3)

    def test_aggregate_products_match_table_5_1_6_and_lightweight(self):
        for agg, prod in (("basalt_dense_limestone", 25800.0), ("quartzite", 21500.0), ("limestone", 19400.0), ("sandstone", 15100.0)):
            assert vsv.value("fib2010.Ec0") * fib.aggregate_factor(agg) == pytest.approx(prod, rel=4e-3)   # the printed products are rounded (0.9 x 21500 = 19350, printed 19400)
        assert fib.lightweight_modulus(30000.0, 2200.0) == pytest.approx(30000.0)
        assert fib.lightweight_modulus(30000.0, 1100.0) == pytest.approx(7500.0)
        with pytest.raises(ValueError):
            fib.aggregate_factor("granite")

    def test_grade_lookup_and_interpolation(self):
        assert fib.grade_for_fck(35.0) == "C35"
        with pytest.raises(ValueError):
            fib.grade_for_fck(33.0)
        assert fib.interpolate(32.5, "eps_c1") == pytest.approx(0.0023)
        with pytest.raises(ValueError):
            fib.interpolate(10.0, "eps_c1")

    def test_concrete_grade_now_reads_the_final_table(self):
        assert cg.MC2010_EPS_C1_PER_MILLE[50.0] == 2.6 and cg.MC2010_EPS_C1_PER_MILLE[45.0] == 2.5
        assert cg.mc2010_eps_c1(30.0) == pytest.approx(0.0023)
        assert cg.mc2010_eps_c1(27.5) == pytest.approx((2.2 + 2.3) / 2 / 1000.0)


class TestMurugesan:
    def test_printed_formulas_at_30_mpa(self):
        assert mu.eps_co(30.0) == pytest.approx(0.0015 + 30 / 70000)
        assert mu.modulus(30.0) == pytest.approx(5000 * math.sqrt(30))
        assert mu.eps_sp(30.0) == pytest.approx(0.009)
        assert mu.fcu(30.0, 1.0) == pytest.approx(12.0) and mu.fcu(30.0, 1.5) == pytest.approx(27.0)
        assert mu.eps_cc(30.0, 1.5) == pytest.approx(mu.eps_co(30.0) * 3.5)

    @pytest.mark.parametrize("build", [lambda: mu.unconfined_params(30.0), lambda: mu.confined_params(30.0, 1.5), mu.timber_compression_params, mu.timber_tension_params])
    def test_curve_shape(self, build):
        p = build()
        assert mu.stress(0.0, p) == 0.0
        assert mu.stress(p["eps_peak"], p) == pytest.approx(p["f_peak"])
        assert mu.stress(p["eps_u"], p) == pytest.approx(p["f_u"])
        assert mu.stress(p["eps_f"], p) == 0.0 and mu.stress(2 * p["eps_f"], p) == 0.0
        h = 1e-10
        assert mu.stress(h, p) / h == pytest.approx(p["E"], rel=1e-4)          # initial tangent is Ec (Eq. 93/94/135)
        eps = np.linspace(1e-6, p["eps_f"] * 0.999, 4000)
        f = np.array([mu.stress(e, p) for e in eps])
        assert np.all(np.diff(f[eps > p["eps_peak"]]) <= 1e-9)                   # descending after the peak

    def test_continuity_at_breakpoints(self):
        for p in (mu.unconfined_params(40.0), mu.confined_params(40.0, 1.3)):
            for e in (p["eps_peak"], p["eps_u"]):
                assert mu.stress(e * (1 - 1e-9), p) == pytest.approx(mu.stress(e * (1 + 1e-9), p), rel=1e-6)

    def test_confined_needs_k_above_one(self):
        with pytest.raises(ValueError):
            mu.confined_params(30.0, 1.0)

    def test_closed_form_inversion_roundtrip(self):
        p = mu.unconfined_params(30.0)
        for br, f in ((1, 20.0), (2, 25.0), (3, 5.0)):
            assert mu.stress(mu.strain_from_stress(f, p, br), p) == pytest.approx(f)
        with pytest.raises(ValueError):
            mu.strain_from_stress(1.0, p, 4)

    def test_stress_block_integrals_match_quadrature(self):
        for p in (mu.unconfined_params(30.0), mu.confined_params(30.0, 1.5), mu.timber_compression_params()):
            for et in (0.5 * p["eps_peak"], p["eps_peak"], 0.5 * (p["eps_peak"] + p["eps_u"]), p["eps_u"], 0.5 * (p["eps_u"] + p["eps_f"])):
                xs = np.linspace(0.0, et / p["eps_peak"], 200001)
                f = np.array([mu.stress(x * p["eps_peak"], p) for x in xs])
                A, M = mu.area_and_moment(et, p)
                assert A == pytest.approx(np.trapezoid(f, xs), rel=1e-7)
                assert M == pytest.approx(np.trapezoid(f * xs, xs), rel=1e-7)

    def test_stress_block_limits(self):
        # linear elastic branch only (tiny strain): triangular block, alpha_beta = 1/2 f/f'c at that strain, beta = 2/3
        p = mu.unconfined_params(30.0)
        sb = mu.stress_block(1e-5, p)
        assert sb["beta"] == pytest.approx(2.0 / 3.0, abs=2e-3)
        assert sb["alpha_beta"] == pytest.approx(0.5 * mu.stress(1e-5, p) / 30.0, rel=2e-3)
        with pytest.raises(ValueError):
            mu.stress_block(0.0, p)

    def test_example_inputs_and_timber_factors(self):
        x = mu.section_3_4_inputs()
        assert x["section"] == {"b": 500.0, "cover": 25.0}
        assert x["concrete"]["eps_sp"] == 0.007 and x["concrete"]["Ec"] == 27000.0
        assert x["timber"]["compression"]["f_peak"] == 50.0 and x["timber"]["tension"]["E"] == 9000.0
        assert x["steel"]["Esh"] == 8000.0 and x["steel"]["db"] == 25.0
        assert mu.timber_stress_block_nominal() == (0.80, 0.67)


class TestDehghaniTobber:
    def test_alpha_f_limits_and_inverse(self):
        assert dt.alpha_f(30e6, 50.0, 0.0, 0.7, 100.0) == 0.0
        assert dt.alpha_f(30e6, 50.0, 1e18, 0.7, 100.0) == pytest.approx(1.0, abs=1e-6)
        ko = dt.ko_from_alpha_f(0.5, 30e6, 50.0, 0.7, 100.0)
        assert dt.alpha_f(30e6, 50.0, ko, 0.7, 100.0) == pytest.approx(0.5)
        with pytest.raises(ValueError):
            dt.ko_from_alpha_f(1.0, 30e6, 50.0, 0.7, 100.0)

    def test_moment_relations(self):
        assert dt.outrigger_yield_moment(1200.0, 4.0) == 300.0
        assert dt.outrigger_yield_moment_from_damper(250.0, 6.0) == 1500.0
        assert dt.damper_yield_force(1500.0, 6.0) == 250.0
        assert dt.wall_base_yield_moment(9000.0, 4.5) == 2000.0
        assert dt.effective_wall_r(9000.0, 2000.0, 1.0) == 4.5
        assert dt.effective_wall_r(100.0, 100.0, 5.6) == 5.6
        assert dt.beta_r(0.01, 0.02) == 0.5
        with pytest.raises(ZeroDivisionError):
            dt.beta_r(1.0, 0.0)

    def test_table_1_reproduces_the_reported_990_prototypes(self):
        assert [len(dt.prototypes(s)) for s in (30, 40, 50, 60, 70)] == [210, 180, 210, 180, 210]
        assert dt.prototype_count() == dt.reported_counts()["prototypes"] == 990
        c = dt.reported_counts()
        assert c["time_histories"] == 2 * c["prototypes"] * c["ground_motions"] == 45540
        assert dt.table_1(40)["r_otg_is_multiple_of_rw"] and dt.table_1(40)["hysteresis"] == ("A", "C")
        assert dt.table_1(30)["r_otg"] == (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0)
        with pytest.raises(ValueError):
            dt.table_1(25)

    def test_constants(self):
        assert dt.recommended_rotg_range() == (2.0, 4.0)
        assert dt.code_r_factors() == {"nbc2020": 5.6, "asce7_22": 6.0}
        assert dt.spectral_matching_range(2.0, 10.0) == pytest.approx((0.4, 15.0))


class TestNaseri2024:
    def test_table_7(self):
        s = na.pnvd_specs(60)
        assert s["alpha"] == 0.5 and s["total_damping"] == 0.20 and s["Cd_as_printed"] == 91482479.0
        assert na.damper_force(2.0, 100.0, 0.5) == pytest.approx(100 * 2.0 ** 0.5) and na.damper_force(-2.0, 100.0, 0.5) < 0
        assert na.site_spectrum()["Ts"] == 0.77 and na.record_criteria()["vs30"] == (183.0, 366.0)
        with pytest.raises(ValueError):
            na.pnvd_specs(40)

    def test_abstract_and_text_disagree_and_that_is_recorded(self):
        m = dict(na.abstract_vs_text())
        assert m[27.4] == [("acc", 50, "diagonal")] and m[64.98] == [("acc", 60, "vertical")]
        assert all(m[a] == [] for a in (25.56, 74.05, 36.88, 40.63))      # no body-text maximum matches these four abstract values
        assert na.text_reductions()[("drift", 60, "vertical")] == 76.31


class TestKolozvariSpecimens:
    def test_u_walls(self):
        a, d = kv.u_wall("TUA"), kv.u_wall("TUD")
        assert a["tw_mm"] == 150.0 and a["fc_mpa"] == 77.9 and d["axial_ratio"] == 0.15 and d["rho_h_web"] == pytest.approx(0.0057)
        assert a["flange_width_mm"] == 1050.0 and a["shear_span"] == {"NS": 2.81, "EW": 2.58}
        with pytest.raises(ValueError):
            kv.u_wall("TUE")

    def test_c_and_box_walls_and_convergence(self):
        assert kv.c_wall_tuc()["fc_mpa"] == 42.0
        b = kv.box_wall("SD-06-45")
        assert b["hw_mm"] == 700.0 and b["lw_mm"] == 1500.0 and b["fc_mpa"] == 33.2 and b["loading_deg"] == 45
        assert kv.box_wall("SD-06-00")["fc_mpa"] == 30.7
        r = kv.convergence_report()
        assert r["steps"] == 2636 and r["rates"]["E-SFI-MVLEM-3D"] > r["rates"]["SFI-MVLEM"]
        with pytest.raises(ValueError):
            kv.box_wall("SD-07")


class TestNist2254:
    def test_oat_and_nominal_range(self):
        cases = ns.oat_cases([10.0, 2.0])
        assert cases[0][1][0] == pytest.approx(8.0) and cases[0][2][0] == pytest.approx(12.0) and cases[1][2][1] == pytest.approx(2.4)
        std = ns.oat_cases([10.0], mode="std", stds=[0.5])
        assert std[0][1][0] == pytest.approx(9.5)
        with pytest.raises(ValueError):
            ns.oat_cases([1.0], mode="std")
        r = ns.oat_responses(lambda x: x[0] ** 2 * x[1], [2.0, 3.0])
        assert ns.nominal_range_sensitivity(r[0][1], r[0][2]) == pytest.approx((17.28 - 7.68) / 17.28)
        with pytest.raises(ZeroDivisionError):
            ns.nominal_range_sensitivity(0.0, 0.0)

    def test_local_sensitivity_of_power_law_is_the_exponent(self):
        x0, y = 2.0, lambda x: x ** 3
        assert ns.normalized_local_sensitivity(y(2.0 + 1e-6), y(2.0 - 1e-6), y(x0), 2.0 + 1e-6, 2.0 - 1e-6, x0) == pytest.approx(3.0, rel=1e-6)

    def test_rdr_importance_and_uniform(self):
        assert ns.relative_deviation_ratio(0.3, 0.1) == pytest.approx(3.0)
        rng = np.random.default_rng(1)
        x = rng.normal(10, 1, 20000)
        assert ns.importance_index(x, 3.0 * x) == pytest.approx(1.0 / 9.0, rel=1e-9)
        xl = np.exp(rng.normal(0, 0.2, 20000))
        assert ns.importance_index(xl, xl ** 2, log_transform=True) == pytest.approx(0.25, rel=1e-9)
        lo, hi = ns.uniform_bounds(10.0, 1.0)
        assert (hi - lo) ** 2 / 12.0 == pytest.approx(1.0)                      # a uniform of that width has variance sigma^2
        assert ns.importance_factor_points(5.0, 0.5) == (3.0, 4.0, 5.0, 6.0, 7.0)
        assert ns.first_importance_factor(7.0, 3.0, 6.0, 4.0, 0.5) == pytest.approx(2.0 * 0.5 * 2.0)

    def test_fosm_log_exact_for_linear_log_model(self):
        mu_, sg = np.log([2.0, 3.0]), [0.1, 0.2]
        m, s, g = ns.fosm_log(lambda v: 2.0 * v[0] + v[1], mu_, sg)
        assert m == pytest.approx(2 * math.log(2) + math.log(3)) and s == pytest.approx(math.hypot(0.2, 0.2)) and np.allclose(g, [2.0, 1.0])
        rho = np.array([[1.0, 1.0], [1.0, 1.0]])
        assert ns.fosm_log(lambda v: 2.0 * v[0] + v[1], mu_, sg, rho)[1] == pytest.approx(0.2 + 0.2)


class TestCharney2008:
    def test_printed_example_is_self_consistent(self):
        e = ch.charney_example()
        assert e["a0"] * e["mass"] == pytest.approx(e["c_mass"], abs=0.1) and e["a1"] * e["k_stiffness"] == pytest.approx(e["c_stiff"], abs=0.5)
        s = 2 * e["xi"] / e["a1"]
        p = e["a0"] * s / (2 * e["xi"])
        d = math.sqrt(s * s - 4 * p)
        w1, w3 = (s - d) / 2, (s + d) / 2
        a0, a1 = ch.rayleigh_coefficients(e["xi"], e["xi"], w1, w3)
        assert a0 == pytest.approx(0.183) and a1 == pytest.approx(0.00128)
        assert ch.damping_ratio(w1, a0, a1) == pytest.approx(0.02) and ch.damping_ratio(w3, a0, a1) == pytest.approx(0.02)
        assert ch.damping_ratio(math.sqrt(w1 * w3), a0, a1) < 0.02            # ratio dips between the two fitted frequencies

    def test_two_ratio_solution_and_errors(self):
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.05, 5.0, 20.0)
        assert ch.damping_ratio(5.0, a0, a1) == pytest.approx(0.02) and ch.damping_ratio(20.0, a0, a1) == pytest.approx(0.05)
        with pytest.raises(ValueError):
            ch.rayleigh_coefficients(0.02, 0.02, 5.0, 5.0)

    def _shear_building(self, k_scale=1.0):
        m = np.diag([2.0, 2.0, 2.0])
        k = 5000.0 * np.array([[2.0, -1.0, 0.0], [-1.0, 2.0, -1.0], [0.0, -1.0, 1.0]])
        return m, k, k_scale * k

    def test_modal_strain_energy_is_exact_for_classical_damping(self):
        m, k0, _ = self._shear_building()
        w, phi = ch.frequencies_and_modes(m, k0)
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.02, w[0], w[2])
        c = ch.damping_matrix(m, k0, a0, a1)
        for j in range(3):
            assert ch.modal_strain_energy_ratio(phi[:, j], c, m, w[j]) == pytest.approx(ch.damping_ratio(w[j], a0, a1))

    def test_approaches_under_uniform_softening(self):
        m, k0, kt = self._shear_building(0.5)
        r = ch.approach_damping_ratios(m, k0, kt, (0, 2), 0.02)
        w0, _ = ch.frequencies_and_modes(m, k0)
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.02, w0[0], w0[2])
        wt, _ = ch.frequencies_and_modes(m, kt)
        for q in range(3):
            assert r["B"][q] == pytest.approx(ch.damping_ratio(wt[q], a0, a1))               # B lies on the original curve at the tangent frequencies
            assert r["A"][q] == pytest.approx(0.02 * 0 + (a0 + a1 * w0[q] ** 2) / (2 * wt[q]))  # A: damping force kept at initial stiffness, so ratio rises as w falls
            assert r["A"][q] > r["B"][q]
        assert r["C"][0] == pytest.approx(0.02) and r["C"][2] == pytest.approx(0.02)         # C restores the target ratios exactly
