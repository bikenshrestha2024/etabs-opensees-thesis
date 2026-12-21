"""Ordered M6 gravity checks in a private worker. [REF nodal_phases.py.md]"""

import argparse
import csv
import json
import math
import os
import subprocess
import traceback
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

from . import m6_direct_trial as direct
from . import nodal_devices, wall_runtime

ROOT = Path("Joint_Review/Consistency/NodePhases")
ALL = (1, 2, 3, 4, 5, 6)
PLANE = (1, 2, 6)
OUT = (3, 4, 5)
AXES = ("UX", "UY", "UZ", "RX", "RY", "RZ")
LIMITS = (1e-4,) * 3 + (1e-3,) * 3  # [REF m6_joint_equilibrium.py::balanced]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def vector(values, width=6):
    require(len(values) == width and all(map(math.isfinite, values)), "Invalid vector")
    return values


def project(q, dx, dy):
    """Map a slave action to the diaphragm master by virtual work, kN and kN m."""
    return [q[0], q[1], 0, 0, 0, q[5] + dx * q[1] - dy * q[0]]


def equations(role, raw, parent):
    """Map Transformation's reduced order back to locally owned physical DOFs."""
    vector(raw)
    if role == "FLOOR_SLAVE":
        require(raw[3:] == [parent[i - 1] for i in PLANE], "Wrong retained equations")
        return [None, None, *raw[:3], None]
    if role == "BASE_TIE":
        require(raw == parent == [-1] * 6, "Wrong retained base equations")
    return [eq if eq >= 0 else None for eq in raw]


def perimeter(head, points, sill):
    """Return the header plus the jambs below it and the existing floor edge."""
    left, right = head["left_jamb"], head["right_jamb"]
    nodes = {
        *left,
        *right,
        *head["top_seats"],
        head["bottom_mid"],
        head["i"],
        head["j"],
    }
    x0, y0, top = points[left[0]]
    x1, y1, z1 = points[right[0]]
    require(y0 == y1 and top == z1 and x0 < x1 and sill < top, "Invalid opening")
    chains = [[], [], []]
    for n, (x, y, z) in points.items():
        if y != y0 or not (sill <= z <= top and x0 <= x <= x1):
            continue
        require(x in (x0, x1) or z in (sill, top), f"Node {n} inside opening interior")
        nodes.add(n)
        if x in (x0, x1):
            chains[int(x == x1)].append((z, n))
        if sill > 0 and z == sill:
            chains[2].append((x, n))
    edges = []
    for i, chain in enumerate(chains):
        if i == 2 and sill == 0:  # No floor or artificial tie across the ground void.
            continue
        stations, tags = zip(*sorted(chain), strict=True)
        require(
            (stations[0], stations[-1]) == ((x0, x1) if i == 2 else (sill, top)),
            "Missing opening corner",
        )
        edges.extend(pairwise(tags))
    return nodes, edges


def header_pairs(head):
    """Expected element end order, including both sides of the split shear spring."""
    a, b, c = head["left_jamb"]
    d, e, f = head["right_jamb"]
    i, j = head["i"], head["j"]
    tags = [*head["halves"], head["hinge"], *head["arms"]]
    pairs = [
        [b, i],
        [j, e],
        [i, j],
        [a, b],
        [b, c],
        [d, e],
        [e, f],
        [i, head["top_seats"][1]],
        [head["bottom_mid"], j],
    ]
    return dict(zip(tags, pairs, strict=True))


