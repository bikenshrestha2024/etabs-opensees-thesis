"""Section fiber analysis and column force-displacement procedure of RC-COLA, Chang and Mander (1994), Sec. 4.2 and 4.4, comparison only.

[REF L060 Chang and Mander 1994, NCEER-94-0006, Eqs. 4-1 to 4-51 (uniaxial moment-curvature), 4-103 to 4-116 (deformations), 4-126 to 4-154 (CIST shear model), p. 4-29 solver strategy]
[REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]

Sign convention of the report: tension positive (axial load P positive in tension, Eq. 4-139). Material callbacks return (stress, tangent) for a strain.
Implemented: Eq. 4-1 plane-section strain, Eqs. 4-42 to 4-51 fiber integration (linear width profile; Simpson for constant width), Newton-Raphson on
(e0, phi) with the symmetric stiffness of Eq. 4-5, the secant / regula-falsi / bracketing solver of the p. 4-29 strategy, steps a.1-a.4 (centroidal strain for a
given curvature), Eqs. 4-107 to 4-114 flexural deformations, Eqs. 4-115/4-116 elastic shear, Eqs. 4-137/4-138 shear force, Eqs. 4-130 to 4-133 and 4-140 to 4-153
(CIST forces, transverse strain, shear force, average longitudinal strain).
Added later: shear zone lengths and deflections (Eqs. 4-122 to 4-125, 4-153, 4-154), the crack inclination limit analysis (Eqs. 4-155 to 4-166), the outer
shear-distortion loop (step c.9), the P-Delta iteration, and biaxial bending (Eqs. 4-53 to 4-84, rectangular mesh with the five-node parabolic interpolation).
Not implemented: the form factor and A_q of Eq. 4-116 (inputs), the hysteretic loop bookkeeping, the biaxial cracking/yielding interaction for deformations
(the report states it was not investigated) and the whole-column analysis program UB-COLA; the biaxial module covers section response only.
Biaxial tangent: the curvature block follows Eqs. 4-61 to 4-63 (second moments of the interpolated E) and differs from the exact derivative of the interpolated forces by a small step-independent amount; Newton convergence is unaffected.
Assumptions not printed in the report: L_e is capped at L (uncracked member), L_crc/L_crh clipped at zero, mode 2 of the limit analysis is skipped when rho_sv f_yv >= f_c.
Nothing is applied to the building model.
"""
from __future__ import annotations

import math

import numpy as np


# ---- Eqs. 4-42 to 4-51: section response ---------------------------------------------------------------------
def section_response(e0, phi, y0, fibers, b0, b2, concrete, steel_layers, steel):
    """P, M, EA, EZ, EI of a section by Eqs. 4-47 to 4-51. fibers = [(y_oi, dy)] (strip spans y_oi to y_oi + 2 dy, widths b0 at start and b2 at end),
    concrete(e) and steel(e) return (stress, tangent), steel_layers = [(y, A_s)]. [REF L060 Eq. 4-1, 4-42 to 4-51]"""
    P = M = EA = EZ = EI = 0.0
    for y_oi, dy in fibers:
        f, E = zip(*[concrete(e0 + phi * (y_oi + k * dy - y0)) for k in range(3)])
        # local strip integrals of Eqs. 4-36 to 4-38 (one implementation, strip_integrals_linear_width), moved to global axes by Eqs. 4-42 to 4-46
        dP, m1, _ = strip_integrals_linear_width(f, b0, b2, dy)
        dEA, z1, i2 = strip_integrals_linear_width(E, b0, b2, dy)
        dM = m1 + y_oi * dP
        dEZ = z1 + y_oi * dEA
        dEI = i2 + 2 * y_oi * dEZ - y_oi ** 2 * dEA
        P, M, EA, EZ, EI = P + dP, M + dM, EA + dEA, EZ + dEZ, EI + dEI
    for y, a in steel_layers:
        e = e0 + phi * (y - y0)
        fs, Es = steel(e)
        fc, Ec = concrete(e)
        P += (fs - fc) * a
        M += y * (fs - fc) * a
        EA += (Es - Ec) * a
        EZ += y * (Es - Ec) * a
        EI += y * y * (Es - Ec) * a
    M -= y0 * P
    EZ -= y0 * EA
    EI -= 2 * y0 * EZ + y0 * y0 * EA
    return {"P": P, "M": M, "EA": EA, "EZ": EZ, "EI": EI}


