"""Measure same-state response changes on every M6 node. [REF nodal_refresh.py.md]"""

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
