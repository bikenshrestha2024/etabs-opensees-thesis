"""Damper, outrigger-location and MR-damper relations from seven read papers; every constant is read from verified_source_values.

[REF L122 Lak, Zahrai, Mirhosseini and Zeighami 2023 doi:10.1007/s11803-023-2209-5 Eq. 10, Table 2]
[REF L123 Kim and Kang 2017 doi:10.1007/s13296-017-1201-1 Tables 2-4]
[REF L124 Kavyashree, Patil and Rao 2022 doi:10.1007/s41062-021-00645-3 Eq. 13, Tables 1-2]
[REF L172 Morales-Beltran, Turan, Dursun and Nijsse 2018 doi:10.1002/tal.1554 Sects. 3.1-3.4, Table 5]
[REF L125 Xue, Zhang, Luo, Qi and Yan 2023 doi:10.1007/s43452-022-00574-7 Eqs. 16, 28, 30, 33, Tables 5-6]
[REF L126 Kamgar and Rahgozar 2017 doi:10.1007/s13296-014-0172-8 Eqs. 4, 12, 15, 18, Table 1]
[REF L127 Shayanfar, Broujerdian and Ghamari 2020 doi:10.1007/s40996-019-00246-2 verification case]
[REF L128 Kamgar and Rahgozar 2019 doi:10.1007/s42107-019-00142-0 Tables 1-3]
[REF docs/source/components/sections/outrigger_damper_literature.py.md]

Reference only. None of these functions changes a model, a damper card, an NBC 105:2025 load or a default. Each paper stays its own source and the closed-form
or polynomial relations are the papers' own; L126's three optimum-location polynomials were also checked here against an independent numerical energy optimisation
(tests/test_outrigger_damper_literature_20261209.py). L129 (Kasliwal et al. 2026 review) is indexed but contributes no value. Units: damper C in kN/(mm/s)^a unless
the function name says otherwise; lengths m; stiffness kN/m; moments kN*m.
"""
from __future__ import annotations

import math

from . import verified_source_values as _v

value = _v.value

_LOADS = ("uniform", "triangular", "top")


# ------------------------------------------------------------------ L122 Lak et al. 2023
def lak2023_table2(case: str) -> tuple:
    """(C in kN/(mm/s)^a, alpha) of Table 2; case is cfd_linear, test_linear, cfd_nonlinear or test_nonlinear. [REF L122]"""
    if case not in ("cfd_linear", "test_linear", "cfd_nonlinear", "test_nonlinear"):
        raise ValueError(f"unknown Lak 2023 case {case!r}")
    return value(f"lak2023.table2.{case}.C"), value(f"lak2023.table2.{case}.alpha")


def lak2023_closed_form_c_kN_s_per_mm(udot_mm_s: float) -> float:
    """Eq. 10 closed-form coefficient of the linear damper, C = 1.42 + 0.004 udot (kN s/mm, udot in mm/s). [REF L122]"""
    return value("lak2023.eq10.c0", "kN*s/mm") + value("lak2023.eq10.c1") * float(udot_mm_s)


def damper_force_kN(c: float, alpha: float, velocity_mm_s: float) -> float:
    """F = C sign(v) |v|^alpha with C in kN/(mm/s)^a and v in mm/s (the form every Table 2 row is fitted to). [REF L122]"""
    v = float(velocity_mm_s)
    return math.copysign(abs(v) ** float(alpha), v) * float(c)


# ------------------------------------------------------------------ L125 Xue et al. 2023
def xue2023_equivalent_c(c: float, f: float, alpha: float) -> float:
    """Eq. 16 equivalent coefficient of a lever-amplified damper, Ce = f^(alpha+1) C. [REF L125]"""
    return float(c) * float(f) ** (float(alpha) + 1.0)


def xue2023_similitude_c_scale(length_scale: float, alpha: float) -> float:
    """Scale factor of C at a length scale s with force 1/s^2 and time sqrt(s): s^(2 - 0.5 alpha) (1/4 and alpha 0.3 give about 1/13). [REF L125]"""
    return float(length_scale) ** (2.0 - 0.5 * float(alpha))