def newton_section(response, p_target, m_target, e0=0.0, phi=0.0, tol=1e-9, max_iter=50):
    """Newton-Raphson for (e0, phi) given P and M with the stiffness [[EA, EZ], [EZ, EI]] (Eqs. 4-4, 4-5). Returns (e0, phi, iterations). [REF L060 Eq. 4-4 to 4-5]"""
    for n in range(1, max_iter + 1):
        r = response(e0, phi)
        dp, dm = p_target - r["P"], m_target - r["M"]
        if abs(dp) <= tol * (1.0 + abs(p_target)) and abs(dm) <= tol * (1.0 + abs(m_target)):
            return e0, phi, n - 1
        det = r["EA"] * r["EI"] - r["EZ"] ** 2
        e0 += (dp * r["EI"] - r["EZ"] * dm) / det
        phi += (r["EA"] * dm - r["EZ"] * dp) / det
    raise RuntimeError("section Newton-Raphson did not converge")


# ---- p. 4-29 solver strategy ------------------------------------------------------------------------------------
def solve_secant_regula_falsi(f, x0, x1, tol=1e-10, max_iter=200, max_step=None):
    """(1) secant first with a maximum step; (2) regula falsi once a sign change is bracketed; (3) otherwise bracket by expanding steps, then regula falsi;
    (4) iteration counter, best solution kept. Returns (x, info). [REF L060 Sec. 4.4.4.1, p. 4-29 to 4-30]"""
    pts = {}

    def ev(x):
        if x not in pts:
            pts[x] = f(x)
        return pts[x]

    def best():
        return min(pts, key=lambda x: abs(pts[x]))

    def finish(it, bracketed):
        b = best()
        return b, {"iterations": it, "bracketed": bracketed, "converged": abs(pts[b]) <= tol, "residual": pts[b], "best": b}

    def bracket():
        xs = sorted(pts)
        for a, b in zip(xs, xs[1:]):
            if pts[a] * pts[b] <= 0.0:
                return a, b
        return None

    a, b = x0, x1
    ev(a), ev(b)
    it = 0
    stall = 0
    while it < max_iter:
        if abs(pts[best()]) <= tol:
            return finish(it, bracket() is not None)
        br = bracket()
        if br is not None:                                   # regula falsi
            a, b = br
            fa, fb = pts[a], pts[b]
            if fa == 0.0 or fb == 0.0:
                return finish(it, True)
            x = (a * fb - b * fa) / (fb - fa)
            it += 1
            ev(x)
            if (x == a or x == b) or abs(b - a) <= 1e-15 * (1.0 + abs(a)):
                return finish(it, True)
            continue
        fa, fb = pts[a], pts[b]                               # secant with a maximum step
        it += 1
        if fb == fa:
            step = (max_step or 1.0) * (1.0 if abs(fb) > 0 else 0.0)
            x = b - math.copysign(step, fb) if step else b
        else:
            x = b - fb * (b - a) / (fb - fa)
            if max_step is not None and abs(x - b) > max_step:
                x = b + math.copysign(max_step, x - b)
        if x in pts:                                          # secant stalled: bracketing routine by expanding steps
            h = max_step or max(abs(b - a), 1e-6)
            k = 1
            while it < max_iter and bracket() is None:
                it += 1
                for s in (1, -1):
                    ev(best() + s * h * k)
                k *= 2
            continue
        ev(x)
        a, b = b, x
        stall += 1
    return finish(it, bracket() is not None)


def solve_centroidal_strain(p_of_e0, p_target, e_start=0.0, e_second=1e-4, tol=1e-6, **kw):
    """Steps a.2-a.4: centroidal strain e0 giving the external axial load for a fixed curvature. Returns (e0, info). [REF L060 Sec. 4.4.4.1 steps a.1-a.4]"""
    e0, info = solve_secant_regula_falsi(lambda e: p_of_e0(e) - p_target, e_start, e_second, tol=tol, **kw)
    return e0, info


