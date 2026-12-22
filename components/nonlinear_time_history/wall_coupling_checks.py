"""Record wall and coupling-beam demand in a nonlinear run and screen it after the run.

[REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
Wall steel is the user-supplied project web layout. Element peaks need not occur together, so a
pier shear built from them is an upper bound. No row is a code acceptance.
"""
from __future__ import annotations

from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re

import numpy as np

from components.inputs.output_contract import atomic_json

TARGETS = "Wall_Coupling_Targets.json"
WALLS = "Wall_Peak_Global_Force.out"
HINGE_FORCE = "Coupling_Beam_Peak_Force.out"
HINGE_SLIP = "Coupling_Beam_Peak_Deformation.out"
CHECKS = "Wall_Coupling_Checks.json"
SCOPE = "SCREEN_NOT_ENGINEERING_ACCEPTANCE"


def shell_tags(payload, element_map):
    """Solver tag of every wall shell still in the domain, in source order.

    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    used, found = defaultdict(int), {}
    count = defaultdict(int)
    for shell in payload["shells"]:
        count[str(shell["object"])] += 1
    for index, shell in enumerate(payload["shells"]):
        name = str(shell["object"])
        tags = element_map.get("AREA:" + name, [])
        if shell["category"] == "SHEAR WALL" and len(tags) == count[name] and max(tags) < 9_000_000:
            found[index] = tags[used[name]]
        used[name] += 1
    return found


def attach(ops, payload, element_map, folder, hinges=None):
    """Start peak recorders on walls and coupling-beam hinges. Return the saved target list.

    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    folder = Path(folder)
    shells = shell_tags(payload, element_map)
    present = set(ops.getEleTags())
    if not shells or not set(shells.values()) <= present:
        raise ValueError("Wall elements are missing from the assembled model.")
    walls = [[index, tag, [int(n) for n in ops.eleNodes(tag)]] for index, tag in sorted(shells.items(), key=lambda v: v[1])]
    ops.recorder("EnvelopeElement", "-file", str(folder / WALLS), "-ele", *(row[1] for row in walls), "globalForce")
    hinges = {str(k): int(v) for k, v in (hinges or {}).items()}
    order = sorted(hinges, key=hinges.get)
    if order:
        tags = [hinges[k] for k in order]
        ops.recorder("EnvelopeElement", "-file", str(folder / HINGE_FORCE), "-ele", *tags, "force")
        ops.recorder("EnvelopeElement", "-file", str(folder / HINGE_SLIP), "-ele", *tags, "deformation")
    atomic_json(folder / TARGETS, dict(walls=walls, hinges=order))
    return walls, order


def _peaks(path, items):
    """Absolute envelope row, one line per item. The file holds minimum, maximum and absolute maximum."""
    data = np.atleast_2d(np.loadtxt(path))
    if data.shape[0] != 3 or data.shape[1] % items or not np.isfinite(data).all():
        raise ValueError(f"{Path(path).name} is incomplete.")
    return data[2].reshape(items, -1)


def _grade(name):
    found = re.fullmatch(r"M(\d+(?:\.\d+)?)", str(name).strip(), re.I)
    if not found:
        raise ValueError(f"The wall material {name} has no M grade to read fck from.")
    return float(found[1])