def xue2023_ke(ko: float, kd: float, f: float = 1.0) -> float:
    """ke = Ko / Kde with Kde = f^2 Kd, the ratio of the support stiffness to the damper stiffness seen at the damper. [REF L125]"""
    return float(ko) / (float(f) ** 2 * float(kd))


def xue2023_working_efficiency(ke: float, alpha: float) -> float:
    """beta = ke^(1+alpha) / (ke^(1+alpha) + 1). [REF L125]"""
    x = float(ke) ** (1.0 + float(alpha))
    return x / (x + 1.0)


def xue2023_ke_min(beta: float = 0.9, alpha: float = 1.0) -> float:
    """Smallest ke for a target working efficiency, (beta/(1-beta))^(1/(1+alpha)); beta 0.9 gives 9^(1/(1+alpha)) of Eq. 33, and 3 for a linear damper. [REF L125]"""
    if not 0.0 < beta < 1.0:
        raise ValueError("beta must lie in (0, 1)")
    return (float(beta) / (1.0 - float(beta))) ** (1.0 / (1.0 + float(alpha)))


def xue2023_jgj297_ko_min(c: float, period_s: float) -> float:
    """Eq. 28 (JGJ 297) support stiffness for a linear damper, Ko >= 6 pi C / T. [REF L125]"""
    return value("xue2023.jgj297.Ko_coeff") * math.pi * float(c) / float(period_s)


# ------------------------------------------------------------------ L126 Kamgar and Rahgozar 2017
def kamgar2017_eta(a: float, d: float, io: float) -> float:
    """eta = A d^2 / I with A the exterior-column area, d the column-to-core lever arm and I the core inertia. [REF L126]"""
    return float(a) * float(d) ** 2 / float(io)


def kamgar2017_mu(a: float, d: float, io: float, height: float) -> float:
    """mu = A d^3 / (Io L). [REF L126]"""
    return float(a) * float(d) ** 3 / (float(io) * float(height))


def kamgar2017_spring_k(e: float, io: float, a: float, d: float, a_star: float, rigid: bool = False) -> float:
    """Eq. 4 equivalent rotational spring k = 12 E Io A d^2 / (A d^3 + 24 a* Io); rigid=True is the limit A d^3 -> 0, k = E A d^2 / (2 a*). [REF L126]"""
    if rigid:
        return float(e) * float(a) * float(d) ** 2 / (2.0 * float(a_star))
    return 12.0 * e * io * a * d ** 2 / (a * d ** 3 + 24.0 * a_star * io)


def _poly_uniform(x, mu, eta):
    return (x ** 4 * (480 + 240 * eta) + x ** 3 * (44 * mu - 864 - 432 * eta + 8 * mu * eta)
            + x ** 2 * (288 + 144 * eta - 84 * mu - 12 * mu * eta + mu ** 2) + x * (36 * mu - 2 * mu ** 2) + mu ** 2)


def _poly_triangular(x, mu, eta):
    return (x ** 5 * (168 + 84 * eta) + x ** 4 * (15 * mu + 3 * mu * eta) + x ** 3 * (mu ** 2 / 3 - 216 * eta - 432)
            + x ** 2 * (192 + 96 * eta - 42 * mu - 6 * mu * eta) + x * (24 * mu - mu ** 2) + 2 * mu ** 2 / 3)


def _poly_top(x, mu, eta):
    return x ** 3 * (864 + 432 * eta) + x ** 2 * (84 * mu - 576 - 288 * eta + 12 * mu * eta) + x * (-72 * mu + 2 * mu ** 2) - 2 * mu ** 2


_POLY = {"uniform": _poly_uniform, "triangular": _poly_triangular, "top": _poly_top}