# ---- Eqs. 4-103 to 4-116, 4-137, 4-138: deformations ------------------------------------------------------------
def deflection_from_moment_curvature(moments, curvatures, length):
    """Eq. 4-107 (discrete form of the first-moment integrals Eqs. 4-104 to 4-106): Delta = (1/6)(L/M_L)^2 sum (M_j - M_j-1)[phi_j(2M_j + M_j-1) + phi_j-1(M_j + 2M_j-1)], M_0 = phi_0 = 0. [REF L060 Eq. 4-104 to 4-107]"""
    m_l = moments[-1]
    s, mp, pp = 0.0, 0.0, 0.0
    for m, p in zip(moments, curvatures):
        if m == 0.0 and mp == 0.0:
            continue
        s += (m - mp) * (p * (2 * m + mp) + pp * (m + 2 * mp))
        mp, pp = m, p
    return (length / m_l) ** 2 * s / 6.0


def effective_stiffness(m_y, length, delta_y):
    """EI_eff = M_y L^2 / (3 Delta_y). [REF L060 Eq. 4-108]"""
    return m_y * length ** 2 / (3.0 * delta_y)


def elastic_flexural_deflection(m, length, ei_eff):
    """Delta_e = phi_e L^2/3 = M L^2 / (3 EI_eff). [REF L060 Eq. 4-109]"""
    return m * length ** 2 / (3.0 * ei_eff)


def plastic_curvature(phi, phi_e):
    """phi_p = phi - phi_e. [REF L060 Eq. 4-110]"""
    return phi - phi_e


def plastic_length(length, m_y, m_max):
    """L_pc = L - L|M_y/M_max|. [REF L060 Eq. 4-111]"""
    return length - length * abs(m_y / m_max)


def yield_penetration_length_mm(db_mm):
    """L_py = 32 sqrt(d_b) in mm (6.35 sqrt(d_b) in inches). [REF L060 Eq. 4-112]"""
    return 32.0 * math.sqrt(db_mm)


def plastic_rotation(phi_p, l_pc, l_py):
    """theta_p = phi_p (L_pc/3 + L_py). [REF L060 Eq. 4-113]"""
    return phi_p * (l_pc / 3.0 + l_py)


def plastic_deflection(theta_p, length, l_pc):
    """Delta_p = theta_p (L - L_pc/4). [REF L060 Eq. 4-114]"""
    return theta_p * (length - l_pc / 4.0)


def shear_stiffness(ec, a_q, form_factor):
    """K_ve = 0.4 E_c A_q / f (G = 0.4 E_c, nu = 0.25). [REF L060 Eq. 4-116]"""
    return 0.4 * ec * a_q / form_factor


def elastic_shear_deflection(v, length, k_ve):
    """Delta_se = V L / K_ve. [REF L060 Eq. 4-115]"""
    return v * length / k_ve


def shear_force(m, length, p=0.0, delta=0.0, beta=0.0, alpha=0.0):
    """V = M/L (4-137, no P-delta) or V = (M + beta P Delta)/(L + alpha beta Delta) (4-138); P positive in tension. [REF L060 Eq. 4-137, 4-138]"""
    return (m + beta * p * delta) / (length + alpha * beta * delta)


# ---- Eqs. 4-130 to 4-133, 4-140 to 4-153: CIST model --------------------------------------------------------------
def strut_tie_shear_correction(theta):
    """Error 1 - 2 sin^2(theta) of the tie term of Eq. 4-130 against the MCFT form Eq. 4-131 (zero at 45 degrees; 0.5 at 30 degrees). [REF L060 Eq. 4-130, 4-131]"""
    return 1.0 - 2.0 * math.sin(theta) ** 2


def strut_tie_strains(e_oe, e_v, gamma, theta):
    """e1* = e_oe cos^2 + e_v sin^2 + gamma sin cos (tie), e2* = e_oe cos^2 + e_v sin^2 - gamma sin cos (strut). [REF L060 Eq. 4-132, 4-133]"""
    base = e_oe * math.cos(theta) ** 2 + e_v * math.sin(theta) ** 2
    cs = gamma * math.sin(theta) * math.cos(theta)
    return base + cs, base - cs


