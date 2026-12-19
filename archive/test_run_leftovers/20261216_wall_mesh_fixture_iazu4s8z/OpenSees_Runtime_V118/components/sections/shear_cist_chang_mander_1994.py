"""Shear deformation relations of Chang and Mander (1994), Sec. 4.4, for comparison only.

Covers the uncracked shear stiffness (Eqs. 4-115, 4-116), the yield-penetration length (4-112), the zone sum of the elastic shear deflection (4-124), the plastic
shear deflection (4-125) and the Cyclic Inelastic Strut-Tie equilibrium and strain transformation (4-126 to 4-133). The Park-Paulay cracked stiffness
(4-118, 4-120), the zone lengths of 4-122 and the step-by-step column procedure are not transcribed. Nothing is applied to the building model.
[REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 4.4]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v


def _k(name: str) -> float:
    return _v.value("chang_mander1994.shear." + name)


def uncracked_shear_stiffness(ec: float, area_shear: float, rectangular: bool = True) -> float:
    """Kve = 0.4 Ec Av / f, f = 1.2 rectangular and 1.0 for T, I, hollow. [REF L060 Eq. 4-116]"""
    f = _k("form_factor_rectangular") if rectangular else _k("form_factor_T_I_hollow")
    return _k("G_over_Ec") * ec * area_shear / f


def uncracked_shear_deflection(shear: float, kve: float) -> float:
    """delta = V / Kve. [REF L060 Eq. 4-115]"""
    return shear / kve


def yield_penetration_length_mm(db_mm: float) -> float:
    """Lpy = 32 sqrt(db) with db in mm. [REF L060 Eq. 4-112]"""
    return _k("yield_penetration_coeff_mm") * math.sqrt(db_mm)


def yield_penetration_length_in(db_in: float) -> float:
    """Lpy = 6.35 sqrt(db) with db in inches. [REF L060 Eq. 4-112]"""
    return _k("yield_penetration_coeff_in") * math.sqrt(db_in)


def elastic_shear_deflection(shear: float, le: float, kve: float, lcrc: float, kvc: float, lcrh: float, kvh: float) -> float:
    """Dse = V (Le/Kve + Lcrc/Kvc + Lcrh/Kvh). [REF L060 Eq. 4-124]"""
    return shear * (le / kve + lcrc / kvc + lcrh / kvh)


def plastic_shear_deflection(gamma: float, lpc: float) -> float:
    """Dsp = gamma Lpc. [REF L060 Eq. 4-125]"""
    return gamma * lpc


def cist_shear_force(av_over_s: float, f_sv: float, jd: float, bw: float, f_t: float, theta: float) -> float:
    """V = (Av/s) fsv jd cot(theta) + ft jd bw cot(theta) (2 sin^2 theta); equals the MCFT form at theta = 45 deg. [REF L060 Eq. 4-130]"""
    return av_over_s * f_sv * jd / math.tan(theta) + f_t * jd * bw / math.tan(theta) * 2.0 * math.sin(theta) ** 2


def cist_mcft_tension_ratio(theta: float) -> float:
    """CIST over MCFT concrete-tension term = 2 sin^2 theta, so the printed error is 1 - 2 sin^2 theta. [REF L060 Eq. 4-130, 4-131]"""
    return 2.0 * math.sin(theta) ** 2


def strut_strains(eps_oe: float, eps_v: float, gamma: float, theta: float) -> tuple[float, float]:
    """Tension-tie and compression-strut strains: eps1 = eoe cos2 + ev sin2 + g sin cos, eps2 = eoe cos2 + ev sin2 - g sin cos. [REF L060 Eq. 4-132, 4-133]"""
    base = eps_oe * math.cos(theta) ** 2 + eps_v * math.sin(theta) ** 2
    cross = gamma * math.sin(theta) * math.cos(theta)
    return base + cross, base - cross


# ---- flexural deformation (Sec. 4.4.1, 4.4.2) and cracked-section shear stiffness (Sec. 4.4.3) ---------------------
def flexural_deflection_discrete(moments: list, curvatures: list, length: float) -> float:
    """Delta = (1/6)(L/ML)^2 sum (Mj - Mj-1)[phi_j (2 Mj + Mj-1) + phi_j-1 (Mj + 2 Mj-1)], first point (0, 0) prepended. [REF L060 Eq. 4-107]"""
    m = [0.0] + list(moments)
    p = [0.0] + list(curvatures)
    ml = m[-1]
    total = sum((m[j] - m[j - 1]) * (p[j] * (2 * m[j] + m[j - 1]) + p[j - 1] * (m[j] + 2 * m[j - 1])) for j in range(1, len(m)))
    return (1.0 / 6.0) * (length / ml) ** 2 * total


def effective_flexural_stiffness(m_y: float, length: float, delta_y: float) -> float:
    """EIeff = My L^2 / (3 Delta_y). [REF L060 Eq. 4-108]"""
    return m_y * length ** 2 / (3.0 * delta_y)


def elastic_flexural_deflection(moment: float, length: float, ei_eff: float) -> float:
    """Delta_e = phi_e L^2/3 = M L^2/(3 EIeff). [REF L060 Eq. 4-109]"""
    return moment * length ** 2 / (3.0 * ei_eff)


def plastic_curvature(phi: float, phi_e: float) -> float:
    """phi_p = phi - phi_e. [REF L060 Eq. 4-110]"""
    return phi - phi_e


def plastic_curvature_length(length: float, m_y: float, m_max: float) -> float:
    """Lpc = L - L |My/Mmax|. [REF L060 Eq. 4-111]"""
    return length - length * abs(m_y / m_max)


def plastic_rotation(phi_p: float, lpc: float, lpy: float) -> float:
    """theta_p = phi_p (Lpc/3 + Lpy). [REF L060 Eq. 4-113]"""
    return phi_p * (lpc / 3.0 + lpy)


def plastic_deflection(theta_p: float, length: float, lpc: float) -> float:
    """Delta_p = theta_p (L - Lpc/4). [REF L060 Eq. 4-114]"""
    return theta_p * (length - lpc / 4.0)


def hoop_volumetric_ratio(av: float, s: float, bw: float) -> float:
    """rho_v = Av/(s bw). [REF L060 Eq. 4-119]"""
    return av / (s * bw)


def cracked_shear_stiffness_park_paulay(rho_v: float, theta: float, es: float, ec: float, bw: float, d: float, beta: float = math.pi / 2.0) -> float:
    """Kv = rho_v sin^4(th) sin^4(b) (cot th + cot b) / (sin^4(th) + n rho_v sin^4(b)) Es bw d, n = Es/Ec. [REF L060 Eq. 4-118]"""
    n = es / ec
    s4t, s4b = math.sin(theta) ** 4, math.sin(beta) ** 4
    return rho_v * s4t * s4b * (1.0 / math.tan(theta) + 1.0 / math.tan(beta)) / (s4t + n * rho_v * s4b) * es * bw * d


def cracked_shear_stiffness_90(rho_v: float, theta: float, es: float, ec: float, bw: float, d: float) -> float:
    """Kv = bw d cot(th) / (1/(Es rho_v) + 1/(Ec sin^4 th)) for stirrups at 90 degrees. [REF L060 Eq. 4-120]"""
    return bw * d / math.tan(theta) / (1.0 / (es * rho_v) + 1.0 / (ec * math.sin(theta) ** 4))


def uncracked_zone_length(length: float, m_cr: float, m_max: float) -> float:
    """Le = L |Mcr/Mmax|. [REF L060 Eq. 4-122]"""
    return length * abs(m_cr / m_max)


def cracked_zone_length(length: float, le: float) -> float:
    """Lcr = L - Le. [REF L060 Eq. 4-123]"""
    return length - le


def elastic_shear_deflection_cracked_in_hinge(shear: float, length: float, m_cr: float, m_max: float, kve: float, kvh: float) -> float:
    """Dse = V L [ (1/Kve)(Mcr/Mmax) + (1/Kvh)(1 - Mcr/Mmax) ], cracking shorter than the hinge. [REF L060 Eq. 4-117]"""
    r = m_cr / m_max
    return shear * length * (r / kve + (1.0 - r) / kvh)


def elastic_shear_deflection_cracked_beyond_hinge(shear: float, length: float, l_hinge: float, m_cr: float, m_max: float, kve: float, kvh: float, kvc: float) -> float:
    """Dse = V L [ (1/Kve)(Mcr/Mmax) + (1/Kvh)(Lh/L) + (1/Kvc)(1 - Mcr/Mmax - Lh/L) ]. [REF L060 Eq. 4-121]"""
    r = m_cr / m_max
    return shear * length * (r / kve + (l_hinge / length) / kvh + (1.0 - r - l_hinge / length) / kvc)


# ---- CIST procedure steps (Sec. 4.4.4.1, 4.4.4.2) ----------------------------------------------------------------
def shear_force_no_pdelta(moment: float, length: float) -> float:
    """V = M/L. [REF L060 Eq. 4-137]"""
    return moment / length


def shear_force_with_pdelta(moment: float, length: float, axial: float, delta: float, beta: float = 1.0, alpha: float = 0.0) -> float:
    """V = (M + beta P Delta)/(L + alpha beta Delta), P positive in tension per the report's sign note. [REF L060 Eq. 4-138]"""
    return (moment + beta * axial * delta) / (length + alpha * beta * delta)


