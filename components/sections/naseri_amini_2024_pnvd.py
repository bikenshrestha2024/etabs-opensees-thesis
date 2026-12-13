"""Passive nonlinear viscous damper (PNVD) outrigger data of Naseri, Amini and Haji Kazemi (2024), 50/60/70-storey tubular buildings, far-fault records.

[REF L029 Naseri, Amini, Haji Kazemi, Innov. Infrastruct. Solut. (2024), doi:10.1007/s41062-024-01574-7, Tables 7-10 and Tables 13-18 text]
[REF components/sections/verified_source_values.py (register keys naseri2024.*)]
[REF docs/source/components/sections/naseri_amini_2024_pnvd.py.md]

Comparison-only data module. The paper's Chicago site, three far-fault records and 50-70 storey tubular frames are not the thesis building.

Documented discrepancies (kept, not resolved):
- The abstract lists six maximum reductions (25.56, 27.40, 74.05, 64.98, 36.88, 40.63 percent) 'respectively' for drift and acceleration of the 50, 60 and 70
  storey buildings. The body text on Tables 13-18 gives different maxima: drift 25.37/18.02, 76.31/21.03, 44.55/24.86 and acceleration 27.39/8.60, 64.99/26.02,
  51.01/36.78 percent (diagonal / vertical placements as stated there). Only 27.40 ~ 27.39 and 64.98 ~ 64.99 correspond; the others do not.
- Table 7 prints K (header 'N/mm') and Cd as 8- and 9-digit integers; the unit of K was not checked against the finite-element input.
- The viscous damper law F = Cd |v|^alpha sign(v) is the standard form (alpha = 0.5 here); the paper's printed Eq. 1 was not viewed as an image.
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv

_P = "naseri2024."
STORIES = (50, 60, 70)


def pnvd_specs(stories: int) -> dict:
    """Table 7 for one height: K and Cd as printed, alpha = 0.5, inherent damping 0.05, damping with dampers 0.20. [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    if stories not in STORIES:
        raise ValueError("Table 7 covers 50, 60 and 70 stories")
    return {"K_as_printed": vsv.value(f"{_P}pnvd.K.s{stories}"), "Cd_as_printed": vsv.value(f"{_P}pnvd.Cd.s{stories}"),
            "alpha": vsv.value(_P + "pnvd.alpha"), "inherent_damping": vsv.value(_P + "pnvd.inherent_damping"),
            "total_damping": vsv.value(_P + "pnvd.total_damping")}


def damper_force(velocity: float, cd: float, alpha: float) -> float:
    """F = Cd |v|^alpha sign(v) (consistent units supplied by the caller). [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    return math.copysign(cd * abs(velocity) ** alpha, velocity) if velocity != 0.0 else 0.0


def site_spectrum() -> dict:
    """Table 8: site class D, SDS 0.13 g, SD1 0.1 g, T0 0.15 s, TS 0.77 s, TL 12 s. [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    return {k: vsv.value(_P + "site." + k) for k in ("Sds", "Sd1", "T0", "Ts", "TL")}


def record_criteria() -> dict:
    """Table 9: three records, 15-40 km, Vs30 183-366 m/s, magnitude 5-8. [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    return {"n": int(vsv.value(_P + "records.n")),
            "distance_km": (vsv.value(_P + "records.distance_min_km", "km"), vsv.value(_P + "records.distance_max_km", "km")),
            "vs30": (vsv.value(_P + "records.vs30_min"), vsv.value(_P + "records.vs30_max")), "mw": (vsv.value(_P + "records.mw_min"), vsv.value(_P + "records.mw_max"))}


def text_reductions() -> dict:
    """Maximum reductions (percent) as stated in the body text, keyed (quantity, stories, placement). [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    out = {}
    for q in ("drift", "acc"):
        for s in STORIES:
            for pl in ("diagonal", "vertical"):
                out[(q, s, pl)] = vsv.value(f"{_P}text.{q}.s{s}.{pl}")
    return out


def abstract_reductions() -> tuple:
    """The six percentages of the abstract, in the printed order. [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    return tuple(vsv.value(f"{_P}abstract.r{i}") for i in range(1, 7))


def abstract_vs_text(tol: float = 0.05) -> list:
    """For each abstract value, the body-text reductions within ``tol`` percentage points (empty list = no match). [REF L029 Naseri, Amini, Haji Kazemi 2024 (Tables 7-10, 13-18); docs/source/components/sections/naseri_amini_2024_pnvd.py.md]"""
    t = text_reductions()
    return [(a, [k for k, v in t.items() if abs(v - a) <= tol]) for a in abstract_reductions()]
