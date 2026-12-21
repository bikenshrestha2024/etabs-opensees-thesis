"""Measure same-state response changes on every M6 node. [REF nodal_refresh.py.md]"""

import csv
import math

import numpy as np

from . import wall_scan

CHANNELS = (
    "wall_kPa",
    "wall_strain",
    "frame_kPa",
    "frame_strain",
    "steel_kPa",
    "slab_kN_m",
    "slab_kNm_m",
    "end_kN",
    "end_kNm",
    "reaction_kN",
    "reaction_kNm",
)


def empty(tags):
    return {n: dict.fromkeys(CHANNELS) for n in tags}


def attach(rows, tags, channel, value):
    """Map maxima only to incident nodes. Keep absent channels empty."""
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid refresh change")
    for n in tags:
        old = rows[n][channel]
        if old is None or value > old:
            rows[n][channel] = float(value)


def slab_changes(before, after):
    """Split P11 P22 P12 M11 M22 M12 Q1 Q2 at each of the four slab points."""
    if len(before) != 32 or len(after) != 32:
        raise ValueError("Expected four slab vectors")
    diff = [abs(a - b) for a, b in zip(before, after, strict=True)]
    if not all(map(math.isfinite, diff)):
        raise ValueError("Nonfinite slab resultant")
    return tuple(
        max(d for i, d in enumerate(diff) if (3 <= i % 8 <= 5) == bending)
        for bending in (False, True)
    )


def fibers(op, t, section):
    """Read y,z,area,stress,strain for the complete native fiber section."""
    data = op.eleResponse(t, "section", section, "fiberData")
    values = np.asarray(data, dtype=float).reshape(-1, 5)
    if not len(values) or not np.isfinite(values).all():
        raise ValueError(f"Invalid frame fiber data at {t}/{section}")
    return values[:, 3:].copy()


def delta_ends(rows, n, before, after, prefix):
    diff = [abs(x - y) for x, y in zip(before, after, strict=True)]
    if len(diff) != 6 or not all(map(math.isfinite, diff)):
        raise ValueError(f"Invalid {prefix} data at {n}")
    attach(rows, [n], prefix + "_kN", max(diff[:3]))
    attach(rows, [n], prefix + "_kNm", max(diff[3:]))


def summary(rows):
    metrics = {}
    for key in CHANNELS:
        values = {n: row[key] for n, row in rows.items() if row[key] is not None}
        metrics[key] = {
            "nodes": len(values),
            "changed": sum(v > 0 for v in values.values()),
            "max": max(values.values()),
        }
    return metrics


def compare(op, raw, folder):
    """Bracket a dynamic reaction query at static preload without a time increment."""
    nodes, elements = raw["nodes"], raw["elements"]
    rows = empty(nodes)
    clock = op.getTime()
    wall = wall_scan.WallScan(op, folder)
    before = wall._snapshot(op)
    slabs, frames, braces = {}, {}, {}
    for t, e in elements.items():
        if e["kind"] == "ShellDKGQ":
            slabs[t] = op.eleResponse(t, "stresses")
        elif e["kind"] == "ForceBeamColumn3d":
            stations = op.eleResponse(t, "integrationPoints")
            if len(stations) != 5 or not all(map(math.isfinite, stations)):
                raise ValueError(f"Unexpected frame integration at {t}")
            for section in range(1, len(stations) + 1):
                frames[t, section] = fibers(op, t, section)
        elif e["kind"] == "CorotTruss":
            (braces[t],) = op.eleResponse(t, "material", "stress")
    if (len(slabs), len(frames), len(braces)) != (14800, 27750, 72):
        raise ValueError("Incomplete M6 section coverage")

    op.reactions("-dynamic")
    changes = np.abs(wall._snapshot(op) - before).reshape(len(wall.tags), -1, 2, 5)
    for corners, (strain, stress) in zip(
        wall.corners, changes.max(axis=(1, 3)), strict=True
    ):
        attach(rows, corners, "wall_kPa", stress)
        attach(rows, corners, "wall_strain", strain)
    for t, data in slabs.items():
        p, m = slab_changes(data, op.eleResponse(t, "stresses"))
        attach(rows, elements[t]["nodes"], "slab_kN_m", p)
        attach(rows, elements[t]["nodes"], "slab_kNm_m", m)
    for (t, section), data in frames.items():
        current = fibers(op, t, section)
        if current.shape != data.shape:
            raise ValueError(f"Changed fiber count at {t}/{section}")
        stress, strain = np.abs(current - data).max(axis=0)
        attach(rows, elements[t]["nodes"], "frame_kPa", stress)
        attach(rows, elements[t]["nodes"], "frame_strain", strain)
    for t, stress in braces.items():
        (current,) = op.eleResponse(t, "material", "stress")
        attach(rows, elements[t]["nodes"], "steel_kPa", abs(current - stress))
    for t, e in elements.items():
        actions = op.eleForce(t)
        if len(actions) != len(e["actions"]):
            raise ValueError(f"Missing end action at {t}")
        for j, n in enumerate(e["nodes"]):
            sl = slice(j * 6, j * 6 + 6)
            delta_ends(rows, n, e["actions"][sl], actions[sl], "end")
    for n, row in nodes.items():
        if op.nodeDisp(n) != row["u"] or op.getTime() != clock:
            raise ValueError(f"Changed state at {n}")
        delta_ends(rows, n, row["reaction"], op.nodeReaction(n), "reaction")
        row["refresh"] = rows[n]
    return {
        "time_s": clock,
        "wall_vectors": len(before),
        "slab_vectors": len(slabs) * 4,
        "frame_sections": len(frames),
        "frame_fibers": sum(map(len, frames.values())),
        "steel_trusses": len(braces),
        "end_actions": sum(len(e["nodes"]) for e in elements.values()),
        "channels": summary(rows),
    }