def cist_forces(e_oe, e_v, gamma, theta, f_conf, f_unconf, jd_bwc, jd_bwo, a_sv_jd_over_s, steel=None):
    """Force components of steps c.4-c.9 for the four struts: F_cc1, F_co1, F_cc2, F_co2 (Eqs. 4-146 to 4-149), F_v (4-150, with the hoop stress f_sv),
    equilibrium residual F_v + (sum F_c) sin(theta) (4-151) and shear force V = (F_cc1 + F_co1 - F_cc2 - F_co2) sin(theta) (4-152).
    f_sv is taken from `steel(e_v)` when given, else it is zero. a_sv_jd_over_s = A_sv jd / s. These are the strut, tie and hoop forces of Eqs. 4-126 to 4-129
    with the stresses of Eqs. 4-134 to 4-136 (constitutive callbacks). [REF L060 Eq. 4-126 to 4-129, 4-134 to 4-136, 4-146 to 4-152]"""
    e1, e2 = strut_tie_strains(e_oe, e_v, gamma, theta)
    c = math.cos(theta)
    fsv = steel(e_v) if steel is not None else 0.0
    fsv = fsv[0] if isinstance(fsv, tuple) else fsv
    F = {
        "F_cc1": f_conf(e1) * jd_bwc * c, "F_co1": f_unconf(e1) * jd_bwo * c,
        "F_cc2": f_conf(e2) * jd_bwc * c, "F_co2": f_unconf(e2) * jd_bwo * c,
        "F_v": a_sv_jd_over_s * fsv / math.tan(theta) if a_sv_jd_over_s else 0.0, "e1": e1, "e2": e2, "f_sv": fsv,
    }
    s = math.sin(theta)
    F["residual"] = F["F_v"] + (F["F_cc1"] + F["F_co1"] + F["F_cc2"] + F["F_co2"]) * s
    F["V"] = (F["F_cc1"] + F["F_co1"] - F["F_cc2"] - F["F_co2"]) * s
    return F


def solve_transverse_strain(e_oe, gamma, theta, f_conf, f_unconf, steel, jd_bwc, jd_bwo, a_sv_jd_over_s, e_v_start=0.0, **kw):
    """Steps c.3-c.8: the transverse strain e_v that satisfies Eq. 4-151, by the p. 4-29 solver. Returns (e_v, forces). [REF L060 Sec. 4.4.4.1 c.3-c.8]"""
    def resid(ev):
        return cist_forces(e_oe, ev, gamma, theta, f_conf, f_unconf, jd_bwc, jd_bwo, a_sv_jd_over_s, steel=steel)["residual"]
    ev, info = solve_secant_regula_falsi(resid, e_v_start, e_v_start + 1e-4 + 1e-4 * abs(gamma), tol=1e-9, **kw)
    return ev, cist_forces(e_oe, ev, gamma, theta, f_conf, f_unconf, jd_bwc, jd_bwo, a_sv_jd_over_s, steel=steel)


def average_strain_location(l_cr, jd, theta):
    """Step c.1(i): distance y from the critical section to the average longitudinal strain, the lesser of L_cr/2 and (jd cot theta)/2.
    [REF L060 Sec. 4.4.4.1 step c.1(i), p. 4-28] [REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]"""
    return min(0.5 * l_cr, 0.5 * jd / math.tan(theta))


def average_longitudinal_strain(m, m_y, y, e0, e_oy, e_ocr, e_oo, l, l_cr, m_cr):
    """e_oe by step c.1: M <= M_y uses Eqs. 4-140 to 4-142, M > M_y uses Eqs. 4-143 to 4-145. Eq. 4-142 is used as printed, M*_cr = M (L - L_cr)/L_cr
    (registered discrepancy chang_mander1994.discrepancy.label.eq_4_142_denominator). [REF L060 Eq. 4-140 to 4-145]"""
    m_star = m * (l - l_cr) / l_cr
    e_star = e_oo + (e_ocr - e_oo) * abs(m_star / m_cr)
    if m <= m_y:
        return e0 + (e_star - e0) * y / l_cr
    l_y = l * (1.0 - m_y / m)
    if y >= l_y:
        return e_star + (e_oy - e_star) * (l_cr - y) / (l_cr - l_y)
    return e_oy + (e0 - e_oy) * ((l_y - y) / l_y) ** 2



