"""Damped-outrigger reduction-factor framework of Dehghani and Tobber (2026): alpha_f, M_o,y, M_b,y, R_w^eff, beta_R and the Table 1 design space.

[REF L020 Dehghani and Tobber, Structures 83 (2026) 110897, doi:10.1016/j.istruc.2025.110897, Eqs. 3-9, Table 1, Sec. 3.1]
[REF components/sections/verified_source_values.py (register keys dehghani2026.*)]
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
