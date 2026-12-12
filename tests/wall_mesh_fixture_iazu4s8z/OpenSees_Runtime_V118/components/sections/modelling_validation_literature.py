"""Reference-only helpers for the L150-L163 upload set (2026-12-09): wall and frame modelling validation, Rayleigh damping, viscous dampers, record selection.

Every number comes from ``verified_source_values``; nothing here is an NBC 105:2025 value, a model default or an engineering acceptance.
Verdict gate: SOURCE_CHECKED only.
"""
from __future__ import annotations

import math

from . import verified_source_values as _v


def rayleigh_coefficients(zeta: float, omega_1: float, omega_2: float) -> tuple[float, float]:
    """[REF L150] Rayleigh mass and stiffness coefficients (a0, a1) giving damping ratio ``zeta`` at circular frequencies omega_1 and omega_2 (rad/s)."""
    if zeta < 0:
        raise ValueError("damping ratio must not be negative")
    if omega_1 <= 0 or omega_2 <= 0 or omega_1 == omega_2:
        raise ValueError("anchor frequencies must be positive and different")
    s = omega_1 + omega_2
    return 2.0 * zeta * omega_1 * omega_2 / s, 2.0 * zeta / s


def rayleigh_ratio(a0: float, a1: float, omega: float) -> float:
    """[REF L150] Damping ratio a0/(2 omega) + a1 omega/2 produced by Rayleigh coefficients at circular frequency omega."""
    if omega <= 0:
        raise ValueError("omega must be positive")
    return a0 / (2.0 * omega) + a1 * omega / 2.0


def sun2023_target_within_asce_cap() -> bool:
    """[REF L150] True when the paper's Rayleigh target ratio does not exceed the ASCE 7-16 cap it quotes."""
    return _v.value("sun2023.damping.target") <= _v.value("sun2023.damping.asce7_cap")


def relative_error(calculated: float, measured: float) -> float:
    """[REF L151] (calculated - measured) / measured; positive means over-prediction."""
    if measured == 0:
        raise ValueError("measured reference must be non-zero")
    return (calculated - measured) / measured


def _j(key_calc: str, key_meas: str) -> float:
    return relative_error(_v.value("janevski2023." + key_calc), _v.value("janevski2023." + key_meas))


def janevski2023_wall_drift_error() -> float:
    """[REF L151] Relative error of the maximum wall-direction drift, strongest test."""
    return _j("drift.wall_calc", "drift.wall_meas")


def janevski2023_frame_drift_error() -> float:
    """[REF L151] Relative error of the maximum frame-direction drift."""
    return _j("drift.frame_calc", "drift.frame_meas")


def janevski2023_wall_acc_error() -> float:
    """[REF L151] Relative error of the maximum wall-direction acceleration."""
    return _j("acc.wall_calc", "acc.wall_meas")


def janevski2023_frame_acc_error() -> float:
    """[REF L151] Relative error of the maximum frame-direction acceleration."""
    return _j("acc.frame_calc", "acc.frame_meas")


def alpha_in_range(alpha: float, source: str) -> bool:
    """[REF L158] Whether a damper velocity exponent lies in the range quoted by ``dedomenico2021`` (L158) or ``kiral2024`` (L159)."""
    if source == "dedomenico2021":
        return _v.value("dedomenico2021.alpha.comm_min") <= alpha <= _v.value("dedomenico2021.alpha.comm_max")
    if source == "kiral2024":
        return _v.value("kiral2024.alpha.min") <= alpha <= _v.value("kiral2024.alpha.max")
    raise ValueError("source must be 'dedomenico2021' or 'kiral2024'")


def pant2016_count_meets_minimum(n_records: int) -> bool:
    """[REF L160] Whether a record count reaches the seven time histories found sufficient for isolation displacement demand (isolated structures only)."""
    return n_records >= _v.value("pant2016.records.min")


def damping_survey() -> list[dict]:
    """[REF L150] Rayleigh damping set-ups in the tall-building and wall NLTHA papers read: ratio, anchor modes and stiffness basis (as stated by each paper)."""
    v = _v.value
    return [
        {"source": "L150", "ratio": v("sun2023.damping.target"), "modes": (int(v("sun2023.damping.mode_a")), int(v("sun2023.damping.mode_b"))), "stiffness_basis": "tangent"},
        {"source": "L139", "ratio": v("budak2022.damping.target"), "modes": (int(v("budak2022.damping.mode_a")), int(v("budak2022.damping.mode_b"))), "stiffness_basis": "not stated"},
        {"source": "L153", "ratio": v("zapata2025.damping.target"), "modes": (int(v("zapata2025.damping.mode_a")), int(v("zapata2025.damping.mode_b"))), "stiffness_basis": "initial"},
        {"source": "L154", "ratio": v("deng2026.damping.target"), "modes": (), "stiffness_basis": "tangent"},
        {"source": "L152", "ratio": v("tsai2025.damping.post_sim"), "modes": (1, 2), "stiffness_basis": "not stated"},
    ]


