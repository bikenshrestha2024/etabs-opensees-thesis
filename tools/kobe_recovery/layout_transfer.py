"""Cross-check M6 transfer paths on a saved XY/YX pair, without running a solver.

[REF layout_transfer.py.md, m6_joint_audit.py, m6_member_history.py, m6_end_transfer.py]
"""

import argparse
import json
import math
from pathlib import Path

from . import m6_end_transfer as ends
from . import m6_joint_audit as joints
from . import m6_member_history as members
from .layout_native_record import FORCE_TOL_KN, SLIP_TOL_M
from .m6_connectivity import require
from .m6_fitted_review import read, stopped


def indexed(rows, key, expected, time):
    result = {int(r[key]): r for r in rows}
    require(
        len(result) == len(rows) and result.keys() == expected,
        f"Missing, duplicate or changed {key} at {time:g} s",
    )
    return result


def track(peaks, name, delta, tol, time, tag):
    value = abs(delta)
    require(value <= tol, f"{name} difference {value:g} on {tag} at {time:g} s")
    peaks[name] = max(peaks.get(name, 0.0), value)


def floor_shift(position, floor):
    """Small-angle XY displacement in m at a diaphragm slave relative to gravity."""
    x, y, _ = position
    spin = float(floor["RZ_rad"])
    return (
        float(floor["UX_m"]) - spin * (y - float(floor["master_Y_m"])),
        float(floor["UY_m"]) + spin * (x - float(floor["master_X_m"])),
    )


def brace_force(chord, shift, length, axial):
    """Global j-end force (kN) using the gravity chord and the *current* truss length."""
    dx, dy = chord[0] + shift[0], chord[1] + shift[1]
    z2 = length**2 - dx**2 - dy**2
    require(length > 0 and z2 > 0 and chord[2] != 0, "Invalid corotational chord")
    dz = math.copysign(math.sqrt(z2), chord[2])
    return [axial * d / length for d in (dx, dy, dz)]


def opening(row, plan, actions, prior, peaks, t):
    """Reconcile spring endpoints, signed work increments and monitored end shears."""
    obj = plan["object"]
    tag, i, j = plan["hinge"], plan["i"], plan["j"]
    require(
        all(row[k] == plan[k] for k in ("object", "story", "bay"))
        and (int(row["tag"]), int(row["node_i"]), int(row["node_j"])) == (tag, i, j),
        f"Opening {obj} connection changed at {t:g} s",
    )
    u, v, work = (float(row[k]) for k in ("slip_m", "shear_kN", "signed_work_kJ"))
    previous, force, total = prior.get(tag, (u, v, 0.0))
    computed = total + 0.5 * (force + v) * (u - previous)
    track(peaks, "spring_work_kJ", work - computed, 1e-10, t, obj)
    prior[tag] = u, v, computed
    for node, expected in ((i, -v), (j, v)):
        if (node, tag) in actions:
            track(
                peaks,
                "spring_end_kN",
                actions[node, tag][2] - expected,
                FORCE_TOL_KN,
                t,
                obj,
            )


def device(member, row, direction, axial, extension, force, offset, actions, peaks, t):
    """Compare axial outputs, gravity-referenced motion and signed end actions."""
    tag = member["tag"]
    require(
        row["device_kind"] == "FVD" and row["source_frame"] == member["source_frame"],
        f"Changed FVD source {tag} at {t:g} s",
    )
    q = float(row["signed_force_kN"])
    track(peaks, "fvd_axial_kN", axial - q, FORCE_TOL_KN, t, tag)
    track(
        peaks,
        "fvd_extension_m",
        extension - offset - float(row["relative_displacement_m"]),
        SLIP_TOL_M,
        t,
        tag,
    )
    track(
        peaks,
        "fvd_end_kN",
        math.dist(force, ends.projected(direction, q, 1)[:3]),
        FORCE_TOL_KN,
        t,
        tag,
    )
    for end, key in enumerate(("node_i", "node_j")):
        action = actions.get((member[key], tag))
        if action is not None:
            reference = ends.projected(direction, q, end)
            track(
                peaks,
                "fvd_joint_kN",
                math.dist(action[:3], reference[:3]),
                FORCE_TOL_KN,
                t,
                tag,
            )
            track(peaks, "fvd_joint_kNm", math.hypot(*action[3:]), 1e-8, t, tag)