def moment_with_pdelta(shear: float, length: float, axial: float, delta: float, beta: float = 1.0) -> float:
    """M = V L - beta P Delta. [REF L060 Eq. 4-139]"""
    return shear * length - beta * axial * delta


def average_strain_distance(l_cr: float, jd: float, theta: float) -> float:
    """y = lesser of Lcr/2 and (jd/2) cot(theta). [REF L060 Sec. 4.4.4.1 (c.1)(i)]"""
    return min(0.5 * l_cr, 0.5 * jd / math.tan(theta))


def centroidal_strain_at_cracked_limit(eps_00: float, eps_ocr: float, m_cr_star: float, m_cr: float) -> float:
    """e*_ocr = e_00 + (e_ocr - e_00) |M*cr/Mcr|. [REF L060 Eq. 4-141]"""
    return eps_00 + (eps_ocr - eps_00) * abs(m_cr_star / m_cr)


def moment_at_cracked_limit(moment: float, length: float, l_cr: float) -> float:
    """M*cr = M (L - Lcr)/Lcr as printed. [REF L060 Eq. 4-142]"""
    return moment * (length - l_cr) / l_cr


def average_longitudinal_strain_elastic(eps_o: float, eps_ocr_star: float, y: float, l_cr: float) -> float:
    """M <= My: e_oe = e_o + (e*_ocr - e_o) y/Lcr. [REF L060 Eq. 4-140]"""
    return eps_o + (eps_ocr_star - eps_o) * y / l_cr


