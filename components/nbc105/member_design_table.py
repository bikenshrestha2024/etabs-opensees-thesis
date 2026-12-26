"""One table with the forces, steel area, percentage and clear cover of every designed member.

[REF docs/source/components/nbc105/member_design_table.py.md]
"""
from __future__ import annotations

from collections import Counter
import math

import numpy as np

from components.nbc105 import rc_section_design as rc
from components.nbc105.slab_design import COVER_MM, MIN_RATIO
from components.nbc105.annex_a_rc_detailing import (
    BOUNDARY_VERTICAL_MAX_RATIO, BOUNDARY_VERTICAL_MIN_RATIO, WALL_WEB_MIN_RATIO,
)

FILE = "Member_Design_Table.csv"
COLUMNS = (
    "group", "member", "part", "z_m", "size_mm", "concrete_MPa", "P_compression_kN", "P_tension_kN", "V_major_kN", "V_minor_kN", "T_kNm",
    "M_major_kNm", "M_minor_kNm", "V_design_kN", "governing_case", "earthquake_factor", "clear_cover_mm", "bars", "steel_needed_mm2",
    "steel_provided_mm2", "steel_pct", "steel_min_pct", "steel_max_pct", "hoops", "shear_steel_needed_mm2_per_m",
    "shear_steel_provided_mm2_per_m", "bending_use", "shear_use", "use", "use_at_2_75E", "connection_kN", "floor_pull_kN", "floor_steel_mm2", "wall_length_mm", "wall_length_over_thickness", "result", "reason", "clause")
CLAUSES = {
    "Beam": "NBC 105:2025 Annex A §4.1, pp. 60–64", "Column": "NBC 105:2025 Annex A §§4.2–4.3, pp. 64–72",
    "Steel brace": "NBC 105:2025 Annex B §6.1, p. 93; IS 800:2007 §§6.2, 7.1.2", "Shear wall": "NBC 105:2025 Annex A §§5.1–5.8, pp. 76–80",
    "Coupling beam": "NBC 105:2025 Annex A §5.5, pp. 78–79",
    "Slab": "NBC 105:2025 §3.6.1, p. 19; IS 456:2000 §§22–24, Table 26, Annex C; IS 16700:2023 §5.6.3",
    "Beam-column joint": "NBC 105:2025 Annex A §4.4, pp. 70–74",
    "Viscous damper": "Project rating 3,000 kN and 125 mm; NBC 105:2025 has no damper rule"}


def member_forces(actions, which, places):
    """Largest force of each component over all combinations, both ends and both signs of the earthquake part.

    Axial force is split into compression and tension; the solver reports tension as positive. The raised
    earthquake factor beside a brace is not in these values. [REF NBC105-2025 §3.6.1, printed pp. 19–20]
    """
    g, e = ((actions.frame_g, actions.frame_e) if which == "frame" else (actions.wall_g, actions.wall_e))
    g, e = g[:, places], np.abs(e[:, places])
    total = (np.abs(g) + e).reshape(-1, 6).max(0)
    major, minor = ((2, 4), (1, 5)) if which == "frame" else ((1, 4), (2, 5))
    return dict(P_compression_kN=max(float((e - g)[..., 0].max()), 0.), P_tension_kN=max(float((g + e)[..., 0].max()), 0.),
                V_major_kN=float(total[major[0]]), V_minor_kN=float(total[minor[0]]), T_kNm=float(total[3]),
                M_major_kNm=float(total[major[1]]), M_minor_kNm=float(total[minor[1]]))