def geometry(folder, elems, observed, selection):
    """Compare the staged model with both Direct archives, then use live incidence."""
    from . import m6_joint_audit as joints

    source, data = joints.audit(direct.DEST)
    domain = folder / "Domain"
    for key, sha in source["inputs_sha256"].items():
        if key != "header_builder_checked" and not key.startswith(("XY/", "YX/")):
            require(
                direct.digest(domain / key) == sha, f"Staged topology changed at {key}"
            )
    expected = {r["node"]: r for r in data["Joints"]}
    demand = {head["object"]: head for head in data["Openings"]}
    model = direct.read(domain / joints.m6_member_history.MODEL)
    mapping = direct.read(domain / joints.m6_member_history.MAPPING)
    active = {}
    if selection:
        active = nodal_devices.remap(folder, expected, mapping, selection)
        if selection["selected"] == "Inverted":
            original = direct.read(domain / "Native_Device_Assignment.json")
            paths = nodal_devices.beam_paths(
                original["links"],
                active,
                {n: r["xyz"] for n, r in observed.items()},
                {
                    t: r["nodes"]
                    for t, r in elems.items()
                    if r["kind"] == "ForceBeamColumn3d"
                },
            )
            require(
                len(paths) == 20 and paths == selection["beam_paths"],
                "Inverted beam path changed during gravity",
            )
        steel = {t: r["nodes"] for t, r in elems.items() if r["kind"] == "CorotTruss"}
        pairs = nodal_devices.full_x(steel, {n: r["xyz"] for n, r in observed.items()})
        require(
            len(pairs) == 36 and pairs == selection["steel_x_pairs"],
            "Steel X inventory changed during gravity",
        )
    require(
        observed.keys() == expected.keys()
        and elems.keys() == {t for group in mapping.values() for t in group},
        "Incomplete or unexpected native tags",
    )
    coords = {n: tuple(round(x, 7) for x in row["xyz"]) for n, row in observed.items()}
    levels = {0: round(model["base_z_m"], 7)}
    levels.update(
        {d["storey_number"]: round(d["master_xyz"][2], 7) for d in model["diaphragms"]}
    )
    faults = defaultdict(set)
    incidence = defaultdict(set)
    shell_edges = set()
    for t, el in elems.items():
        for n in el["nodes"]:
            incidence[n].add(t)
        if el["kind"] in ("ShellDKGQ", "ShellMITC4"):
            ends = el["nodes"]
            for a, b in pairwise([*ends, ends[0]]):
                shell_edges.add((a, b))
                shell_edges.add((b, a))
    openings = defaultdict(set)
    for name, head in demand.items():
        sill = levels[int(head["story"].removeprefix("Story")) - 1]
        nodes, edges = perimeter(head, coords, sill)
        for n in nodes:
            openings[n].add(name)
        for a, b in edges:
            if (a, b) not in shell_edges:
                for n in (a, b):
                    faults[n].add("disconnected perimeter")
        for t, ends in header_pairs(head).items():
            if elems[t]["nodes"] != ends:
                for n in ends:
                    faults[n].add("header orientation")
        e = elems[head["hinge"]]
        v, slip, tangent = e["shear"]
        i, j = head["i"], head["j"]
        if (
            abs(observed[j]["u"][2] - observed[i]["u"][2] - slip) > 1e-12
            or abs(e["actions"][2] + v) > 1e-8
            or abs(e["actions"][8] - v) > 1e-8
            or tangent <= 0
        ):
            for n in (i, j):
                faults[n].add("spring transfer or tangent")
    offset = Counter()
    for item in (*model["frames"], *model["shells"]):
        ends = item["nodes"]
        area = len(ends) == 4
        if area and item["object"] in demand:
            continue
        key = ("AREA:" if area else "FRAME:") + item["object"]
        # Preserve the source mapping for steel. Device hosts may use new ends.
        tags = (
            mapping[key] if item["category"] == "BRACE" else [mapping[key][offset[key]]]
        )
        offset[key] += 1
        for t in tags:
            work_points = active[t]["nodes"] if t in active else ends
            if elems[t]["nodes"] != work_points:
                for n in work_points:
                    faults[n].add("element orientation")
    for n, row in expected.items():
        tags = {t for group in joints.TYPES for t in row[group]}
        if tags != incidence[n] or any(
            elems[t]["kind"] != kind
            for group, kind in joints.TYPES.items()
            for t in row[group]
        ):
            faults[n].add("element incidence")
        if (
            math.dist(observed[n]["xyz"], [row[k] for k in ("x_m", "y_m", "z_m")])
            > 1e-7
        ):
            faults[n].add("coordinates")
    walls = {n for n, row in expected.items() if row["PIER"]}
    require(
        len(openings) == 1408 and len(demand) == 100 and len(walls) == 4662,
        "M6 coverage changed",
    )
    return source, expected, openings, walls, faults, model