def damping_basis_conflict() -> bool:
    """[REF L153] True when the surveyed papers use more than one stiffness basis (initial and tangent) for Rayleigh damping."""
    return {"initial", "tangent"} <= {r["stiffness_basis"] for r in damping_survey()}


def zapata2025_slab_inertia_fractions() -> list[float]:
    """[REF L153] Slab inertia fractions of gross inertia used by the linear-slab cases, sorted ascending."""
    keys = ("ig_ls10", "ig_ls25", "ig_ls40", "ig_ls50", "ig_ls100")
    return sorted(_v.value("zapata2025.slab." + k) for k in keys)


def fvd_alpha_bracket() -> tuple[float, float]:
    """[REF L115] Thesis FVD velocity-exponent bracket (0.3 to 1.0); the end cases are the ones Altieri et al. 2018 compare."""
    return (_v.value("altieri2018.alpha.low"), _v.value("altieri2018.alpha.high"))


def alpha_in_fvd_bracket(alpha: float) -> bool:
    """[REF L115] True when alpha lies inside the thesis FVD bracket (inclusive)."""
    lo, hi = fvd_alpha_bracket()
    return lo <= float(alpha) <= hi


def rayleigh_modal_difference(zeta_target: float, a0: float, a1: float, omegas) -> dict:
    """[REF L035] Rayleigh damping ratio per circular frequency against the modal target ratio.

    Output: rows of omega, rayleigh, target, difference (rayleigh minus target) and max_abs_difference.
    """
    rows = []
    for w in omegas:
        z = rayleigh_ratio(a0, a1, w)
        rows.append({"omega": float(w), "rayleigh": z, "target": float(zeta_target), "difference": z - float(zeta_target)})
    return {"rows": rows, "max_abs_difference": max((abs(r["difference"]) for r in rows), default=0.0)}


def record_plan_status(n_pairs: int, n_pulse_like: int, n_basin_long_period: int) -> dict:
    """[REF L114] Check a ground-motion plan: three-pair NBC minimum, 7 to 11 pairs recommended, pulse-like and basin subsets present.

    The 7 to 11 range and the two subsets are thesis recommendations, not code clauses.
    """
    return {
        "meets_nbc_minimum": int(n_pairs) >= 3,
        "in_recommended_range": 7 <= int(n_pairs) <= 11,
        "has_pulse_subset": int(n_pulse_like) >= 1,
        "has_basin_record": int(n_basin_long_period) >= 1,
    }


def baker2007_pulse_indicator(pgv_ratio: float, energy_ratio: float) -> float:
    """[REF L164] Baker 2007 Eq. 3 pulse indicator from the residual-to-original PGV ratio and energy ratio, both in 0..1.

    The ratios come from the wavelet pulse extraction, which is not implemented here.
    """
    for r in (pgv_ratio, energy_ratio):
        if not (isinstance(r, (int, float)) and math.isfinite(r) and 0.0 <= r <= 1.0):
            raise ValueError("PGV ratio and energy ratio must be finite numbers between 0 and 1")
    z = _v.value("baker2007.logit.c0") + _v.value("baker2007.logit.c_pgv") * pgv_ratio + _v.value("baker2007.logit.c_energy") * energy_ratio
    return 1.0 / (1.0 + math.exp(z))


def baker2007_pulse_class(indicator: float) -> str:
    """[REF L164] 'pulse-like' above 0.85, 'non-pulse-like' below 0.15, otherwise 'ambiguous' (Baker 2007)."""
    if indicator > _v.value("baker2007.pulse_threshold"):
        return "pulse-like"
    if indicator < _v.value("baker2007.nonpulse_threshold"):
        return "non-pulse-like"
    return "ambiguous"


def baker2007_directivity_pulse(*, indicator: float, t20_orig_s: float, t10_pulse_s: float, pgv_m_s: float) -> bool:
    """[REF L164] All three Baker 2007 criteria: indicator above 0.85, early pulse (t20 of the original record later than t10 of the pulse), PGV above 30 cm/s."""
    return (baker2007_pulse_class(indicator) == "pulse-like"
            and t20_orig_s > t10_pulse_s
            and pgv_m_s > _v.value("baker2007.pgv_min"))