def _row(group, member, z, forces, row, **values):
    use = row.get("use")
    failed = bool(row.get("reason")) or use is None or not math.isfinite(use) or use > 1
    found = dict(group=group, member=str(member), z_m=z, concrete_MPa=row.get("fck_MPa"), governing_case=row.get("case") or row.get("shear_case", ""),
                 earthquake_factor=row.get("brace_factor") or 1., use_at_2_75E=row.get("full_rule_use"), use=use, connection_kN=row.get("connection_kN"),
                 floor_pull_kN=row.get("floor_pull_kN", row.get("beam_pull_each_side_kN")), floor_steel_mm2=row.get("floor_steel_mm2"),
                 wall_length_mm=row.get("wall_length_mm"), wall_length_over_thickness=row.get("wall_length_over_thickness"), result="FAIL" if failed else "PASS",
                 reason=row.get("reason", ""), clause=CLAUSES[group], **forces)
    return {k: {**found, **values}.get(k) for k in COLUMNS}


def _links(hoops):
    text = f"{hoops['legs']} legs T{hoops['hoop_mm']:.0f} at {hoops['spacing_mm']:.0f}" if hoops.get("legs") else ""
    return text + (f", middle {hoops['middle_spacing_mm']:.0f}" if text and hoops.get("middle_spacing_mm") else "")


def _shear(hoops):
    return dict(hoops=_links(hoops), shear_steel_needed_mm2_per_m=hoops.get("needed_mm2_per_m"),
                shear_steel_provided_mm2_per_m=hoops.get("provided_mm2_per_m"), shear_use=hoops.get("use"))


def _outside(row, part):
    """A steel percentage outside its NBC limits is a failure even when the strength is enough."""
    pct, low, high = part["steel_pct"], part["steel_min_pct"], part["steel_max_pct"]
    if (low is not None and pct < low - 1e-6) or (high is not None and pct > high + 1e-6):
        part["result"] = "FAIL"
        part["reason"] = ";".join(v for v in (part["reason"], "STEEL_PERCENTAGE_OUTSIDE_LIMITS") if v)
    return part


def _brace_text(name):
    """Name of a brace tube for the tables, for example SHS 350 x 350 x 16 ribs 84 x 15 or CHS 457.2 x 19.05."""
    kind = "CHS" if name.endswith(" CHS") else "SHS"
    return f"{kind} " + name.replace(f" {kind}", "").replace("*", " x ")


