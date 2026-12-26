"""Check every member against every saved NBC 105:2025 load combination, with the final sizes and steel.

    python -m components.nbc105.combination_checks "<layout folder>" [more layouts]

[REF NBC105-2025 §3.6.1, printed pp. 19–20 (combinations for concrete and steel); §§4.2, 5.5, printed pp. 27, 36–37 (serviceability)]
[REF docs/source/components/nbc105/combination_checks.py.md]

The reinforcement design keeps the worst value of all combinations. This table shows each combination by itself, so a reader sees which one
governs and that no member is left over. The ULS uses compare factored forces with the design strength. The SLS uses compare the serviceability
forces with the same strength, which shows that the building stays below it. A pass is a number inside its limit, not a design approval.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
import json
from pathlib import Path
import time

import numpy as np

from components.inputs.output_contract import atomic_json, write_table
from components.nbc105 import rc_section_design as rc
from components.nbc105.reinforcement_design import (Actions, COVER, DIAGONAL_DEG, FY, HOOP_ALLOWANCE, beam_zones, combination_folders, diagonal_forces, latest_design, zone_actions)

FOLDER = Path("09_SOFTWARE_DIAGNOSTICS") / "COMBINATION_CHECK"
NAME = "Combination_Check"
GROUPS = dict(beams="RC beams", columns="RC columns", walls="Shear wall piers", coupling_beams="Coupling beams", braces="Steel braces")
MEMBER = dict(beams="beam", columns="column", walls="pier", coupling_beams="beam", braces="brace")
STATES = ("ULS", "SLS")
COLUMNS = ("state", "case", "combination", "clause", "group", "checked", "passed", "highest_use", "member", "z_m", "storey", "result")
STOREY_COLUMNS = ("state", "storey", "group", "checked", "highest_use", "member", "combination", "case", "result")


def describe(name):
    """The combination as the code prints it. [REF NBC105-2025 §3.6.1, printed pp. 19–20]"""
    if "GRAVITY" in name:
        return "1.2 DL + 1.5 LL"
    axis = "x" if "_X_" in name else "y"
    return ("0.9 DL" if "STABILITY" in name else "DL + 0.3 LL") + f" ± E{axis}"


def storey(group, z, levels):
    """Storey number of a member. A beam belongs to the storey below its floor. [REF docs/source/components/nbc105/combination_checks.py.md]"""
    return (bisect_left(levels, z - 1e-3) if group == "beams" else bisect_right(levels, z + 1e-3)) + 1


def _largest(values, cases, count):
    out = np.zeros(count)
    np.maximum.at(out, cases, values)
    return out


def _sum(actions, which, at):
    """Largest |gravity| + |earthquake| of each component: (case, component)."""
    g, e = (actions.frame_g, actions.frame_e) if which == "frame" else (actions.wall_g, actions.wall_e)
    return (np.abs(g[:, at]) + np.abs(e[:, at])).reshape(len(g), -1, 6).max(1)


def _beams(payload, rows, actions, place):
    edge, count = COVER["BEAM"] + HOOP_ALLOWANCE, len(actions.names)
    apexes = {row["apex_node"] for row in rows if "apex_node" in row}
    zones = [(span, kind) for span in beam_zones(payload, apexes) for kind in dict.fromkeys(span["zones"])]
    if len(zones) != len(rows):
        raise ValueError("The beam design does not match the beams of the model.")
    for row, (span, kind) in zip(rows, zones):
        if (row["beam"], row["zone"]) != (span["beam"], kind):
            raise ValueError(f"The design of beam {row['beam']} does not match the model.")
        values, cases = zone_actions(payload, actions, place, span, kind)
        axial, moment, extra = -values[:, 0], values[:, 1], rc.torsion_moment(values[:, 2], row["width_mm"], row["depth_mm"])
        top, bottom = rc.Face(*row["top"]), rc.Face(*row["bottom"])
        curves = [rc.beam_curve(row["width_mm"], row["depth_mm"], a, b, edge, row["fck_MPa"], FY) for a, b in ((top, bottom), (bottom, top))]
        bending = np.maximum(rc.use(np.maximum(moment + extra, 0), rc.moment_capacity(curves[0], axial)),
                             rc.use(np.maximum(extra - moment, 0), rc.moment_capacity(curves[1], axial)))
        shear = np.max([_sum(actions, "frame", place[i])[:, 2] for i, z in zip(span["segments"], span["zones"]) if z == kind], axis=0)
        # The hoops were chosen for the largest of the analysis shear, the shear of a yielding beam and the pull of the braces.
        hoops = shear / max(rc.hoop_shear(row), 1e-9) * row["hoops"]["use"]
        yield np.maximum(_largest(bending, cases, count), hoops)


def _columns(payload, rows, actions, place):
    edge, count = COVER["COLUMN"] + HOOP_ALLOWANCE, len(actions.names)
    for row in rows:
        at = place[row["segment"]]
        values, cases = actions.sets("frame", at, [0, 4, 5])
        bending = rc.column_use(rc.saved_cage(row), -values[:, 0], values[:, 1], values[:, 2], size=row["size_mm"], edge=edge,
                                fck=row["fck_MPa"], fy=FY, height_mm=1e3 * payload["frames"][row["segment"]]["length"])
        shear = _sum(actions, "frame", at)[:, 1:3].max(1)
        yield np.maximum(_largest(bending, cases, count), shear / max(rc.hoop_shear(row), 1e-9) * row["hoops"]["use"])


def pier_uses(row, actions, places):
    """Use of one wall pier in every combination. ``places`` are its rows in the wall forces.

    [REF NBC105-2025 Annex A §§5.2–5.8, printed pp. 76–80; docs/source/components/nbc105/combination_checks.py.md]
    """
    count = len(actions.names)
    length, t, zone, fck = row["length_mm"], row["thickness_mm"], row["end_zone_mm"], row["fck_MPa"]
    from components.nonlinear_time_history.wall_steel_plates import concrete_only, elastic_use

    t, web, end = concrete_only(t, row.get("plate_mm"), row["web_ratio"], row["end_ratio"])         # the plate takes its space from the concrete
    curve = rc.wall_curve(length, t, web, end, zone, fck, FY)
    weak = rc.wall_weak_curve(length, t, row["vertical_steel_mm2"], fck, FY)
    out = np.zeros(count)
    for at in places:
        values, cases = actions.sets("wall", at, [0, 4])
        axial, moment, total = -values[:, 0], np.abs(values[:, 1]), _sum(actions, "wall", at)
        uses = [rc.use(moment, rc.moment_capacity(curve, axial)), rc.use(total[cases, 5], rc.moment_capacity(weak, axial))]
        if row["end_zone_required"]:
            uses.append((axial * zone / length + moment * 1e3 / (length - zone)) / row["end_zone_strength_kN"])
        if row.get("plate_share"):                                          # AISC 341 Eq. H6-1 and the plastic strength of the strip
            share = row["plate_share"]
            uses.append(elastic_use(row, share["N"] * axial, share["N"] * moment, share["V"] * total[cases, 1])[1])
        stress = total[:, 1] * 1e3 / (.8 * t * length)                      # Annex A Eq. 5.2.1
        out = np.maximum(out, np.maximum(_largest(np.max(uses, axis=0), cases, count), stress / row["shear_stress_limit_MPa"]))
    return out


def _walls(payload, rows, actions, place):
    parts = {}
    for at, wall in enumerate(actions.walls):
        if wall["kind"] == "PIER":
            parts.setdefault(wall["member"], []).append(at)
    for row in rows:
        yield pier_uses(row, actions, parts[row["pier"]])


def _coupling_beams(payload, rows, actions, place):
    at = {wall["member"]: k for k, wall in enumerate(actions.walls) if wall["kind"] == "COUPLING_BEAM"}
    for row in rows:
        total, angle = np.abs(actions.wall_g[:, at[row["beam"]]]) + np.abs(actions.wall_e[:, at[row["beam"]]]), row.get("diagonal_angle_deg", DIAGONAL_DEG)
        steel = rc.diagonal_steel_mm2(*diagonal_forces(total, row["span_m"]), fy=FY, angle_deg=angle)
        yield steel.reshape(len(steel), -1).max(1) / max(row["diagonal_provided_mm2"], 1e-9)


def _braces(payload, rows, actions, place):
    for row in rows:
        g, e = actions.frame_g[:, place[row["segment"]], :, 0], actions.frame_e[:, place[row["segment"]], :, 0]
        yield np.maximum((g + abs(e)).max(1) / row["yield_kN"], (abs(e) - g).max(1) / row["buckling_kN"])


def member_uses(payload, design, actions, place):
    """Use of every designed member in every combination: ``{group: (rows, uses[member, combination])}``.

    [REF docs/source/components/nbc105/combination_checks.py.md]
    """
    found = {}
    for group, check in (("beams", _beams), ("columns", _columns), ("walls", _walls), ("coupling_beams", _coupling_beams), ("braces", _braces)):
        rows = design[group]
        if rows:
            found[group] = rows, np.array(list(check(payload, rows, actions, place)))
    return found


def _levels(payload):
    return sorted(d["master_xyz"][2] for d in payload["diaphragms"])


def table(payload, design, actions, place, *, state, uses=None):
    """One row for each combination and member group. [REF NBC105-2025 §3.6.1, printed pp. 19–20]"""
    levels, rows = _levels(payload), []
    uses = uses or member_uses(payload, design, actions, place)
    for k, name in enumerate(actions.names):
        for group, (members, values) in uses.items():
            worst, passed = int(values[:, k].argmax()), int((values[:, k] <= 1 + 1e-9).sum())
            z = members[worst]["z_m"]
            rows.append(dict(state=state, case=name, combination=describe(name), clause="3.6.1", group=GROUPS[group], checked=len(members), passed=passed,
                             highest_use=float(values[worst, k]), member=str(members[worst][MEMBER[group]]), z_m=z, storey=storey(group, z, levels),
                             result="PASS" if passed == len(members) else "FAIL"))
    return rows


def storey_table(payload, actions, uses, *, state):
    """Governing member and combination of each storey and group. [REF docs/source/components/nbc105/combination_checks.py.md]"""
    levels, rows = _levels(payload), []
    for group, (members, values) in uses.items():
        where = np.array([storey(group, m["z_m"], levels) for m in members])
        for level in sorted(set(where.tolist())):
            chosen = np.flatnonzero(where == level)
            i, k = np.unravel_index(values[chosen].argmax(), values[chosen].shape)
            name, use = actions.names[k], float(values[chosen][i, k])
            rows.append(dict(state=state, storey=level, group=GROUPS[group], checked=len(chosen), highest_use=use, member=str(members[chosen[i]][MEMBER[group]]),
                             combination=describe(name), case=name, result="PASS" if use <= 1 + 1e-9 else "FAIL"))
    return sorted(rows, key=lambda r: (r["storey"], list(GROUPS.values()).index(r["group"])))


def run(export, *, states=STATES):
    """Check one layout and save the two tables inside it. [REF docs/source/components/nbc105/combination_checks.py.md]"""
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    from components.ui.opensees_studio_case import load_case

    case = load_case(export)
    saved = latest_design(case.root, case.model_sha256)
    if saved is None:
        raise ValueError("Design the reinforcement of this layout first.")
    design, rows, storeys, missing = json.loads(saved.read_bytes()), [], [], []
    for state in states:
        try:
            folders = combination_folders(case.root, case.model_sha256, state=state)
        except ValueError as error:
            missing.append(f"{state}: {error}")
            continue
        actions = Actions(folders)
        place = {int(row["tag"]) - FRAME_SOLVER_TAG_BASE: at for at, row in enumerate(actions.frames)}
        uses = member_uses(case.payload, design, actions, place)
        rows += table(case.payload, design, actions, place, state=state, uses=uses)
        storeys += storey_table(case.payload, actions, uses, state=state)
    out = Path(case.root) / FOLDER / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True)
    write_table(out / f"{NAME}.csv", rows, columns=COLUMNS)
    write_table(out / "Storey_Use.csv", storeys, columns=STOREY_COLUMNS)
    atomic_json(out / f"{NAME}.json", dict(model_sha256=case.model_sha256, design=saved.parent.name, approved=False, missing=missing, rows=rows, storeys=storeys))
    for state in states:
        own = [r for r in rows if r["state"] == state]
        if own:
            cases, bad, worst = {r["case"] for r in own}, {r["case"] for r in own if r["result"] == "FAIL"}, max(own, key=lambda r: r["highest_use"])
            print(f"[RESULT] {state} combinations: {len(cases) - len(bad)} of {len(cases)} pass the recorded force checks · highest use {worst['highest_use']:.2f} "
                  f"({worst['group']}, {worst['member']}, storey {worst['storey']}, {worst['combination']})", flush=True)
    for text in missing:
        print("[RESULT] NOT RUN", text, flush=True)
    print("[OUTPUT]", out, flush=True)
    return out, rows


def latest(root, model_sha256):
    """Newest saved check of this exact model, or None. [REF docs/source/components/nbc105/combination_checks.py.md]"""
    for path in sorted((Path(root) / FOLDER).glob(f"*/{NAME}.json"), reverse=True):
        data = json.loads(path.read_bytes())
        if data["model_sha256"] == model_sha256:
            return data
    return None


def main(argv=None):
    """[REF docs/source/components/nbc105/combination_checks.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, nargs="+")
    good = True
    for export in parser.parse_args(argv).export:
        print("[LAYOUT]", export.name, flush=True)
        good &= all(r["result"] == "PASS" for r in run(export)[1])
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
