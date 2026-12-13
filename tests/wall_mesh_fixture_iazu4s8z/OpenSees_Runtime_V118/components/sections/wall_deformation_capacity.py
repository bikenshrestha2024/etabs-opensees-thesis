"""RC wall deformation-capacity formulae from Shegay et al. (2019) and Ji et al. (2023), for comparison and screening only.

Shegay: curvature-ductility capacity of a flexural wall from a concrete strain limit, capped by a bar-buckling limit on s/db.
Ji: yield drift, the Segura-Wallace drift-capacity limits (Eqs. 4 and 5) and the Adebar effective-stiffness bounds for T-walls at high axial load.
Nothing here is applied to the building model, and a formula result is not engineering acceptance.
[REF L073 Shegay 2019 Earthquake Spectra 35(3) Table 4, Eq. 8] [REF L008 Ji 2023 EESD Eqs. 4-5, Fig. 9]
Second, complete read of L073 (2026-12-04) adds Eqs. 1-3, 5-6, the Fig. 4 and 5 trend lines, the Table 5 R2 and gradient statistics and an approximate Eq. 1-2 reproduction of the database.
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


def plastic_rotation_from_displacement(delta_u: float, h_eff: float, phi_y: float, lp: float, lsp: float = 0.0) -> dict:
    """Eq. 1 (lumped plasticity): delta_y = phi_y h_eff^2 / 3 and theta_p = (delta_u - delta_y) / (h_eff - (0.5 Lp - Lsp)).
    Lengths in one unit, phi_y in 1/length. Returns theta_p and delta_y. [REF L073 Eq. 1, Fig. 3]"""
    dy = phi_y * h_eff ** 2 / _s("eq1.dy_denominator")
    return {"theta_p": (delta_u - dy) / (h_eff - (_s("eq1.lp_half_factor") * lp - lsp)), "delta_y": dy}


def kd_from_plastic_rotation(theta_p: float, lp: float, phi_y: float) -> float:
    """Curvature ductility from plastic rotation, Kd = theta_p / (Lp phi_y) + 1 (inverse of Eq. 9; Table 1 note Kd = phi_p / phi_y + 1). [REF L073 Eq. 9, Table 1]"""
    return theta_p / (lp * phi_y) + 1.0


def kd_from_asce41_rotation(theta_p: float, eps_y: float) -> float:
    """Eq. 2: Kd = theta_p / eps_y + 1, valid for the ASCE 41-17 hinge length Lp = 0.5 Lw with phi_y = 2 eps_y / Lw. [REF L073 Eq. 2]"""
    return theta_p / eps_y + _s("eq2.kd_offset")


def asce41_equivalent_kd(c_over_lw: float, confined: bool, eps_y: float | None = None) -> float:
    """ASCE 41-17 Collapse Prevention plastic rotation of Table 1 converted to curvature ductility with Eq. 2 (eps_y defaults to the 0.0021 used in the paper). [REF L073 Eq. 2, Table 1]"""
    ey = _s("buckling.eps_y_for_Kd_max") if eps_y is None else eps_y
    return kd_from_asce41_rotation(asce41_plastic_rotation(c_over_lw, confined), ey)


def curvature_capacity_concrete(eps_cm: float, c: float) -> float:
    """Eq. 3: phi_cap = eps_cm / c (plane sections; c in the length unit of the result's reciprocal). [REF L073 Eq. 3]"""
    return eps_cm / c


def curvature_capacity_buckling(eps_sc: float, lw: float) -> float:
    """Eq. 5: phi_cap = eps_sc / Lw, the curvature at the buckling strain parameter eps_sc (Eq. 7). Eq. 6 divides by phi_y = 2 eps_y / Lw (see buckling_kd_max). [REF L073 Eqs. 5-7]"""
    return eps_sc / lw


_FIG_TREND_PANELS = ("4a", "4b", "4c", "4d", "4e", "4f", "5a", "5b")


def shegay_trend_line(panel: str, x: float) -> float:
    """Trend lines printed in Figs. 4 and 5 for the experimental curvature ductility of the 71-wall database: 4a/4b against c/Lw (NZS 3101 / NZ Assessment Lp),
    4c/4d against s/db, 4e/4f against Vu/(Ag sqrt(f'c)); 5a Ductile walls with s/db at or below 5, 5b Nominally and Limited Ductile. The annotations print
    rounded coefficients, so values are descriptive of the 2019 database only. [REF L073 Figs. 4, 5]"""
    if panel not in _FIG_TREND_PANELS:
        raise ValueError(f"panel must be one of {_FIG_TREND_PANELS}")
    return _s(f"fig{panel}.intercept") + _s(f"fig{panel}.slope") * x


def shegay_trend_stats(method: str, detailing: str, parameter: str) -> dict:
    """Table 5 R2 and standardized trendline gradient m of the accuracy ratio against parameter 'c_over_Lw', 's_over_db' or 'shear' for one method
    (nz_assessment, asce41, proposed_assessment, nzs3101, proposed_design) and detailing ('ductile' or 'nominally_limited'). [REF L073 Table 5]"""
    if method not in _SHEGAY_T5_METHODS:
        raise ValueError(f"method must be one of {_SHEGAY_T5_METHODS}")
    if detailing not in _SHEGAY_T5_DETAILING:
        raise ValueError(f"detailing must be one of {tuple(_SHEGAY_T5_DETAILING)}")
    if parameter not in ("c_over_Lw", "s_over_db", "shear"):
        raise ValueError("parameter must be c_over_Lw, s_over_db or shear")
    k = f"table5.{method}.{_SHEGAY_T5_DETAILING[detailing]}."
    return {"R2": _s(k + "R2_" + parameter), "m": _s(k + "m_" + parameter)}


def kd_from_database_wall(wall: dict, eps_y: float | None = None, lsp_over_lw: float = 0.0) -> float:
    """APPROXIMATE experimental curvature ductility of one Table A1 wall using Eq. 1 with the NZS 3101 hinge length Lp = min(0.15 heff, 0.5 Lw).
    Per-wall eps_y, fy, db and the effective height are not in Table A1, so heff = (M/(V Lw)) Lw is assumed and eps_y defaults to the 0.0021 cap;
    the paper's own Fig. 4a used the test values, so this reproduces its trend only roughly. Lw is taken as 1 (all terms scale with Lw). [REF L073 Eqs. 1, 9, Table 1, Fig. 4a]"""
    ey = _s("eps_y.cap") if eps_y is None else eps_y
    heff = wall["M_over_VLw"]
    phi_y = _s("eq4.phi_y_factor") * ey
    lp = nzs3101_lp(heff, 1.0)
    out = plastic_rotation_from_displacement(wall["drift_capacity_percent"] / 100.0 * heff, heff, phi_y, lp, lsp_over_lw)
    return kd_from_plastic_rotation(out["theta_p"], lp, phi_y)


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