def mask(row, ref, nodes):
    """Validate the active masks, equation ownership and actual restraint kinematics."""
    role = ref["role"]
    fixed, tied = {
        "FIXED": (ALL, ()),
        "BASE_TIE": ((), ALL),
        "MASTER": (OUT, ()),
        "FLOOR_SLAVE": ((), PLANE),
        "FREE": ((), ()),
    }[role]
    owner = ref["retained"]
    require(
        tuple(row["fixed"]) == fixed
        and tuple(row["tied"]) == tied
        and row["parents"] == ([owner] if tied else []),
        "Unexpected constraint",
    )
    parent = nodes[owner] if tied else None
    local = equations(role, row["eq"], parent["eq"] if tied else [])
    require(
        all(
            (e is None if i in fixed + tied else e is not None and e >= 0)
            for i, e in enumerate(local, 1)
        ),
        "Unexpected equation ownership",
    )
    u = [0.0] * 6
    if role == "FLOOR_SLAVE":
        x, y, _ = row["xyz"]
        px, py, _ = parent["xyz"]
        a = parent["u"]
        u[0], u[1], u[5] = a[0] - (y - py) * a[5], a[1] + (x - px) * a[5], a[5]
    gap = max((abs(row["u"][i - 1] - u[i - 1]) for i in fixed + tied), default=0.0)
    return local, gap


def diaphragms(nodes, refs, actions):
    """Accumulate all slave actions on the independent master equations."""
    projected = {n: actions[n].copy() for n, r in refs.items() if r["role"] == "MASTER"}
    for n, row in refs.items():
        if row["role"] == "FLOOR_SLAVE":
            master = row["retained"]
            x, y, _ = nodes[n]["xyz"]
            px, py, _ = nodes[master]["xyz"]
            q = project(actions[n], x - px, y - py)
            for i in (0, 1, 5):
                projected[master][i] += q[i]
    return projected


def assemble(nodes, elems, model):
    """Sum all global end vectors and subtract the source's factored nodal loads."""
    loads = {n: [0.0] * 6 for n in nodes}
    for pattern in model["gravity"].values():
        for key, vec in pattern.items():
            for i, value in enumerate(vector(vec)):
                loads[int(key)][i] += value
    net = {n: [-x for x in r] for n, r in loads.items()}
    for row in elems.values():
        for j, n in enumerate(row["nodes"]):
            for i in range(6):
                net[n][i] += row["actions"][6 * j + i]
    return loads, net


def supports(folder, nodes, net):
    """Apply the actual base recovery operators, then compare common-origin cuts."""
    from .m6_joint_equilibrium import resultant

    base = direct.read(folder / "Domain/Base_Transfer.json")
    recovered = {n: net[n].copy() for n in base["anchors"]}
    stations = {int(k): v for k, v in base["stations"].items()}
    for n, s in stations.items():
        for t, matrix in zip(s["supports"], s["operators"], strict=True):
            for i, col in enumerate(zip(*matrix, strict=True)):
                recovered[t][i] += math.fsum(
                    a * b for a, b in zip(col, net[n], strict=True)
                )

    def cut(data):
        vectors = [resultant(nodes[n]["xyz"], v) for n, v in data.items()]
        return [math.fsum(row) for row in zip(*vectors, strict=True)]

    raw = cut({n: net[n] for n in recovered.keys() | stations.keys()})
    after = cut(recovered)
    change = [v - w for v, w in zip(after, raw, strict=True)]
    require(
        all(abs(d) < lim for d, lim in zip(change, LIMITS)),
        "Base transfer changed the common-origin cut",
    )
    return recovered, {"raw": raw, "recovered": after, "difference": change}


