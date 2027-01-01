"""Largest use of every kind of member over all earthquake records of M0 to M6, beside the size of the member.

    python -m components.nonlinear_time_history.record_demands "<folder that holds M0 to M6>"

It reads the finished nonlinear runs of the present models and starts no analysis. NBC 105:2025 §9.3.3, printed p. 47, takes the largest
value of fewer than 7 records and the mean of more than 7. Both are given. The code does not name exactly 7, so the largest is taken there.
A run that covers only the seconds with the largest demands is a sizing trial. It is no complete check of §9.3.
[REF docs/source/components/nonlinear_time_history/record_demands.py.md]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys
from typing import NamedTuple

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
from components.nonlinear_time_history import aci_wall_shear, wall_steel_plates
from components.sections.concrete_grade import cylinder_strength
from components.validation import report_folder

FRAME_TAG = 100001          # solver tag of the first frame. The design counts the same frames from 0.
MEAN_ABOVE = 7              # records, NBC 105:2025 §9.3.3
CRUSHING_STRAIN = .0035     # concrete without confinement, IS 456:2000 §38.1(b)
SHEAR_ANGLE = .006          # drift of a primary wall governed by shear, life safety, FEMA 356 Table 6-19, p. 6-52
COLUMN_AXIAL = .40          # of fck Ag, IS 13920:2016 §7.1, p. 7
SAVED = "Record_Demands.json"


class Check(NamedTuple):
    """One limit of one kind of member. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    member: str
    title: str
    unit: str
    basis: str
    side: bool = False          # informs, while another check decides


PLATE_RULE = "The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added"
CHECKS = {
    "drift": Check("Storeys", "Drift", "ratio", "NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS"),
    "column_core": Check("Columns", "Strain of the confined core", "ratio of the strain limit", "Strain at hoop fracture of the designed hoops"),
    "column_shear": Check("Columns", "Shear", "kN", "Design shear strength of the section and its hoops, IS 456:2000 §40. A reference for the linear design. The real strength of the hoops decides", True),
    "column_shear_expected": Check("Columns", "Shear against the real strength of the hoops", "kN", "Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete does not count, §18.7.6.2.1, p. 340. "
                                   "Project rule: factors of nonlinear runs use real strengths"),
    "column_axial": Check("Columns", "Axial compression with gravity", "kN", "0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides", True),
    "beam_core": Check("Beams", "Strain of the confined core", "ratio of the strain limit", "Strain at hoop fracture of the designed hoops"),
    "beam_shear": Check("Beams", "Shear", "kN", "Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. "
                         "A reference for the linear design. The real strength of the hoops decides", True),
    "beam_shear_torsion": Check("Beams", "Shear with the torsion of the same moment", "kN", "Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the "
                                "cracking torque, ACI 318-25 §22.7.3.2, p. 462. A reference for the linear design. The real strength of the hoops decides", True),
    "beam_shear_expected": Check("Beams", "Shear and torsion against the real strength of the hoops", "kN", "Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. "
                                 "The concrete of a yielding end does not count, §18.6.5.2, p. 333. Project rule: factors of nonlinear runs use real strengths"),
    "wall_core": Check("Walls", "Strain of the confined ends", "ratio of the strain limit", "Strain at hoop fracture of the designed hoops"),
    "wall_shear_bars": Check("Walls", "Strain of the horizontal bars", "strain", "Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48"),
    "wall_shear_struts": Check("Walls", "Strain of the diagonal concrete", "strain", "0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48"),
    "wall_shear_angle": Check("Walls", "Shear angle of the piers", "ratio", "0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48"),
    "wall_shear_strength": Check("Walls", "Shear of the whole wall against its expected strength", "MPa on the net area", "PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains"),
    "wall_shear_storey": Check("Walls", "Shear of all walls of one direction", "MPa on the net area", f"{aci_wall_shear.RULE}. Project rule for the wall shear of nonlinear runs. {PLATE_RULE}"),
    "wall_shear_pier": Check("Walls", "Shear of a single pier", "MPa on the net area", f"{aci_wall_shear.RULE}. Project rule for the wall shear of nonlinear runs. {PLATE_RULE}"),
    "wall_shear_storey_concrete": Check("Walls", "Shear of all walls of one direction, as if they had no plate", "MPa on the net area", aci_wall_shear.RULE + ". Shows what the plate is needed for", True),
    "wall_shear_pier_concrete": Check("Walls", "Shear of a single pier, as if it had no plate", "MPa on the net area", aci_wall_shear.RULE + ". Shows what the plate is needed for", True),
    "wall_aci_concrete": Check("Walls", "Vertical concrete strain at the wall ends", "strain", "0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds"),
    "wall_aci_bars": Check("Walls", "Vertical bar strain at the wall ends", "strain", "0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds"),
    "wall_concrete_share": Check("Walls", "Residual shear in RC and jamb links", "MPa on the net area", "Expected strength 1.5 (2 √f'ce + ρ fy), ACI 318-25 §A.11.3.2.1.1, p. 630, without safety factors. "
                                 "Sampled total minus simultaneous plate shear includes any jamb links. Use separate signed RC cuts for RC alone.", True),
    "wall_shear": Check("Walls", "Total demand on gross RC reference screen", "MPa", "NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear", True),
    "wall_bars": Check("Walls", "Horizontal steel, minimum only for plated piers", "mm²", "NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open"),
    "wall_bars_concrete": Check("Walls", "Gross RC bar reference without plate", "mm²", "NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling", True),
    "plate_shear": Check("Steel plates", "Shear in the plate itself", "kN", "0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126"),
    "plate_strain": Check("Steel plates", "Vertical strain of the plate", "strain", "0.005 in compression and 0.01 in tension, the limits of the wall around it, ACI 318-25 §A.11.3.2.1(c)-(d), p. 630. "
                          "The steel yields at 0.0017 and does not fail there"),
    "plate_use": Check("Steel plates", "Axial force, bending and shear of the plate at the same time", "share of the real yield strength",
                       "1.1 Fy without a safety factor, ANSI/AISC 341-22 Table A3.2, p. 9.1-6, lowered by the shear stress (von Mises), M/Mp + (N/Np)². At 1 the plate yields. The strain decides", True),
    "coupling_shear": Check("Coupling beams", "Shear", "kN", "Shear at which the hinge yields. A yielded beam stays at it and the rotation decides", True),
    "coupling_turn": Check("Coupling beams", "Hinge rotation after yield", "mrad", "Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5"),
    "brace_shortening": Check("Braces", "Shortening after buckling", "mm", "ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48"),
    "brace_extension": Check("Braces", "Extension after yield", "mm", "ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48"),
    "brace_fracture": Check("Braces", "Way from the longest to the shortest state", "mm", "Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are "
                            "shorter than the tested ones, so this informs only. The model has no fracture", True),
    "brace_tension": Check("Braces", "Tension", "kN", "Yield strength. The extension decides", True),
    "brace_compression": Check("Braces", "Compression", "kN", "Buckling strength. The shortening decides", True),
    "damper_force": Check("Dampers", "Force with the design margins", "kN", "Assumed rating"),
    "damper_stroke": Check("Dampers", "Stroke with the design margins", "mm", "Assumed rating"),
}


