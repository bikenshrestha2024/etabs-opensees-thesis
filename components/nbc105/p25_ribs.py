"""Ribbed SHS audit using the actual signed R90 axial action envelopes.
[REF docs/validation/P25_BOUNDARY.md] SI design units N, mm and MPa.
"""

from math import isclose, pi, sqrt

from components.nbc105 import reinforcement_design as rd
from components.nbc105.p25 import require
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


def section(b, t):
    """Sharp corners, four equal radial plates centred on exterior SHS faces. [REF docs/source/components/nbc105/p25_ribs.py.md]"""
    require((b, t) in ((0, 0), (70, 18), (90, 14), (100, 14)), "unknown rib")
    area = 350**2 - 318**2 + 4 * b * t
    inertia = (350**4 - 318**4) / 12 + 2 * (
        t * b**3 / 12 + b * t * (175 + b / 2) ** 2 + b * t**3 / 12
    )
    return area, inertia


def strengths(b, t, length, compression, tension):
    """Fixed-demand comparisons. Full pin distance K=1. No gusset strength credit. [REF docs/source/components/nbc105/p25_ribs.py.md]"""
    area, inertia = section(b, t)
    slender = 1000 * length / sqrt(inertia / area)
    fy = rd.BRACE_FY
    require(fy == 345 and length > 0, "brace basis")
    # AISC 360-22 E3, D2 gross yielding only. E4, E6 and E7 require separate review.
    fe = pi * pi * 200000 / slender**2
    fcr = fy * 0.658 ** (fy / fe) if fy / fe <= 2.25 else 0.877 * fe
    yielding, buckling = rd.brace_strengths(area, slender, fy, 0.34 if b else 0.49)
    return {
        "rib_mm": b,
        "t_mm": t,
        "area_mm2": area,
        "inertia_mm4": inertia,
        "length_m": length,
        "KL_r": slender,
        "E3_phi_Pn_kN": 0.9 * fcr * area / 1000,
        "AISC_gross_use": max(compression / fcr, tension / fy) * 1000 / (0.9 * area),
        "IS_buckling_kN": buckling,
        "IS_full_use": max(compression / buckling, tension / yielding),
        "rib_outstand": b / t if t else 0,
        "release": "OPEN",
    }


def add(tables, case, actions, design):
    """Add the rib checks of one layout to the tables. [REF docs/source/components/nbc105/p25_ribs.py.md]"""
    name = case.root.name
    place = {
        int(row["tag"]) - FRAME_SOLVER_TAG_BASE: i
        for i, row in enumerate(actions.frames)
    }
    braces = rd.design_braces(case.payload, actions, place)
    require(len(braces) == len(design["braces"]), "brace inventory")
    for leg in braces:
        p = case.payload["frames"][leg["segment"]]["properties"]
        a, i = section(90, 14)
        require(
            p.get("ribs_m") == [0.09, 0.014]
            and leg["brace_layout"] == "Inverted V"
            and isclose(a, p["A"] * 1e6)
            and all(isclose(i, p[k] * 1e12) for k in ("Iy", "Iz")),
            "wrong physical rib section",
        )
        for b, t in [(0, 0), (90, 14), (100, 14)]:
            row = strengths(
                b, t, leg["length_m"], leg["compression_kN"], leg["tension_kN"]
            )
            tables["Rib_forces"].append(
                dict(
                    layout=name,
                    brace=leg["brace"],
                    tag=leg["segment"],
                    z_m=leg["z_m"],
                    push_kN=leg["compression_kN"],
                    pull_kN=leg["tension_kN"],
                    saved_length_m=leg["effective_length_m"],
                    saved_use=leg["use"] if b == 90 else "",
                    basis="R90" if b == 90 else "R90 forces held fixed",
                    **row,
                )
            )
    for damper in design["dampers"]:
        require(damper["Cd"] == 5200 and damper["alpha"] == 0.4, "wrong damper")
        tables["FVD_reference"].append(
            dict(
                layout=name,
                **{
                    k: damper[k]
                    for k in (
                        "storey",
                        "legs",
                        "Cd",
                        "alpha",
                        "K_kN_m",
                        "design_force_kN",
                        "rated_force_kN",
                        "design_stroke_mm",
                        "rated_stroke_mm",
                        "demand_from",
                    )
                },
                release="NO P25 DYNAMIC VALIDATION",
            )
        )


def classification():
    """AISC 341 Table D1.1a. Split is a sensitivity requiring proven restraint. [REF docs/source/components/nbc105/p25_ribs.py.md]"""
    for shape, ry, t in (
        ("A500 C", 1.3, 0.93 * 16),
        ("A1085", 1.25, 16.0),
        ("Built-up A572 Gr50", 1.1, 16.0),
    ):
        # 360 B4.1b and B4.2. HSS flat b if radii unknown. Built-up between webs.
        flat = 350 - (2 if shape.startswith("Built") else 3) * t
        for detail, b, thick, coef, r in [
            ("uncredited face", flat, t, 0.65, ry),
            ("ideal supported strip", (flat - 14) / 2, t, 0.65, ry),
            ("outstand proxy 90", 90, 14, 0.30, 1.1),
            ("outstand proxy 100", 100, 14, 0.30, 1.1),
        ]:
            hd = coef * sqrt(200000 / (r * 345))
            md = (0.76 if coef == 0.65 else 0.38) * sqrt(200000 / (r * 345))
            yield {
                "shape": shape,
                "detail": detail,
                "clear_mm": b,
                "t_mm": thick,
                "Ry": r,
                "Fy_MPa": 345,
                "width_t": b / thick,
                "HD_limit": hd,
                "MD_limit": md,
                "HD_use": b / thick / hd,
                "MD_use": b / thick / md,
                "release": "OPEN",
            }