def labels(values):
    return " ".join(map(str, values))


def screen(n, row, ref, nodes, diagonal, loads, net, masters, reactions, faults):
    """Test independent equations only. Keep signed constraint forces for inspection."""
    from .m6_joint_audit import TYPES

    ids, gap = mask(row, ref, nodes)
    if gap >= 1e-10:
        faults.add("constraint motion")
    signed = masters.get(n, net[n])
    record = {
        "node": n,
        "role": ref["role"],
        "retained": ref["retained"],
        "x_m": row["xyz"][0],
        "y_m": row["xyz"][1],
        "z_m": row["xyz"][2],
        "fixed": labels(row["fixed"]),
        "tied": labels(row["tied"]),
        "constraint_gap": gap,
        "vertical_foot": ref["vertical_foot"],
        **{kind: labels(ref[kind]) for kind in TYPES},
    }
    for i, (axis, eq) in enumerate(zip(AXES, ids, strict=True)):
        limit = LIMITS[i]
        error = net[n][i] - row["reaction"][i]
        if abs(error) >= limit:
            faults.add(f"end sum {axis}")
        if abs(loads[n][i] - row["load"][i]) >= limit:
            faults.add(f"applied load {axis}")
        if eq is not None:
            require(0 <= eq < len(diagonal), "Equation out of range")
            if diagonal[eq] <= 0:
                faults.add(f"nonpositive diagonal {axis}")
            if abs(signed[i]) >= limit:
                faults.add(f"equilibrium {axis}")
        record.update(
            {
                axis: row["u"][i],
                "eq_" + axis: eq,
                "K_" + axis: diagonal[eq] if eq is not None else None,
                "load_" + axis: loads[n][i],
                "reaction_" + axis: row["reaction"][i],
                "end_error_" + axis: error,
                "residual_" + axis: signed[i] if eq is not None else None,
                "support_" + axis: reactions[n][i] if n in reactions else None,
            }
        )
    record["failures"] = " | ".join(sorted(faults))
    return record