def review(payload, model_sha256, folder, *, plan=None, material_basis=None, complete=False):
    """Check pier shear and coupling beams from the recorded peaks and save the result.

    [REF NBC105-2025 Annex A §§5.2, 5.5]
    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    from components.nonlinear_time_history.wall_boundary_mapping import review_nbc_wall_model

    folder = Path(folder)
    targets = json.loads((folder / TARGETS).read_text(encoding="utf-8"))
    forces = _peaks(folder / WALLS, len(targets["walls"])).reshape(len(targets["walls"]), 4, 6)
    peak = {index: (nodes, value) for (index, _, nodes), value in zip(targets["walls"], forces)}
    nodes = payload["nodes"]
    base = review_nbc_wall_model(payload, model_sha256, material_basis=material_basis)
    steel = next(row for row in base["model_steel"] if row["region"] == "WEB")["reference_layout"]
    ratio = lambda t: steel["curtains"] * math.pi * steel["vertical_bar_diameter_mm"] ** 2 / 4 / (t * steel["vertical_spacing_mm"])
    located = _pier_shells(payload, model_sha256)
    evidence = {}
    for pier in base["piers"]:
        rows = defaultdict(float)
        for index in located[pier["id"]]:
            ids, value = peak[index]
            xyz = np.array([nodes[str(n)] for n in ids])
            along = int(np.argmax(np.ptp(xyz[:, :2], axis=0)))
            low = xyz[:, 2] < xyz[:, 2].mean()
            rows[round(float(xyz[:, 2].min()), 3)] += float(value[low, along].sum())
        t = pier["thickness_mm"]
        horizontal = steel["curtains"] * math.pi * steel["horizontal_bar_diameter_mm"] ** 2 / 4 / (t * steel["horizontal_spacing_mm"])
        evidence[pier["id"]] = dict(
            factored_shear_kn=max(rows.values()), vertical_ratio=ratio(t), horizontal_ratio=horizontal,
            fck_mpa=_grade(payload["shells"][located[pier["id"]][0]]["properties"]["material"]), fy_mpa=steel["steel_fy_MPa"],
            horizontal_spacing_mm=steel["horizontal_spacing_mm"], rectangular=True,
            bar_diameter_mm=steel["vertical_bar_diameter_mm"], bar_spacing_mm=steel["vertical_spacing_mm"],
            reinforcement_curtains=steel["curtains"])
    checked = review_nbc_wall_model(payload, model_sha256, material_basis=material_basis, wall_evidence=dict(
        model_sha256=model_sha256, source="Recorded NLTHA peaks and " + steel["source"], piers=evidence))
    piers = []
    for pier in checked["piers"]:
        shear, given = pier["shear"], evidence[pier["id"]]
        tau, limit = shear["shear_stress_mpa"], shear["maximum_shear_strength_mpa"]
        provided = given["horizontal_ratio"] * pier["thickness_mm"] * given["horizontal_spacing_mm"]
        needed = shear["required_horizontal_mm2"]
        piers.append(dict(
            pier=pier["id"], z_min_m=pier["z_min_m"], length_mm=pier["wall_length_mm"], thickness_mm=pier["thickness_mm"],
            shear_upper_bound_kN=given["factored_shear_kn"], stress_MPa=tau, stress_limit_MPa=limit, stress_ratio=tau / limit,
            steel_needed_mm2=needed, steel_provided_mm2=provided,
            screen="STRESS_ABOVE_LIMIT" if tau >= limit else "MORE_HORIZONTAL_STEEL" if needed > provided else "WITHIN_SCREEN"))
    beams = []
    if targets["hinges"]:
        count = len(targets["hinges"])
        force = np.abs(_peaks(folder / HINGE_FORCE, count)).reshape(count, -1)[:, 2]
        slip = np.abs(_peaks(folder / HINGE_SLIP, count))[:, 0]
        for name, v, s in zip(targets["hinges"], force, slip):
            row = plan[name]
            rotation = float(s) / row["ln_m"]
            table = row["table5"]
            beams.append(dict(
                beam=name, storey=row["story"], bay=row["bay"], shear_kN=float(v), capacity_kN=row["vn_kN"],
                shear_ratio=float(v) / row["vn_kN"], hinge_rotation_rad=rotation, plateau_rad=table["a"], strength_loss_rad=table["b"],
                screen="BEYOND_STRENGTH_LOSS" if rotation > table["b"] else "BEYOND_PLATEAU" if rotation > table["a"] else
                "YIELDED" if v >= 0.999 * row["vn_kN"] else "NOT_YIELDED"))
    result = dict(
        scope=SCOPE, model_sha256=model_sha256, record="FULL" if complete else "PARTIAL_RECORD", web_steel=steel,
        shear_basis="Sum of element peaks on one row, which need not occur together. Upper bound.",
        openings=len(checked["openings"]), openings_without_edge_steel=sum(o["detailing"] is None for o in checked["openings"]),
        piers=piers, coupling_beams=beams, coupling_model="HINGE" if beams else "WALL_ELEMENTS_NO_HINGE_ROTATION",
        summary=dict(piers=len(piers), pier_screens=_count(piers), beams=len(beams), beam_screens=_count(beams),
                     highest_pier_stress_ratio=max(p["stress_ratio"] for p in piers),
                     highest_beam_rotation_rad=max((b["hinge_rotation_rad"] for b in beams), default=None)),
        missing=checked["missing_evidence"])
    atomic_json(folder / CHECKS, result)
    for stem, rows in (("Wall_Pier_Checks.csv", piers), ("Coupling_Beam_Checks.csv", beams)):
        if rows:
            with (folder / stem).open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, rows[0])
                writer.writeheader()
                writer.writerows(rows)
    return result


def _count(rows):
    found = defaultdict(int)
    for row in rows:
        found[row["screen"]] += 1
    return dict(found)


def _pier_shells(payload, model_sha256):
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    return {p["id"]: p["source_shell_indices"] for p in node_derived_pier_layout(payload, model_sha256)["piers"]}


def hinge_plan(payload, basis, demand_path, root, limit_state):
    """Coupling-beam capacity and rotation limits behind the installed hinges.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan

    rows = lintel_beam_hinge_plan(payload, basis, with_demand=True, model_dir=root, limit_state=limit_state,
                                  support_case="PHYSICAL_32", demand_path=demand_path)
    return {k: {n: v[n] for n in ("story", "bay", "ln_m", "vn_kN", "vu_kN")} | {"table5": v["backbone"]["table5"]}
            for k, v in rows.items()}
