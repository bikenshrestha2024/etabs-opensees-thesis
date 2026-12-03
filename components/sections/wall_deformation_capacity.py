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


def buckling_kd_max(s_over_db: float, eps_y: float | None = None) -> float:
    """Eq. 6 with Eq. 7: Kd_max = eps_sc / (2 eps_y) = 3 (s/db)^-2.5 / (2 eps_y), eps_y = 0.0021. The paper prints 22.0, 12.6 and 8.0 for s/db of 4, 5 and 6
    (the formula gives 22.3, 12.8 and 8.1); Table 4 rounds s/db 4 to 22 and s/db 5 to 12. [REF L073 Eqs. 6-7]"""
    ey = _s("buckling.eps_y_for_Kd_max") if eps_y is None else eps_y
    return moyer_kowalsky_eps_sc(s_over_db) / (2.0 * ey)


def plastic_rotation_from_kd(kd: float, lp: float, phi_y: float) -> float:
    """Eq. 9: theta_p = Lp phi_y (Kd - 1), with Kd = phi_p / phi_y + 1. [REF L073 Eq. 9]"""
    return lp * phi_y * (kd - 1.0)


def nzs3101_lp(m_over_v: float, lw: float) -> float:
    """NZS 3101 plastic hinge length min(0.15 M/V, 0.5 Lw). [REF L073 Table 1]"""
    return min(_s("nzs3101.Lp.m_over_v_coeff") * m_over_v, _s("nzs3101.Lp.lw_fraction") * lw)


def nz_assessment_lp(k_h_eff: float, lw: float, lsp: float) -> float:
    """NZ Assessment Guideline Lp = k heff + 0.1 Lw + Lsp (pass k heff already multiplied). [REF L073 Table 1]"""
    return k_h_eff + _s("nz.Lp.wall_fraction") * lw + lsp


def nz_k(fu_over_fy: float) -> float:
    """k = 0.2 (fu/fy - 1), not above 0.08. [REF L073 Table 1 notes]"""
    return min(_s("nz.Lp.k_cap"), _s("nz.Lp.k_coeff") * (fu_over_fy - 1.0))


def nz_lsp(db: float, fy_mpa: float) -> float:
    """Strain-penetration length Lsp = 0.022 db fy (fy in MPa; result in the unit of db). [REF L073 Table 1 notes]"""
    return _s("nz.Lp.sp_coeff") * db * fy_mpa


def crowe_kd(c_over_lw: float) -> float:
    """Crowe (2018) unconfined-wall curvature ductility Kd = 15 - 20 c/Lw. [REF L073 Table 1]"""
    return _s("crowe2018.Kd_coeff_a") - _s("crowe2018.Kd_coeff_b") * c_over_lw


def asce41_plastic_rotation(c_over_lw: float, confined: bool) -> float:
    """ASCE 41-17 plastic rotation (Collapse Prevention, low shear stress): confined 0.020 to 0.012, unconfined 0.015 to 0.005 over c/Lw 0.18 to 0.45, linear between. [REF L073 Table 1]"""
    kind = "confined" if confined else "unconfined"
    hi, lo = _s(f"asce41.{kind}.c_le_018"), _s(f"asce41.{kind}.c_ge_045")
    a, b = _s("asce41.c_over_lw_low"), _s("asce41.c_over_lw_high")
    if c_over_lw <= a:
        return hi
    if c_over_lw >= b:
        return lo
    return hi + (lo - hi) * (c_over_lw - a) / (b - a)


def aci318_drift_limit(c_over_lw: float) -> float:
    """ACI 318-14 trigger written as a drift limit theta <= 1 / (600 (1.5 c/Lw)) (Table 1, footnote: theta_p = du/hw). [REF L073 Table 1]"""
    return 1.0 / (_s("aci318.drift_trigger_coeff") * (_s("aci318.drift_trigger_factor") * c_over_lw))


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


def load_database_A1() -> list:
    """The 71 wall tests of Table A1 as dicts (LITERATURE/Components/shegay2019_table_A1.csv). [REF L073 Table A1]"""
    import csv, pathlib
    path = pathlib.Path(__file__).resolve().parents[2] / "LITERATURE" / "Components" / "shegay2019_table_A1.csv"
    with open(path, encoding="utf-8", newline="") as f:
        out = []
        for r in csv.DictReader(f):
            out.append({k: (v if k in ("study", "wall", "shape") else float(v)) for k, v in r.items()})
    return out


def classify_plastic_hinge(s_over_db: float, rho_l_over_limit: float | None = None) -> str:
    """Table 3 s/db criterion: Ductile at or below 6, Limited Ductile at or below 10, otherwise Nominally Ductile. The reinforcement-ratio and thickness
    criteria of Table 3 are registered but need wall data not in Table A1. [REF L073 Table 3]"""
    if s_over_db <= _s("table3.sdb_max.ductile"):
        return "ductile"
    return "limited" if s_over_db <= _s("table3.sdb_max.limited") else "nominal"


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


_SHEGAY_T5_METHODS = ("nz_assessment", "asce41", "proposed_assessment", "nzs3101", "proposed_design")
_SHEGAY_T5_DETAILING = {"ductile": "duct", "nominally_limited": "nom_lim"}


def shegay_prediction_accuracy(method: str, detailing: str = "ductile") -> dict:
    """Table 5 statistics of experimental over predicted curvature ductility for one prediction method: mean accuracy, COV (percent) and the percentage of
    walls under-predicted, for ductile or nominally/limited ductile walls. Statistics of the 2019 test database, not design factors. [REF L073 Table 5]"""
    if method not in _SHEGAY_T5_METHODS:
        raise ValueError(f"method must be one of {_SHEGAY_T5_METHODS}")
    if detailing not in _SHEGAY_T5_DETAILING:
        raise ValueError(f"detailing must be one of {tuple(_SHEGAY_T5_DETAILING)}")
    k = f"shegay2019.table5.{method}.{_SHEGAY_T5_DETAILING[detailing]}."
    return {"mean_accuracy": _s(k[len("shegay2019."):] + "mean_accuracy"), "cov_percent": _s(k[len("shegay2019."):] + "cov_percent"),
            "under_predicted_percent": _s(k[len("shegay2019."):] + "under_predicted_percent")}


def expected_experimental_kd(predicted_kd: float, method: str, detailing: str = "ductile") -> float:
    """Mean experimental curvature ductility implied by a predicted value: predicted x mean accuracy of Table 5. Comparison use only. [REF L073 Table 5]"""
    return predicted_kd * shegay_prediction_accuracy(method, detailing)["mean_accuracy"]
