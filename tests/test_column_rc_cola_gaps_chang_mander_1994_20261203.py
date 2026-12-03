"""Tests for the L060 items not previously coded: shear zones (Eqs. 4-122 to 4-125), crack inclination limit analysis (Eqs. 4-155 to 4-166),
the outer shear-distortion / P-Delta loops (steps c.9 and Eq. 4-154) and biaxial bending (Eqs. 4-53 to 4-84)."""
import math
import pytest
from components.sections import column_rc_cola_chang_mander_1994 as K


# ---- Eqs. 4-122 to 4-125 -------------------------------------------------------------------------------------------
def test_shear_zones_partition_the_length_when_cracking_passes_the_hinge():
    z = K.shear_zone_lengths(length=3000.0, m_cr=0.2, m_max=1.0, l_h=400.0, l_pc=150.0)
    assert z["L_e"] == pytest.approx(600.0)                 # Eq. 4-122
    assert z["L_cr"] == pytest.approx(2400.0)               # Eq. 4-123
    assert z["L_crc"] == pytest.approx(2000.0)              # L_cr - L_h
    assert z["L_crh"] == pytest.approx(250.0)               # L_h - L_pc
    assert z["L_e"] + z["L_crc"] + z["L_crh"] + z["L_pc"] == pytest.approx(3000.0)


def test_shear_zones_when_cracking_stays_inside_the_hinge():
    z = K.shear_zone_lengths(length=3000.0, m_cr=0.9, m_max=1.0, l_h=2000.0, l_pc=150.0)
    assert z["L_cr"] == pytest.approx(300.0)
    assert z["L_crc"] == 0.0
    assert z["L_crh"] == pytest.approx(300.0 - 150.0)       # L_cr - L_pc
    assert z["L_e"] + z["L_crc"] + z["L_crh"] + z["L_pc"] == pytest.approx(3000.0)


def test_uncracked_member_has_no_cracked_zone():
    z = K.shear_zone_lengths(length=3000.0, m_cr=2.0, m_max=1.0, l_h=400.0, l_pc=0.0)
    assert z["L_e"] == pytest.approx(3000.0) and z["L_cr"] == 0.0 and z["L_crc"] == 0.0 and z["L_crh"] == 0.0


def test_elastic_shear_deflection_sums_the_three_zones():
    d = K.elastic_shear_deflection_zones(v=10.0, l_e=600.0, l_crc=2000.0, l_crh=250.0, k_ve=1e4, k_vc=5e3, k_vh=2e3)
    assert d == pytest.approx(10.0 * (600.0 / 1e4 + 2000.0 / 5e3 + 250.0 / 2e3))


def test_inelastic_shear_and_total_deflection():
    assert K.inelastic_shear_deflection(gamma=0.004, l_pc=150.0) == pytest.approx(0.6)
    assert K.total_deflection(d_e=5.0, d_p=3.0, d_se=1.0, d_sp=0.6) == pytest.approx(9.6)


# ---- Eqs. 4-155 to 4-166 -------------------------------------------------------------------------------------------
def test_reinforcement_ratios():
    assert K.long_ratio(a_st=2400.0, jd=400.0, b_w=300.0) == pytest.approx(0.02)      # Eq. 4-159
    assert K.transverse_ratio(a_sv=100.0, s=100.0, b_w=300.0) == pytest.approx(1.0 / 300.0)   # Eq. 4-160


def test_mode_one_both_steels_yield():
    r = K.crack_angle_modes(rho_s=0.02, rho_sv=0.005, f_y=400.0, f_yv=300.0, f_c=1000.0)
    m1 = r["modes"][1]
    assert m1["tan_theta"] == pytest.approx(math.sqrt(0.005 * 300.0 / (0.02 * 400.0)))     # Eq. 4-158
    assert m1["tau_u"] == pytest.approx(math.sqrt(0.02 * 0.005 * 400.0 * 300.0))           # Eq. 4-161
    assert r["mode"] == 1


def test_mode_two_and_three_formulas():
    r = K.crack_angle_modes(rho_s=0.05, rho_sv=0.01, f_y=400.0, f_yv=400.0, f_c=20.0)
    m2, m3 = r["modes"][2], r["modes"][3]
    assert math.sin(m2["theta"]) == pytest.approx(math.sqrt(0.01 * 400.0 / 20.0))          # Eq. 4-162
    assert m2["tau_u"] == pytest.approx(math.sqrt((20.0 - 0.01 * 400.0) * 0.01 * 400.0))   # Eq. 4-163
    assert m3["theta"] == pytest.approx(math.radians(45.0)) and m3["tau_u"] == pytest.approx(10.0)   # Eqs. 4-164, 4-165


def test_all_three_modes_coincide_at_the_common_boundary():
    f_c = 30.0
    rho_f = f_c / 2.0                     # rho_s f_y = rho_sv f_yv = f_c / 2
    r = K.crack_angle_modes(rho_s=rho_f / 400.0, rho_sv=rho_f / 400.0, f_y=400.0, f_yv=400.0, f_c=f_c)
    for k in (1, 2, 3):
        assert r["modes"][k]["theta"] == pytest.approx(math.radians(45.0))
        assert r["modes"][k]["tau_u"] == pytest.approx(f_c / 2.0)