def yield_zone_length(length: float, m_y: float, m: float) -> float:
    """Ly = L (1 - My/M). [REF L060 Eq. 4-145]"""
    return length * (1.0 - m_y / m)


def average_longitudinal_strain_yielded(eps_o: float, eps_oy: float, eps_ocr_star: float, y: float, l_y: float, l_cr: float) -> float:
    """M > My: e_oe = e*_ocr + (e_oy - e*_ocr)(Lcr - y)/(Lcr - Ly) for y >= Ly, or e_oy + (e_o - e_oy)((Ly - y)/Ly)^2 for y < Ly. [REF L060 Eq. 4-143, 4-144]"""
    if y >= l_y:
        return eps_ocr_star + (eps_oy - eps_ocr_star) * (l_cr - y) / (l_cr - l_y)
    return eps_oy + (eps_o - eps_oy) * ((l_y - y) / l_y) ** 2


def strut_force(stress: float, jd: float, bw: float, theta: float) -> float:
    """F = f jd bw cos(theta) for a strut or tie (Eq. 4-146 to 4-149). [REF L060 Eq. 4-146 to 4-149]"""
    return stress * jd * bw * math.cos(theta)


def hoop_force(a_sv: float, f_sv: float, jd: float, s: float, theta: float) -> float:
    """Fv = Asv fsv (jd/s) cot(theta). [REF L060 Eq. 4-150]"""
    return a_sv * f_sv * jd / s / math.tan(theta)


def cist_equilibrium_residual(f_v: float, f_cc1: float, f_co1: float, f_cc2: float, f_co2: float, theta: float) -> float:
    """Fv + (Fcc1 + Fco1 + Fcc2 + Fco2) sin(theta), to be driven to zero (compression struts carry negative stress). [REF L060 Eq. 4-151]"""
    return f_v + (f_cc1 + f_co1 + f_cc2 + f_co2) * math.sin(theta)


def cist_shear_from_struts(f_cc1: float, f_co1: float, f_cc2: float, f_co2: float, theta: float) -> float:
    """V = (Fcc1 + Fco1 - Fcc2 - Fco2) sin(theta). [REF L060 Eq. 4-152]"""
    return (f_cc1 + f_co1 - f_cc2 - f_co2) * math.sin(theta)


def total_deflection(d_e: float, d_p: float, d_se: float, d_sp: float) -> float:
    """Delta = Delta_e + Delta_p + Delta_se + Delta_sp. [REF L060 Eq. 4-103, 4-154]"""
    return d_e + d_p + d_se + d_sp


def crack_angle_limit_analysis(rho_s: float, f_y: float, rho_sv: float, f_yv: float, fc_eff: float, jd: float, length: float) -> dict:
    """Crack inclination by limit analysis: mode 1 both steels yield, tan(th) = sqrt(rho_sv fyv/(rho_s fy)), tu = sqrt(rho_s rho_sv fy fyv);
    mode 2 transverse steel yields and concrete crushes, sin(th) = sqrt(rho_sv fyv/f'c), tu = sqrt((f'c - rho_sv fyv) rho_sv fyv);
    mode 3 th = 45 deg, tu = f'c/2. The lowest tu governs and th is not taken below tan(th_min) = jd/(2L). Returns the angle (rad), mode and tau_u. [REF L060 Eq. 4-155 to 4-166]"""
    th1 = math.atan(math.sqrt(rho_sv * f_yv / (rho_s * f_y)))
    tu1 = math.sqrt(rho_s * rho_sv * f_y * f_yv)
    ratio = rho_sv * f_yv / fc_eff
    th2 = math.asin(math.sqrt(ratio)) if ratio <= 1.0 else None
    tu2 = math.sqrt((fc_eff - rho_sv * f_yv) * rho_sv * f_yv) if ratio <= 1.0 else None
    th3, tu3 = math.pi / 4.0, 0.5 * fc_eff
    modes = [(tu1, 1, th1), (tu3, 3, th3)] + ([(tu2, 2, th2)] if th2 is not None else [])
    tu, mode, th = min(modes)
    th_min = math.atan(jd / (2.0 * length))
    return {"theta": max(th, th_min), "mode": mode, "tau_u": tu, "theta_min": th_min}