# ---- Eqs. 4-122 to 4-125, 4-153, 4-154: shear zones and deflections -----------------------------------------------
def shear_zone_lengths(length, m_cr, m_max, l_h, l_pc):
    """Four shear zones of Fig. 4-6. L_e = L |M_cr / M_max| (4-122), L_cr = L - L_e (4-123); cracked zone outside the hinge L_crc = L_cr - L_h
    (zero if cracking has not passed the hinge); cracked zone in the hinge L_crh = L_h - L_pc, or L_cr - L_pc if cracking has not passed the hinge;
    yielded zone L_pc. L_e is capped at L and L_crh at zero (not printed). [REF L060 Eq. 4-122 to 4-124, p. 4-21]"""
    l_e = length if m_max == 0.0 else min(length, length * abs(m_cr / m_max))
    l_cr = length - l_e
    if l_cr > l_h:
        l_crc, l_crh = l_cr - l_h, l_h - l_pc
    else:
        l_crc, l_crh = 0.0, l_cr - l_pc
    return {"L_e": l_e, "L_cr": l_cr, "L_crc": l_crc, "L_crh": max(l_crh, 0.0), "L_pc": l_pc}


def elastic_shear_deflection_zones(v, l_e, l_crc, l_crh, k_ve, k_vc, k_vh):
    """Delta_se = V (L_e/K_ve + L_crc/K_vc + L_crh/K_vh). [REF L060 Eq. 4-124]"""
    return v * (l_e / k_ve + l_crc / k_vc + l_crh / k_vh)


def inelastic_shear_deflection(gamma, l_pc):
    """Delta_sp = gamma L_pc. [REF L060 Eq. 4-125, 4-153]"""
    return gamma * l_pc


def total_deflection(d_e, d_p, d_se, d_sp):
    """Delta = Delta_e + Delta_p + Delta_se + Delta_sp. [REF L060 Eq. 4-154]"""
    return d_e + d_p + d_se + d_sp


# ---- Eqs. 4-155 to 4-166: crack inclination (limit analysis) ------------------------------------------------------
def long_ratio(a_st, jd, b_w):
    """rho_s = A_st / (jd b_w). [REF L060 Eq. 4-159]"""
    return a_st / (jd * b_w)


def transverse_ratio(a_sv, s, b_w):
    """rho_sv = A_sv / (s b_w). [REF L060 Eq. 4-160]"""
    return a_sv / (s * b_w)


def minimum_crack_angle(jd, length):
    """tan(theta_min) = jd / (2 L), the rocking limit. [REF L060 Eq. 4-166]"""
    return math.atan(jd / (2.0 * length))


def crack_angle_modes(rho_s, rho_sv, f_y, f_yv, f_c):
    """Three limit-analysis failure modes of a membrane element (Marti and Meyboom 1992); the governing mode has the lowest tau_u.
    1: both steels yield (4-155 to 4-158, 4-161); 2: transverse steel yields, concrete crushes (4-162, 4-163), skipped if rho_sv f_yv >= f_c;
    3: concrete crushes, both steels elastic (4-164, 4-165). The effective concrete strength is the uniaxial f_c, as the report states.
    Returns {'modes': {k: {theta, tau_u}}, 'mode', 'theta', 'tau_u'}. [REF L060 Eq. 4-155 to 4-165]"""
    modes = {}
    t1 = math.sqrt(rho_sv * f_yv / (rho_s * f_y))
    modes[1] = {"theta": math.atan(t1), "tan_theta": t1, "tau_u": math.sqrt(rho_s * rho_sv * f_y * f_yv)}
    if rho_sv * f_yv < f_c:
        sin_t = math.sqrt(rho_sv * f_yv / f_c)
        modes[2] = {"theta": math.asin(sin_t), "tau_u": math.sqrt((f_c - rho_sv * f_yv) * rho_sv * f_yv)}
    modes[3] = {"theta": math.radians(45.0), "tau_u": 0.5 * f_c}
    mode = min(modes, key=lambda k: modes[k]["tau_u"])
    return {"modes": modes, "mode": mode, "theta": modes[mode]["theta"], "tau_u": modes[mode]["tau_u"]}


def crack_angle(rho_s, rho_sv, f_y, f_yv, f_c, jd, length):
    """Crack inclination of the CIST model: the governing mode's angle, not below the rocking minimum of Eq. 4-166. [REF L060 Eq. 4-155 to 4-166]"""
    return max(crack_angle_modes(rho_s, rho_sv, f_y, f_yv, f_c)["theta"], minimum_crack_angle(jd, length))