def phase(folder, index, name, tags, check):
    """Evaluate one set completely before opening the next set's output."""
    path = folder / f"{index}_{name}.csv"
    equations_seen, roles, problems = set(), Counter(), {}
    peaks, ranges = {}, defaultdict(list)
    refresh = {}
    with path.open("x", encoding="utf-8", newline="") as out:
        for j, n in enumerate(sorted(tags)):
            row = check(n)
            if not j:
                writer = csv.DictWriter(out, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            roles[row["role"]] += 1
            if row["failures"]:
                problems[n] = row["failures"]
            for key, value in row.items():
                if key.startswith("delta_") and value is not None:
                    item = refresh.setdefault(
                        key, {"nodes": 0, "changed": 0, "max": 0.0}
                    )
                    item["nodes"] += 1
                    item["changed"] += int(value != 0)
                    item["max"] = max(item["max"], value)
            for i, axis in enumerate(AXES):
                eq = row["eq_" + axis]
                group = "force_kN" if i < 3 else "moment_kNm"
                for prefix in ("end_error", "residual"):
                    value = row[prefix + "_" + axis]
                    if value is not None:
                        key = prefix + "_" + group
                        if key not in peaks or abs(value) > abs(peaks[key]["signed"]):
                            peaks[key] = {"node": n, "dof": axis, "signed": value}
                if eq is not None:
                    require(eq not in equations_seen, "Duplicate independent equation")
                    equations_seen.add(eq)
                    ranges[axis].append((row["K_" + axis], n))
    stats = {
        "phase": index,
        "name": name,
        "nodes": len(tags),
        "roles": dict(roles),
        "failures": len(problems),
        "failed_nodes": dict(problems),
        "equations": len(equations_seen),
        "max_force_kN": abs(peaks["residual_force_kN"]["signed"]),
        "max_moment_kNm": abs(peaks["residual_moment_kNm"]["signed"]),
        "peaks": peaks,
        "refresh": refresh,
        "diagonal": {
            axis: {
                "min": min(vals),
                "max": max(vals),
                "max_over_min": (
                    max(vals)[0] / min(vals)[0] if min(vals)[0] > 0 else None
                ),
            }
            for axis, vals in ranges.items()
        },
        "csv": path.name,
        "csv_sha256": direct.digest(path),
    }
    save(path.with_suffix(".json"), stats)
    print(
        name,
        len(tags),
        "nodes,",
        len(problems),
        "flagged, max kN and kN m",
        stats["max_force_kN"],
        stats["max_moment_kNm"],
        flush=True,
    )
    return stats


def audit(folder, inverted=False):
    """Replay a frozen snapshot after digest checks. No native solver required."""
    from scipy.sparse import load_npz

    from . import nodal_refresh

    state = direct.read(folder / "Capture.json")
    selection = state.get("selection")
    require(
        ((selection or {}).get("selected") == "Inverted") == inverted,
        "Wrong capture for requested device study",
    )
    require(
        "refresh" in state and set(state["files"]) == {"Native.json", "K.npz", "M.npz"},
        "Use a complete capture with same-state stress observations",
    )
    for name, sha in state["files"].items():
        require(direct.digest(folder / name) == sha, f"Changed capture {name}")
    raw = direct.read(folder / "Native.json")
    nodes = {int(k): v for k, v in raw["nodes"].items()}
    elems = {int(k): v for k, v in raw["elements"].items()}
    source, refs, openings, walls, faults, model = geometry(
        folder, elems, nodes, selection
    )
    k = load_npz(folder / "K.npz")
    diagonal = vector(k.diagonal().tolist(), raw["equations"])
    require(
        raw["equations"] == source["source"]["equations_expected"],
        "Independent equation inventory mismatch",
    )
    loads, net = assemble(nodes, elems, model)
    masters = diaphragms(nodes, refs, net)
    reactions, cut = supports(folder, nodes, net)
    active = sorted(t for t, el in elems.items() if el["kind"] == "TwoNodeLink")
    require(
        active == sorted(state["scope"]["active_fvd_tags"]), "Unexpected active devices"
    )
    require(
        abs(cut["recovered"][2] - state["gravity"]["support_vertical_reaction_kN"])
        < LIMITS[2],
        "Source and native reaction totals differ",
    )

    def check(n):
        change = nodes[n]["refresh"]
        for k in nodal_refresh.CHANNELS:
            if change[k] is not None and change[k] > 0:
                faults[n].add("refresh " + k)
        record = screen(
            n,
            nodes[n],
            refs[n],
            nodes,
            diagonal,
            loads,
            net,
            masters,
            reactions,
            faults[n],
        )
        record.update({"delta_" + k: value for k, value in change.items()})
        record["opening_ids"] = labels(sorted(openings.get(n, ())))
        record["mass_z_t"] = nodes[n]["mass"][2]
        record["spring_kN_per_m"] = next(
            (elems[t]["shear"][2] for t in refs[n]["HINGE"]), None
        )
        return record

    stages = []
    for i, (name, tags) in enumerate(
        (("Openings", openings), ("Walls", walls), ("Building", nodes)), 1
    ):
        stages.append(phase(folder, i, name, tags, check))
    require(stages[-1]["equations"] == raw["equations"], "Unowned native equations")
    require(
        stages[-1]["refresh"]
        == {"delta_" + k: value for k, value in state["refresh"]["channels"].items()},
        "Refresh coverage changed",
    )
    report = {
        "status": "REVIEW" if any(p["failures"] for p in stages) else "SCREEN_COMPLETE",
        "purpose": "M6 fitted seismic preload only",
        "phases": stages,
        "model_sha256": state["scope"]["model_sha256"],
        "base_cut": cut,
        "capture_sha256": direct.digest(folder / "Capture.json"),
        "audit_sha256": direct.digest(Path(__file__)),
        "gravity": state["gravity"],
        "gravity_factors": state["gravity_factors"],
        "limits": {"force_kN": LIMITS[0], "moment_kNm": LIMITS[3]},
        "source": source["source"],
        "inputs_sha256": source["inputs_sha256"],
        "native_elements": len(elems),
        "active_fvds": len(active),
        "selection": selection,
        "schedule_sha256": selection["schedule_sha256"] if selection else None,
        "refresh": state["refresh"],
        "source_offset_policy": source["source_offset_policy"],
        "runtime": state["runtime"],
        "combined_nodes": len(openings.keys() | walls),
        "openings": len({name for names in openings.values() for name in names}),
        "engineering_acceptance": "NOT_VERIFIED",
    }
    save(folder / "Report.json", report)
    return report


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(
            data, f, allow_nan=False, indent=2 if path.name != "Native.json" else None
        )


def snapshot(op, *, dynamic=False):
    """Freeze six-component residuals, end actions and constraints."""
    op.reactions(*(["-dynamic"] if dynamic else []))
    constrained = set(op.getConstrainedNodes())
    fixed = set(op.getFixedNodes())
    nodes, elements = {}, {}
    for n in op.getNodeTags():
        nodes[n] = {
            "xyz": vector(op.nodeCoord(n), 3),
            "u": vector(op.nodeDisp(n)),
            "mass": vector(op.nodeMass(n)),
            "load": vector(op.nodeUnbalance(n)),
            "reaction": vector(op.nodeReaction(n)),
            "fixed": sorted(op.getFixedDOFs(n)) if n in fixed else [],
            "tied": sorted(op.getConstrainedDOFs(n)) if n in constrained else [],
            "parents": list(op.getRetainedNodes(n)) if n in constrained else [],
            "eq": vector(op.nodeDOFs(n)),
        }
    for t in op.getEleTags():
        ends = op.eleNodes(t)
        kind = op.eleType(t)
        elements[t] = {
            "kind": kind,
            "nodes": ends,
            "actions": vector(op.eleForce(t), 6 * len(ends)),
        }
        if kind == "ZeroLength":
            elements[t]["shear"] = vector(
                op.eleResponse(t, "material", 1, "stressStrainTangent"), 3
            )
    return {"nodes": nodes, "elements": elements, "equations": op.systemSize()}


def capture(folder, selected=False, inverted=False):
    """Use the same fitted M6 builder and frozen preload as the isolated tower pilot."""
    import psutil

    from . import layout_native, nodal_refresh
    from . import m6_fitted_sections as sections

    require(wall_runtime.identity() is not None, "Use the isolated research worker")
    require(
        direct.alongside_ready(
            psutil.virtual_memory().available / 2**30,
            direct.commit_gib(),
            direct.storage_gib(),
        ),
        "Insufficient memory or storage",
    )
    h, proof, demand = direct.load_runtime(Path.cwd())
    from components.shared import eigen_solver

    op = h.ops
    out = folder / "Domain"
    out.mkdir()
    try:
        props, materials, coupons = sections.preflight(h, "XY", proof)
        with sections.fitted(h, props, materials, coupons):
            built = h.build(
                out,
                "XY",
                target=direct.TARGET,
                layout="M6",
                layout_demand=demand,
                wall_flags=(),
                edge=True,
            )
        _, _, _, _, _, assembly, expected, scope, repair, recovered = built
        direct.same_model(scope, proof, "XY")
        layout_native.verify_sections(out, proof["model_sha256"], coupons)
        require(len(expected["wall_mesh_points"]) == 23, "Base stations changed")
        selection = (
            nodal_devices.install(op, folder, inverted=inverted)
            if selected or inverted
            else None
        )
        if selection:
            scope = dict(
                scope,
                active_fvd_tags=selection["active_fvd_tags"],
                schedule_sha256=selection["schedule_sha256"],
            )
        print("M6 fitted gravity starting", flush=True)
        gravity = h.driver.run_gravity_stage(
            op,
            scope["physical_supports"],
            assembly["applied_vertical_load_kN"],
            model_nodes=op.getNodeTags(),
            nsteps=5,
            adaptive=True,
            support_reaction=recovered,
            diagnostic_path=out / "Gravity_Failure.json",
        )
        require(gravity["gravity_frozen"] and op.getTime() == 0, "Gravity not frozen")
        state = {
            "utc": datetime.now(timezone.utc).isoformat(),
            "base_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
            ).strip(),
            "scope": scope,
            "selection": selection,
            "gravity": gravity,
            "contacts": h.gravity_check(op, repair),
            "gravity_factors": direct.read(built[0].config_path)["gravity_factors"],
            "device_workbook_sha256": direct.digest(h.BOOK),
            "solver": op.version(),
            "runtime": wall_runtime.identity(),
            "wall_concrete": materials["wall_concrete"],
            "coupons": coupons,
            "sources": {
                Path(p).name: direct.digest(Path(p))
                for p in (
                    __file__,
                    sections.__file__,
                    direct.__file__,
                    eigen_solver.__file__,
                )
            },
        }
        print("Saving native actions and actual DOF maps", flush=True)
        raw = snapshot(op)
        print("Measuring force and material changes at constant gravity", flush=True)
        state["refresh"] = nodal_refresh.compare(op, raw, folder)
        state["sources"]["nodal_refresh.py"] = direct.digest(
            Path(nodal_refresh.__file__)
        )
        save(folder / "Native.json", raw)
        print("Checking the gravity tangent with one sparse eigenpair", flush=True)
        with patch.dict(os.environ, OPENSEES_EIGEN_MATRIX_DUMP=str(folder)):
            state["eigenvalue_rad2_s2"] = eigen_solver.solve_eigen(op, 1)[0]
        require(
            all(
                op.nodeDOFs(n) == r["eq"] and op.nodeDisp(n) == r["u"]
                for n, r in raw["nodes"].items()
            ),
            "Equation numbering or displacements changed during matrix extraction",
        )
        state["files"] = {
            f: direct.digest(folder / f) for f in ("Native.json", "K.npz", "M.npz")
        }
        save(folder / "Capture.json", state)
    finally:
        op.wipe()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("capture", "audit"))
    parser.add_argument("--name")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument(
        "--selected",
        action="store_true",
        help="Replace source FVDs before gravity using the selected M6 schedule",
    )
    layout.add_argument(
        "--inverted",
        action="store_true",
        help="Use the inverted-V schedule and a separate Inverted study",
    )
    args = parser.parse_args()
    if args.name is None:
        args.name = "InvertedCommon" if args.inverted else "Audit"
    if args.name.casefold().startswith("inverted") != args.inverted:
        parser.error("Use --inverted and a name starting with Inverted together")
    if args.selected and (args.task != "capture" or args.name == "Audit"):
        parser.error("--selected requires capture and a distinct --name")
    if args.task == "capture" and args.name == "Selected" and not args.selected:
        parser.error("Use --selected to capture the Selected study")
    folder = (ROOT / args.name).absolute()
    require(
        folder.parent == ROOT.absolute() and folder.resolve() == folder,
        "Use a private study name",
    )
    if args.task == "capture":
        folder.mkdir(parents=True)
        try:
            capture(folder, args.selected, args.inverted)
        except Exception:
            save(folder / "CaptureFailure.json", {"traceback": traceback.format_exc()})
            raise
    else:
        if audit(folder, args.inverted)["status"] != "SCREEN_COMPLETE":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