def shear_strengths(design):
    """{solver tag: design shear strength in kN} of the beams and columns with their hoops.

    Concrete and hoops add up to at most the stress limit of the section. Use the lesser of the two scheduled beam depths in mm.
    Only designs without face depths and columns recover depth from their original design stress.
    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nbc105.rc_section_design import STEEL_FACTOR, STIRRUP_FY_LIMIT

    def strength(row, width, torsion=0.):
        hoops = row["hoops"]
        stress = hoops["concrete_MPa"] + hoops["provided_mm2_per_m"] / 1e3 * STEEL_FACTOR * STIRRUP_FY_LIMIT / width
        return min(stress, hoops["stress_limit_MPa"]) * width * shear_depth(row, width, torsion) / 1e3

    return _by_tag(design, strength)


def shear_depth(row, width, torsion=0.):
    """Effective depth in mm of a designed beam or column. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    from components.nbc105.rc_section_design import hoop_shear

    if "top_effective_mm" in row or "bottom_effective_mm" in row:
        # EnvelopeLinks includes the static 1.05 factor and alternate brace pull. Its stress cannot invert the nominal shear.
        faces = (row.get("top_effective_mm"), row.get("bottom_effective_mm"))
        if not all(isinstance(d, (int, float)) and 0 < d < row["depth_mm"] for d in faces):
            raise ValueError(f"Missing or invalid effective depth for beam {row.get('beam')} zone {row.get('zone')}")
        return min(faces)
    return (hoop_shear(row) + 1.6 * torsion / (width / 1e3)) * 1e3 / (width * row["hoops"]["stress_MPa"])


def _by_tag(design, strength):
    """{solver tag: strength(row, width, torsion)} of the designed columns and beams."""
    found = {FRAME_TAG + row["segment"]: strength(row, row["size_mm"]) for row in design["columns"]}
    for row in design["beams"]:
        found.update(dict.fromkeys((FRAME_TAG + s for s in row["segments"]), strength(row, row["width_mm"], row["T_kNm"])))
    return found


