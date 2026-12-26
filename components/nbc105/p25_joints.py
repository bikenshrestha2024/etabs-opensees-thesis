"""Steel-core sensitivities for embedded P25 boundaries. Inputs in mm, MPa.
[REF docs/validation/P25_BOUNDARY_CLAUSES.md] Supplementary, no building solve.
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from math import ceil, sqrt
from pathlib import Path

from components.model import p25_boundary as model
from components.nbc105.p25_h6 import ES, FY, RY

PLATE = 25
AXIAL_FRACTIONS = (0, 0.1, 0.2, 0.3, 0.5)  # Parametric fractions of steel Fy Ag only.


def _geometry():
    """(axis, type, L, Lcf, framing count) → number of such stations per rail level."""
    vertical = {(x, y): name for x, y, _, name in model.stations()}
    links = defaultdict(list)
    for axis, line, lo, hi in model.runs():
        ends = [model.point(axis, u, line, 0)[:2] for u in (lo, hi)]
        distance = hi - lo
        clear = distance - sum(model.SECTIONS[vertical[xy]].depth for xy in ends) / 2
        if clear <= 0:
            raise ValueError("Nonpositive rail clear length")
        for xy in ends:
            links[axis, xy].append((distance, clear))
    groups = Counter()
    for (axis, xy), spans in links.items():
        if len(set(spans)) != 1 or len(spans) > 2:
            raise ValueError("Review unequal or overlapping rail spans before grouping")
        groups[axis, vertical[xy], *spans[0], len(spans)] += 1
    if not groups:
        raise ValueError("Missing P25 rail stations")
    return groups


def _trials():
    return {
        "initial": model.Section(420, 300, 22, 35),
        "revised": model.SECTIONS["RAIL"],
    }


def stiffness():
    """AISC 341-22 F5.4a centreline checks including a lost-restraint sensitivity. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    spans = sorted({(axis, name, L, clear) for axis, name, L, clear, _ in _geometry()})
    heights = sorted({b - a for a, b in zip(model.LEVELS, model.LEVELS[1:])})
    for axis, name, L, clear in spans:
        ic = model.SECTIONS[name].inertia()
        for h in heights:
            if h <= 0:
                raise ValueError("Nonpositive HBE vertical pitch")
            # At an interior HBE with equal thicknesses the difference is zero.
            ic_min = 0.0031 * PLATE * h**4 / L
            ib_min = 0.0031 * PLATE * L**4 / h
            for trial, beam in _trials().items():
                ib = beam.inertia()
                rows.append(
                    {
                        "axis": axis,
                        "section": name,
                        "trial": trial,
                        "L_mm": L,
                        "h_mm": h,
                        "Lcf_mm": clear,
                        "Ic_mm4": ic,
                        "Ic_min_mm4": ic_min,
                        "Ic_use": ic_min / ic,
                        "Ic_unrestrained_3800_use": 0.0031 * PLATE * 3800**4 / L / ic,
                        "Ib_mm4": ib,
                        "Ib_end_min_mm4": ib_min,
                        "Ib_end_use": ib_min / ib,
                        "design_status": "OPEN",
                    }
                )
    return rows


def slenderness():
    """Table D1.1b cases 7, 12 and 13. Bare box is the stricter steel-only screen. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    scale = sqrt(ES / (RY * FY))
    for name, s in {**model.SECTIONS, "INITIAL_RAIL": _trials()["initial"]}.items():
        # Case 13 lower bound across compression levels. No composite credit.
        flange = (s.width - 2 * s.web if s.box else s.width / 2) / s.flange
        web = (s.depth - 2 * s.flange) / s.web
        limit = (0.55 if s.box else 0.30) * scale
        web_limit = 1.56 * scale
        rows.append(
            {
                "section": name,
                "depth_mm": s.depth,
                "width_mm": s.width,
                "web_mm": s.web,
                "flange_mm": s.flange,
                "area_mm2": s.area,
                "Z_mm3": s.plastic_modulus,
                "flange_case": 12 if s.box else 7,
                "flange_ratio": flange,
                "flange_max": limit,
                "web_case": 13,
                "web_ratio": web,
                "web_limit_floor": web_limit,
                "max_use": max(flange / limit, web / web_limit),
                "design_status": "OPEN",
            }
        )
    return rows


def shear():
    """F5.6b with E1-1 and 0, 1 or 2 same-sign tension field reactions, kN. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    spans = sorted({(axis, clear) for axis, _, _, clear, _ in _geometry()})
    for axis, clear in spans:
        for trial, beam in _trials().items():
            face = 1.1 * RY * FY * beam.plastic_modulus / 1e6
            shear_e1 = 2 * face * 1000 / clear
            # σzz at α = 45° to vertical is Ry Fy cos²α. Half the line load
            # goes to each end of the simply supported comparison span.
            reaction = RY * FY * 0.5 * PLATE * clear / 2 / 1000
            # AISC 360-22 I4.1(a), G1 and G2.1(b), welded unstiffened core.
            kv = 5.34
            slender = (beam.depth - 2 * beam.flange) / beam.web
            cv = min(1.0, 1.10 * sqrt(kv * ES / FY) / slender)
            capacity = 0.90 * 0.6 * FY * beam.depth * beam.web * cv / 1000
            for panels in (0, 1, 2):
                total = shear_e1 + panels * reaction
                rows.append(
                    {
                        "axis": axis,
                        "trial": trial,
                        "Lcf_mm": clear,
                        "panels_added": panels,
                        "face_kNm": face,
                        "E1_1_kN": shear_e1,
                        "one_reaction_kN": reaction,
                        "kv": kv,
                        "h_over_tw": slender,
                        "Cv1": cv,
                        "total_kN": total,
                        "web_kN": capacity,
                        "use": total / capacity,
                        "steel_screen": "EXCEEDS" if total > capacity else "WITHIN",
                        "design_status": "OPEN",
                    }
                )
    return rows