# ---- Outer loops: step c.9 and Eq. 4-154 -------------------------------------------------------------------------
def solve_shear_distortion(v_target, e_oe, theta, f_conf, f_unconf, steel, jd_bwc, jd_bwo, a_sv_jd_over_s, gamma_start=0.0, tol=1e-9, **kw):
    """Step c.9: adjust gamma (step c.2) until the CIST shear force of Eq. 4-152 equals the target of Eq. 4-138; the transverse strain is solved inside
    for every trial gamma (steps c.3-c.8, p. 4-29 solver). Returns {gamma, e_v, forces, converged, info}. [REF L060 Sec. 4.4.4.1 c.2-c.9, Eq. 4-152]"""
    state = {"ev": 0.0}

    def resid(g):
        ev, forces = solve_transverse_strain(e_oe, g, theta, f_conf, f_unconf, steel, jd_bwc, jd_bwo, a_sv_jd_over_s, state["ev"])
        state["ev"] = ev
        return forces["V"] - v_target

    g, info = solve_secant_regula_falsi(resid, gamma_start, gamma_start + 1e-4, tol=tol * max(1.0, abs(v_target)), **kw)
    ev, forces = solve_transverse_strain(e_oe, g, theta, f_conf, f_unconf, steel, jd_bwc, jd_bwo, a_sv_jd_over_s, state["ev"])
    return {"gamma": g, "e_v": ev, "forces": forces, "converged": info["converged"], "info": info}


def solve_p_delta(deflection_of_shear, m, length, p, beta, alpha, tol=1e-10, max_iter=100):
    """P-Delta loop of Eq. 4-154: V from Eq. 4-138 with the current total deflection, deflection recomputed from V, repeated until it stops changing.
    `deflection_of_shear(V)` is the whole procedure A-D for a given shear. Returns {delta, V, iterations, converged}. [REF L060 Eq. 4-138, 4-154, p. 4-29]"""
    d = 0.0
    for it in range(1, max_iter + 1):
        v = shear_force(m, length, p, d, beta, alpha)
        d_new = deflection_of_shear(v)
        done = abs(d_new - d) <= tol * (1.0 + abs(d_new))
        d = d_new
        if done:
            return {"delta": d, "V": shear_force(m, length, p, d, beta, alpha), "iterations": it, "converged": True}
    return {"delta": d, "V": shear_force(m, length, p, d, beta, alpha), "iterations": max_iter, "converged": False}


# ---- Eqs. 4-53 to 4-84: biaxial bending ---------------------------------------------------------------------------
def interp_coefficients(m, n):
    """a_0..a_4 of Eq. 4-78a-e for the integral of eta^m xi^n f over a fiber element with the parabolic interpolation of Eq. 4-64. [REF L060 Eq. 4-78]"""
    a0 = (1.0 / ((m + 1) * (n + 1))) * (1.0 / ((m + 2) * (m + 3)) + 1.0 / ((n + 2) * (n + 3))) - (1.0 / (2.0 * (m + 2) * (n + 2))) * (1.0 / (m + 1) + 1.0 / (n + 1))
    a1 = 1.0 / ((m + 3) * (n + 1)) - 1.0 / ((m + 2) * (n + 2))
    a2 = 1.0 / ((m + 1) * (n + 3)) - 1.0 / ((m + 2) * (n + 2))
    a3 = 2.0 / ((m + 1) * (n + 2) * (n + 3)) + 2.0 / ((m + 2) * (m + 3) * (n + 1))
    a4 = 1.0 / ((m + 2) * (n + 2)) - a3 / 4.0
    return [a0, a1, a2, a3, a4]


def element_integrals(nodes, dx, dy, x0, y0):
    """Integrals of f, y f, x f, x y f, x^2 f, y^2 f over one element from node values f_0..f_4 (nodes: lower-left, lower-right, upper-left, centre,
    upper-right, Fig. 4-4b), (x0, y0) = lower-left corner. [REF L060 Eq. 4-71 to 4-78]"""
    def J(m, n):
        return dx ** (m + 1) * dy ** (n + 1) * sum(a * f for a, f in zip(interp_coefficients(m, n), nodes))
    i_f = J(0, 0)
    i_yf = J(0, 1) + y0 * i_f
    i_xf = J(1, 0) + x0 * i_f
    i_xyf = J(1, 1) + x0 * i_yf + y0 * i_xf - x0 * y0 * i_f
    i_x2f = J(2, 0) + 2.0 * x0 * i_xf - x0 * x0 * i_f
    i_y2f = J(0, 2) + 2.0 * y0 * i_yf - y0 * y0 * i_f
    return {"f": i_f, "yf": i_yf, "xf": i_xf, "xyf": i_xyf, "x2f": i_x2f, "y2f": i_y2f}