def test_governing_mode_is_lowest_tau_and_angle_not_below_minimum():
    r = K.crack_angle_modes(rho_s=0.05, rho_sv=0.01, f_y=400.0, f_yv=400.0, f_c=20.0)
    assert r["tau_u"] == pytest.approx(min(m["tau_u"] for m in r["modes"].values()))
    assert K.minimum_crack_angle(jd=400.0, length=800.0) == pytest.approx(math.atan(400.0 / 1600.0))       # Eq. 4-166
    th = K.crack_angle(rho_s=0.02, rho_sv=1e-5, f_y=400.0, f_yv=300.0, f_c=30.0, jd=400.0, length=800.0)
    assert th == pytest.approx(math.atan(400.0 / 1600.0))      # limit analysis gives a flatter angle than the rocking minimum


def test_mode_two_is_skipped_when_hoop_stress_exceeds_concrete_strength():
    r = K.crack_angle_modes(rho_s=0.05, rho_sv=0.1, f_y=400.0, f_yv=400.0, f_c=20.0)
    assert 2 not in r["modes"]


# ---- Outer loops ---------------------------------------------------------------------------------------------------
STEEL = lambda e: 200000.0 * e
FCC = lambda e: 20000.0 * e
FCO = lambda e: 10000.0 * e


def test_outer_loop_matches_cist_shear_to_target():
    th = math.radians(40.0)
    target = 15.0
    out = K.solve_shear_distortion(target, 2e-3, th, FCC, FCO, STEEL, 5e4, 4e4, 150.0)
    assert out["converged"]
    assert out["forces"]["V"] == pytest.approx(target, rel=1e-6)
    assert abs(out["forces"]["residual"]) < 1e-5
    assert out["gamma"] > 0.0


def test_outer_loop_shear_is_antisymmetric_in_target():
    th = math.radians(40.0)
    a = K.solve_shear_distortion(12.0, 1e-3, th, FCC, FCO, STEEL, 5e4, 4e4, 150.0)
    b = K.solve_shear_distortion(-12.0, 1e-3, th, FCC, FCO, STEEL, 5e4, 4e4, 150.0)
    assert a["gamma"] > 0.0 > b["gamma"]


def test_p_delta_fixed_point_converges_to_eq_4_138():
    # deflection linear in shear: delta = c V; V = (M + beta P delta)/(L + alpha beta delta)
    c, m, length, p, beta, alpha = 0.02, 3000.0, 3000.0, -500.0, 1.0, 0.0
    out = K.solve_p_delta(lambda v: c * v, m, length, p, beta, alpha)
    assert out["converged"]
    d = out["delta"]
    v = K.shear_force(m, length, p, d, beta, alpha)
    assert d == pytest.approx(c * v, rel=1e-9)
    assert v == pytest.approx((m + beta * p * d) / (length + alpha * beta * d))


def test_p_delta_without_axial_load_is_the_first_pass():
    out = K.solve_p_delta(lambda v: 0.02 * v, 3000.0, 3000.0, 0.0, 1.0, 0.0)
    assert out["delta"] == pytest.approx(0.02 * 1.0)
    assert out["iterations"] <= 2


# ---- Biaxial bending: Eqs. 4-53 to 4-84 ----------------------------------------------------------------------------
def test_interpolation_coefficients_sum_to_the_exact_moment_of_unity():
    for m in range(3):
        for n in range(3):
            a = K.interp_coefficients(m, n)
            assert sum(a) == pytest.approx(1.0 / ((m + 1) * (n + 1)))


def test_interpolation_coefficients_match_eq_4_79():
    a = K.interp_coefficients(0, 0)
    assert a == pytest.approx([1 / 12, 1 / 12, 1 / 12, 2 / 3, 1 / 12])


def test_element_integrals_exact_for_polynomial_fields():
    dx, dy = 2.0, 3.0
    # f = 1 + 2 (eta/dx + xi/dy) + 3 eta xi/(dx dy) + 4 (eta/dx)^2 + 5 (xi/dy)^2 is the family the interpolation of Eq. 4-64 spans
    def f(eta, xi):
        return 1 + 2 * (eta / dx + xi / dy) + 3 * eta * xi / (dx * dy) + 4 * (eta / dx) ** 2 + 5 * (xi / dy) ** 2
    nodes = [f(0, 0), f(dx, 0), f(0, dy), f(dx / 2, dy / 2), f(dx, dy)]
    x0, y0 = 1.0, -2.0
    I = K.element_integrals(nodes, dx, dy, x0, y0)
    # reference by 2-D Gauss-Legendre (3 point is exact for degree <= 5)
    pts = [(-math.sqrt(0.6), 5 / 9), (0.0, 8 / 9), (math.sqrt(0.6), 5 / 9)]
    ref = dict.fromkeys(("f", "yf", "xf", "xyf", "x2f", "y2f"), 0.0)
    for (u, wu) in pts:
        for (v, wv) in pts:
            eta, xi = dx * (u + 1) / 2, dy * (v + 1) / 2
            w = wu * wv * dx * dy / 4
            x, y, ff = x0 + eta, y0 + xi, f(eta, xi)
            ref["f"] += w * ff; ref["yf"] += w * y * ff; ref["xf"] += w * x * ff
            ref["xyf"] += w * x * y * ff; ref["x2f"] += w * x * x * ff; ref["y2f"] += w * y * y * ff
    for k, v in ref.items():
        assert I[k] == pytest.approx(v, rel=1e-10), k


