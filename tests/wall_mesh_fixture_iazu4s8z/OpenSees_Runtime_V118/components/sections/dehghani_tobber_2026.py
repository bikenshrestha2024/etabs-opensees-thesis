"""Damped-outrigger reduction-factor framework of Dehghani and Tobber (2026): alpha_f, M_o,y, M_b,y, R_w^eff, beta_R and the Table 1 design space (L020), plus the controlled-rocking higher-mode study of the same authors (L022, second half of this file).

[REF L020 Dehghani and Tobber, Structures 83 (2026) 110897, doi:10.1016/j.istruc.2025.110897, Eqs. 3-9, Table 1, Sec. 3.1]
[REF components/sections/verified_source_values.py (register keys dehghani2026.*)]
[REF L022 Dehghani and Tobber, Soil Dyn. Earthq. Eng. 210 (2026) 110576, doi:10.1016/j.soildyn.2026.110576, Eqs. 1-10, Tables 1-6, register keys dehghanisde2026.*]
[REF docs/source/components/sections/dehghani_tobber_2026.py.md]

Comparison-only: these are the paper's definitions, kept apart from the thesis model. Nothing here sets a design value for the 25-storey building,
and the paper's 2-4 range for R_OTG is a finding for its 30-70 storey Canadian/US archetypes, not a rule for NBC 105:2025.

Equations (core wall: Ec, Iw, height H; outrigger at a H; rotational spring ko):
  Eq. 3  alpha_f = 1 / (Ec Iw / (ko a H) + 1)         0 = cantilever (no outrigger), 1 = rigid outrigger
  Eq. 4  M_o,y = f_o,y L_o                             yield moment of the equivalent outrigger spring
  Eq. 5  M_o,y = M_oE / R_OTG                          M_oE: elastic outrigger moment from linear dynamic analysis
  Eq. 6  M_b,y = M_bE / R_w^eff                        wall base yield moment
  Eq. 8  beta_R = theta_o / theta_b                    outrigger rotation over base rotation
  Eq. 9  R_w^eff = (M_Db / M_Cb) R                     M_Db demand and M_Cb capacity at the base, R code value

Limitations: Eq. 3 and 9 are read from the text extraction and the Fig. 3 flow chart; the printed Eq. 1, 2 and 7 (story-drift definition) are not implemented.
The reported 45,540 analyses are exactly twice 990 x 23; the paper does not say what the factor 2 is, so only the arithmetic is tested.
"""
from __future__ import annotations

import itertools

from components.sections import verified_source_values as vsv

_P = "dehghani2026."


def alpha_f(ec: float, iw: float, ko: float, a: float, h: float) -> float:
    """Eq. 3. ``ko`` in the same moment-per-rotation unit as Ec Iw / H (for example kN m/rad with Ec in kN/m2, Iw in m4). [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    for name, v in (("ec", ec), ("iw", iw), ("a", a), ("h", h)):
        if v <= 0:
            raise ValueError(f"{name} must be positive")
    if ko < 0:
        raise ValueError("ko must be non-negative")
    if ko == 0.0:
        return 0.0
    return 1.0 / (ec * iw / (ko * a * h) + 1.0)


def ko_from_alpha_f(alpha: float, ec: float, iw: float, a: float, h: float) -> float:
    """Inverse of Eq. 3: ko = alpha_f Ec Iw / ((1 - alpha_f) a H); infinite for alpha_f = 1. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if not 0.0 <= alpha < 1.0:
        raise ValueError("alpha_f must satisfy 0 <= alpha_f < 1 (alpha_f = 1 is an infinitely rigid outrigger)")
    return alpha * ec * iw / ((1.0 - alpha) * a * h)


def outrigger_yield_moment_from_damper(f_oy: float, l_o: float) -> float:
    """Eq. 4: M_o,y = f_o,y L_o. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return float(f_oy) * float(l_o)


def outrigger_yield_moment(m_oe: float, r_otg: float) -> float:
    """Eq. 5: M_o,y = M_oE / R_OTG. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if r_otg <= 0:
        raise ValueError("R_OTG must be positive")
    return float(m_oe) / float(r_otg)