def moment_ratios():
    """E3-1–3 sensitivity, revised HBE only. Distinct per-axis joints at shared boxes. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    cases = {
        (r["axis"], r["Lcf_mm"], r["panels_added"]): r
        for r in shear()
        if r["trial"] == "revised"
    }
    # End zones credit one developed column segment only. No base stub assumption.
    zones = (("base", 1, 1), ("interior", 2, len(model.LEVELS) - 2), ("top", 1, 1))
    for (axis, name, _, clear, nb), count in sorted(_geometry().items()):
        column = model.SECTIONS[name]
        for zone, nc, levels in zones:
            # F5.4b excludes the web effects for E3-1. Added reactions below
            # are separate stress tests. Only interiors have two adjacent panels.
            for panels in range(nc + 1):
                case = cases[axis, clear, panels]
                # Hinge assumed at VBE face. Mpr proxy from E1.6b(a) is not a
                # qualified expected hinge moment for a custom composite joint.
                projection = case["total_kN"] * column.depth / 2000
                mbe = nb * (case["face_kNm"] + projection)
                for fraction in AXIAL_FRACTIONS:
                    pr = fraction * FY * column.area
                    mpc = nc * column.plastic_modulus * (FY - pr / column.area) / 1e6
                    ratio = mpc / mbe
                    rows.append(
                        {
                            "axis": axis,
                            "section": name,
                            "zone": zone,
                            "joint_count": count * levels,
                            "HBE_count": nb,
                            "VBE_count": nc,
                            "panels_added": panels,
                            "Lcf_mm": clear,
                            "basis": "WEB_EXCLUDED_PROXY"
                            if panels == 0
                            else "ADDITIVE_SENSITIVITY",
                            "P_over_Py": fraction,
                            "Pr_kN": pr / 1000,
                            "face_proxy_kNm": case["face_kNm"],
                            "projection_kNm": projection,
                            "sum_Mpc_kNm": mpc,
                            "sum_Mbe_kNm": mbe,
                            "ratio": ratio,
                            "screen": "ABOVE_ONE" if ratio > 1 else "AT_OR_BELOW_ONE",
                            "design_status": "OPEN",
                        }
                    )
    return rows


def _alternatives():
    """Retain outer sizes. Test one common thickness schedule per VBE family."""
    reference = [
        r
        for r in moment_ratios()
        if r["zone"] == "interior" and r["panels_added"] == 0 and r["P_over_Py"] == 0
    ]
    for name in ("JAMB", "BOX"):
        original = model.SECTIONS[name]
        demand = max(r["sum_Mbe_kNm"] for r in reference if r["section"] == name)
        # 100 mm ceiling from AISC 341-22 Table A3.1(c) for A572 Gr 50.
        candidates = [
            model.Section(original.depth, original.width, web, flange, original.box)
            for web in range(original.web, 101, 5)
            for flange in range(original.flange, 101, 5)
            if not original.box or web == flange
        ]
        yield name, "retained", original, demand, len(candidates)
        feasible = [
            s for s in candidates if 2 * 0.7 * FY * s.plastic_modulus / 1e6 > demand
        ]
        if feasible:
            least = min(feasible, key=lambda s: (s.area, -s.plastic_modulus))
            yield name, "least_area", least, demand, len(candidates)
        yield (
            name,
            "ceiling",
            max(candidates, key=lambda s: s.plastic_modulus),
            demand,
            len(candidates),
        )


def vbe_sensitivity():
    """Projected ratio envelope excluding plate reactions. No model assignments. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    for name, variant, s, demand, count in _alternatives():
        nominal = FY * s.plastic_modulus / 1e6
        # AISC 360-22 I2.1e. Illustrative side layer, not an assigned cage.
        space = (600 - s.width) / 2
        required = 40 + 10 + 28 + max(38, 1.5 * 28)
        rows.append(
            {
                "section": name,
                "variant": variant,
                "combinations_tested": count,
                "width_mm": s.width,
                "depth_mm": s.depth,
                "web_mm": s.web,
                "flange_mm": s.flange,
                "area_mm2": s.area,
                "extra_mm2": s.area - model.SECTIONS[name].area,
                "Z_mm3": s.plastic_modulus,
                "governing_Mbe_kNm": demand,
                "interior_ratio_0pct": 2 * nominal / demand,
                "interior_ratio_30pct": 1.4 * nominal / demand,
                "interior_ratio_50pct": nominal / demand,
                "end_ratio_0pct": nominal / demand,
                "end_ratio_30pct": 0.7 * nominal / demand,
                "side_space_mm": space,
                "D28_side_margin_mm": space - required,
                "design_status": "OPEN",
            }
        )
    return rows