def biaxial_section_response(e0, phi_x, phi_y, x0, y0, elements, dx, dy, bars, concrete, steel):
    """P, M_x, M_y and the 3x3 tangent stiffness [[EA, EZx, EZy], [EZx, EIx, EIxy], [EZy, EIxy, EIy]] by Eqs. 4-53 to 4-63 with strain
    e = e0 + phi_x (y - y0) - phi_y (x - x0) (4-53). elements = [(x, y) lower-left corners], uniform dx, dy; bars = [(x, y, A_s)]; tension positive.
    The concrete integrals use the parabolic interpolation of Eq. 4-64 (Eqs. 4-71 to 4-78), the bars are summed (their concrete area is removed, 4-54).
    The section totals are the sums of Eqs. 4-94 to 4-102 (steps 5 and 6 of Sec. 4.3). [REF L060 Eq. 4-53 to 4-63, 4-94 to 4-102]"""
    P = Mx = My = EA = EZx = EZy = EIx = EIy = EIxy = 0.0
    for ex, ey in elements:
        pts = [(ex, ey), (ex + dx, ey), (ex, ey + dy), (ex + dx / 2.0, ey + dy / 2.0), (ex + dx, ey + dy)]
        res = [concrete(e0 + phi_x * (y - y0) - phi_y * (x - x0)) for x, y in pts]
        f = element_integrals([r[0] for r in res], dx, dy, ex, ey)
        E = element_integrals([r[1] for r in res], dx, dy, ex, ey)
        P += f["f"]; Mx += f["yf"]; My -= f["xf"]
        EA += E["f"]; EZx += E["yf"]; EZy -= E["xf"]
        EIx += E["y2f"]; EIy += E["x2f"]; EIxy -= E["xyf"]
    for x, y, a in bars:
        e = e0 + phi_x * (y - y0) - phi_y * (x - x0)
        (fs, Es), (fc, Ec) = steel(e), concrete(e)
        df, dE = (fs - fc) * a, (Es - Ec) * a
        P += df; Mx += y * df; My -= x * df
        EA += dE; EZx += y * dE; EZy -= x * dE
        EIx += y * y * dE; EIy += x * x * dE; EIxy -= x * y * dE
    Mx -= y0 * P
    My += x0 * P
    EZx -= y0 * EA
    EZy += x0 * EA
    EIx -= 2.0 * y0 * EZx + y0 * y0 * EA
    EIy += 2.0 * x0 * EZy - x0 * x0 * EA
    EIxy += x0 * EZx - y0 * EZy + x0 * y0 * EA
    return {"P": P, "Mx": Mx, "My": My, "K": [[EA, EZx, EZy], [EZx, EIx, EIxy], [EZy, EIxy, EIy]]}


def newton_biaxial(response, p_target, mx_target, my_target, e0=0.0, phi_x=0.0, phi_y=0.0, tol=1e-9, max_iter=50):
    """Newton-Raphson for (e0, phi_x, phi_y) from P, M_x, M_y with the stiffness matrix of Eq. 4-57. `response(e0, phi_x, phi_y)` returns the dict of
    biaxial_section_response. [REF L060 Eq. 4-57]"""
    x = np.array([e0, phi_x, phi_y], float)
    target = np.array([p_target, mx_target, my_target], float)
    scale = np.maximum(np.abs(target), 1.0)
    for it in range(1, max_iter + 1):
        r = response(*x)
        res = target - np.array([r["P"], r["Mx"], r["My"]])
        if np.all(np.abs(res) <= tol * scale):
            return {"e0": x[0], "phi_x": x[1], "phi_y": x[2], "iterations": it - 1, "converged": True}
        x = x + np.linalg.solve(np.array(r["K"]), res)
    r = response(*x)
    res = target - np.array([r["P"], r["Mx"], r["My"]])
    return {"e0": x[0], "phi_x": x[1], "phi_y": x[2], "iterations": max_iter, "converged": bool(np.all(np.abs(res) <= tol * scale))}