def member_rows(design, actions, place):
    """Rows of beams (top and bottom), columns, braces, walls (whole pier and end zone), coupling beams, slabs, joints and dampers.

    Needed steel is the area for bending and axial force. For a beam it is the provided area times the bending use, which is on the
    safe side because the lever arm grows when steel is taken away. For columns and walls it is the smallest standard set of bars
    that passes. [REF NBC105-2025 Annex A §§4.1.2, 4.2.2, 5.1, 5.3(4), printed pp. 60–65, 76–78]
    """
    cover, out = design["cover_mm"], []
    fy = design.get("steel_fy_MPa", 500.)
    for r in design["beams"]:
        forces = member_forces(actions, "frame", [place[i] for i in r["segments"]])
        for part, key, use in (("top", "top", r["use_hogging"]), ("bottom", "bottom", r["use_sagging"])):
            face = rc.Face(*r[key])
            area = r["width_mm"] * rc.effective_depth(r["depth_mm"], face, cover["BEAM"] + 16.)
            low = rc.beam_minimum_ratio(r["fck_MPa"], fy)
            out.append(_outside(r, _row(
                "Beam", r["beam"], r["z_m"], forces, r, part=f"{r['zone'].capitalize()} {part}", size_mm=f"{r['width_mm']:.0f} x {r['depth_mm']:.0f}",
                V_design_kN=rc.hoop_shear(r), clear_cover_mm=cover["BEAM"], bars=f"{face.count} T{face.diameter:.0f}",
                steel_needed_mm2=max(use * face.area, low * area), steel_provided_mm2=face.area, steel_pct=100 * face.area / area,
                steel_min_pct=100 * low, steel_max_pct=100 * rc.BEAM_MAX_RATIO, bending_use=use, **_shear(r["hoops"]))))
    for r in design["columns"]:
        out.append(_outside(r, _row(
            "Column", r["column"], r["z_m"], member_forces(actions, "frame", [place[r["segment"]]]), r, part="", size_mm=f"{r['size_mm']:.0f} x {r['size_mm']:.0f}",
            V_design_kN=rc.hoop_shear(r), clear_cover_mm=cover["COLUMN"], bars=rc.bar_text(r),
            steel_needed_mm2=r["steel_needed_mm2"], steel_provided_mm2=r["steel_ratio"] * r["size_mm"] ** 2, steel_pct=100 * r["steel_ratio"],
            steel_min_pct=100 * rc.COLUMN_RATIOS[0], steel_max_pct=100 * rc.COLUMN_RATIOS[1], bending_use=r["bending_use"], **_shear(r["hoops"]))))
    for r in design["braces"]:
        out.append(_row("Steel brace", r["brace"], r["z_m"], member_forces(actions, "frame", [place[r["segment"]]]), r, part="",
                        bars=_brace_text(r["section"]), size_mm=_brace_text(r["section"]).partition(" ")[2]))
    piers = {}
    for at, wall in enumerate(actions.walls):
        piers.setdefault(wall["member"], []).append(at)
    for r in design["walls"]:
        forces, size = member_forces(actions, "wall", piers[r["pier"]]), f"{r['length_mm']:.0f} x {r['thickness_mm']:.0f}"
        level, web = r["horizontal_bars"], r["web_bars"]
        shear = dict(hoops=f"horizontal T{level[0]:.0f} at {level[1]:.0f} on both faces" if level else "", shear_use=r["shear_use"],
                     shear_steel_needed_mm2_per_m=r["horizontal_needed_mm2_per_m"], V_design_kN=r["horizontal_steel_shear_kN"],
                     shear_steel_provided_mm2_per_m=2e3 * rc.bar_area(level[0]) / level[1] if level else None)
        out.append(_outside(r, _row(
            "Shear wall", r["pier"], r["z_m"], forces, r, part="Whole pier", size_mm=size, clear_cover_mm=cover["WALL"],
            bars=f"web T{web[0]:.0f} at {web[1]:.0f} on both faces", steel_needed_mm2=r["vertical_needed_mm2"], steel_provided_mm2=r["vertical_steel_mm2"],
            steel_pct=100 * r["vertical_steel_mm2"] / (r["length_mm"] * r["thickness_mm"]), steel_min_pct=100 * WALL_WEB_MIN_RATIO,
            bending_use=r["bending_use"], **shear)))
        if r.get("plate_mm"):
            out.append(_row("Shear wall", r["pier"], r["z_m"], forces, r, part="Steel plate", size_mm=f"{r['length_mm']:.0f} x {r['plate_mm']:.0f}",
                            bars=f"plate {r['plate_mm']:.0f} mm in the middle of the wall", bending_use=r["plate_use"], shear_use=r["plate_shear_use"]))
        if r["end_bars"]:
            hoops = r.get("end_hoops") or {}
            area = r["end_ratio"] * r["end_zone_mm"] * r["thickness_mm"]
            out.append(_outside(r, _row(
                "Shear wall", r["pier"], r["z_m"], forces, r, part="End zone", size_mm=f"{r['end_zone_mm']:.0f} x {r['thickness_mm']:.0f}",
                clear_cover_mm=cover["WALL"], bars=f"{r['end_bars'][0]} T{r['end_bars'][1]:.0f}", steel_provided_mm2=area, steel_pct=100 * r["end_ratio"],
                steel_min_pct=100 * BOUNDARY_VERTICAL_MIN_RATIO, steel_max_pct=100 * BOUNDARY_VERTICAL_MAX_RATIO, bending_use=r["bending_use"],
                hoops=f"T{hoops['hoop_mm']:.0f} at {hoops['spacing_mm']:.0f}" if hoops else "")))
    for r in design["coupling_beams"]:
        out.append(_row(
            "Coupling beam", r["beam"], r["z_m"], member_forces(actions, "wall", piers[r["beam"]]), r, part="Above opening", V_design_kN=r["design_shear_kN"],
            size_mm=f"{1e3 * r['thickness_m']:.0f} x {1e3 * r['depth_m']:.0f}, span {1e3 * r['span_m']:.0f}", clear_cover_mm=cover["WALL"],
            governing_case=r["shear_case"], bars=rc.diagonal_text(r), steel_needed_mm2=r["diagonal_needed_mm2"],
            steel_provided_mm2=r["diagonal_provided_mm2"], steel_pct=1e-4 * r["diagonal_provided_mm2"] / (r["thickness_m"] * r["depth_m"]),
            hoops="T{:.0f} at {:.0f} around each diagonal".format(*r["diagonal_hoops_mm"]) if r.get("diagonal_hoops_mm") else f"around each diagonal at {r['hoop_spacing_limit_mm']:.0f} or less", shear_use=r["use"]))
    for r in design.get("slabs", ()):
        for part, bars in r["strips"].items():
            out.append(_outside(r, _row(
                "Slab", r["slab"], r["z_m"], dict(V_major_kN=r["shear_kN_m"], M_major_kNm=bars["M_kNm_m"]), r, part=f"{part.replace(' ', ' span ').capitalize()}, per m",
                size_mm=f"{1e3 * r['lx_m']:.0f} x {1e3 * r['ly_m']:.0f} x {r['thickness_mm']:.0f}", governing_case="1.2D + 1.5L", V_design_kN=r["shear_kN_m"],
                clear_cover_mm=COVER_MM, bars=f"T{bars['bar_mm']:.0f} at {bars['spacing_mm']:.0f}", steel_needed_mm2=bars["needed_mm2_m"],
                steel_provided_mm2=bars["provided_mm2_m"], steel_pct=bars["provided_mm2_m"] / (10 * r["thickness_mm"]), steel_min_pct=100 * MIN_RATIO,
                steel_max_pct=None, bending_use=r["bending_use"], shear_use=r["shear_use"])))
    for r in design.get("joints", ()):
        checks = dict(STRONG_COLUMN=(r["strong_column"], r["needed"] / r["ratio"] if r["ratio"] else math.inf),
                      JOINT_SHEAR=(r["joint_shear"], r["joint_steel_needed_mm2"] / r["joint_steel_provided_mm2"] if r["joint_steel_provided_mm2"] else math.inf))
        failed = [name for name, (state, _) in checks.items() if state == "FAIL"]
        use = max([v for state, v in checks.values() if state in ("PASS", "FAIL")], default=0.)
        out.append(_row("Beam-column joint", f"Node {r['node']}", r["z_m"], dict(M_major_kNm=r["column_moment_kNm"]), dict(use=use, reason=";".join(failed)),
                        part=f"Direction {r['direction']}", V_design_kN=r["joint_shear_kN"], steel_needed_mm2=r["joint_steel_needed_mm2"],
                        steel_provided_mm2=r["joint_steel_provided_mm2"], shear_use=checks["JOINT_SHEAR"][1], governing_case="Beams at yield"))
    for r in design.get("dampers", ()):
        out.append(_row("Viscous damper", f"{r['axis']} legs, storey {r['storey']}", r.get("z_m"), dict(P_compression_kN=r["design_force_kN"], P_tension_kN=r["design_force_kN"]), r,
                        part=f"{r['legs']} legs", size_mm=f"Cd {r['Cd']:,.0f} kN(s/m)^{r['alpha']:g}", governing_case=r["demand_from"]))
    return out


def failing(rows):
    """Number of members with a failed row in each group. [REF docs/source/components/nbc105/member_design_table.py.md]"""
    return dict(Counter(group for group, _ in {(r["group"], r["member"]) for r in rows if r["result"] != "PASS"}))