def _actions(rows, expected, t):
    incidence = {(int(r["node"]), int(r["element"])): r for r in rows}
    require(
        len(incidence) == len(rows) and incidence.keys() == expected.keys(),
        f"Incomplete joint set at {t:g} s",
    )
    result = {}
    for key, row in incidence.items():
        result[key] = [float(row[k]) for k in ends.FIELDS]
        require(
            expected[key] == row["source"] and all(map(math.isfinite, result[key])),
            f"Wrong source or invalid force on {key} at {t:g} s",
        )
    return result


def _frames(items, meta, floors, links, devices, actions, preload, peaks, t):
    for m, values in zip(meta, items, strict=True):
        tag = m["tag"]
        q, u, *force = values
        if m["kind"] == "FVD":
            if t == 0:
                preload[tag] = u
            device(
                m,
                devices[tag],
                links[tag]["direction"],
                q,
                u,
                force,
                preload[tag],
                actions,
                peaks,
                t,
            )
        elif m["kind"] == "COLUMN":
            # The source column is vertical. Transverse force is not an axial component.
            vertical = math.copysign(1, m["xyz_j"][2] - m["xyz_i"][2])
            track(
                peaks, "column_axial_kN", force[2] - vertical * q, FORCE_TOL_KN, t, tag
            )
        else:
            a, b = m["xyz_i"], m["xyz_j"]
            length = math.dist(a, b) + u
            track(
                peaks,
                "brace_norm_kN",
                math.hypot(*force) - abs(q),
                FORCE_TOL_KN,
                t,
                tag,
            )
            if t == 0:
                # The recorder omits the static master translations and rotations.
                require(
                    q != 0 and force[2] * (b[2] - a[2]) * q > 0,
                    f"Cannot infer gravity chord for {tag}",
                )
                preload[tag] = [v * length / q for v in force]
            i, j = m["story"] - 1, m["story"]
            if a[2] > b[2]:
                i, j = j, i
            shift = [
                y - x
                for x, y in zip(
                    floor_shift(a, floors[i]), floor_shift(b, floors[j]), strict=True
                )
            ]
            predicted = brace_force(preload[tag], shift, length, q)
            track(
                peaks, "brace_end_kN", math.dist(force, predicted), FORCE_TOL_KN, t, tag
            )