def kamgar2017_optimum_alpha(load: str, mu: float, eta: float) -> float:
    """Optimum outrigger location x/L (measured from the base) for a uniform, triangular or top-concentrated load: the unique root in (0, 1) of Eq. 12, 15 or 18. [REF L126]"""
    if load not in _LOADS:
        raise ValueError(f"load must be one of {_LOADS}")
    f = _POLY[load]
    n = 4000
    xs = [1e-6 + (1.0 - 1e-6) * i / n for i in range(n + 1)]
    ys = [f(x, mu, eta) for x in xs]
    roots = []
    for i in range(n):
        if ys[i] == 0.0:
            roots.append(xs[i])
        elif ys[i] * ys[i + 1] < 0.0:
            lo, hi = xs[i], xs[i + 1]
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                if f(lo, mu, eta) * f(mid, mu, eta) <= 0.0:
                    hi = mid
                else:
                    lo = mid
            roots.append(0.5 * (lo + hi))
    if len(roots) != 1:
        raise ValueError(f"expected one root in (0, 1) for {load!r}, mu={mu}, eta={eta}; found {len(roots)}")
    return roots[0]


def kamgar2017_rigid_limit(load: str) -> float:
    """Optimum x/L for a rigid outrigger (mu = 0; the result does not depend on eta): 0.4417, 0.4903 and 2/3 for uniform, triangular and top loads. [REF L126]"""
    return kamgar2017_optimum_alpha(load, 0.0, 1.0)


# ------------------------------------------------------------------ L128 Kamgar and Rahgozar 2019
def kamgar2019_roof_reduction(n_belts: str) -> float:
    """Fractional roof-displacement reduction of the proposed belt-truss locations against Stafford Smith's, from Table 2 (n_belts one, two or three). [REF L128]"""
    s, p = value(f"kamgar2019.roof.{n_belts}.smith"), value(f"kamgar2019.roof.{n_belts}.proposed")
    return (s - p) / s


def kamgar2019_axial_reduction(n_belts: str) -> float:
    """Fractional first-storey column axial-force reduction against Stafford Smith's locations, from Table 3. [REF L128]"""
    s, p = value(f"kamgar2019.axial.{n_belts}.smith"), value(f"kamgar2019.axial.{n_belts}.proposed")
    return (s - p) / s


# ------------------------------------------------------------------ L123 Kim and Kang 2017
def kim2017_total_mass_kg() -> float:
    """Total model mass, storeys x mass per storey (equals the printed 2.0e7 kg). [REF L123]"""
    return value("kim2017.model.storeys") * value("kim2017.model.storey_mass")


def kim2017_passive_average_j() -> dict:
    """Mean of the wind and earthquake J1 values of each passive MR damper (Tables 2 and 3), the figure Table 4's fuzzy controller average is compared with. [REF L123]"""
    return {f"damper{i}": 0.5 * (value(f"kim2017.table{i + 1}.wind.J1") + value(f"kim2017.table{i + 1}.eq.J1")) for i in (1, 2)}


# ------------------------------------------------------------------ L124 Kavyashree et al. 2022
def kavyashree2022_cpdamp_kNms(cvis_kN_s_per_m: float, e_m: float) -> float:
    """Eq. 13, Cpdamp = 8 Cvis e^2 (kN m s): rotational damping of the eight dampers of one direction acting through lever arm e. [REF L124]"""
    return value("kavyashree2022.eq13.coeff") * float(cvis_kN_s_per_m) * float(e_m) ** 2


def kavyashree2022_core_area_m2() -> float:
    """Core area from the printed geometry, outer square minus the inner square (equals the printed 23 m2). [REF L124]"""
    b, t = value("kavyashree2022.model.core"), value("kavyashree2022.model.core_wall")
    return b ** 2 - (b - 2 * t) ** 2


def kavyashree2022_core_inertia_m4() -> float:
    """Core second moment of area of the hollow square (equals the printed 507.91 m4). [REF L124]"""
    b, t = value("kavyashree2022.model.core"), value("kavyashree2022.model.core_wall")
    return (b ** 4 - (b - 2 * t) ** 4) / 12.0