def baker2007_expected_pulse_period_s(mw: float, n_sigma: float = 0.0) -> float:
    """[REF L164] Baker 2007 Eq. 5: Tp = exp(-5.78 + 1.02 Mw + n_sigma 0.55) seconds, to compare with the fundamental period of the structure."""
    return math.exp(_v.value("baker2007.tp.c0") + _v.value("baker2007.tp.c_mw") * mw + n_sigma * _v.value("baker2007.tp.sigma_ln"))


def l158_brace_stiffness(es: float, ab: float, lb: float) -> float:
    """[REF L158] Axial stiffness kb = Es Ab / Lb of the damper support brace (L158 Eq. 12)."""
    if es <= 0 or ab <= 0 or lb <= 0:
        raise ValueError("es, ab and lb must be positive")
    return es * ab / lb


def l158_rho(*, cd: float, alpha: float, kb: float, omega: float, delta_d0: float, u_tot: float) -> float:
    """[REF L158] Solve L158 Eq. 15 for rho = keq / cd, so the ViscousDamper K is rho * cd.

    rho = (1/u_tot) * (omega*delta_d0 / (1 + cd*rho/(kb - cd*rho)))**alpha, which equals
    (omega*delta_d0*(kb - cd*rho)/kb)**alpha / u_tot. The right side falls as rho rises on
    (0, kb/cd), so bisection finds the single root. Units must be consistent (for example
    kN, m, s). omega is the first natural circular frequency, delta_d0 the damper-axis
    amplitude (inter-storey drift times cos theta), u_tot the printed total elongation
    (10.8 mm in L158 for its S275 brace; frame specific, not a thesis value).

    Reference only: L158 is a steel frame with an EC8 spectrum. The thesis K still
    needs its own native modal run.
    """
    if min(cd, alpha, kb, omega, delta_d0, u_tot) <= 0:
        raise ValueError("all arguments must be positive")
    hi = kb / cd
    lo = 0.0

    def f(r):
        return (omega * delta_d0 * (kb - cd * r) / kb) ** alpha / u_tot - r

    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def l158_drift_cov(drifts) -> float:
    """[REF L158] Coefficient of variation of the maximum interstorey drift ratio across storeys (convergence measure of the Eq. 16 loop).

    Population standard deviation divided by the mean. The paper says only "standard deviation divided by average"; the divisor is not stated.
    """
    d = [float(x) for x in drifts]
    if not d or sum(d) <= 0:
        raise ValueError("drifts must be non-empty with a positive mean")
    mean = sum(d) / len(d)
    return math.sqrt(sum((x - mean) ** 2 for x in d) / len(d)) / mean


def l158_cd_update(cd, drift_max, drift_target: float, gamma: float | None = None) -> dict:
    """[REF L158 Eq. 16] One sequential update c_(n+1) = c_n * (drift_max / drift_target) ** gamma for each damper level.

    Output: new coefficients, the convergence factor used, the drift CoV before the update and notes. gamma defaults to the registered 2.0
    of the paper; values above 4.0 are flagged as not recommended, not blocked. A level with zero drift returns zero damping, which is the
    paper's finding that some storeys need no damper. Reference only: the paper's frames have interstorey dampers and no outrigger, so
    applying this to outrigger diagonals is a thesis choice that needs its own native NLTHA loop.
    """
    cds = [float(x) for x in cd]
    drifts = [float(x) for x in drift_max]
    if len(cds) != len(drifts) or not cds:
        raise ValueError("cd and drift_max need the same non-zero length")
    if min(cds) < 0 or min(drifts) < 0:
        raise ValueError("cd and drift_max must not be negative")
    if not float(drift_target) > 0:
        raise ValueError("drift_target must be positive")
    g = _v.value("l158.update.gamma") if gamma is None else float(gamma)
    if not g > 0:
        raise ValueError("gamma must be positive")
    notes = []
    if g > _v.value("l158.update.gamma_not_above"):
        notes.append("gamma %.3g exceeds %.3g: not recommended by L158 (fluctuation, may not converge)" % (g, _v.value("l158.update.gamma_not_above")))
    cov = l158_drift_cov(drifts) if sum(drifts) > 0 else float("nan")
    return {"cd": [c * (d / float(drift_target)) ** g for c, d in zip(cds, drifts)], "gamma": g, "cov_before": cov, "notes": notes}