EC, ES = 25000.0, 200000.0
B, H = 300.0, 500.0
NX, NY = 6, 10
DX, DY = B / NX, H / NY
ELEMENTS = [(-B / 2 + i * DX, -H / 2 + j * DY) for i in range(NX) for j in range(NY)]
BARS = [(-120.0, -200.0, 600.0), (120.0, -200.0, 600.0), (-120.0, 200.0, 600.0), (120.0, 200.0, 600.0)]


def conc(e):
    return EC * e, EC


def steel(e):
    return ES * e, ES


def conc_nl(e):                    # smooth, strictly nonlinear (compression positive stress would differ: use report sign convention, tension positive)
    s = EC * e / (1.0 + 400.0 * e * e * 1e4)
    t = EC * (1.0 - 400.0 * e * e * 1e4) / (1.0 + 400.0 * e * e * 1e4) ** 2
    return s, t


def bi(e0, px, py, c=conc, s=steel, x0=0.0, y0=0.0):
    return K.biaxial_section_response(e0, px, py, x0, y0, ELEMENTS, DX, DY, BARS, c, s)


def test_biaxial_axial_and_flexure_closed_forms():
    ag = B * H
    as_ = sum(a for _, _, a in BARS)
    r = bi(1e-4, 0.0, 0.0)
    assert r["P"] == pytest.approx((EC * ag + (ES - EC) * as_) * 1e-4, rel=1e-9)
    ix = B * H ** 3 / 12.0
    iy = H * B ** 3 / 12.0
    r = bi(0.0, 1e-5, 0.0)
    assert r["Mx"] == pytest.approx((EC * ix + (ES - EC) * sum(a * y * y for _, y, a in BARS)) * 1e-5, rel=1e-9)
    r = bi(0.0, 0.0, 1e-5)
    # strain = - phi_y (x - x0): curvature phi_y > 0 gives My = +E Iy phi_y by Eq. 4-56
    assert r["My"] == pytest.approx((EC * iy + (ES - EC) * sum(a * x * x for x, _, a in BARS)) * 1e-5, rel=1e-9)
    assert r["Mx"] == pytest.approx(0.0, abs=1e-6)


def test_biaxial_cross_terms_vanish_for_a_symmetric_section():
    r = bi(0.0, 1e-5, 2e-5)
    assert r["K"][0][1] == pytest.approx(0.0, abs=1e-3) and r["K"][0][2] == pytest.approx(0.0, abs=1e-3)
    assert r["K"][1][2] == pytest.approx(0.0, abs=1e-3)


def test_biaxial_tangent_matrix_equals_finite_difference_for_nonlinear_concrete():
    e0, px, py = 4e-4, 3e-6, -2e-6
    r = bi(e0, px, py, conc_nl, steel, 10.0, -15.0)
    h = (1e-8, 1e-12, 1e-12)
    base = (e0, px, py)
    for j in range(3):
        up = list(base); dn = list(base)
        up[j] += h[j]; dn[j] -= h[j]
        a, b = bi(*up, conc_nl, steel, 10.0, -15.0), bi(*dn, conc_nl, steel, 10.0, -15.0)
        col = [(a[k] - b[k]) / (2 * h[j]) for k in ("P", "Mx", "My")]
        for i in range(3):
            # Eqs. 4-61 to 4-63 integrate y^2 E (E interpolated), which is not the exact derivative of the interpolated force (E (y - y0) interpolated):
            # the curvature block differs by a small, step-independent amount (about 2e-3 here); every term with the axial strain is exact.
            tol = 1e-5 if (i == 0 or j == 0) else 5e-3
            assert r["K"][i][j] == pytest.approx(col[i], rel=tol, abs=1e-3)


def test_biaxial_stiffness_matrix_is_symmetric():
    r = bi(4e-4, 3e-6, -2e-6, conc_nl, steel, 10.0, -15.0)
    for i in range(3):
        for j in range(3):
            assert r["K"][i][j] == pytest.approx(r["K"][j][i], rel=1e-6, abs=1e-3)


def test_biaxial_newton_recovers_strain_and_curvatures():
    e0, px, py = 3e-4, 4e-6, -3e-6
    t = bi(e0, px, py, conc_nl, steel)
    out = K.newton_biaxial(lambda a, b, c: bi(a, b, c, conc_nl, steel), t["P"], t["Mx"], t["My"])
    assert out["e0"] == pytest.approx(e0, rel=1e-6)
    assert out["phi_x"] == pytest.approx(px, rel=1e-6)
    assert out["phi_y"] == pytest.approx(py, rel=1e-6)