def expected_shear_strengths(design):
    """{solver tag: real shear strength in kN} of the beams and columns, without safety factors. It decides in nonlinear runs, ``shear_strengths`` is the reference.

    Confinement by hoops raises the strength in compression and bending. The codes give no higher shear strength for it. What a nonlinear
    run may use is the expected strength: the yield strength of the hoops. The concrete does not count, because the ends may yield. Its struts
    limit the shear to 10 √f'ce with f'ce = 1.3 f'c and the cylinder strength f'c.
    [REF ACI 318-25 §A.11.3.2, p. 630, §18.6.5.2, p. 333, §18.7.6.2.1, p. 340, §22.5.1.2, p. 442, and Table 22.5.5.1, p. 444;
    docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    def strength(row, width, torsion=0.):
        root = (aci_wall_shear.EXPECTED_CONCRETE * cylinder_strength(row["fck_MPa"]) * aci_wall_shear.PSI) ** .5      # the formulas are written in psi
        hoops = row["hoops"]["provided_mm2_per_m"] / 1e3 * design["steel_fy_MPa"] / width
        return min(hoops, 10 * root) * width * shear_depth(row, width, torsion) / 1e3

    return _by_tag(design, strength) if design.get("steel_fy_MPa") and all(r.get("fck_MPa") for r in (*design["columns"], *design["beams"])) else {}


def cracking_torque(width, depth, fck):
    """Torque in kN m at which a solid rectangular section cracks. Sizes in mm, cube strength fck in MPa. The formula gets the cylinder strength.

    [REF ACI 318-25 Table 22.7.5.1(a), printed p. 464; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    root = (cylinder_strength(fck) * aci_wall_shear.PSI) ** .5              # the formula is written in psi
    return 4 * root * (width * depth) ** 2 / (2 * (width + depth)) / 1e6


def beam_shear_torsion(run, design, limits=None):
    """Largest equivalent shear V + 1.6 T/b of every beam from its saved history: (check, storey, beam, kN, limit in kN).

    Shear and torsion of the same moment count. The model keeps the beam elastic in torsion. In a frame the torque of a real beam stops
    rising when the beam cracks, so more than the cracking torque does not count. The limits are the design strengths unless others are given.
    [REF IS 456:2000 §41.3.1; ACI 318-25 §22.7.3.2, printed p. 462; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    if run["members"] is None or not len(run["members"].time):
        return []
    names, channels, values = run["members"].group("BEAM")
    tags = next(g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM")
    column = {k: channels.index(k) for k in ("VY", "VZ", "T")}
    storeys = {int(r["element"]): r["storey"] for r in run["states"] if r["category"] == "BEAM"}
    limits = shear_strengths(design) if limits is None else limits
    sizes = {FRAME_TAG + s: (b["width_mm"], cracking_torque(b["width_mm"], b["depth_mm"], b["fck_MPa"])) for b in design["beams"] for s in b["segments"]}
    out = []
    for at, (name, tag) in enumerate(zip(names, tags)):
        if tag not in limits or tag not in sizes or tag not in storeys:
            continue
        width, cracks = sizes[tag]
        history = np.asarray(values[:, at, :], float)
        shear = np.hypot(history[:, column["VY"]], history[:, column["VZ"]])
        torque = np.minimum(abs(history[:, column["T"]]), cracks)
        out.append(("beam_shear_torsion", storeys[tag], name, float((shear + 1.6 * torque / (width / 1e3)).max()), limits[tag]))
    return out


def yield_strain(design):
    """Strain at which the designed bars yield. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    from components.nbc105.rc_section_design import E_STEEL

    return design["steel_fy_MPa"] / E_STEEL


def wall_shear_strains(run):
    """Shear deformation of every wall element: its horizontal bars and its diagonal concrete, each as [(storey, wall element, largest strain)].

    A wall fails in shear when the horizontal bars yield or when the diagonal concrete crushes. The bars count in tension and
    compression, the concrete in compression only. All panels of the element are read.
    [REF NBC105-2025 §9.3.3.2, printed p. 48, docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history.full_recorders import read_peaks

    names = [r["file"] for r in run["index"].get("native", ()) if r["file"].startswith("Wall_Peak_")]

    def largest(kinds, channel, value):
        found = {}
        for name in (n for n in names if any(f"_Panel_{kind}_" in n for kind in kinds)):
            row, peaks = read_peaks(run["data"], name)
            for tag, strain in zip(row["tags"], value(peaks[:2, :, row["channels"].index(channel)])):
                found[int(tag)] = max(found.get(int(tag), 0.), float(strain))
        return [(row["storey"], row["member"], found[int(row["element"])]) for row in run["states"] if row["category"] == "WALL" and int(row["element"]) in found]

    return largest(("SteelX",), "steel_strain", lambda v: np.abs(v).max(axis=0)), largest(("Strut1", "Strut2"), "concrete_strain", lambda v: np.maximum(-v[0], 0.))


def expected_wall_shear(fck, fy, ratio):
    """Expected shear strength of a slender wall in MPa on its whole net area, with the horizontal steel ratio ``ratio``.

    1.5 (2 √f'ce + ρ fye) in psi, at most 15 √f'ce, with f'ce = 1.3 f'c. It holds while the mean largest strains stay below 0.005 in the
    concrete and 0.01 in the vertical bars. ``fck`` is the cube strength and f'c the cylinder strength. The guideline has no
    expected yield strength for Fe500, so the specified one is used.
    [REF PEER 2017/06 Eq. 4-2, p. 4-29, and Table 4-2, p. 4-22; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    root = (1.3 * cylinder_strength(fck) * aci_wall_shear.PSI) ** .5              # the formula is written in psi
    return min(1.5 * (2 * root + ratio * fy), 15 * root)


def wall_shear_strengths(planes, design):
    """[(storey, wall, shear stress on the net area, expected strength)] of every whole wall. The pier with the least horizontal bars counts.

    The steel plates alone set the strength where they are stronger than the concrete wall. The two are never added.

    [REF NBC105-2025 Annex A §5.6(1), printed p. 79; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    found = []
    for row in planes:
        level = row["plane"].rsplit("_", 1)[0] + "_"
        piers = [w for w in design.get("walls") or () if w["pier"].startswith(level)]
        ratios = [w["horizontal_ratio"] or 0. for w in piers]
        plates = sum(w["length_mm"] * w["plate_mm"] for w in piers if w.get("plate_mm")) * wall_steel_plates.SHEAR_YIELD * wall_steel_plates.FY
        if ratios and row["shear_kN"] is not None:
            found.append((row["storey"], row["plane"], row["shear_kN"] / row["area"] / 1e3,
                          max(expected_wall_shear((row["limit"] / .62) ** 2, design["steel_fy_MPa"], min(ratios)), plates / (row["area"] * 1e6))))
    return found


def aci_shear(run):
    """[(check, storey, member, stress, allowed mean)] of the wall shear rule, as the run saved it, with its steel plates.

    [REF ACI 318-25 §A.11.3.2.1, p. 630; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    return [(f"wall_shear_{row['scope'].lower()}", int(row["storey"]), row["member"] + (", plate alone" if row.get("decides") == "plate" else ""),
             float(row["stress_MPa"]), float(row["limit_MPa"])) for row in run.get("aci_checks") or ()]


def concrete_shear(run, design):
    """The same rule for the walls of a plated design as if they had no plate. A side value, so the work of the plate stays visible.

    [REF ACI 318-25 §A.11.3.2.1, p. 630; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    if not any(wall.get("plate_mm") for wall in design.get("walls") or ()):
        return []
    return [(f"wall_shear_{row['scope'].lower()}_concrete", int(row["storey"]), row["member"], row["stress_MPa"], row["limit_MPa"])
            for row in aci_wall_shear.rows_of_design(design, run, plates=False)]


def horizontal_bars(run, design):
    """[(check, storey, pier, steel needed, steel provided)] of every pier, in mm² per bar spacing.

    For plated piers show only a minimum detailing check conditional on the independent plate screen.
    The hypothetical solid RC comparison ends at the NBC stress ceiling. A failed plate screen remains
    open and cannot be replaced by a calculated bar area.
    [REF NBC105-2025 Annex A §5.2, printed p. 77; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history import report_tables

    piers, walls = report_tables._piers(run), {w["pier"]: w for w in design.get("walls") or ()}
    carried = {row["member"] for row in run.get("aci_checks") or ()
               if row["scope"] == "PIER" and row.get("decides") == "plate" and float(row["stress_MPa"]) <= float(row["limit_MPa"])}
    found = []
    for row in piers.rows if piers else ():
        wall = walls.get(row["pier"])
        if not wall or row["shear_kN"] is None or not wall.get("horizontal_bars"):
            continue
        need = rc_wall_shear_design(thickness_mm=row["thickness_mm"], wall_length_mm=row["length_mm"], fck_mpa=wall["fck_MPa"], fy_mpa=design["steel_fy_MPa"],
                                    vertical_ratio=wall["vertical_steel_mm2"] / (row["length_mm"] * row["thickness_mm"]),
                                    horizontal_spacing_mm=wall["horizontal_bars"][1], factored_shear_kn=row["shear_kN"], rectangular=True)
        whole = need["required_horizontal_mm2"]
        if wall.get("plate_mm") and row["pier"] in carried:
            found.append(("wall_bars", row["storey"], row["pier"], need["minimum_horizontal_mm2"], row["provided"]))
        if whole is not None:
            key = "wall_bars_concrete" if wall.get("plate_mm") else "wall_bars"
            found.append((key, row["storey"], row["pier"], whole, row["provided"]))
    return found


def plate_forces(run, design):
    """[(check, storey, pier, demand, limit)] of the steel plates: the largest shear in the plate, and its use by all forces at the same time.

    The shear peaks come from every accepted step. The combined use needs the member histories of a run with the plate axial force and moment.
    [REF ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history import wall_steel_plates as steel
    from components.nonlinear_time_history.wall_coupling_checks import SECTIONS

    walls = {w["pier"]: w for w in design.get("walls") or () if w.get("plate_mm")}
    if not walls or not run["index"]:
        return []
    base, found = np.array(run["index"]["storey_base_z_m"]), []
    storey = lambda pier, z=None: int(np.searchsorted(base, (float(pier.split("_Z")[1].split("-")[0]) if z is None else z) + 1e-3))
    path, peaks = Path(run["data"]) / SECTIONS, {}
    for cut in json.loads(path.read_text(encoding="utf-8"))["cuts"] if path.is_file() else ():
        if cut["pier"] in walls and "plate_shear_kN" in cut:
            low, force = peaks.get(cut["pier"], (cut["z_m"], 0.))
            peaks[cut["pier"]] = min(low, cut["z_m"]), max(force, *map(abs, cut["plate_shear_kN"]))
    for pier, (z, force) in peaks.items():
        found.append(("plate_shear", storey(pier, z), pier, force, steel.STRENGTH_FACTOR * steel.SHEAR_YIELD * steel.FY * walls[pier]["length_mm"] * walls[pier]["plate_mm"] / 1e3))
    members = run.get("members")
    if members is None or not any(g["category"] == "PIER" for g in members.index["groups"]):
        return found
    names, channels, data = members.group("PIER")
    channels, uses = list(channels), {}
    if "N_PLATE_kN" in channels:
        at = [channels.index(c) for c in ("N_PLATE_kN", "M_PLATE_kNm", "V_PLATE_kN")]
        for k, name in enumerate(names):
            pier, _, z = name.partition("@")
            if pier in walls:
                n, m, v = (np.asarray(data[:, k, c], dtype=float) for c in at)
                low, use = uses.get(pier, (float(z), 0.))
                uses[pier] = min(low, float(z)), max(use, float(steel.elastic_use(walls[pier], n, m, abs(v), expected=True)[1].max()))
    return found + [("plate_use", storey(pier, z), pier, use, 1.) for pier, (z, use) in uses.items()]


def plate_strains(run, shells):
    """[(check, storey, pier, strain, limit)]: vertical strain of the steel plate of every pier, from every accepted step.

    Steel does not fail when it yields. The plate moves with the wall, so the strain limits of the wall hold for it.
    [REF ACI 318-25 §A.11.3.2.1(c)-(d), p. 630; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history.full_recorders import read_peaks

    name, worst = "Wall_Plate_Peak_Strain.out", {}
    if not any(r["file"] == name for r in run["index"].get("native", ())):
        return []
    row, peaks = read_peaks(run["data"], name)
    vertical = peaks[:2, :, 1::8]                   # eight strains at each Gauss point, the second is vertical
    for k, tag in enumerate(row["tags"]):
        pier = shells.get(int(tag) - wall_steel_plates.TAG_BASE)
        if pier:
            mine = max(((max(0., -float(vertical[0, k].min())), aci_wall_shear.CONCRETE_STRAIN), (max(0., float(vertical[1, k].max())), aci_wall_shear.BAR_STRAIN)), key=lambda v: v[0] / v[1])
            old = worst.get(pier[:2], (0., 1.))
            worst[pier[:2]] = mine if mine[0] / mine[1] > old[0] / old[1] else old
    return [("plate_strain", storey, pier, strain, most) for (pier, storey), (strain, most) in worst.items()]


def concrete_share(run, design):
    """[(check, storey, pier, stress, expected strength)] in MPa on the net concrete of every plated pier. A side value.

    The historical key describes a residual on net area. It includes any jamb links.
    Take the signed difference at each sampled time before enveloping.
    [REF ACI 318-25 §A.11.3.2.1.1, p. 630; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    walls, members = {w["pier"]: w for w in design.get("walls") or () if w.get("plate_mm")}, run.get("members")
    if not walls or members is None or not any(g["category"] == "PIER" for g in members.index["groups"]):
        return []
    names, channels, data = members.group("PIER")
    channels, base, worst = list(channels), np.array(run["index"]["storey_base_z_m"]), {}
    if "V_PLATE_kN" not in channels:
        return []
    whole, plate = (np.asarray(data[:, :, channels.index(c)], dtype=float) for c in ("V_kN", "V_PLATE_kN"))
    for k, force in enumerate(abs(whole - plate).max(axis=0)):
        pier, _, z = names[k].partition("@")
        if pier in walls:
            low, most = worst.get(pier, (float(z), 0.))
            worst[pier] = min(low, float(z)), max(most, float(force))
    return [("wall_concrete_share", int(np.searchsorted(base, low + 1e-3)), pier, force * 1e3 / (w["length_mm"] * (w["thickness_mm"] - w["plate_mm"])),
             aci_wall_shear.limit(w["fck_MPa"], design["steel_fy_MPa"], w["horizontal_ratio"], single=True).expected)
            for pier, (low, force) in worst.items() for w in (walls[pier],)]


def column_axial(frames, design):
    """[(check, storey, column, compression, 0.40 fck Ag)] in kN. A side value.

    [REF IS 13920:2016 §7.1, printed p. 7; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    limits = {FRAME_TAG + int(c["segment"]): COLUMN_AXIAL * c["fck_MPa"] * c["size_mm"] ** 2 / 1e3 for c in design.get("columns") or () if c.get("fck_MPa")}
    return [("column_axial", row["storey"], row["member"], row["compression_kN"], limits[int(row["element"])])
            for row in (frames.rows if frames else ()) if int(row["element"]) in limits]


def aci_strains(walls):
    """[(check, storey, wall element, strain, limit)]: vertical strains at the wall ends that ACI asks for before its shear strength holds.

    The wall table gives the strains in thousandths.
    [REF ACI 318-25 §A.11.3.2.1(c)-(d), p. 630; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    return [(check, row["storey"], row["member"], row[side] / 1000, most) for check, side, most in (
        ("wall_aci_concrete", "compression", aci_wall_shear.CONCRETE_STRAIN), ("wall_aci_bars", "tension", aci_wall_shear.BAR_STRAIN)) for row in walls if row[side] is not None]


def wall_shells(run):
    """{wall shell: (pier, storey, height, length)} from the model of the run. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    from components.nonlinear_time_history.report_tables import payload
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    model, tops = payload(run), run["index"]["storey_base_z_m"]
    found = {}
    for pier in node_derived_pier_layout(model, "")["piers"]:
        for shell in pier["source_shell_indices"]:
            at = np.array([model["nodes"][str(n)] for n in model["shells"][int(shell)]["nodes"]], dtype=float)
            wide = np.ptp(at, axis=0)
            found[int(shell)] = (pier["id"], int(np.searchsorted(tops, at[:, 2].min() + 1e-3)), float(wide[2]), float(np.hypot(*wide[:2])))
    return found


def wall_shear_angles(run, shells):
    """[(storey, pier, shear angle)]: shear displacement of an element over its height, mean of the element peaks weighted by area.

    The elements peak at different instants, so the angle of a pier is a little on the safe side.
    [REF FEMA 356 (2000) Table 6-19, p. 6-52; NBC105-2025 §9.3.3.2, printed p. 48; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history.full_recorders import read_peaks

    name = "Wall_Peak_Shear_Deformation.out"
    if not any(r["file"] == name for r in run["index"].get("native", ())):
        return []
    row, peaks = read_peaks(run["data"], name)
    peak = dict(zip(row["tags"], np.abs(peaks[:2]).max(axis=(0, 2))))
    area, total = defaultdict(float), defaultdict(float)
    for shell, tag in run["index"]["wall_shell_tags"].items():
        if int(shell) in shells and tag in peak:
            pier, storey, high, long = shells[int(shell)]
            area[storey, pier] += high * long
            total[storey, pier] += peak[tag] * long          # angle = displacement / height, times the area
    return [(storey, pier, float(total[storey, pier] / area[storey, pier])) for storey, pier in area]


def brace_limits(run, design=None):
    """{brace: deformation limits} of the steel braces that can buckle, with the clear length of the design when there is one. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    from components.nonlinear_time_history.buckling_braces import deformation_limits
    from components.nonlinear_time_history.report_tables import BRACES

    path = Path(run["data"]) / BRACES
    clear = {str(b["brace"]): b.get("effective_length_m") for b in (design or {}).get("braces") or ()}
    return {str(b["source"]): deformation_limits(b, clear.get(str(b["source"]))) for b in json.loads(path.read_text(encoding="utf-8"))["braces"]} if path.is_file() else {}


def brace_deformations(run, rows, design=None):
    """Shortening beyond the buckling load, extension beyond yield and the whole way between both ends: (check, storey, brace, mm, limit in mm).

    The force stops rising when a brace buckles, so the force alone does not show how far the brace went. The whole change of length between
    the joints counts for the clear length of the brace, because the parts inside the beams stay rigid.
    [REF ANSI/AISC 342-22 Table C3.4, printed pp. 38-39; NBC105-2025 §9.3.3.2, printed p. 48; docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    limits, out = brace_limits(run, design), []
    for row in rows:
        own = limits.get(row["brace"])
        if own and row["shorter_mm"] is not None:
            out += [("brace_shortening", row["storey"], row["brace"], max(0., row["shorter_mm"] - own["buckling_mm"]), own["shortening_mm"]),
                    ("brace_extension", row["storey"], row["brace"], max(0., row["longer_mm"] - own["yield_mm"]), own["extension_mm"]),
                    ("brace_fracture", row["storey"], row["brace"], max(0., row["longer_mm"]) + max(0., row["shorter_mm"]), own["fracture_range_mm"])]
    return out


def damper_demands(folder):
    """[(check, storey, direction, demand, rating)]: largest force and stroke of the dampers, each with its own storey.

    [REF docs/source/components/sections/damper_sizing.py.md]
    """
    from components.sections import damper_sizing

    return [found for row in damper_sizing.run_rows(folder) for found in (
        ("damper_force", str(row["force_storey"]), row["axis"], row["design_force_kN"], row["rated_force_kN"]),
        ("damper_stroke", str(row["stroke_storey"]), row["axis"], row["design_stroke_mm"], row["rated_stroke_mm"]))]


def member_rows(run, design):
    """Every checked member of one run: check, storey, member, demand, limit and use. ``run`` comes from ``result_book.load_run``.

    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history import report_tables
    from components.nonlinear_time_history.damped_outrigger import DRIFT_LIMITS

    rows = []

    def add(check, storey, member, demand, limit):
        if demand is not None and limit:
            rows.append(dict(check=check, storey=int(storey), member=str(member), demand=float(demand), limit=float(limit), use=float(demand) / float(limit)))

    for axis, values in run["drift"].items():
        for k, value in enumerate(values, 1):
            add("drift", k, axis, value, DRIFT_LIMITS[run["plan"]["limit_state"]])
    strength = shear_strengths(design)
    real = expected_shear_strengths(design) or strength          # an older design without its steel grade keeps the lower design strength
    for row in run["states"]:
        kind = row["category"].lower()
        add(f"{kind}_core", row["storey"], row["member"], row["core_ratio"] or None, 1.)
        if kind != "wall":
            add(f"{kind}_shear", row["storey"], row["member"], row["shear_kN"], strength.get(int(row["element"])))
        if kind == "column":
            add("column_shear_expected", row["storey"], row["member"], row["shear_kN"], real.get(int(row["element"])))
    for found in beam_shear_torsion(run, design):
        add(*found)
    for _, *found in beam_shear_torsion(run, design, real):
        add("beam_shear_expected", *found)
    piers, planes, coupling, braces = (t(run) for t in (report_tables._piers, report_tables._planes, report_tables._coupling, report_tables._braces))
    bars, struts = wall_shear_strains(run)
    for check, found, limit in (("wall_shear_bars", bars, yield_strain(design)), ("wall_shear_struts", struts, CRUSHING_STRAIN)):
        for storey, member, strain in found:
            add(check, storey, member, strain, limit)
    for row in planes.rows if planes else ():
        add("wall_shear", row["storey"], row["plane"], row["stress"], row["limit"])
    for found in wall_shear_strengths(planes.rows if planes else (), design):
        add("wall_shear_strength", *found)
    for found in aci_shear(run) + (concrete_shear(run, design) if run["index"] else []):
        add(*found)
    walls = report_tables._walls(run) if run["index"] else None
    for found in aci_strains(walls.rows if walls else ()):
        add(*found)
    if bars:
        for storey, pier, angle in wall_shear_angles(run, wall_shells(run)):
            add("wall_shear_angle", storey, pier, angle, SHEAR_ANGLE)
    for found in horizontal_bars(run, design):
        add(*found)
    for found in plate_forces(run, design) + concrete_share(run, design) + (column_axial(report_tables._frames(run, "COLUMN"), design) if run["index"] else []):
        add(*found)
    if run["index"] and any(w.get("plate_mm") for w in design.get("walls") or ()):
        for found in plate_strains(run, wall_shells(run)):
            add(*found)
    for row in coupling.rows if coupling else ():
        add("coupling_shear", row["storey"], row["beam"], row["shear_kN"], row["capacity_kN"])
        add("coupling_turn", row["storey"], row["beam"], row["rotation_mrad"], row["plateau_mrad"])
    for found in brace_deformations(run, braces.rows if braces else (), design):
        add(*found)
    for row in braces.rows if braces else ():
        add("brace_tension", row["storey"], row["brace"], row["tension_kN"], row["yield_kN"])
        add("brace_compression", row["storey"], row["brace"], row["compression_kN"], row["buckling_kN"])
    for found in damper_demands(run["folder"]):
        add(*found)
    return rows


def runs_of(case, model_sha256):
    """{(event, orientation, piece): run folder} of the newest finished runs of the present model. Piece 0 is the full record, 1 and 2 are short trials.

    A newer full record takes the place of the trials, and a newer trial takes the place of the full record.

    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    found = {}
    for done in sorted((Path(case) / report_folder.NONLINEAR).glob("*/Completed.json"), key=lambda p: p.stat().st_mtime):
        card = json.loads((done.parent / "Inputs.json").read_text(encoding="utf-8"))
        plan = card["plan"]
        if (card["model_sha256"] == model_sha256 and plan["level"] == "NONLINEAR_RC" and plan["limit_state"] == "ULS"
                and (plan.get("peak_window") or not plan.get("duration_s"))):
            piece = int(plan.get("peak_part") or 1) if plan.get("peak_window") else 0
            for other in ((1, 2) if piece == 0 else (0,)):
                found.pop((plan["event"], plan["orientation"], other), None)
            found[plan["event"], plan["orientation"], piece] = done.parent
    return found


def reading_tag(design_file):
    """The design and the limits that saved values belong to. Values with another tag are read again.

    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    return [Path(design_file).parent.name, {name: check.basis for name, check in CHECKS.items()}]


def read_run(folder, design_file):
    """One run as {layout, event, rows, ...}. It is kept beside the run, so a later call is fast.

    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nonlinear_time_history import result_book

    folder, design_file = Path(folder), Path(design_file)
    saved, tag = folder / SAVED, reading_tag(design_file)
    if saved.is_file():
        kept = json.loads(saved.read_text(encoding="utf-8"))
        if kept["tag"] == tag:
            return dict(kept, folder=str(folder))
    run = result_book.load_run(folder)
    plan = run["plan"]
    row = dict(tag=tag, layout=json.loads((folder / "Inputs.json").read_text(encoding="utf-8"))["layout"], event=plan["event"], orientation=plan["orientation"],
               start_s=plan.get("start_s") or 0., duration_s=float(run["time"][-1]), full_record=bool(run["complete"]), status=run["result"]["status"],
               **{f"base_shear_{a}_kN": float(abs(run["shear"][a]).max()) for a in "XY"}, **{f"roof_{a}_mm": 1e3 * float(abs(run["disp"][a][-1]).max()) for a in "XY"},
               energy_error=(run["result"].get("energy_balance") or {}).get("max_relative_error"),
               rows=member_rows(run, json.loads(design_file.read_text(encoding="utf-8"))))
    atomic_json(saved, row)
    return dict(row, folder=str(folder))


def envelope(runs):
    """{(layout, check): largest use, its place and record, and the highest mean that one member has over the records}.

    The worst member changes from record to record. The mean of those peaks belongs to no member, so the mean is taken member by member.
    [REF NBC105-2025 §9.3.3, printed p. 47, docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    peaks, members = defaultdict(dict), defaultdict(lambda: defaultdict(dict))
    for run in runs:
        for row in run["rows"]:
            mine, own = peaks[run["layout"], row["check"]], members[run["layout"], row["check"]][row["storey"], row["member"]]
            own[run["event"]] = max(own.get(run["event"], 0.), row["use"])
            if run["event"] not in mine or row["use"] > mine[run["event"]]["use"]:
                mine[run["event"]] = row
    found = {}
    for key, records in peaks.items():
        event = max(records, key=lambda e: records[e]["use"])
        top = records[event]
        means = {place: float(np.mean(list(uses.values()))) for place, uses in members[key].items()}
        place = max(means, key=means.get)
        found[key] = dict(max=top["use"], mean=means[place], mean_storey=place[0], mean_member=place[1], records=len(records), event=event,
                          storey=top["storey"], member=top["member"], demand=top["demand"], limit=top["limit"], by_event={e: r["use"] for e, r in records.items()})
    return found


def deciding(row):
    """The value that NBC takes: the mean of more than 7 records, else the largest. [REF NBC105-2025 §9.3.3, printed p. 47]"""
    return row["mean"] if row["records"] > MEAN_ABOVE else row["max"]


def storeys(runs, check):
    """{layout: {storey: largest use of all records}}. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    found = {}
    for run in runs:
        mine = found.setdefault(run["layout"], {})
        for row in run["rows"]:
            if row["check"] == check:
                mine[row["storey"]] = max(mine.get(row["storey"], 0.), row["use"])
    return found


def sizes(design):
    """{kind of member: size in words} from a saved reinforcement design. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    def several(rows, text):
        found = sorted({text(r) for r in rows})
        return " and ".join(f"{v:,.0f}" for v in found) if found and not isinstance(found[0], str) else " and ".join(found)

    found = {"Beams": several(design["beams"], lambda r: f"{r['width_mm']:,.0f} × {r['depth_mm']:,.0f} mm"),
             "Columns": several(design["columns"], lambda r: r["size_mm"]), "Walls": several(design["walls"], lambda r: r["thickness_mm"]),
             "Coupling beams": several(design["coupling_beams"], lambda r: f"{1e3 * r['thickness_m']:,.0f} × {1e3 * r['depth_m']:,.0f} mm"),
             "Braces": several(design["braces"], lambda r: r["section"]), "Slabs": several(design.get("slabs") or [], lambda r: r["thickness_mm"]),
             "Dampers": several(design.get("dampers") or [], lambda r: f"Cd {float(r['Cd']):,.0f} kN(s/m)^{float(r['alpha']):g}")}
    plates = several(design["walls"], lambda r: r.get("plate_mm") or 0.)
    words = {"Columns": " mm square", "Walls": " mm" + (f", steel plate {plates} mm" if plates not in ("", "0") else ""), "Slabs": " mm"}
    return {k: v + words.get(k, "") for k, v in found.items() if v}


def verdict(row, *, side=False):
    """What the records say about the size, in words. [REF NBC105-2025 §9.3.3, printed p. 47]"""
    if side:
        return "Side value. " + verdict(dict(row, records=0))
    above = ", ".join(e for e, u in row["by_event"].items() if u > 1)
    if row["max"] <= 1:
        return "Enough in every record"
    return ("Mean of the records is enough. " if deciding(row) <= 1 else "") + f"Above the limit in {above}"


# --- figures ----------------------------------------------------------------------------------------------------------------

def _grid(rows, columns, value, *, size=(9.2, 5.6)):
    """Table of uses, darker for a higher use. A use above the limit has bold figures, and a frame where the check decides."""
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Rectangle

    from components.nonlinear_time_history.result_book import INK, _figure

    fig, (ax,) = _figure(1, 1, size)
    ax.grid(False)
    side_value = [r in CHECKS and CHECKS[r].side for r in rows]
    shades = LinearSegmentedColormap.from_list("use", ("#ffffff", "#cfe1f7", "#7fb1ea", "#257de0", "#123f73"))
    data = np.array([[np.nan if value(r, c) is None else value(r, c) for c in columns] for r in rows], dtype=float)
    ax.imshow(np.ma.masked_invalid(data), cmap=shades, vmin=0, vmax=1.25, aspect="auto")
    for i, j in np.ndindex(data.shape):
        use = data[i, j]
        if np.isfinite(use):
            ax.text(j, i, f"{use:.2f}", ha="center", va="center", fontsize=9, color="white" if use > .7 else INK, fontweight="bold" if use > 1 else "normal")
            if use > 1 and not side_value[i]:
                ax.add_patch(Rectangle((j - .47, i - .45), .94, .9, fill=False, edgecolor=INK, linewidth=1.8))
        else:
            ax.text(j, i, "–", ha="center", va="center", fontsize=9, color=INK)
    ax.set_xticks(range(len(columns)), columns)
    ax.set_yticks(range(len(rows)), [f"{CHECKS[r].member}: {CHECKS[r].title.lower()}" + " (side value)" * side if r in CHECKS else r for r, side in zip(rows, side_value)])
    ax.tick_params(length=0, labelsize=8.5)
    ax.xaxis.tick_top()
    for side in ax.spines.values():
        side.set_visible(False)
    return fig


def _by_storey(runs, check, scale, label, limit):
    """One panel for each layout: every record thin, the largest of all records thick."""
    from components.nonlinear_time_history.result_book import COLOURS, GRID, INK, MUTED, _figure

    layouts = sorted({r["layout"] for r in runs})
    across = min(4, len(layouts))
    down = -(-len(layouts) // across)
    fig, axes = _figure(across, down, (2.6 * across + .6, 3.5 * down + .6))
    for ax in axes[len(layouts):]:
        ax.set_axis_off()
    for ax, layout in zip(axes, layouts):
        mine, events = [r for r in runs if r["layout"] == layout], 0
        for run in mine:
            own = storeys([run], check)[layout]
            events += 1
            ax.plot([scale * own[k] for k in sorted(own)], sorted(own), color=MUTED, linewidth=.9, alpha=.6, label="Each record" if events == 1 else None)
        top = storeys(mine, check)[layout]
        ax.plot([scale * top[k] for k in sorted(top)], sorted(top), color=COLOURS[0], linewidth=2.2, label="Largest of the records")
        ax.axvline(limit, color=INK, linestyle="--", linewidth=1.2, label="Limit")
        ax.set_title(f"{layout}, {events} record{'s' if events > 1 else ''}", fontsize=9, color=INK)
        ax.set(xlabel=label, ylabel="Storey", ylim=(.5, None))
        ax.set_xlim(left=0)
        ax.grid(color=GRID, linewidth=.6)
    # The layout engine reserves one strip for both the legend and the footer, so the legend gets its own strip above the footer.
    high = fig.get_size_inches()[1]
    rows, footer = 1 if across > 1 else 3, .22
    strip = (footer + .2 * rows + .05) / high
    fig.get_layout_engine().set(rect=(0, strip, 1, 1 - strip))
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(.5, footer / high), borderaxespad=0, borderpad=0, ncols=3 // rows)
    return fig


def _figures(runs, found):
    layouts, events = sorted({r["layout"] for r in runs}), list(dict.fromkeys(r["event"] for r in runs))
    checks = [c for c in CHECKS if any(k[1] == c for k in found)]
    get = lambda key: lambda c, m: found[m, c][key] if (m, c) in found else None
    per_record = lambda c, e: max((found[m, c]["by_event"][e] for m in layouts if e in found.get((m, c), {}).get("by_event", {})), default=None)
    drawn = [("01_Largest_Use", "Largest use of each kind of member in any record. 1.00 is the limit", _grid(checks, layouts, get("max"))),
             ("02_Mean_Use", "Highest mean that one member has over the records. 1.00 is the limit", _grid(checks, layouts, get("mean")))]
    if "wall_shear" in checks:
        drawn.append(("03_Wall_Shear_by_Storey", "Shear stress of the whole walls against 0.62√fck", _by_storey(runs, "wall_shear", 1., "Shear stress / limit", 1.)))
    if "drift" in checks:
        drawn.append(("04_Drift_by_Storey", "Storey drift, larger of both directions", _by_storey(runs, "drift", 2.5, "Storey drift (%)", 2.5)))
    drawn.append(("05_Governing_Record", "Largest use of each record over all layouts. 1.00 is the limit", _grid(checks, events, per_record)))
    return drawn


# --- files ------------------------------------------------------------------------------------------------------------------

def _basis(runs):
    """What the runs cover, in one sentence."""
    events, layouts = len({r["event"] for r in runs}), len({r["layout"] for r in runs})
    if all(r["full_record"] for r in runs):
        return f"{len(runs)} nonlinear runs of {layouts} layouts with {events} record pairs, full records."
    return (f"{len(runs)} short nonlinear runs of {layouts} layouts with {events} record pairs, each a short piece of the record around its largest ground acceleration. "
            "This is a sizing trial and no full-record check of NBC 105:2025 §9.3.")


def _tables(runs, found, member_sizes):
    from components.nonlinear_time_history.report_tables import Column, Table

    use = lambda key="use", header="Use": Column(key, header, "0.00", "{demand}/{limit}")
    order = {c: k for k, c in enumerate(CHECKS)}
    keys = sorted(found, key=lambda k: (k[0], order[k[1]]))
    rows = [dict(layout=m, kind=CHECKS[c].member, check=CHECKS[c].title, unit=CHECKS[c].unit, use=found[m, c]["max"], verdict=verdict(found[m, c], side=CHECKS[c].side), basis=CHECKS[c].basis,
                 **{k: found[m, c][k] for k in ("event", "storey", "member", "demand", "limit", "mean", "mean_storey", "mean_member", "records")}) for m, c in keys]
    summary = Table("Summary", "Largest use of every kind of member over the earthquake records", (
        Column("layout", "Layout", "@"), Column("kind", "Member", "@"), Column("check", "Check", "@"), Column("demand", "Demand", "#,##0.000"), Column("limit", "Limit", "#,##0.000"),
        Column("unit", "Unit", "@"), use("use", "Largest use"), Column("mean", "Highest mean of one member", "0.00"),
        Column("mean_storey", "Storey of the mean", "0"), Column("mean_member", "Member of the mean", "@"), Column("records", "Records", "0"),
        Column("event", "Governing record", "@"), Column("storey", "Storey", "0"), Column("member", "Member or wall", "@"), Column("verdict", "Result", "@"), Column("basis", "Limit from", "@")), rows, _basis(runs))
    kinds = list(dict.fromkeys(k for own in member_sizes.values() for k in own))
    size = Table("Sizes", "Sizes used in the runs", (Column("kind", "Member", "@"), *(Column(m, m, "@") for m in sorted(member_sizes))),
                 [dict(kind=k, **{m: member_sizes[m].get(k, "–") for m in member_sizes}) for k in kinds], "Read from the reinforcement design of each layout.")
    events = list(dict.fromkeys(r["event"] for r in runs))
    record = Table("By record", "Largest use in each record", (Column("layout", "Layout", "@"), Column("kind", "Member", "@"), Column("check", "Check", "@"), *(Column(e, e, "0.00") for e in events)),
                   [dict(layout=m, kind=CHECKS[c].member, check=CHECKS[c].title, **{e: found[m, c]["by_event"].get(e) for e in events}) for m, c in keys], "1.00 is the limit.")
    floors = Table("By storey", "Largest use in each storey over the records", (Column("layout", "Layout", "@"), Column("kind", "Member", "@"), Column("check", "Check", "@"),
                   Column("storey", "Storey", "0"), Column("use", "Largest use", "0.00")),
                   [dict(layout=m, kind=CHECKS[c].member, check=CHECKS[c].title, storey=s, use=u) for c in CHECKS for m, own in sorted(storeys(runs, c).items()) for s, u in sorted(own.items())], "1.00 is the limit.")
    done = Table("Runs", "Runs behind these results", (Column("layout", "Layout", "@"), Column("event", "Record", "@"), Column("orientation", "Directions", "@"), Column("start_s", "Begins at (s)", "0.00"),
                 Column("duration_s", "Length (s)", "0.00"), Column("part", "Covers", "@"), Column("base_shear_X_kN", "Base shear X (kN)", "#,##0"), Column("base_shear_Y_kN", "Base shear Y (kN)", "#,##0"),
                 Column("roof_X_mm", "Roof displacement X (mm)", "#,##0"), Column("roof_Y_mm", "Roof displacement Y (mm)", "#,##0"), Column("energy_error", "Energy balance error", "0.000%"), Column("run", "Run folder", "@")),
                 [dict(r, part="Full record" if r["full_record"] else "Seconds around the peaks", run=Path(r["folder"]).name) for r in sorted(runs, key=lambda r: (r["layout"], r["event"]))], "Every run ended by itself.")
    return [summary, size, record, floors, done]


def _workbook(path, tables):
    import xlsxwriter

    from components.nonlinear_time_history import run_report

    class Book(run_report._Book):
        def __init__(self):
            self.book, self.formats = xlsxwriter.Workbook(str(path), dict(nan_inf_to_errors=False)), {}
            for table in tables:
                self._table(table)
            self.book.close()

    Book()


def _report(path, runs, found, member_sizes, figures):
    from components.nonlinear_time_history.run_report import _Word

    word, layouts = _Word(dict(tables={}), figures), sorted({r["layout"] for r in runs})
    word.text("Member sizes under the earthquake records", "Title")
    word.text(_basis(runs))
    word.heading("Result")
    decides = {k: r for k, r in found.items() if not CHECKS[k[1]].side}
    failed = {k for k, r in decides.items() if deciding(r) > 1}
    word.text(f"{len(decides) - len(failed)} of {len(decides)} deciding checks stay within their limit by NBC 105:2025 §9.3.3, p. 47." + (" Every one passes." if not failed else ""))
    for title, group in (("Above the limit:", failed), ("Within the limit in the mean of the records, but above it in single records:", {k for k, r in decides.items() if r["max"] > 1} - failed),
                         ("Side values above 1. Another check decides:", {k for k, r in found.items() if CHECKS[k[1]].side and r["max"] > 1})):
        above, lines = sorted(group, key=lambda k: -found[k]["max"]), []
        if not above:
            continue
        word.text(title)
        for check in dict.fromkeys(c for _, c in above):
            mine = [(m, found[m, c]) for m, c in above if c == check]
            (layout, top), means = mine[0], sorted(r["mean"] for _, r in mine)
            also = ", ".join(sorted(m for m, _ in mine[1:]))
            lines.append(f"{CHECKS[check].member}, {CHECKS[check].title.lower()}: up to {top['max']:.2f} of the limit in {layout} ({top['event']}, storey {top['storey']})."
                         + (f" Also above in {also}." if also else "") + f" Highest mean of one member {means[0]:.2f}" + (f" to {means[-1]:.2f}." if len(means) > 1 else "."))
        word.bullets(lines)
    word.text("NBC 105:2025 §9.3.3, p. 47, uses the mean of more than 7 records and the largest value of fewer. The mean is taken for each member by itself. The code judges members of a nonlinear run by their deformation (§9.3.3.2, p. 48). "
              "For the shear of the walls these are the strains of the horizontal bars and of the diagonal concrete, and for the braces the shortening after buckling and the extension after yield (ANSI/AISC 342-22 Table C3.4, pp. 38-39). NBC names no wall shear rule for nonlinear runs. The project therefore checks the shear strength of the walls by ACI 318-25 Appendix A (§A.11.3.2.1, p. 630) with the margin of ASCE 7-22 (Eq. 16.4-1, p. 190), for all walls of a direction and for every pier. All values are in N, mm and MPa. The shear stress limit of the linear design and the brace strengths are further screens. A brace is meant to yield or buckle before the members beside it (Annex B §6.1, p. 93).")
    word.heading("Sizes")
    kinds = list(dict.fromkeys(k for own in member_sizes.values() for k in own))
    same = {k: sorted({own[k] for own in member_sizes.values() if k in own}) for k in kinds}
    word.table("Sizes and largest use of each kind of member", ("Member", "Size", "Largest use", "Check", "Layout", "Record"),
               [(k, " or ".join(same[k]), *((f"{found[top]['max']:.2f}", CHECKS[top[1]].title, top[0], found[top]["event"]) if top else ("–", "Not checked in these runs", "", "")))
                for k in kinds for top in [max((q for q in decides if CHECKS[q[1]].member == k), key=lambda q: found[q]["max"], default=None)]], widths=(1.5, 3, 1.1, 2.6, .9, 1.4), words=(0, 1, 3, 4, 5))
    word.heading("Every check")
    word.figure("01_Largest_Use", "02_Mean_Use", "05_Governing_Record")
    word.heading("Over the height")
    word.figure("03_Wall_Shear_by_Storey", "04_Drift_by_Storey")
    word.heading("Runs")
    word.table("Runs and their largest response", ("Layout", "Record", "Begins (s)", "Length (s)", "Base shear X (MN)", "Base shear Y (MN)", "Roof X (mm)", "Roof Y (mm)"),
               [(r["layout"], r["event"], f"{r['start_s']:.2f}", f"{r['duration_s']:.2f}", f"{r['base_shear_X_kN'] / 1e3:.1f}", f"{r['base_shear_Y_kN'] / 1e3:.1f}", f"{r['roof_X_mm']:.0f}", f"{r['roof_Y_mm']:.0f}")
                for r in sorted(runs, key=lambda r: (r["layout"], r["event"]))], words=(0, 1))
    word.heading("Limits of this check")
    word.bullets([*([] if all(r["full_record"] for r in runs) else ["Tall-building response can peak long after the ground peak. In seven past full Kobe runs the first 6.7 s held 56 to 75% of the earthquake part of the column force."]),
                  "Only one of the two directions of each pair was run. NBC 105:2025 §9.3.2.3(c), p. 47, asks for both.",
                  "Peaks of different members do not happen at the same time.", "Damper rating and margins are project assumptions. A maker must confirm them."])
    word.doc.save(str(path))
    return layouts


def _captioned(figure, title):
    """Title above and scope note below the figure."""
    from components.nonlinear_time_history.result_book import INK, MUTED, SCOPE

    figure.suptitle(title, fontsize=10, color=INK)
    figure.supxlabel(SCOPE, fontsize=7, color=MUTED)
    return figure


def write(runs, member_sizes, target):
    """Write figures, tables, workbook and Word report into a new folder. [REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    from components.nonlinear_time_history.result_book import _fresh

    if not runs:
        raise ValueError("No finished nonlinear run of the present models is saved.")
    target, found = _fresh(target), envelope(runs)
    figures = []
    for name, title, figure in _figures(runs, found):
        _captioned(figure, title).savefig(target / f"{name}.png")
        figures.append((name, title, target / f"{name}.png"))
    tables = _tables(runs, found, member_sizes)
    _workbook(target / "Record_Demands.xlsx", tables)
    with (target / "Record_Demands.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([c.key for c in tables[0].columns])
        writer.writerows([row[c.key] for c in tables[0].columns] for row in tables[0].rows)
    _report(target / "Record_Demands.docx", runs, found, member_sizes, figures)
    return target


def build(folder, target=None, *, workers=4, orientation="XY"):
    """Read the finished runs of every layout in ``folder`` and write the report. Returns the new folder.

    [REF docs/source/components/nonlinear_time_history/record_demands.py.md]
    """
    from components.nbc105.reinforcement_design import latest_design
    from components.ui.studio_damped_nltha import layout_cases

    asked, member_sizes = [], {}
    for name, root, digest in layout_cases(folder):
        picked = [run for (_, direction, _), run in runs_of(root, digest).items() if direction == orientation]
        design = latest_design(root, digest) if picked else None
        if picked and design is None:
            print(f"[NO DESIGN] {name} is left out.", flush=True)
        elif picked:
            asked += [(run, design) for run in picked]
            member_sizes[name] = sizes(json.loads(design.read_text(encoding="utf-8")))
    with ProcessPoolExecutor(workers) as pool:
        runs = list(pool.map(read_run, *zip(*asked))) if asked else []
    return write(runs, member_sizes, target or report_folder.comparison(Path(folder) / "M0", report_folder.RECORDS, "Records"))


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/record_demands.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="Folder that holds M0 to M6")
    parser.add_argument("--target", type=Path, help="New folder for the report")
    parser.add_argument("--orientation", choices=("XY", "YX"), default="XY")
    args = parser.parse_args(argv)
    made = build(args.folder, args.target, orientation=args.orientation)
    if args.target is None:
        report_folder.write_index(report_folder.reports_root(Path(args.folder) / "M0"))
    print(f"[OUTPUT] {made}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