def panel_zones():
    """I-jamb J10.6 proxy only. Actual column shear and continuity plates unknown. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    rows = []
    rail = model.SECTIONS["RAIL"]
    face = 1.1 * RY * FY * rail.plastic_modulus / 1e6
    joints = [
        r for r in moment_ratios() if r["section"] == "JAMB" and not r["panels_added"]
    ]
    # Upper and lower VBE ends of the steel model, including the short base stub.
    vertical = [
        box
        for member in model.members()
        if member["section"] == "JAMB"
        for box in member["boxes"]
    ]
    zlo, zhi = min(b[2] for b in vertical), max(b[5] for b in vertical)
    for name, variant, s, _, _ in _alternatives():
        if name != "JAMB":
            continue  # No simple J10 wide-flange substitution for a biaxial box.
        thickness_min = (rail.depth - 2 * rail.flange + s.depth - 2 * s.flange) / 90
        for r in joints:
            # Project face moments to a flange-centroid couple, zero column shear.
            # H6.6b/F5.6b/E3.6e override G/J resistance factor at end zones only.
            zone, axial = r["zone"], r["P_over_Py"]
            phi = 0.90 if zone == "interior" else 1.0
            load = r["HBE_count"] * face * 1000 / (rail.depth - rail.flange)
            # AISC 360-22 J10-9/10. No inelastic panel-zone stability credit.
            coefficient = 1.0 if axial <= 0.4 else 1.4 - axial
            strength_per_mm = phi * 0.60 * FY * s.depth * coefficient / 1000
            effective = load / strength_per_mm
            deficit = max(0, effective - s.web)
            # Two equal doublers in 5 mm increments. No weld or fit credit.
            each = 5 * ceil(max(6, thickness_min, deficit / 2) / 5) if deficit else 0
            elevations = {
                "top": model.LEVELS[-1:],
                "base": model.LEVELS[:1],
                "interior": model.LEVELS[1:-1],
            }[zone]
            extension = (
                min(min(elevations) - zlo, zhi - max(elevations)) - rail.depth / 2
            )
            rows.append(
                {
                    "section": name,
                    "variant": variant,
                    "axis": r["axis"],
                    "zone": zone,
                    "P_over_Py": axial,
                    "joint_count": r["joint_count"],
                    "HBE_count": r["HBE_count"],
                    "phi": phi,
                    "proxy_kN": load,
                    "strength_kN": strength_per_mm * s.web,
                    "use": effective / s.web,
                    "web_mm": s.web,
                    "E3_6_min_mm": thickness_min,
                    "required_effective_mm": effective,
                    "per_doubler_mm": each,
                    "end_space_mm": extension,
                    "extension_possible": extension >= 150,
                    "design_status": "OPEN",
                }
            )
    return rows


def write(out: Path):
    """Write deterministic, shared M0–M6 geometry sensitivities to the given folder. [REF docs/source/components/nbc105/p25_joints.py.md]"""
    tables = {
        "Stiffness": stiffness(),
        "Slenderness": slenderness(),
        "Shear": shear(),
        "MomentRatio": moment_ratios(),
        "VBE_Sensitivity": vbe_sensitivity(),
        "PanelZone": panel_zones(),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
