"""One table row per rejected solver attempt: when it failed, how, and which joint and members still moved.

[REF docs/source/components/nonlinear_time_history/rejected_steps.py.md]
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

NAME = "Rejected_Steps.csv"
DIRECTIONS = ("X", "Y", "Z", "RX", "RY", "RZ")
FIELDS = ("start_s", "dt_s", "halvings", "algorithm", "iterations", "last_change", "tolerance", "joint", "direction",
          "share_percent", "x_m", "y_m", "z_m", "wall_members", "frame_members", "other_members")
FRAMES = ("beamcolumn", "truss", "timoshenko")


def members_at(ops, joint):
    """Wall, frame and other elements that meet at a joint. [REF docs/source/components/nonlinear_time_history/rejected_steps.py.md]"""
    found = dict(wall_members=[], frame_members=[], other_members=[])
    for tag in ops.getEleTags():
        if joint in ops.eleNodes(tag):
            kind = ops.eleType(tag).lower()
            group = ("wall_members" if "mvlem" in kind else "frame_members" if any(name in kind for name in FRAMES)
                     else "other_members")
            found[group].append(int(tag))
    return found


def row(ops, correction, *, start, dt, halvings, algorithm, tolerance):
    """Describe one rejected attempt from the last solver change kept by OpenSees.

    [REF docs/source/components/nonlinear_time_history/rejected_steps.py.md]
    """
    out = dict(start_s=round(start, 9), dt_s=dt, halvings=halvings, algorithm=algorithm, tolerance=tolerance,
               iterations=correction.get("test_iterations", ""))
    largest = correction.get("largest") or []
    norm = math.sqrt(correction.get("square_sum") or 0.0)
    if not largest or not norm:
        return out
    top = largest[0]
    out.update(last_change=norm, share_percent=round(100 * (top["correction"] / norm) ** 2, 1))
    if top["node_dofs"]:
        joint, dof = top["node_dofs"][0]["node"], top["node_dofs"][0]["dof"]
        out.update(joint=joint, direction=DIRECTIONS[dof - 1])
        out.update(zip(("x_m", "y_m", "z_m"), (round(v, 3) for v in ops.nodeCoord(joint)), strict=True))
        out.update({k: " ".join(map(str, v)) for k, v in members_at(ops, joint).items()})
    return out


def append(path, values):
    """Add one row and keep the file readable while the run goes on. [REF docs/source/components/nonlinear_time_history/rejected_steps.py.md]"""
    path = Path(path)
    new = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(values)


def read(path):
    """Rows of one run, oldest first. [REF docs/source/components/nonlinear_time_history/rejected_steps.py.md]"""
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))