def kavyashree2022_mass_per_m_readings() -> tuple:
    """Three readings of the printed mass per metre (core plus slab over the 3.5 m storey): full slab, slab net of the core outer footprint, slab net of the core inner footprint; none equals the printed 90308.6 kg/m. [REF L124]"""
    rho, h, ts, plan = value("kavyashree2022.model.rho"), value("kavyashree2022.model.storey_height"), value("kavyashree2022.model.slab"), value("kavyashree2022.model.plan")
    b, t = value("kavyashree2022.model.core"), value("kavyashree2022.model.core_wall")
    core = kavyashree2022_core_area_m2() * rho
    return tuple(core + ts * (plan ** 2 - a) * rho / h for a in (0.0, b ** 2, (b - 2 * t) ** 2))


def kavyashree2022_peak_reduction(record: str, case: str) -> float:
    """Fractional peak top-displacement reduction of case (viscous, mr_on or mr_pid) against uncontrolled for record elcentro or kobe (Table 1). [REF L124]"""
    u, c = value(f"kavyashree2022.table1.{record}.uncontrolled.disp"), value(f"kavyashree2022.table1.{record}.{case}.disp")
    return (u - c) / u


# ------------------------------------------------------------------ L127 Shayanfar et al. 2020
def shayanfar2020_verification_difference() -> float:
    """Relative difference of the roof displacement from the proposed equations against finite elements in the 67 m verification case (0.45 %). [REF L127]"""
    fe, eq = value("shayanfar2020.verify.fe_roof"), value("shayanfar2020.verify.eq_roof")
    return abs(eq - fe) / fe


# ------------------------------------------------------------------ L172 Morales-Beltran et al. 2018
def morales2018_optimum(configuration: str) -> dict:
    """Optimum linear damped-outrigger data of the 210 m, 60-storey 2D model; Cd in kN*s/m (exponent 1), zeta absolute. [REF L172 Sects. 3.1-3.4]

    configuration is single, double or combined. Reference only: the Cd belongs to that model's core and outrigger stiffness and is not transferable to the 25-storey 3D model.
    """
    g = lambda k, u: value("morales2018." + k, u)
    if configuration == "single":
        card = dict(lambda_min=g("single.lambda_min", "1"), lambda_max=g("single.lambda_max", "1"), Cd_kN_s_per_m=g("single.Cd_opt", "kN*s/m"),
                    zeta_absolute=g("single.zeta_opt", "1"))
    elif configuration == "double":
        card = {"lambda": (g("double.lambda1", "1"), g("double.lambda2_max", "1")),
                "Cd_kN_s_per_m": (g("double.Cd1", "kN*s/m"), g("double.Cd2_lambda0.8", "kN*s/m")), "zeta_absolute": g("double.zeta_opt", "1")}
    elif configuration == "combined":
        card = {"lambda": (g("double.lambda1", "1"), g("double.lambda2_min", "1")), "damped_level": 0.5, "fixed_level": 0.7,
                "Cd_kN_s_per_m": g("double.Cd1", "kN*s/m"), "zeta_absolute": g("combined.zeta_opt", "1")}
    else:
        raise ValueError("configuration must be single, double or combined")
    card.update(alpha=g("fvd.alpha", "1"), source="L172", reference_only=True, status="TRANSFERRED_NOT_CALIBRATED")
    return card


def morales2018_position_check(lambda_h: float) -> dict:
    """Is a single damped outrigger at lambda = z / H inside the 0.7 to 0.8 band that L172 found optimum for increasing damping? [REF L172 Sect. 3.1]"""
    lo, hi = value("morales2018.single.lambda_min", "1"), value("morales2018.single.lambda_max", "1")
    return dict(lambda_h=float(lambda_h), band=(lo, hi), inside_optimum_band=lo <= float(lambda_h) <= hi, source="L172", reference_only=True)
