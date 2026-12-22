"""Solve one bare tower for unit brace, floor and modal loads used by the outrigger storey sweep.

[REF docs/source/components/model/outrigger_storey_sweep.py.md]
The M0 layout is assembled once per limit state with gravity, P-Delta and 32 physical
supports. Every candidate brace of Storeys 3 to 23 then receives a unit axial force pair.
All solves share one factorization. No export or result folder of the case is changed.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import time

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.outrigger_layout import CONFIG, MODEL, STOREYS, TOPOLOGY, plan_layout
from components.shared.file_hashing import sha256_file

UNIT_KN = 100.0


def candidate_braces(parent):
    """List every brace the sweep can switch on, with end nodes and axial stiffness.

    Outrigger and belt diagonals exist once per target storey. The cap exists once.
    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    parent = Path(parent)
    topology, settings = (json.loads((parent / name).read_text(encoding="utf-8-sig")) for name in (TOPOLOGY, CONFIG))
    payload = json.loads((parent / MODEL).read_text(encoding="utf-8-sig"))
    frames = {}
    for frame in payload["frames"]:
        if frame["category"] == "BRACE":
            frames.setdefault(str(frame["object"]), []).append(frame)
    rows, seen = [], set()
    for storey in STOREYS:
        plan, _, added, roles = plan_layout(topology, settings, (storey,), belt=True, cap=True)
        templates = {clone["etabs_object"]: original for original, _, clone in added}
        elements = {str(e["etabs_object"]): e for e in plan["elements"] if e["dimension"] == "line_2_node"}
        for name, role in roles.items():
            if name in seen:
                continue
            seen.add(name)
            template = frames[templates.get(name, name)]
            if len(template) != 1 or not template[0]["hinged_brace"]:
                raise ValueError(f"Brace {name} is not one pinned member.")
            i, j = map(int, elements[name]["node_tags"])
            a, b = (payload["nodes"][str(n)] for n in (i, j))
            length = math.dist(a, b)
            p = template[0]["properties"]
            rows.append(dict(name=name, role=role, storey=int(elements[name]["storey_number"]), node_i=i, node_j=j,
                             length_m=length, direction=[(y - x) / length for x, y in zip(a, b)],
                             EA_kN=p["E"] * p["A"], weight_kN=p["weight"] * p["A"] * length))
    return rows