def _case(folder, openings, masters):
    progress = read(folder / "Progress.json")
    scope = read(folder / joints.ASSEMBLY)["scope"]
    end = float(progress["accepted_s"])
    require(
        progress["scope"] == scope
        and progress["orientation"] == folder.name
        and progress["layout"] == "M6"
        and progress["target_s"] == scope["motion"]["runtime_duration_s"] == 40.94
        and progress["status"]
        in ("DYNAMIC", "FULL SOLVER COMPLETE", "BOUNDED SOLVER COMPLETE")
        and not progress.get("failure")
        and 0 < end <= 40.94 + 1e-9,
        "No usable M6 history prefix",
    )
    frozen = stopped(folder)
    require(not frozen or progress["status"] == "DYNAMIC", "Inconsistent stop notice")
    if progress["status"] == "FULL SOLVER COMPLETE":
        require(
            progress["full_record"] is True and abs(end - 40.94) < 1e-9,
            "Wrong endpoint",
        )
    _, links, expected, _, files = ends.inputs(folder)
    index = members.inventory(folder, read(folder / members.MAPPING))
    require(index == read(folder / members.INDEX_FILE), "Member index changed")
    meta = index["members"]
    keys = [tuple(m[k] for k in members.KEYS) for m in meta]
    receipts = {}

    def blocks(name):
        return ends.blocks(folder / (name + ".csv"), end, receipts)

    commits = list(blocks("Committed_Iterations"))
    require(
        len(commits) + 1 == progress["accepted_states"]
        and all(len(group) == 1 for _, group in commits),
        "Wrong step count",
    )
    ends.verify_steps([(t, float(group[0]["dt_s"])) for t, group in commits])
    require(commits and abs(commits[-1][0] - end) < 1e-9, "Unmatched clock")
    streams = [
        blocks(n)
        for n in (
            "Member_History",
            "Native_Device_History",
            "Storey_Centre_History",
            "Opening_Shears",
            "Joint_Actions",
        )
    ]
    member, device_stream, floor, header, joint = streams
    peaks, preload, prior = {}, {}, {}
    for t in [0.0, *(time for time, _ in commits)]:
        actions = _actions(ends.sample(joint, t), expected, t) if t else {}
        floors = indexed(ends.sample(floor, t), "storey", masters.keys(), t)
        for level, r in floors.items():
            m = masters[level]
            require(
                int(r["master_tag"]) == m["master_tag"]
                and all(
                    float(r["master_" + axis + "_m"]) == v
                    for axis, v in zip("XYZ", m["master_xyz"], strict=True)
                ),
                f"Changed floor {level} at {t:g} s",
            )
        devices = indexed(ends.sample(device_stream, t), "element_tag", links.keys(), t)
        entries = indexed(ends.sample(header, t), "tag", openings.keys(), t)
        for tag, row in entries.items():
            opening(row, openings[tag], actions, prior, peaks, t)
        current = []
        for key, row in zip(keys, ends.sample(member, t), strict=True):
            require(
                all(row[k] == str(v) for k, v in zip(members.KEYS, key, strict=True)),
                f"Changed member {key} at {t:g} s",
            )
            vals = [float(row[k]) for k in members.CHANNELS]
            require(all(map(math.isfinite, vals)), f"Nonfinite member {key} at {t:g} s")
            current.append(vals)
        _frames(current, meta, floors, links, devices, actions, preload, peaks, t)
    require(all(next(s, None) is None for s in streams), "Extra recorder time")
    return {
        "worker_status": "STOPPED" if frozen else progress["status"],
        "through_s": end,
        "states": len(commits) + 1,
        "max_difference": peaks,
        "watched_openings": sorted(
            {openings[tag]["object"] for _, tag in expected if tag in openings}
        ),
        "watched_nodes": sorted({node for node, _ in expected}),
        "csv_prefixes": receipts,
        "inputs_sha256": files,
    }


def audit(root: Path):
    """Read the two saved M6 cases, with neither solver import nor results mutation."""
    summary, detail = joints.audit(root)
    topology = summary["model"]
    require(
        not topology["other_unrestrained_single_element_nodes"],
        "Unexpected single-element joint",
    )
    model = read(root / "XY" / members.MODEL)
    masters = {m["storey_number"]: m for m in model["diaphragms"]}
    openings = {h["hinge"]: h for h in detail["Openings"]}
    cases = {axis: _case(root / axis, openings, masters) for axis in ("XY", "YX")}
    joint = next(r for r in detail["Joints"] if r["node"] == 3967)
    require(
        joint["role"] == "FREE" and len(joint["PIER"]) == 4,
        "Changed node 3967 connections",
    )
    return {
        "status": "ARCHIVE_TOPOLOGY_AND_CHANNELS_CHECKED",
        "equilibrium": "NOT_VERIFIED",
        "engineering_acceptance": "NOT_VERIFIED",
        "topology": topology,
        "source_counts": summary["source"],
        "node_3967": {
            "wall_elements": joint["PIER"],
            "joint_actions_recorded": {
                a: 3967 in r["watched_nodes"] for a, r in cases.items()
            },
        },
        "source_offset_policy": summary["source_offset_policy"],
        "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair", type=Path)
    print(json.dumps(audit(parser.parse_args().pair), allow_nan=False, indent=2))