def damper_yield_force(m_oy: float, l_o: float) -> float:
    """Step 7 of the design procedure: inverse of Eq. 4, f_o,y = M_o,y / L_o. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if l_o <= 0:
        raise ValueError("L_o must be positive")
    return float(m_oy) / float(l_o)


def wall_base_yield_moment(m_be: float, r_w_eff: float) -> float:
    """Eq. 6: M_b,y = M_bE / R_w^eff. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if r_w_eff <= 0:
        raise ValueError("R_w^eff must be positive")
    return float(m_be) / float(r_w_eff)


def effective_wall_r(m_demand_base: float, m_capacity_base: float, r_code: float) -> float:
    """Eq. 9: R_w^eff = (M_Db / M_Cb) R. Equals R when the wall capacity is exactly the reduced demand M_Db/R. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if m_capacity_base <= 0:
        raise ValueError("M_Cb must be positive")
    return float(m_demand_base) / float(m_capacity_base) * float(r_code)


def beta_r(theta_outrigger: float, theta_base: float) -> float:
    """Eq. 8: beta_R = theta_o / theta_b. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if theta_base == 0:
        raise ZeroDivisionError("base rotation is zero")
    return float(theta_outrigger) / float(theta_base)


def code_r_factors() -> dict:
    """R for the wall used in the paper: NBC 2020 (R_d R_o = 5.6) and ASCE 7-22 (6). [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return {"nbc2020": vsv.value(_P + "code_r.nbc2020"), "asce7_22": vsv.value(_P + "code_r.asce7_22")}


def recommended_rotg_range() -> tuple:
    """The 2-4 range the abstract gives as generally optimal (depends on alpha_f and R_w). [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return vsv.value(_P + "rotg.recommended.low"), vsv.value(_P + "rotg.recommended.high")


def table_1(stories: int) -> dict:
    """Table 1 design space for one prototype height: outrigger locations, R_w^eff, alpha_f, R_OTG and the hysteresis types studied.

    R_OTG is the integer set 1..7 for 30, 50 and 70 stories and the multiples 0.2, 0.6, 1.0, 1.4, 1.8 of R_w for 40 and 60 stories.
    alpha_f has five values for 30/50/70 stories and three (0, 0.5, 0.9) for 40/60 stories. Hysteresis Types A and C for 40/60, Type C otherwise.
     [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if stories not in (30, 40, 50, 60, 70):
        raise ValueError("Table 1 lists 30, 40, 50, 60 and 70 stories")
    a_vals = (vsv.value(_P + "a.near_top"), vsv.value(_P + "a.roof"))
    rw = tuple(vsv.value(_P + k) for k in ("rw_eff.low", "rw_eff.mid", "rw_eff.high"))
    scaled_heights = stories in (40, 60)
    if scaled_heights:
        af = tuple(vsv.value(_P + k) for k in ("alpha_f.s0", "alpha_f.s2", "alpha_f.s4"))
        rotg = tuple(vsv.value(_P + f"rotg.scaled.{i}") for i in range(5))
        hyst = ("A", "C")
    else:
        af = tuple(vsv.value(_P + k) for k in ("alpha_f.s0", "alpha_f.s1", "alpha_f.s2", "alpha_f.s3", "alpha_f.s4"))
        lo, hi = int(vsv.value(_P + "rotg.min")), int(vsv.value(_P + "rotg.max"))
        rotg = tuple(float(i) for i in range(lo, hi + 1))
        hyst = ("C",)
    return {"a": a_vals, "rw_eff": rw, "alpha_f": af, "r_otg": rotg, "r_otg_is_multiple_of_rw": scaled_heights, "hysteresis": hyst}


def prototypes(stories: int):
    """All (a, R_w^eff, alpha_f, R_OTG, hysteresis) combinations of Table 1 for one height.

    alpha_f = 0 is crossed with every R_OTG like the other values: only then do the paper's 990 prototypes add up (630 + 360).
     [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    t = table_1(stories)
    return list(itertools.product(t["a"], t["rw_eff"], t["alpha_f"], t["r_otg"], t["hysteresis"]))


def prototype_count() -> int:
    """Total over 30, 40, 50, 60, 70 stories; the paper reports 990. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return sum(len(prototypes(s)) for s in (30, 40, 50, 60, 70))


def reported_counts() -> dict:
    """Counts as the paper states them: prototypes, ground motions per prototype, total time-history analyses. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return {"prototypes": int(vsv.value(_P + "n_prototypes_reported")), "ground_motions": int(vsv.value(_P + "n_ground_motions")),
            "time_histories": int(vsv.value(_P + "n_time_histories_reported")),
            "story_range": (int(vsv.value(_P + "stories.min")), int(vsv.value(_P + "stories.max")))}


def spectral_matching_range(t1_shortest: float, t1_tallest: float) -> tuple:
    """Sec. 3.2: Tmin = 0.2 T1 of the shortest prototype to Tmax = 1.5 T1 of the tallest prototype. [REF L020 Dehghani and Tobber 2026 (Eqs. 3-9, Table 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return vsv.value(_P + "tmin_factor") * float(t1_shortest), vsv.value(_P + "tmax_factor") * float(t1_tallest)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# L022: Dehghani and Tobber, Soil Dyn. Earthq. Eng. 210 (2026) 110576 (controlled rocking core wall with a damped outrigger, reduced-order model)
# Applicability: a 2D reduced-order wall with a base-rocking SelfCentering spring and ONE rooftop or 0.7H outrigger spring. The thesis building is a 25-storey
# asymmetric 3D RC core-wall frame with a fixed base (no rocking interface), nonlinear walls and FVD/BRB outriggers. Only the outrigger series-stiffness algebra
# (Eqs. 1-2), the alpha_f / R_OTG / R_w definitions (shared with L020) and the M/Mb and ratio-to-baseline post-processing definitions are transferable as
# definitions; none of the published trends (R_OTG about 4, alpha_f, 50 percent reductions) is a design value for the thesis building. Nothing here changes the model.
# ---------------------------------------------------------------------------------------------------------------------------------------------
_S = "dehghanisde2026."


def series_axial_stiffness(kc: float, kd: float) -> float:
    """Eq. 1: k_com = (1/kc + 1/kd)^-1, column axial stiffness kc and damper stiffness kd in series (same force/length unit in and out). [REF L022 Dehghani and Tobber 2026 (Eq. 1); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if kc <= 0 or kd <= 0:
        raise ValueError("kc and kd must be positive")
    return 1.0 / (1.0 / float(kc) + 1.0 / float(kd))


def outrigger_rotational_stiffness(ls: float, lo: float, eo: float, io: float, av: float, go: float, kcom: float, shear_term_lo_power: int = 2) -> float:
    """Eq. 2: ko = [2 Ls/(Go Av Lo^p) + Ls^2/(3 Eo Io Lo) + 2/(kcom Lo^2)]^-1, kN m/rad for kN, m units.

    The printed first term has p = 1, which makes it 1/force while the other two terms are 1/(force x length) (DOCUMENTED_DISCREPANCY
    ``dehghanisde2026.discrepancy.eq2_shear_term_lo_power``). The default p = 2 is the dimensionally consistent reading and reproduces the Timoshenko
    cantilever result for Lo = 2 Ls; pass ``shear_term_lo_power=1`` to evaluate the printed form (its value then depends on the length unit).
    Ls: wall-to-mega-column span; Lo: outrigger beam length; Av = 5/6 of the beam area for a rectangular section (register ``eq2.av_fraction``).
    [REF L022 Dehghani and Tobber 2026 (Eq. 2); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    for name, v in (("ls", ls), ("lo", lo), ("eo", eo), ("io", io), ("av", av), ("go", go), ("kcom", kcom)):
        if v <= 0:
            raise ValueError(f"{name} must be positive")
    if shear_term_lo_power not in (1, 2):
        raise ValueError("shear_term_lo_power must be 1 (as printed) or 2 (dimensionally consistent)")
    flex = 2.0 * ls / (go * av * lo ** shear_term_lo_power) + ls ** 2 / (3.0 * eo * io * lo) + 2.0 / (kcom * lo ** 2)
    return 1.0 / flex


def rectangular_shear_area(gross_area: float) -> float:
    """Av = (5/6) Ao,g for a rectangular outrigger section (register ``eq2.av_fraction``). [REF L022 Dehghani and Tobber 2026 (Eq. 2 text); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    return vsv.value(_S + "eq2.av_fraction") * float(gross_area)


def max_to_base_moment_ratio(moments) -> tuple:
    """M/Mb of Figs. 12-13: largest absolute wall moment over the absolute base moment, with the index of the governing level.

    ``moments`` is the sequence of peak wall moments from the base (index 0) upward, one entry per level, same unit. Returns (ratio, index); a ratio of 1
    with index 0 means the base governs, a larger ratio means the flexural demand has moved up the wall (higher-mode amplification or an outrigger spike).
    A post-processing definition only: the paper averages the per-record maxima over its 23 records, which the caller must do.
    [REF L022 Dehghani and Tobber 2026 (Sec. 4, Figs. 12-13); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    vals = [abs(float(m)) for m in moments]
    if not vals or vals[0] == 0.0:
        raise ValueError("a non-empty profile with a non-zero base moment is required")
    i = max(range(len(vals)), key=vals.__getitem__)
    return vals[i] / vals[0], i


def response_ratio_to_baseline(value: float, baseline: float) -> float:
    """Ratio of a response (peak drift, base rotation) to the same response without the outrigger (alpha_f = 0), as plotted in Figs. 9 and 14. [REF L022 Dehghani and Tobber 2026 (Sec. 4, Figs. 9 and 14); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if baseline <= 0:
        raise ValueError("baseline must be positive")
    return float(value) / float(baseline)


def table5_period(stories: int, a: float, alpha: float) -> float:
    """Table 5 fundamental period in seconds for 20, 30 or 40 stories, a = 0.7 or 1.0 and alpha_f in {0, 0.3, 0.5, 0.7, 0.9} (exact table lookup, no interpolation). [REF L022 Dehghani and Tobber 2026 (Table 5); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    if stories not in (20, 30, 40):
        raise ValueError("Table 5 lists 20, 30 and 40 stories")
    if a not in (0.7, 1.0):
        raise ValueError("Table 5 lists a = 0.7 and a = 1.0")
    if alpha not in (0.0, 0.3, 0.5, 0.7, 0.9):
        raise ValueError("Table 5 lists alpha_f = 0, 0.3, 0.5, 0.7 and 0.9")
    return vsv.value(_S + f"table5.s{stories}.a{a:.1f}.af{alpha:.1f}")


def table3_full_factorial_count() -> int:
    """Number of combinations of the Table 3 levels over the three heights (1260); the paper reports 990 prototypes (DOCUMENTED_DISCREPANCY). [REF L022 Dehghani and Tobber 2026 (Table 3, Sec. 3); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    n = lambda stem: len(vsv.keys(_S + "table3." + stem + "."))  # noqa: E731
    return n("stories") * n("a") * n("rw_eff") * n("alpha_f") * n("r_otg") * n("beta")


def table6_records() -> list:
    """The 23 ground motions of Table 6 as dictionaries (rsn, year, scale, mw, rrup, rjb, epid, vs30, near_fault). Records of this suite are not the thesis Soil-C pairs. [REF L022 Dehghani and Tobber 2026 (Table 6); docs/source/components/sections/dehghani_tobber_2026.py.md]"""
    out = []
    for i in range(1, 24):
        out.append({n: vsv.value(_S + f"table6.gm{i:02d}.{n}") for n in ("rsn", "year", "scale", "mw", "rrup", "rjb", "epid", "vs30", "near_fault")})
    return out

