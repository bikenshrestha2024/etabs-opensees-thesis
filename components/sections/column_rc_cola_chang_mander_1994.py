"""Section fiber analysis and column force-displacement procedure of RC-COLA, Chang and Mander (1994), Sec. 4.2 and 4.4, comparison only.

[REF L060 Chang and Mander 1994, NCEER-94-0006, Eqs. 4-1 to 4-51 (uniaxial moment-curvature), 4-103 to 4-116 (deformations), 4-126 to 4-154 (CIST shear model), p. 4-29 solver strategy]
[REF docs/source/components/sections/column_rc_cola_chang_mander_1994.py.md]

Sign convention of the report: tension positive (axial load P positive in tension, Eq. 4-139). Material callbacks return (stress, tangent) for a strain.
Implemented: Eq. 4-1 plane-section strain, Eqs. 4-42 to 4-51 fiber integration (linear width profile; Simpson for constant width), Newton-Raphson on
(e0, phi) with the symmetric stiffness of Eq. 4-5, the secant / regula-falsi / bracketing solver of the p. 4-29 strategy, steps a.1-a.4 (centroidal strain for a
given curvature), Eqs. 4-107 to 4-114 flexural deformations, Eqs. 4-115/4-116 elastic shear, Eqs. 4-137/4-138 shear force, Eqs. 4-130 to 4-133 and 4-140 to 4-153
(CIST forces, transverse strain, shear force, average longitudinal strain).
Not implemented: biaxial bending (Eqs. 4-53 to 4-102, rectangular mesh), crack length L_cr (Eq. 4-123), crack inclination limit analysis (Eqs. 4-155 to 4-165),
the form factor and A_q of Eq. 4-116 (inputs), and the hysteretic loop bookkeeping; a column analysis program is not reproduced as a whole.
Nothing is applied to the building model.
"""
from __future__ import annotations

import math


# ---- Eqs. 4-42 to 4-51: section response ---------------------------------------------------------------------
def section_response(e0, phi, y0, fibers, b0, b2, concrete, steel_layers, steel):
    """P, M, EA, EZ, EI of a section by Eqs. 4-47 to 4-51. fibers = [(y_oi, dy)] (strip spans y_oi to y_oi + 2 dy, widths b0 at start and b2 at end),
    concrete(e) and steel(e) return (stress, tangent), steel_layers = [(y, A_s)]. [REF L060 Eq. 4-1, 4-42 to 4-51]"""
    P = M = EA = EZ = EI = 0.0
    for y_oi, dy in fibers:
        f, E = zip(*[concrete(e0 + phi * (y_oi + k * dy - y0)) for k in range(3)])
        db = b2 - b0
        dP = dy * ((f[0] + 4 * f[1] + f[2]) / 3 * b0 + (2 * f[1] + f[2]) / 3 * db)
        dM = dy ** 2 * (2 * (2 * f[1] + f[2]) / 3 * b0 + (-f[0] + 12 * f[1] + 9 * f[2]) / 15 * db) + y_oi * dP
        dEA = dy * ((E[0] + 4 * E[1] + E[2]) / 3 * b0 + (2 * E[1] + E[2]) / 3 * db)
        dEZ = dy ** 2 * (2 * (2 * E[1] + E[2]) / 3 * b0 + (-E[0] + 12 * E[1] + 9 * E[2]) / 15 * db) + y_oi * dEA
        dEI = dy ** 3 * (2 / 15 * (-E[0] + 12 * E[1] + 9 * E[2]) * b0 + 2 / 15 * (-E[0] + 8 * E[1] + 8 * E[2]) * db) + 2 * y_oi * dEZ - y_oi ** 2 * dEA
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
    """Eq. 4-107: Delta = (1/6)(L/M_L)^2 sum (M_j - M_j-1)[phi_j(2M_j + M_j-1) + phi_j-1(M_j + 2M_j-1)], M_0 = phi_0 = 0. [REF L060 Eq. 4-107]"""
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
    f_sv is taken from `steel(e_v)` when given, else it is zero. a_sv_jd_over_s = A_sv jd / s. [REF L060 Eq. 4-146 to 4-152]"""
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


def average_longitudinal_strain(m, m_y, y, e0, e_oy, e_ocr, e_oo, l, l_cr, m_cr):
    """e_oe by step c.1: M <= M_y uses Eqs. 4-140 to 4-142, M > M_y uses Eqs. 4-143 to 4-145. [REF L060 Eq. 4-140 to 4-145]"""
    m_star = m * (l - l_cr) / l_cr
    e_star = e_oo + (e_ocr - e_oo) * abs(m_star / m_cr)
    if m <= m_y:
        return e0 + (e_star - e0) * y / l_cr
    l_y = l * (1.0 - m_y / m)
    if y >= l_y:
        return e_star + (e_oy - e_star) * (l_cr - y) / (l_cr - l_y)
    return e_oy + (e0 - e_oy) * ((l_y - y) / l_y) ** 2
