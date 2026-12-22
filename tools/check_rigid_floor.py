"""Rigid-floor check of NBC 105:2025 2.2.4 D (p. 14): the same building with rigid floors and with its real floor stiffness.

A floor may be taken as rigid when, modelled with its actual in-plane flexibility, its horizontal displacements nowhere
exceed those of the rigid floor by more than 10 %. The tool applies the equivalent static storey forces, spread over every
floor in proportion to the nodal mass, to the assembled elastic model twice: with the rigid diaphragm constraint and with
the slab shells alone. It compares every floor node and writes the component tables of both states, so the forces that pass
through the slab, the lintels and the trusses can be compared as well.

    python tools/check_rigid_floor.py --model-folder M --output-dir OUT [--membrane 1.0 0.5]

The membrane factor scales the in-plane stiffness of the slab (1.0 = gross section); its bending stiffness stays as set in
the project. Solver comparison only; it does not approve a floor design.

[REF NBC 105:2025 2.2.4 D, p. 14; 6.3, p. 39] [REF docs/source/tools/check_rigid_floor.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA_FILE = "OpenSees_Complete_Model_Data_V118.json"
LIMIT = 1.10


def storey_loads(data, node_tags, exponent):
    """{direction: (nodes, 6)} loads of a unit base shear with the ESM height distribution, by nodal mass on each floor."""
    index = {int(n): i for i, n in enumerate(node_tags)}
    base = float(data.get("base_z_m") or 0.0)
    floors = []
    for group in data["diaphragms"]:
        nodes = [int(n) for n in group["slave_node_tags"]]
        mass = np.array([float(data["nodal_mass"].get(str(n), 0.0)) for n in nodes])
        floors.append((nodes, mass, mass.sum() * (float(group["master_xyz"][2]) - base) ** exponent))
    total = sum(f[2] for f in floors)
    out = {}
    for k, direction in enumerate("XY"):
        load = np.zeros((len(node_tags), 6))
        for nodes, mass, share in floors:
            load[[index[n] for n in nodes], k] = share / total * mass / mass.sum()
        out[direction] = load
    return out


def build(ops, folder, *, rigid, membrane=1.0):
    """Assemble the project; without ``rigid`` the floor constraint is left out and the idle master nodes are held."""
    from OpenSees_Complete_Export_V118 import build_complete_model
    config = json.loads((folder / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))
    root = math.sqrt(float(config["slab_bending_factor"]))
    diaphragm, section = ops.rigidDiaphragm, ops.section
    slab = {round(float(s["properties"]["thickness"]) * root, 9): float(s["properties"]["thickness"])
            for s in json.loads((folder / DATA_FILE).read_text(encoding="utf-8-sig"))["shells"] if s["category"] == "FLOOR"}
    changed = []

    def scaled(kind, *args):
        """Same bending stiffness, membrane stiffness E t times ``membrane``."""
        if kind == "ElasticMembranePlateSection" and round(float(args[3]), 9) in slab and membrane != 1.0:
            tag, modulus, poisson, thickness, *rest = args
            stiffness, bending = modulus * thickness * membrane, modulus * thickness ** 3
            new = math.sqrt(bending / stiffness)
            changed.append(tag)
            return section(kind, tag, stiffness / new, poisson, new, *rest)
        return section(kind, *args)

    try:
        if not rigid:
            ops.rigidDiaphragm = lambda axis, master, *nodes: ops.fix(master, 1, 1, 0, 0, 0, 1)
        ops.section = scaled
        build_complete_model(folder, mode="elastic", preload=True, limit_state="ULS")
    finally:
        ops.rigidDiaphragm, ops.section = diaphragm, section
    if membrane != 1.0 and not changed:
        raise ValueError("No slab section was scaled")


def model_name(rigid, membrane):
    return "RIGID" if rigid else f"SLAB_{membrane:g}".replace(".", "p")


def solve(folder, out, *, rigid, membrane, shear, exponent):
    """Floor displacements {direction: (nodes, 2)} and the component tables of one floor model."""
    import openseespy.opensees as ops
    from components.shared import component_transfer as transfer
    name = model_name(rigid, membrane)
    start = time.perf_counter()
    build(ops, folder, rigid=rigid, membrane=membrane)
    data = json.loads((folder / DATA_FILE).read_text(encoding="utf-8-sig"))
    config = json.loads((folder / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))
    base = transfer.capture_state(ops)
    loads = storey_loads(data, base["node_tags"], exponent)
    directions, moved = list(loads), {}
    for k in transfer.path_states(ops, base, [loads[d] * shear[d] for d in directions]):
        direction = directions[k]
        state = transfer.read_values(ops, base)
        moved[direction] = state["displacement"][:, :2] - base["displacement"][:, :2]
        transfer.record(out, f"FLOOR_{name}_{direction}", data, state, baseline=base, roles=config.get("display_member_roles"),
                        case=f"FLOOR_{name}_{direction}", state="ULS", method="STATIC_FLOOR_CHECK", basis="ELASTIC_CHANGE_FROM_GRAVITY")
    ops.wipe()
    print(f"[FLOOR] {name}: solved in {time.perf_counter() - start:.1f} s", flush=True)
    return base["node_tags"], base["node_xyz"], moved, data


def floor_forces(out, name, direction, data):
    """Rows per floor of one solved floor model: how the horizontal force enters the walls and the columns, storey shears and beam axial force.

    Forces act on the joints of that floor; ``truss`` means outrigger, belt and cap truss diagonals.
    """
    axis = f"F{direction.lower()}_kN"
    prefix = out / f"FLOOR_{name}_{direction}"

    def table(suffix):
        with Path(f"{prefix}_{suffix}.csv").open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    floors = {}
    for r in table("Floor_Load_Path"):
        if r["joint"] in ("SHEAR WALL", "COLUMN") and int(r["floor"]) > 0:
            kind = next((k for k in ("SLAB", "BEAM", "TRUSS", "OUTRIGGER", "DIAPHRAGM") if k in r["source"]), None)
            if kind:
                row = floors.setdefault(int(r["floor"]), {})
                key = f"{'wall' if r['joint'] == 'SHEAR WALL' else 'column'}_from_{'truss' if kind in ('TRUSS', 'OUTRIGGER') else kind.lower()}_kN"
                row[key] = row.get(key, 0.0) + float(r[axis])
    for r in table("Storey_Family_Actions"):
        if r["cut"] == "BOTTOM" and r["family"] in ("SHEAR WALL", "COLUMN"):
            floors[int(r["storey"])][f"{'wall' if r['family'] == 'SHEAR WALL' else 'column'}_storey_shear_kN"] = float(r[axis])
    with np.load(f"{prefix}_Response_State.npz") as state:
        position = {int(t): i for i, t in enumerate(state["element_tags"])}
        pointer, force = 6 * state["element_pointer"], state["element_force"]
        height = {round(float(g["master_xyz"][2]), 4): int(g["storey_number"]) for g in data["diaphragms"]}
        for i, frame in enumerate(data["frames"]):
            if frame["category"] == "BEAM":
                a, b = (np.array(data["nodes"][str(n)], float) for n in frame["nodes"])
                along = (b - a) / np.linalg.norm(b - a)
                start = pointer[position[100001 + i]]
                key = f"beam_{'X' if abs(along[0]) > 0.9 else 'Y'}_axial_kN"
                row = floors[height[round(float(a[2]), 4)]]
                row[key] = max(row.get(key, 0.0), abs(float(force[start:start + 3] @ along)))
    columns = ("wall_from_slab_kN", "wall_from_beam_kN", "wall_from_truss_kN", "wall_from_diaphragm_kN", "column_from_slab_kN", "column_from_beam_kN",
               "column_from_truss_kN", "column_from_diaphragm_kN", "wall_storey_shear_kN", "column_storey_shear_kN", "beam_X_axial_kN", "beam_Y_axial_kN")
    return [dict(floor_model=name, direction=direction, floor=k, **{c: floors[k].get(c, 0.0) for c in columns}) for k in sorted(floors)]


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: f"{v:.6g}" if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    return path


def compare(folder, out, membranes, shear, exponent):
    """Rows per floor, direction and membrane factor with the largest displacement ratio of the flexible floor."""
    tags, xyz, rigid, data = solve(folder, out, rigid=True, membrane=1.0, shear=shear, exponent=exponent)
    index = {int(n): i for i, n in enumerate(tags)}
    rows, forces = [], [r for d in "XY" for r in floor_forces(out, "RIGID", d, data)]
    for membrane in membranes:
        _, _, flexible, _ = solve(folder, out, rigid=False, membrane=membrane, shear=shear, exponent=exponent)
        forces += [r for d in "XY" for r in floor_forces(out, model_name(False, membrane), d, data)]
        for group in sorted(data["diaphragms"], key=lambda g: int(g["storey_number"])):
            nodes = np.array([index[int(n)] for n in group["slave_node_tags"]])
            for k, direction in enumerate("XY"):
                a, b = rigid[direction][nodes, k], flexible[direction][nodes, k]
                ratio = np.abs(b) / np.abs(a)
                worst = int(np.argmax(ratio))
                rows.append(dict(membrane_factor=membrane, direction=direction, floor=int(group["storey_number"]), z_m=float(group["master_xyz"][2]),
                                 rigid_mean_mm=1000 * float(np.mean(np.abs(a))), slab_mean_mm=1000 * float(np.mean(np.abs(b))),
                                 slab_smallest_mm=1000 * float(np.abs(b).min()), slab_largest_mm=1000 * float(np.abs(b).max()),
                                 largest_ratio=float(ratio[worst]), at_x_m=float(xyz[nodes[worst], 0]), at_y_m=float(xyz[nodes[worst], 1]),
                                 limit=LIMIT, rigid_allowed="YES" if ratio[worst] <= LIMIT else "NO"))
    write(out / "Rigid_Floor_Forces.csv", forces)
    path = write(out / "Rigid_Floor_Check.csv", rows)
    return rows, path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model-folder", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--shear-x-kn", type=float, default=24940.05, help="base shear in X; the ratio does not depend on it")
    parser.add_argument("--shear-y-kn", type=float, default=26453.34)
    parser.add_argument("--exponent", type=float, default=1.7693, help="k of NBC 105:2025 6.3")
    parser.add_argument("--membrane", type=float, nargs="+", default=[1.0, 0.5], help="in-plane stiffness factors of the slab")
    options = parser.parse_args(argv)
    os.environ.update(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED")
    folder, out = Path(options.model_folder).resolve(), Path(options.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows, path = compare(folder, out, options.membrane, {"X": options.shear_x_kn, "Y": options.shear_y_kn}, options.exponent)
    summary = dict(source="NBC 105:2025 2.2.4 D, p. 14", limit=LIMIT, exponent=options.exponent, base_shear_kN={"X": options.shear_x_kn, "Y": options.shear_y_kn},
                   model_sha256=hashlib.sha256((folder / DATA_FILE).read_bytes()).hexdigest(), file=path.name,
                   largest={f"{m:g}|{d}": max(r["largest_ratio"] for r in rows if r["membrane_factor"] == m and r["direction"] == d) for m in options.membrane for d in "XY"},
                   scope="Static comparison of two floor models; not a design or an approval of the slab.")
    (out / "Rigid_Floor_Check.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    for key, value in summary["largest"].items():
        print(f"[FLOOR] membrane factor|direction {key}: largest displacement ratio {value:.4f} ({'rigid floor allowed' if value <= LIMIT else 'above 1.10'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
