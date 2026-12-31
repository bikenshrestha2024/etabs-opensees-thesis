"""Hoops of the drawings against the hoops of the running models: confined strength of the wall ends and of the beams.

    python -B docs/validation/20261231_MEMBER_DETAILS/wall_ends.py

The models confine a wall end with one cage over the whole wall thickness. The steel plate does not let its legs pass, so the drawings have one closed
hoop on each side of the plate. The beams along Y have a lower stirrup than the bar table counts with. Same formula and same steel for both.
Writes Tables/Wall_Ends.csv and Tables/Beam_Hoops.csv. No solver runs here.
[REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804), Eqs. 5, 22-24 and 29; NBC105-2025 Annex A §4.3(c), printed pp. 67-70]
[REF README.md beside this file]
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from components.nbc105 import member_details as details, rc_section_design as rc
from components.nonlinear_time_history import designed_reinforcement as model
from components.sections.column_confinement_option import ASSUMPTIONS, resolve_ecu_coefficient
from components.sections.mander_confinement import rectangular_confinement_from_detailing


def material():
    grade = details.curves()["concrete"]
    return grade["cylinder_MPa"], abs(grade["eps_c0"]), details.BAR_FY, resolve_ecu_coefficient()


def cage(wide, deep, held_wide, held_deep, legs_wide, legs_deep, hoop, spacing, bar):
    """Confined strength inside one closed hoop with outside sizes in mm. ``held`` counts restrained bars on a side, ``legs`` the bars that pull along it."""
    fco, eps, fy, coefficient = material()
    return rectangular_confinement_from_detailing(
        width_mm=wide, depth_mm=deep, cover_mm=0., hoop_diameter_mm=hoop, hoop_spacing_mm=spacing, longitudinal_bar_diameter_mm=bar, bars_along_width=held_wide,
        bars_along_depth=held_deep, legs_x=legs_wide, legs_y=legs_deep, fco_mpa=fco, fyh_mpa=fy, eps_co=eps, hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"], ecu_coefficients=(coefficient,))["fcc_mpa"]


def wall_rows():
    """One row for each kind of wall end. [REF README.md beside this file]"""
    kinds = {}
    for m in details.members("M0", "Shear wall"):
        w = details.wall(m["member"])
        kinds.setdefault((w["length_mm"], w["end_bars"][1], m["plate_mm"]), []).append((m, w))
    out = []
    for (length, bar, plate), own in sorted(kinds.items()):
        (m, w), hoop = own[0], own[0][1]["end_hoops"]
        made, link = details.wall_end(m), hoop["hoop_mm"]
        x0, y0, x1, y1 = next(h for h in made["hoops"] if h[1] > 0)
        wide, deep = x1 - x0 + link, abs(y1 - y0) + link
        across = [t for t in made["ties"] if t[0][0] == t[1][0] and t[0][1] > 0]       # ties over the thickness on one side of the plate
        along = [t for t in made["ties"] if t[0][1] == t[1][1] and t[0][1] > 0]
        bars = int(w["end_bars"][0]) // 2
        now = model.wall_end_core(w, bar, hoop, *material())["fcc"]
        then = cage(wide, deep, bars, 2 + len(along), 2 + len(along), 2 + len(across), link, hoop["spacing_mm"], bar)
        gross, core = (w["thickness_mm"] - plate) * w["end_zone_mm"], (w["thickness_mm"] - 80 - plate) * (w["end_zone_mm"] - 80)
        inside, fco = 2 * wide * deep, material()[0]
        gap = max(max(b - a for a, b in zip(v, v[1:])) for v in (sorted({x0, x1, *(t[0][0] for t in across)}), sorted({abs(y0), abs(y1), *(t[0][1] for t in along)})))
        needed = rc.link_area(hoop["spacing_mm"], gap, gross, core, w["fck_MPa"], details.BAR_FY)      # the strip at the plate counts as core, because it cannot spall
        out.append(dict(pier_mm=length, end_mm=w["end_zone_mm"], end_bars=f"{int(w['end_bars'][0])}Ø{bar:g}", plate_mm=plate, piers=len(own), confined_model_MPa=now, confined_drawing_MPa=then,
                        core_model_mm2=core, core_drawing_mm2=inside, force_model_kN=now * core / 1e3, force_drawing_kN=(then * inside + fco * (core - inside)) / 1e3,
                        widest_leg_gap_mm=gap, ash_needed_mm2=needed, ash_one_leg_mm2=math.pi * link ** 2 / 4))
    return out


def beam_rows():
    """One row for each beam section and level: the lower stirrup against one of full height, as the bar table counts it. [REF README.md beside this file]"""
    out = {}
    for m in details.members("M0", "Beam"):
        level = details.beam_level(m)
        for zone in (z.lower() for z in details.ZONES if m[z.lower()]):
            s = details.sections()[m[zone]]
            across, up = details.leg_places(s, level)
            wide, deep = across[-1] - across[0] + s["link_mm"], up[-1] - up[0] + s["link_mm"]
            fco, eps, fy, coefficient = material()
            now = model.confined_concrete(s["width_mm"], s["depth_mm"], s["cover_mm"], s["link_mm"], s["pitch_mm"], s["tie_bar_mm"], s["legs_y"], s["legs_z"], fco, eps, fy, coefficient)["fcc"]
            then = cage(wide, deep, s["legs_y"], s["legs_z"], s["legs_z"], s["legs_y"], s["link_mm"], s["pitch_mm"], s["tie_bar_mm"])
            row = out.setdefault((m[zone], level), dict(section=m[zone], width_mm=s["width_mm"], depth_mm=s["depth_mm"], lowest_storey=m["storey"], highest_storey=m["storey"], zones=0, top_mm=level[0], bottom_mm=level[1],
                                                       hoop_height_mm=deep, confined_model_MPa=now, confined_drawing_MPa=then))
            row.update(zones=row["zones"] + 1, highest_storey=m["storey"])
    return sorted(out.values(), key=lambda r: (r["lowest_storey"], r["section"], r["top_mm"]))


def write(name, found):
    with (HERE / "Tables" / name).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(found[0]))
        writer.writeheader()
        writer.writerows({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in found)


if __name__ == "__main__":
    ends, beams = wall_rows(), beam_rows()
    write("Wall_Ends.csv", ends)
    write("Beam_Hoops.csv", beams)
    for r in ends:
        print({k: round(v, 1) if isinstance(v, float) else v for k, v in r.items()}, round(r["force_drawing_kN"] / r["force_model_kN"], 3))
    ratio = [r["confined_drawing_MPa"] / r["confined_model_MPa"] for r in beams]
    print(len(beams), "beam sections and levels, confined strength against a stirrup of full height", round(min(ratio), 3), "to", round(max(ratio), 3))