def terminal_tangent(op, nodes, refs):
    """Extract the current stiffness on the terminal domain with no time increment."""
    from components.validation.stiffness_conditioning import from_coo

    from . import nodal_phases

    def state():
        return {
            tag: (op.nodeDisp(tag), op.nodeVel(tag), op.nodeAccel(tag)) for tag in nodes
        }

    before = state()
    clock = op.getTime()
    op.wipeAnalysis()
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.algorithm("Linear")
    op.integrator("GimmeMCK", 0.0, 0.0, 1.0)
    op.analysis("Transient")
    result = op.analyze(1, 0.0)
    # An indefinite or singular tangent is itself evidence. Read the assembled
    # sparse matrix even when its factorization failed.
    renumbered = {tag: dict(row, eq=op.nodeDOFs(tag)) for tag, row in nodes.items()}
    owners = {}
    for tag, node in renumbered.items():
        local, gap = nodal_phases.mask(node, refs[tag], renumbered)
        if gap > 1e-10:
            raise ValueError(f"Changed constraint kinematics at {tag}")
        for axis, equation in zip(nodal_phases.AXES, local, strict=True):
            if equation is not None:
                if equation in owners:
                    raise ValueError(f"Equation {equation} has two independent owners")
                owners[equation] = (tag, axis)
    if sorted(owners) != list(range(op.systemSize())):
        raise ValueError("Incomplete independent terminal equation map")
    raw = op.printA("-ret", "-sparse", 0)
    tangent = from_coo(raw["rowIndices"], raw["colIndices"], raw["values"], len(owners))
    if (
        op.getTime() != clock
        or state() != before
        or not np.isfinite(tangent.data).all()
    ):
        raise ValueError("Terminal tangent changed state or returned nonfinite values")
    return (
        tangent,
        [owners[index] for index in range(len(owners))],
        {"route": "GimmeMCK K, UmfPack sparse", "solver_code": result},
    )


def terminal(op, folder, time_s, arms, released, refs):
    """Capture the final committed state before the dedicated solver wipes the domain."""
    from scipy.sparse import save_npz

    from . import nodal_phases, phase_incidence
    from .m6_wall_audit import digest
    from .tower_steps import residual

    if not math.isclose(op.getTime(), time_s, abs_tol=1e-9, rel_tol=0):
        raise ValueError("Terminal clock differs from accepted history")
    path = folder / "Terminal"
    path.mkdir()
    raw = nodal_phases.snapshot(op, dynamic=True)
    nodes, elements = raw["nodes"], raw["elements"]
    if len(nodes) != 20755 or set(nodes) != set(refs):
        raise ValueError("Incomplete terminal node inventory")
    count, (force_residual, moment_residual) = residual(nodes, refs)
    if count != 74100:
        raise ValueError("Incomplete terminal residual")
    devices = {
        tag: op.eleResponse(tag, "basicForce")
        for tag, element in elements.items()
        if element["kind"] == "TwoNodeLink"
    }
    if len(devices) != 40 or any(
        len(q) != 1 or not math.isfinite(q[0]) for q in devices.values()
    ):
        raise ValueError("Invalid terminal device force inventory")
    refresh = compare(op, raw, path)
    device_change = max(
        abs(op.eleResponse(tag, "basicForce")[0] - q[0]) for tag, q in devices.items()
    )
    arm_rows = {}
    for obj, arm in arms.items():
        element = elements[arm["tag"]]
        actions = element["actions"]
        if element["nodes"] != [arm["node_i"], arm["node_j"]]:
            raise ValueError(f"Changed terminal arm at {obj}")
        force, moment = phase_incidence._errors((0, 0, arm["height_m"]), actions)
        if max(force, moment) > 1e-7:
            raise ValueError(f"Arm end equilibrium at {obj}")
        arm_rows[obj] = {"Fx_kN": actions[0], "Fz_kN": actions[2], "My_kNm": actions[4]}
        if released and max(abs(actions[k]) for k in (0, 4, 6, 10)) > 1e-7:
            raise ValueError(f"Unexpected released arm bending action at {obj}")
    with (path / "Nodes.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["node", *CHANNELS])
        for tag, node in nodes.items():
            writer.writerow([tag, *(node["refresh"][key] for key in CHANNELS)])
    tangent, owners, metadata = terminal_tangent(op, nodes, refs)
    if len(owners) != 74100 or not math.isclose(
        op.getTime(), time_s, abs_tol=1e-9, rel_tol=0
    ):
        raise ValueError("Terminal tangent changed the clock or equation coverage")
    save_npz(path / "K.npz", tangent)
    with (path / "Equations.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["equation", "node", "dof"])
        writer.writerows((idx, node, dof) for idx, (node, dof) in enumerate(owners))
    nodal_phases.save(
        path / "Report.json",
        {
            "time_s": time_s,
            "nodes": len(nodes),
            "equations": len(owners),
            "arm_actions": arm_rows,
            "released": released,
            "refresh": refresh,
            "device_change_kN": device_change,
            "free_residual_kN": force_residual,
            "free_residual_kNm": moment_residual,
            "tangent": metadata,
            "trial_sha256": digest(folder / "Trial.json"),
            "files": {
                name: digest(path / name)
                for name in ("Nodes.csv", "K.npz", "Equations.csv")
            },
        },
    )
