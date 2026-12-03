"""Tests for the RC-COLA section/column procedure (L060 Sec. 4.2 and 4.4). Linear materials give closed forms to compare against."""
import math
import pytest
from components.sections import column_rc_cola_chang_mander_1994 as K

EC, ES = 25000.0, 200000.0
B, H = 300.0, 500.0
AS = 2 * 600.0
FIBERS = [(-250.0 + (i * 50.0), 25.0) for i in range(10)]    # (y_start, half-height dy)


def conc(e):
    return EC * e, EC


def steel(e):
    return ES * e, ES


def sec(e0, phi, y0=0.0):
    return K.section_response(e0, phi, y0, FIBERS, B, B, conc, [(-200.0, 600.0), (200.0, 600.0)], steel)


def test_axial_stiffness_matches_closed_form():
    r = sec(1e-4, 0.0)
    ea = EC * B * H + (ES - EC) * AS
    assert r["EA"] == pytest.approx(ea, rel=1e-12)
    assert r["P"] == pytest.approx(ea * 1e-4, rel=1e-12)
    assert r["M"] == pytest.approx(0.0, abs=1e-6)


def test_flexural_rigidity_matches_closed_form():
    r = sec(0.0, 1e-5)
    ei = EC * B * H ** 3 / 12.0 + (ES - EC) * AS * 200.0 ** 2
    assert r["EI"] == pytest.approx(ei, rel=1e-9)
    assert r["M"] == pytest.approx(ei * 1e-5, rel=1e-9)
    assert r["P"] == pytest.approx(0.0, abs=1e-6)


def test_origin_shift_changes_moment_by_y0_p():
    a, b = sec(2e-4, 3e-6, 0.0), sec(2e-4 + 3e-6 * 40.0, 3e-6, 40.0)
    assert a["P"] == pytest.approx(b["P"], rel=1e-9)
    assert a["M"] - 40.0 * a["P"] == pytest.approx(b["M"], rel=1e-9)


def test_tangent_stiffness_matches_finite_difference():
    e0, phi, h = 3e-4, 4e-6, 1e-9
    r = sec(e0, phi)
    dp = (sec(e0 + h, phi)["P"] - sec(e0 - h, phi)["P"]) / (2 * h)
    dm = (sec(e0, phi + h * 1e-3)["M"] - sec(e0, phi - h * 1e-3)["M"]) / (2 * h * 1e-3)
    assert r["EA"] == pytest.approx(dp, rel=1e-6)
    assert r["EI"] == pytest.approx(dm, rel=1e-6)


def test_newton_raphson_recovers_strain_and_curvature():
    t = sec(2e-4, 5e-6)
    e0, phi, n = K.newton_section(lambda a, b: sec(a, b), t["P"], t["M"])
    assert e0 == pytest.approx(2e-4, rel=1e-8) and phi == pytest.approx(5e-6, rel=1e-8) and n <= 3


def test_secant_converges_and_regula_falsi_brackets():
    x, info = K.solve_secant_regula_falsi(lambda v: v ** 3 - 2.0, 0.5, 1.5, tol=1e-12)
    assert x == pytest.approx(2.0 ** (1 / 3), rel=1e-10) and info["bracketed"]


def test_solver_returns_best_solution_if_tolerance_unreachable():
    x, info = K.solve_secant_regula_falsi(lambda v: v + 1.0 + 0.0 * v if v > 0 else v + 1.0, 0.0, 1.0, tol=1e-30, max_iter=20)
    assert info["iterations"] <= 20


def test_solver_brackets_when_secant_start_fails():
    f = lambda v: math.tanh(5.0 * (v - 3.0))
    x, info = K.solve_secant_regula_falsi(f, 0.0, 0.1, tol=1e-10, max_step=1.0)
    assert x == pytest.approx(3.0, abs=1e-8)


def test_centroidal_strain_for_given_curvature_and_axial_load():
    t = sec(2e-4, 5e-6)
    e0, info = K.solve_centroidal_strain(lambda e: sec(e, 5e-6)["P"], t["P"])
    assert e0 == pytest.approx(2e-4, rel=1e-8)


def test_deflection_from_moment_curvature_is_ml2_over_3ei():
    ei, L, M = 4e13, 3000.0, 1e8
    Ms = [M * k / 20 for k in range(21)]
    phis = [m / ei for m in Ms]
    assert K.deflection_from_moment_curvature(Ms, phis, L) == pytest.approx(M * L ** 2 / (3 * ei), rel=1e-9)


def test_plastic_hinge_formulas():
    assert K.plastic_length(3000.0, 300.0, 400.0) == pytest.approx(3000.0 - 3000.0 * 0.75)
    assert K.yield_penetration_length_mm(16.0) == pytest.approx(128.0)
    th = K.plastic_rotation(2e-5, 500.0, 128.0)
    assert th == pytest.approx(2e-5 * (500.0 / 3 + 128.0))
    assert K.plastic_deflection(th, 3000.0, 500.0) == pytest.approx(th * (3000.0 - 125.0))