def extract(root, parent, state, out, modes=60):
    """Write unit responses, modes and mass products for one limit state.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    import numpy as np
    import openseespy.opensees as ops
    from components.gravity.solver_stack import run_gravity_stage
    from components.model.assembly import build_complete_model
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.shared.eigen_solver import solve_eigen

    root, parent = Path(root).resolve(), Path(parent).resolve()
    out = require_unlinked_export_path(Path(out).resolve())
    out.mkdir(parents=True, exist_ok=False)
    clock = time.perf_counter()

    def log(text):
        print(f"[{state} {time.perf_counter() - clock:7.1f} s] {text}", flush=True)

    config = json.loads((root / CONFIG).read_text(encoding="utf-8-sig"))
    layout = config["outrigger_layout"]
    if layout["variant"] != "M0" or layout["source_sha256"][MODEL] != sha256_file(parent / MODEL):
        raise ValueError("The sweep needs the M0 layout built from this parent model.")
    payload = json.loads((root / MODEL).read_text(encoding="utf-8-sig"))
    braces = candidate_braces(parent)
    os.environ.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE")
    native = build_complete_model(root, limit_state=state, preload=False, element_map_output=out / "Element_Map.json")
    supports = sorted(PROJECT_PRIMARY_32)
    gravity = run_gravity_stage(ops, supports, native["applied_vertical_load_kN"], model_nodes=ops.getNodeTags(),
                                nsteps=10, system="UmfPack")
    if not gravity["gravity_frozen"] or native["geometric_transformation"] != "PDelta":
        raise RuntimeError("Gravity with P-Delta did not freeze.")
    log("gravity frozen")
    nodes = sorted(ops.getNodeTags())
    index = {n: i for i, n in enumerate(nodes)}
    mass = np.array([ops.nodeMass(n) for n in nodes])
    values = list(solve_eigen(ops, modes))
    phi = np.array([[ops.nodeEigenvector(n, m) for n in nodes] for m in range(1, modes + 1)])
    phi /= np.sqrt(np.einsum("mnd,nd,mnd->m", phi, mass, phi))[:, None, None]
    log(f"{modes} modes, T1 to T3 = " + ", ".join(f"{2 * math.pi / math.sqrt(v):.4f}" for v in values[:3]))

    floors = sorted(payload["diaphragms"], key=lambda f: f["master_xyz"][2])
    loads = []
    for row in braces:
        pull = [UNIT_KN * v for v in row["direction"]]
        loads.append([(row["node_i"], [-v for v in pull] + [0.] * 3), (row["node_j"], pull + [0.] * 3)])
    for floor in floors:
        for dof in (0, 1, 5):
            loads.append([(floor["master_tag"], [UNIT_KN if k == dof else 0. for k in range(6)])])
    # The static response to omega^2 M phi must return phi. It checks the solver chain and gives mode reactions.
    for value, shape in zip(values, phi):
        force = value * mass * shape
        loads.append([(n, list(map(float, f))) for n, f in zip(nodes, force) if np.any(f)])
    ops.setTime(0.0)
    for k, entries in enumerate(loads):
        tag = 900001 + k
        ops.timeSeries("Path", tag, "-time", float(k), k + 1., k + 2., "-values", 0., 1., 0.)
        ops.pattern("Plain", tag, tag)
        for node, force in entries:
            ops.load(node, *force)
    log(f"{len(loads)} load sets defined")
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.algorithm("Linear", False, "-factorOnce")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")

    def state_now():
        ops.reactions()
        return (np.array([ops.nodeDisp(n) for n in nodes]), np.array([ops.nodeReaction(n) for n in supports]))

    u0, r0 = state_now()
    u = np.zeros((len(loads), len(nodes), 6))
    reactions = np.zeros((len(loads), len(supports), 6))
    for k in range(len(loads)):
        if ops.analyze(1) != 0:
            raise RuntimeError(f"Unit solve {k} failed.")
        a, b = state_now()
        u[k], reactions[k] = a - u0, b - r0
        if k % 100 == 0:
            log(f"solve {k + 1} of {len(loads)}")
    n_unit = len(loads) - modes
    u[:n_unit] /= UNIT_KN
    reactions[:n_unit] /= UNIT_KN
    replay = float(max(np.abs(u[n_unit:] - phi).max(axis=(1, 2)) / np.abs(phi).max(axis=(1, 2))))
    log(f"largest mode replay error {replay:.2e}")
    vectors = np.concatenate([phi, u[:n_unit]])
    flat = (vectors * np.sqrt(mass)).reshape(len(vectors), -1)
    gram = flat @ flat.T
    np.savez(out / "Unit_Responses.npz", eigenvalues=np.array(values), gram=gram, mass=mass, nodes=np.array(nodes),
             vectors=vectors.astype(np.float32), supports=np.array(supports),
             reactions=np.concatenate([reactions[n_unit:], reactions[:n_unit]]),
             masters=np.array([index[f["master_tag"]] for f in floors]))
    atomic_json(out / "Unit_Responses.json", dict(
        limit_state=state, model_sha256=sha256_file(root / MODEL), parent_model_sha256=sha256_file(parent / MODEL),
        config_sha256=sha256_file(root / CONFIG), modes=modes, braces=braces, mode_replay_error=replay,
        gravity_error_percent=gravity["equilibrium_error_percent"], applied_vertical_load_kN=native["applied_vertical_load_kN"],
        wall_stiffness_factor=native["wall_stiffness_factor"], elapsed_s=time.perf_counter() - clock,
        responses_sha256=sha256_file(out / "Unit_Responses.npz")))
    log("done")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("m0", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("state", choices=["ULS", "SLS"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--modes", type=int, default=60)
    args = parser.parse_args()
    extract(args.m0, args.parent, args.state, args.out, args.modes)
