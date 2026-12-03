"""RC wall deformation-capacity formulae from Shegay et al. (2019) and Ji et al. (2023), for comparison and screening only.

Shegay: curvature-ductility capacity of a flexural wall from a concrete strain limit, capped by a bar-buckling limit on s/db.
Ji: yield drift, the Segura-Wallace drift-capacity limits (Eqs. 4 and 5) and the Adebar effective-stiffness bounds for T-walls at high axial load.
Nothing here is applied to the building model, and a formula result is not engineering acceptance.
[REF L073 Shegay 2019 Earthquake Spectra 35(3) Table 4, Eq. 8] [REF L008 Ji 2023 EESD Eqs. 4-5, Fig. 9]
"""
from __future__ import annotations

from . import verified_source_values as _v

_DUCTILE = ("ductile",)
_LIMITED = ("limited", "nominally", "limited_ductile", "nominally_ductile")


def _s(name: str) -> float:
    return _v.value("shegay2019." + name)


def _j(name: str) -> float:
    return _v.value("ji2023." + name)


def shegay_eps_cm(detailing: str = "ductile", bound: str = "probable") -> float:
    """Concrete compressive strain limit of Table 4: Ductile 0.018 (probable, assessment) / 0.014 (lower bound, design);
    Nominally and Limited Ductile 0.012 / 0.008. [REF L073 Table 4]"""
    d = "ductile" if detailing.lower() in _DUCTILE else "limited" if detailing.lower() in _LIMITED else None
    if d is None or bound not in ("probable", "lower"):
        raise ValueError("detailing is ductile or limited; bound is probable or lower")
    return _s(f"eps_cm.{d}_{bound}")


def shegay_kd_max(s_over_db: float, detailing: str = "ductile") -> float:
    """Kd_max of Table 4: Ductile 22 for s/db at or below 4, 12 at or above 5, linear between; Nominally and Limited Ductile 12. [REF L073 Table 4]"""
    if detailing.lower() in _LIMITED:
        return _s("Kd_max.limited")
    lo, hi = _s("sdb.lower"), _s("sdb.upper")
    k_lo, k_hi = _s("Kd_max.ductile_sdb_le4"), _s("Kd_max.ductile_sdb_ge5")
    if s_over_db <= lo:
        return k_lo
    if s_over_db >= hi:
        return k_hi
    return k_lo + (k_hi - k_lo) * (s_over_db - lo) / (hi - lo)


def moyer_kowalsky_eps_sc(s_over_db: float) -> float:
    """Compression-bar buckling strain eps_sc = 3 (s/db)^-2.5 used by the paper to motivate the s/db limit (Eq. 7, Moyer and Kowalsky 2003). [REF L073 Eq. 7]"""
    return _s("buckling.coeff") * s_over_db ** _s("buckling.exponent")


def shegay_curvature_ductility(c_over_lw: float, eps_y: float, s_over_db: float, detailing: str = "ductile",
                               bound: str = "probable", cap_eps_y: bool = True) -> dict:
    """Kd = eps_cm / (2 eps_y c/Lw), not above Kd_max (Eq. 8). eps_y is capped at 0.0021 when cap_eps_y is True, following the
    definition in the paper's Table 1 notes (the cap is documented there for the NZ guideline limits; applying it to Eq. 8 is this module's reading).
    c is the neutral-axis depth at extreme-fibre strain 0.004. [REF L073 Eq. 8, Table 1]"""
    ey = min(eps_y, _s("eps_y.cap")) if cap_eps_y else eps_y
    kd_strain = shegay_eps_cm(detailing, bound) / (2.0 * ey * c_over_lw)
    kd_max = shegay_kd_max(s_over_db, detailing)
    return {"Kd": min(kd_strain, kd_max), "Kd_strain": kd_strain, "Kd_max": kd_max, "governs": "buckling s/db" if kd_max < kd_strain else "concrete strain"}


def nz_eps_cm(rho_st: float, fyh: float, eps_su: float, fcc: float) -> float:
    """NZ Assessment Guideline concrete strain limit eps_cm = min(0.05, 0.004 + 0.6 rho_st fyh eps_su / f'cc) (fyh and f'cc in the same unit). [REF L073 Table 1]"""
    return min(_s("nz.eps_cm.cap"), _s("nz.eps_cm.base") + _s("nz.eps_cm.coeff") * rho_st * fyh * eps_su / fcc)


def nz_eps_sm(eps_su: float) -> float:
    """NZ Assessment Guideline reinforcement strain limit eps_sm = min(0.06, 0.6 eps_su). [REF L073 Table 1]"""
    return min(_s("nz.eps_sm.cap"), _s("nz.eps_sm.fraction_of_su") * eps_su)


# ---- Ji et al. 2023 -------------------------------------------------------------------------------------------------
def yield_drift(lw: float, hw: float) -> float:
    """theta_y = (11/40) phi_y Hw with phi_y = 0.0025/lw (Wallace and Moehle). lw and Hw in the same unit. [REF L008 Sec. 3.4]"""
    return _j("drift.yield_drift_factor") * _j("drift.yield_curvature_coeff") / lw * hw


def drift_limit_compression(theta_y: float, c: float, b: float, alpha: float | None = None, eps_cu: float | None = None) -> float:
    """Eq. 4: theta_max <= theta_y + alpha eps_cu / (c/b). With neither alpha nor eps_cu given, alpha eps_cu = 0.05 (ACI 318-compliant walls). [REF L008 Eq. 4]"""
    ae = _j("drift.alpha_eps_cu_aci") if alpha is None and eps_cu is None else alpha * eps_cu
    return theta_y + ae / (c / b)


def drift_limit_tension(theta_y: float, c: float, lw: float) -> float:
    """Eq. 5: theta_max <= theta_y + 0.025 / (1 - c/lw), the bar-fracture limit (tensile strain limit 0.05). [REF L008 Eq. 5]"""
    return theta_y + _j("drift.eq5_numerator") / (1.0 - c / lw)


def implied_neutral_axis_depth(theta_pred: float, theta_y: float, b: float, alpha: float, eps_cu: float) -> float:
    """Neutral-axis depth c that Eq. 4 needs to give a printed drift prediction; the paper does not print c, so this exposes it for a consistency check. [REF L008 Sec. 3.4]"""
    return alpha * eps_cu * b / (theta_pred - theta_y)


def adebar_effective_stiffness_bounds(n: float) -> dict:
    """Adebar et al. bounds on Eeff/(Ec Ig) versus axial ratio n: upper 0.6 + n (not above 1), lower 0.2 + 2.5 n (not above 0.7). [REF L008 Fig. 9]"""
    up = min(1.0, _j("stiffness.adebar_upper_a") + n)
    lo = min(_j("stiffness.adebar_lower_cap"), _j("stiffness.adebar_lower_a") + _j("stiffness.adebar_lower_b") * n)
    return {"lower": lo, "upper": up}