def test_elastic_flexure_uses_effective_stiffness():
    eff = K.effective_stiffness(2e8, 3000.0, 12.0)
    assert eff == pytest.approx(2e8 * 3000.0 ** 2 / (3 * 12.0))
    assert K.elastic_flexural_deflection(1e8, 3000.0, eff) == pytest.approx(1e8 * 3000.0 ** 2 / (3 * eff))


def test_elastic_shear_deflection():
    k = K.shear_stiffness(EC, 1.5e5, 1.2)
    assert k == pytest.approx(0.4 * EC * 1.5e5 / 1.2)
    assert K.elastic_shear_deflection(5e4, 3000.0, k) == pytest.approx(5e4 * 3000.0 / k)


def test_shear_force_with_and_without_p_delta():
    assert K.shear_force(1e8, 3000.0) == pytest.approx(1e8 / 3000.0)
    v = K.shear_force(1e8, 3000.0, p=-1e5, delta=20.0, beta=1.0, alpha=0.0)
    assert v == pytest.approx((1e8 + 1.0 * -1e5 * 20.0) / 3000.0)
    assert K.shear_force(1e8, 3000.0, p=1e5, delta=20.0, beta=1.0, alpha=0.5) == pytest.approx((1e8 + 1e5 * 20.0) / (3000.0 + 0.5 * 20.0))


def test_strut_and_tie_strains_at_45_degrees_without_shear_distortion():
    e1, e2 = K.strut_tie_strains(2e-3, 1e-3, 0.0, math.radians(45.0))
    assert e1 == pytest.approx(1.5e-3) and e2 == pytest.approx(1.5e-3)


def test_shear_strain_splits_tie_and_strut():
    e1, e2 = K.strut_tie_strains(0.0, 0.0, 1e-3, math.radians(45.0))
    assert e1 == pytest.approx(0.5e-3) and e2 == pytest.approx(-0.5e-3)


def test_cist_equilibrium_and_shear_force_signs():
    th = math.radians(45.0)
    forces = K.cist_forces(0.0, 0.0, 1e-3, th, lambda e: 1000.0 * e, lambda e: 1000.0 * e, 1e5, 1e5, 150.0)
    assert forces["F_v"] == pytest.approx(0.0, abs=1e-12)
    assert forces["V"] == pytest.approx((forces["F_cc1"] + forces["F_co1"] - forces["F_cc2"] - forces["F_co2"]) * math.sin(th))


def test_solve_transverse_strain_satisfies_equilibrium():
    th = math.radians(40.0)
    fcc = lambda e: 20000.0 * e
    fco = lambda e: 10000.0 * e
    fs = lambda e: 200000.0 * e
    e_v, forces = K.solve_transverse_strain(2e-3, 1e-3, th, fcc, fco, fs, 5e4, 4e4, 150.0, 6e-4)
    assert abs(forces["residual"]) < 1e-6


def test_longitudinal_strain_average_below_yield_moment():
    eoe = K.average_longitudinal_strain(m=0.8, m_y=1.0, y=100.0, e0=1e-3, e_oy=5e-3, e_ocr=2e-3, e_oo=0.0, l=3000.0, l_cr=1500.0, m_cr=0.2)
    e_star = 0.0 + (2e-3 - 0.0) * abs((0.8 * (3000.0 - 1500.0) / 1500.0) / 0.2)
    assert eoe == pytest.approx(1e-3 + (e_star - 1e-3) * 100.0 / 1500.0)


def test_longitudinal_strain_average_above_yield_moment_both_branches():
    kw = dict(m=1.5, m_y=1.0, e0=6e-3, e_oy=5e-3, e_ocr=2e-3, e_oo=0.0, l=3000.0, l_cr=1500.0, m_cr=0.2)
    l_y = 3000.0 * (1 - 1.0 / 1.5)
    e_star = 0.0 + (2e-3 - 0.0) * abs((1.5 * (3000.0 - 1500.0) / 1500.0) / 0.2)
    y = 1200.0
    assert K.average_longitudinal_strain(y=y, **kw) == pytest.approx(e_star + (5e-3 - e_star) * (1500.0 - y) / (1500.0 - l_y))
    y = 400.0
    assert K.average_longitudinal_strain(y=y, **kw) == pytest.approx(5e-3 + (6e-3 - 5e-3) * ((l_y - y) / l_y) ** 2)


def test_vierendeel_style_shear_equation_matches_mcft_at_45_degrees():
    assert K.strut_tie_shear_correction(math.radians(45.0)) == pytest.approx(0.0, abs=1e-12)
    assert K.strut_tie_shear_correction(math.radians(30.0)) == pytest.approx(0.5)