# ---- Eqs. 4-22 to 4-41 (strip integrals) and 4-85 to 4-93 (explicit element sums), added in the fix round of 2026-12-04 ----------------------
def strip_integral_parabolic(f, b, dy, power=0):
    """Exact integral over one strip (height 2 dy) of xi^power f b d xi for f and b parabolic through their values at xi = 0, dy, 2 dy (Eqs. 4-27 to 4-35);
    f = (f0, f1, f2), b = (b0, b1, b2). power 0, 1, 2 reproduce Eqs. 4-33, 4-34, 4-35. [REF L060 Eq. 4-27 to 4-35]
    [REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]"""
    f0, f1, f2 = f
    b0, b1, b2 = b
    fc = np.array([f0, (-3 * f0 + 4 * f1 - f2) / (2 * dy), (f0 - 2 * f1 + f2) / (2 * dy ** 2)])  # A, B, C of Eq. 4-30
    bc = np.array([b0, (-3 * b0 + 4 * b1 - b2) / (2 * dy), (b0 - 2 * b1 + b2) / (2 * dy ** 2)])  # D, E, F of Eq. 4-31
    prod = np.convolve(fc, bc)
    h = 2.0 * dy
    return float(sum(c * h ** (i + power + 1) / (i + power + 1) for i, c in enumerate(prod)))


def strip_integrals_linear_width(f, b0, b2, dy):
    """The three integrals of Eqs. 4-36 to 4-38 (width linear from b0 to b2, f parabolic): returns (int f b, int xi f b, int xi^2 f b). With constant width
    they reduce to Eqs. 4-39 to 4-41 (Eq. 4-39 is Simpson's rule). [REF L060 Eq. 4-36 to 4-41]
    [REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]"""
    f0, f1, f2 = f
    db = b2 - b0
    i0 = dy * ((f0 + 4 * f1 + f2) / 3.0 * b0 + (2 * f1 + f2) / 3.0 * db)
    i1 = dy ** 2 * (2.0 / 3.0 * (2 * f1 + f2) * b0 + (-f0 + 12 * f1 + 9 * f2) / 15.0 * db)
    i2 = dy ** 3 * (2.0 / 15.0 * (-f0 + 12 * f1 + 9 * f2) * b0 + 2.0 / 15.0 * (-f0 + 8 * f1 + 8 * f2) * db)
    return i0, i1, i2


def element_explicit_sums(f, dx, dy, x0, y0):
    """Eqs. 4-85 to 4-93 for one rectangular element with the five nodal values f = (f0, f1, f2, f3, f4) (lower-left, lower-right, upper-left, centre, upper-right):
    returns (P, Mx, My, EA, EZx, EZy, EIx, EIy, EIxy) contributions, the first three from stresses and the last six from tangent moduli when f holds E_tc;
    call once with stresses (use the first three) and once with moduli (use the rest). [REF L060 Eq. 4-85 to 4-93]
    [REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]"""
    f0, f1, f2, f3, f4 = f
    p = dx * dy / 12.0 * (f0 + f1 + f2 + 8 * f3 + f4)
    mx = dx * dy ** 2 / 12.0 * (f2 + 4 * f3 + f4) + y0 * p
    my = dx ** 2 * dy / 12.0 * (f1 + 4 * f3 + f4) + x0 * p
    ezx, ezy = mx, my  # same expressions with E_tc in place of f_c (Eqs. 4-89 and 4-90)
    eix = dx * dy ** 3 / 360.0 * (-4 * f0 - 5 * f1 + 27 * f2 + 76 * f3 + 26 * f4) + 2 * y0 * ezx - y0 ** 2 * p
    eiy = dx ** 3 * dy / 360.0 * (-4 * f0 + 27 * f1 - 5 * f2 + 76 * f3 + 26 * f4) + 2 * x0 * ezy - x0 ** 2 * p
    eixy = (dx * dy) ** 2 / 72.0 * (-f0 + f1 + f2 + 12 * f3 + 5 * f4) + x0 * ezx + y0 * ezy - x0 * y0 * p
    return p, mx, my, p, ezx, ezy, eix, eiy, eixy