def _pos(**kw):
    for k, x in kw.items():
        if not (isinstance(x, (int, float)) and x > 0 and x == x and x != float("inf")):
            raise ValueError(f"{k} must be a positive finite number")


def l154_tensile_softening_stiffness(*, fcr: float, l_ele: float, gf: float) -> float:
    """[REF L154] Eq. 1: regularised concrete tensile softening stiffness Ets = fcr^2 * Lele / (2 Gf).

    Consistent units, for example MPa, mm and N/mm. Ets grows with the element length so the dissipated energy stays Gf.
    """
    _pos(fcr=fcr, l_ele=l_ele, gf=gf)
    return fcr ** 2 * l_ele / (2.0 * gf)


def l154_eps20(*, gcf: float, fc: float, ec: float, eps0: float, l_ele: float) -> float:
    """[REF L154] Eq. 2 (Coleman and Spacone 2001): strain at 20 percent of peak compressive strength, eps20 = Gcf/(0.6 fc Lele) - 0.6 fc/E + eps0."""
    _pos(gcf=gcf, fc=fc, ec=ec, eps0=eps0, l_ele=l_ele)
    return gcf / (0.6 * fc * l_ele) - 0.6 * fc / ec + eps0


def l154_eps_u_regularized(*, eps_y: float, eps_u_exp: float, l_gauge: float, l_ele: float) -> float:
    """[REF L154] Eq. 3 (Pugh et al. 2015): regularised ultimate steel strain eps_u,r = eps_y + (eps_u,exp - eps_y) Lgauge / Lele."""
    _pos(eps_y=eps_y, eps_u_exp=eps_u_exp, l_gauge=l_gauge, l_ele=l_ele)
    return eps_y + (eps_u_exp - eps_y) * l_gauge / l_ele


def l154_b_geometric(*, b_exp: float, eps_u: float, eps_y: float, eps_u_exp: float) -> float:
    """[REF L154] Eq. 4 (Pozo et al. 2021): regularised hardening ratio b = b_exp (eps_u - eps_y) / (eps_u,exp - eps_y)."""
    _pos(b_exp=b_exp, eps_u=eps_u, eps_y=eps_y, eps_u_exp=eps_u_exp)
    return b_exp * (eps_u - eps_y) / (eps_u_exp - eps_y)


def l154_shear_spring_k(*, g: float, ag: float, l_trib: float) -> float:
    """[REF L154] Elastic zero-length shear spring stiffness k = G * 0.8 Ag / tributary length (80 percent of the gross area)."""
    _pos(g=g, ag=ag, l_trib=l_trib)
    return g * _v.value("l154.shear_spring.area_factor") * ag / l_trib


def brb_core_strain(*, drift: float, phi_deg: float, lw: float, lc: float) -> float:
    """[REF L166] Eq. 1 of Catalan et al. 2025: maximum average BRB core strain eps_c = drift * sin(2 phi) * Lw / (2 Lc).

    drift is the inter-storey drift ratio, phi the brace angle to the horizontal in degrees, Lw the working length
    node to node and Lc the yielding-core length (same unit as Lw). The relation assumes the elastic deformation of the
    brace and gusset is negligible, so it is an upper bound.
    """
    _pos(drift=drift, phi_deg=phi_deg, lw=lw, lc=lc)
    if phi_deg >= 90.0:
        raise ValueError("phi_deg must be below 90")
    return drift * math.sin(math.radians(2.0 * phi_deg)) * lw / (2.0 * lc)


def brb_min_yield_length_ratio(*, drift: float, phi_deg: float, eps_max: float) -> float:
    """[REF L166] Smallest Lc/Lw that keeps the core strain of Eq. 1 at or below eps_max: drift * sin(2 phi) / (2 eps_max).

    L166 treats a maximum average strain of 2 to 3 percent as satisfactory (keys catalan2025.brb.core_strain_*).
    The drift must come from the thesis native run; no thesis ratio is stated here.
    """
    _pos(drift=drift, phi_deg=phi_deg, eps_max=eps_max)
    if phi_deg >= 90.0:
        raise ValueError("phi_deg must be below 90")
    return drift * math.sin(math.radians(2.0 * phi_deg)) / (2.0 * eps_max)


def brb_series_stiffness(*, kc: float, ke: float) -> float:
    """[REF L166] Equivalent BRB axial stiffness of the yielding core (Kc = E Ac / Lc) in series with the elastic parts (Ke = E Ae / 2 Le)."""
    _pos(kc=kc, ke=ke)
    return kc * ke / (kc + ke)
