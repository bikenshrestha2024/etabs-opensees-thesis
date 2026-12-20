"""M6 saved diagonal connectivity and accepted-step compatibility, kN-m-s.

[REF components/model/assembly.py, components/nonlinear_time_history/device_recording.py]
No model or OpenSees imports. Run as a module with the private case root.
"""

import argparse
import csv
import gzip
import io
import json
import math
from collections import Counter, defaultdict
from itertools import groupby, zip_longest
from pathlib import Path

from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nonlinear_time_history.failure_evidence import (
    is_maxwell_rollback_response,
)

from .m6_checks import piston_mm, selected
from .m6_live import read, read_pair, sha, write
from .m6_results import require, scalar, values


def floor_map(nodes, floors):
    """Check a single coplanar diaphragm per dependent node."""
    masters = {g["master_tag"] for g in floors}
    require(len(masters) == len(floors) and masters.isdisjoint(nodes), "Floor masters")
    result = {}
    for g in floors:
        for n in g["slave_node_tags"]:
            require(
                n not in result and nodes[n][2] == g["master_xyz"][2],
                f"Duplicate or noncoplanar floor node {n}",
            )
            result[n] = g["storey_number"]
    return result


def vertical_paths(nodes, edges, supports, joints):
    """Trace only downward collinear column and retained wall edges to fixed feet."""
    lower = defaultdict(set)
    for edge in edges:
        for i, j in zip(edge, edge[1:] + edge[:1]):
            if nodes[i][:2] == nodes[j][:2] and nodes[i][2] != nodes[j][2]:
                top, foot = sorted((i, j), key=lambda n: -nodes[n][2])
                lower[top].add(foot)
    parent = dict.fromkeys(supports)
    for n in sorted(lower, key=lambda k: nodes[k][2]):
        targets = lower[n].intersection(parent)
        if targets:
            parent[n] = min(targets)
    require(
        joints <= parent.keys(),
        f"No direct vertical path for {sorted(joints - parent.keys())}",
    )
    paths = {}
    for n in sorted(joints):
        chain = [n]
        while chain[-1] not in supports:
            chain.append(parent[chain[-1]])
        paths[n] = chain
    return paths


def trace(folder, assignment):
    """Resolve original frame objects, native replacements, restraints and gravity."""
    model = folder / "model"
    data = read(model / "OpenSees_Complete_Model_Data_V118.json")
    cfg = read(model / "OpenSees_Complete_Model_Config_V118.json")
    mapping = read(model / "OpenSees_Complete_Element_Map_V118.json")
    transfer = read(folder / "Layered_Core_Transfer.json")
    require(
        data["config_sha256"] == sha(model / "OpenSees_Complete_Model_Config_V118.json")
        and transfer["model_sha256"] == assignment["model_sha256"],
        "Model configuration",
    )
    wall_tags = set(transfer["wall_tags"])
    supports = set(PROJECT_PRIMARY_32)
    require(
        {int(n) for n in data["supports"]} == supports
        and all(f == [1] * 6 for f in data["supports"].values()),
        "Physical supports",
    )
    nodes = {int(k): v for k, v in data["nodes"].items()}
    groups = {g["storey_number"]: g for g in data["diaphragms"]}
    slaves = floor_map(nodes, data["diaphragms"])
    require(
        set(groups) == set(range(1, 26)) and supports.isdisjoint(slaves),
        "Diaphragm storeys or support conflict",
    )
    columns = [e["nodes"] for e in data["frames"] if e["category"] == "COLUMN"]
    walls = [
        e["nodes"]
        for e in data["shells"]
        if e["category"] == "SHEAR WALL"
        and wall_tags.intersection(mapping["AREA:" + e["object"]])
    ]
    require(len(walls) == len(wall_tags) == 4250, "Retained native wall panels")
    col = {n for edge in columns for n in edge}
    wall = {n for edge in walls for n in edge}
    braces = [e for e in data["frames"] if e["category"] == "BRACE"]
    joints = {n for e in braces for n in e["nodes"]}
    require(len(joints) == 96 and joints <= slaves.keys(), "Diagonal joint inventory")
    paths = vertical_paths(nodes, columns + walls, supports, joints)
    links = {x["source_frame"]: x for x in assignment["links"]}
    weights = defaultdict(list)
    for r in data["load_provenance"]:
        if r["component"] == "self_weight_brace":
            weights[r["source"]].append(r)
    rows, devices = [], {}
    for b in braces:
        obj = b["object"]
        i, j = b["nodes"]
        source = "FRAME:" + obj
        (tag,) = mapping[source]
        role = cfg["display_member_roles"][obj]
        kind = "FVD" if obj in links else role
        level = max(slaves[i], slaves[j])
        require(
            role == ("CT" if level == 25 else "CO" if kind == "FVD" else "BT")
            and {slaves[i], slaves[j]} == {level - 1, level}
            and all(b[k] for k in ("hinged_brace", "release_i", "release_j")),
            f"Host level, role or releases {tag}",
        )
        length = math.dist(nodes[i], nodes[j])
        require(
            length > 0
            and nodes[i][2] != nodes[j][2]
            and math.isclose(length, b["length"]),
            f"Length or level {tag}",
        )
        axis = tuple((y - x) / length for x, y in zip(nodes[i], nodes[j]))
        if kind == "FVD":
            link = links[obj]
            require(
                link["tag"] == tag
                and link["nodes"] == [i, j]
                and link["level"] == level
                and axis[{"X": 1, "Y": 0}[link["axis"]]] == 0
                and math.isclose(link["chord_mm"], 1000 * length)
                and len({i, j} & col) == len({i, j} & wall) == 1,
                f"FVD identity or wall-column path {tag}",
            )
            devices[tag] = (link, axis, [(nodes[n], slaves[n]) for n in (i, j)])
        else:
            require({i, j} <= col, f"Steel truss column path {tag}")
        p = b["properties"]
        w = length * p["A"] * p["weight"]
        loads = weights[source]
        require(
            w > 0
            and sorted(r["node"] for r in loads) == sorted((i, j))
            and all(
                r["pattern"] == "Self Weight" and math.isclose(r["downward_kN"], w / 2)
                for r in loads
            ),
            f"Diagonal weight {tag}",
        )
        rows.append(
            {
                "tag": tag,
                "source_frame": obj,
                "kind": kind,
                "storey": level,
                "i": i,
                "j": j,
                "i_floor": slaves[i],
                "j_floor": slaves[j],
                "i_host": "wall" if i in wall else "column",
                "j_host": "wall" if j in wall else "column",
                "i_support": paths[i][-1],
                "j_support": paths[j][-1],
                "length_m": length,
                "release_i": b["release_i"],
                "release_j": b["release_j"],
                "original_weight_kN": w,
            }
        )
    require(
        Counter((r["kind"], r["storey"]) for r in rows)
        == {("FVD", 13): 20, ("FVD", 25): 20, ("BT", 13): 36, ("CT", 25): 36}
        and len({(min(r["i"], r["j"]), max(r["i"], r["j"])) for r in rows}) == 112
        and len({r["tag"] for r in rows}) == len(weights) == 112,
        "Duplicate or missing diagonal",
    )
    return rows, paths, devices, groups


def blocks(records, key, ids):
    """Require each tag at each instant, including the last accepted state."""
    for t, batch in groupby(records, key=lambda r: r[0]):
        out = {}
        for _, row in batch:
            n = int(row[key])
            require(
                n in ids and n not in out, f"Unexpected or duplicate {key} {n} at {t}"
            )
            out[n] = row
        require(out.keys() == ids, f"Incomplete {key} at {t}")
        yield t, out


def in_plane(point, floor, axis):
    """Project the rigid diaphragm horizontal motion at one end onto original i-j."""
    x, y, ux, uy, rz = floor
    return axis[0] * (ux - rz * (point[1] - y)) + axis[1] * (uy + rz * (point[0] - x))


def maxwell_error(dt, du, f0, f1, k, cd, alpha):
    """Signed link increment minus spring and trapezoidal piston increments, m.

    [REF R05 Eq. 5, doi:10.3390/buildings16040711] Independent quadrature diagnostic.
    """

    def speed(force):
        return math.copysign((abs(force) / cd) ** (1 / alpha), force)

    return du - (f1 - f0) / k - dt * (speed(f0) + speed(f1)) / 2


def retries(folder, events, devices, joints):
    """Classify only scans preceding a committed increment in this snapshot."""
    count = int(events[-1][1]["failed_attempts"])
    seen = unique = leaders = 0
    if count:
        with (
            (folder / "Rejected_Iterations.csv").open(encoding="utf-8-sig") as f,
            gzip.open(
                folder / "Rejected_Scans.jsonl.gz", "rt", encoding="utf-8"
            ) as stream,
        ):
            rows = csv.DictReader(f)
            previous = 0.0
            for t, commit in events:
                total = int(commit["failed_attempts"])
                require(seen <= total <= count, "Rejection count decreased")
                unique += total > seen
                for _ in range(total - seen):
                    row = next(rows, None)
                    require(row is not None, "Missing rejection row")
                    record = json.loads(stream.readline())
                    scan = record["scan"]
                    seen += 1
                    require(
                        int(row["failure_index"]) == seen
                        and int(row["attempt"]) == record["attempt"]
                        and scalar(row, "committed_s")
                        == scan["analysis_time_s"]
                        == previous
                        and scalar(row, "dt_s") == scan["attempt_dt_s"]
                        and row["algorithm"] == scan["algorithm"]
                        and int(row["active_links"])
                        == int(row["flagged_links"])
                        == len(devices)
                        and {r["tag"] for r in scan["nonfinite_elements"]}
                        == devices.keys()
                        and is_maxwell_rollback_response(scan, devices.keys()),
                        f"Unclassified rejection {folder.name} #{seen}",
                    )
                    leaders += any(
                        x["node"] in joints for x in json.loads(row["node_dofs"])
                    )
                require(
                    int(commit["rollback_recoveries"]) == unique, "Recovery counter"
                )
                previous = t
    require(
        seen == count and int(events[-1][1]["rollback_recoveries"]) == unique,
        "Inconsistent recovery count",
    )
    return {
        "rejections": seen,
        "recovered_intervals": unique,
        "leading_on_diagonal": leaders,
    }


def history(folder, receipt, assignment, devices, floors, paths):
    """Check an accepted prefix, including gravity, against its adaptive time grid."""
    limit = receipt["accepted_s"]
    events = list(values(folder / "Committed_Iterations.csv", limit))
    times = [0.0] + [t for t, _ in events]
    require(
        events
        and len(times) == receipt["accepted_states"]
        and times[-1] == limit
        and all(
            0 < t - t0 <= 0.01000001 and abs(t - t0 - scalar(row, "dt_s")) < 1e-9
            for t0, (t, row) in zip(times, events)
        ),
        "Incomplete accepted clock",
    )
    stats = {
        tag: {
            "tag": tag,
            "min_kN": 0.0,
            "max_kN": 0.0,
            "link_mm": 0.0,
            "piston_mm": 0.0,
            "horizontal_mm": 0.0,
            "implied_relative_z_mm": 0.0,
            "velocity_error_mm": 0.0,
            "law_error_mm": 0.0,
            "reverse_error_mm": 0.0,
        }
        for tag in devices
    }
    previous, governing = {}, {"force_kN": 0.0}
    links = blocks(
        values(folder / "Native_Device_History.csv", limit),
        "element_tag",
        devices.keys(),
    )
    centres = blocks(
        values(folder / "Storey_Centre_History.csv", limit), "storey", floors.keys()
    )
    for t, forces, storeys in zip_longest(times, links, centres):
        require(
            forces and storeys and forces[0] == storeys[0] == t,
            "History clock mismatch",
        )
        motion = {}
        for level, r in storeys[1].items():
            g = floors[level]
            xyz = [scalar(r, f"master_{c}_m") for c in "XYZ"]
            require(
                int(r["master_tag"]) == g["master_tag"] and xyz == g["master_xyz"],
                "Floor identity",
            )
            motion[level] = (
                *xyz[:2],
                *(scalar(r, k) for k in ("UX_m", "UY_m", "RZ_rad")),
            )
        for tag, r in forces[1].items():
            s = stats[tag]
            link, axis, ends = devices[tag]
            group = assignment["selected"][link["group"]]
            k = group["K"]
            require(
                r["device_kind"] == "FVD"
                and r["force_response_type"] == "basicForce"
                and r["source_frame"] == str(link["source_frame"]),
                f"Wrong recorder {tag}",
            )
            u, v, f = (
                scalar(r, name)
                for name in (
                    "relative_displacement_m",
                    "relative_velocity_m_s",
                    "signed_force_kN",
                )
            )
            a, b = (in_plane(point, motion[level], axis) for point, level in ends)
            horizontal = b - a
            if abs(f) > abs(governing["force_kN"]):
                governing = {
                    "tag": tag,
                    "time_s": t,
                    "force_kN": f,
                    "link_mm": 1000 * u,
                    "piston_mm": piston_mm(u, f, k),
                    "horizontal_mm": 1000 * horizontal,
                    "implied_vertical_projection_mm": 1000 * (u - horizontal),
                    "implied_relative_z_mm": 1000 * (u - horizontal) / axis[2],
                }
            if t == 0:
                require(u == v == f == horizontal == 0, "Gravity reference")
            else:
                t0, u0, v0, f0 = previous[tag]
                du, dt = u - u0, t - t0
                dv = abs(du - dt * (v + v0) / 2)
                require(dv < 1.0e-10, f"Newmark velocity mismatch {tag} at {t}")
                residual = maxwell_error(dt, du, f0, f, k, group["Cd"], group["alpha"])
                s["velocity_error_mm"] = max(s["velocity_error_mm"], dv * 1000)
                s["law_error_mm"] += abs(residual) * 1000
                s["reverse_error_mm"] += abs(2 * du - residual) * 1000
            previous[tag] = t, u, v, f
            s["min_kN"] = min(s["min_kN"], f)
            s["max_kN"] = max(s["max_kN"], f)
            s["link_mm"] = max(s["link_mm"], 1000 * abs(u))
            s["piston_mm"] = max(s["piston_mm"], abs(piston_mm(u, f, k)))
            s["horizontal_mm"] = max(s["horizontal_mm"], 1000 * abs(horizontal))
            s["implied_relative_z_mm"] = max(
                s["implied_relative_z_mm"], 1000 * abs((u - horizontal) / axis[2])
            )
    samples = list(stats.values())
    summary = dict(
        folder=folder.name,
        status=receipt["status"],
        accepted_s=limit,
        states=len(times),
        force_records=len(times) * len(devices),
        at_peak_force=governing,
        max_recorded_to_reversed_error_ratio=max(
            (
                s["law_error_mm"] / s["reverse_error_mm"]
                for s in samples
                if s["reverse_error_mm"] > 0
            ),
            default=None,
        ),
        reversed_sign=sum(s["min_kN"] < 0 < s["max_kN"] for s in samples),
        preferred_recorded_sign=sum(
            s["law_error_mm"] < s["reverse_error_mm"] for s in samples
        ),
        peak_abs_kN=max(max(-s["min_kN"], s["max_kN"]) for s in samples),
        **{
            k: max(s[k] for s in samples)
            for k in (
                "link_mm",
                "piston_mm",
                "horizontal_mm",
                "implied_relative_z_mm",
                "velocity_error_mm",
            )
        },
        **retries(folder, events, devices, paths),
    )
    return summary, samples


def audit(root):
    """Compare both model fingerprints before sharing one topology calculation."""
    pair = read_pair(root)
    plan = read(root / "Sizing/Plan.json")
    screen = selected(root / "Sizing", plan, sha)
    attempts = {axis: root / name for axis, name in pair.items()}
    xy = attempts["XY"]
    receipts = {ax: read(folder / "Progress.json") for ax, folder in attempts.items()}
    files = [
        "model/OpenSees_Complete_Model_Data_V118.json",
        "model/OpenSees_Complete_Model_Config_V118.json",
        "model/OpenSees_Complete_Element_Map_V118.json",
        "Layered_Core_Transfer.json",
        "Native_Device_Assignment.json",
    ]
    fingerprints = {k: sha(xy / k) for k in files}
    assignment = read(xy / files[-1])
    require(
        fingerprints == {k: sha(attempts["YX"] / k) for k in files}
        and fingerprints[files[0]] == assignment["model_sha256"] == screen["model"]
        and assignment["links"] == plan["links"]
        and assignment["selected"] == screen["groups"]
        and assignment["workbook_sha256"] == screen["source"],
        "Model, device or pairing mismatch",
    )
    rows, paths, devices, floors = trace(xy, assignment)
    results = {
        "fingerprints": fingerprints,
        "workbook_sha256": screen["source"],
        "audit_sha256": sha(Path(__file__)),
        "diagonal_count": len(rows),
        "joint_count": len(paths),
        "original_weight_kN": {
            k: sum(r["original_weight_kN"] for r in rows if r["kind"] == k)
            for k in ("FVD", "BT", "CT")
        },
        "runs": {},
        "limits": [
            "Accepted prefix only. Topology does not quantify joint force transfer.",
            "Vertical end motion is inferred. Independent end UZ and truss histories unavailable.",
            "Signed force check uses trapezoidal integration. Recorder sign remains unqualified.",
        ],
    }
    samples = []
    for axis, folder in attempts.items():
        receipt = receipts[axis]
        native = read(folder / "Native_Assembly_And_Gravity.json")
        scope, grav, damping = (native[k] for k in ("scope", "gravity", "damping"))
        require(
            receipt["scope"] == scope
            and scope["model_sha256"] == screen["model"]
            and receipt["orientation"] == scope["orientation"] == axis
            and scope["layout"] == "M6"
            and set(scope["physical_supports"]) == set(PROJECT_PRIMARY_32)
            and set(scope["active_fvd_tags"])
            == set(damping["active_fvd_tags"])
            == devices.keys()
            and damping["element_types"]["CorotTruss"] == 72
            and damping["element_types"]["TwoNodeLink"] == 40
            and grav["gravity_frozen"],
            "Native inventory",
        )
        result, records = history(folder, receipt, assignment, devices, floors, paths)
        result.update(
            seismic_preload_kN=grav["applied_vertical_load_kN"],
            gravity_reaction_kN=grav["support_vertical_reaction_kN"],
            source_edb_sha256=scope.get("source_edb_sha256"),
        )
        results["runs"][axis] = result
        samples.extend(
            dict(orientation=axis, accepted_s=result["accepted_s"], **r)
            for r in records
        )

    require(read_pair(root) == pair, "Active attempt changed while reading")
    out = root / "Load_Path"
    out.mkdir(exist_ok=True)
    for filename, records in [
        ("Diagonal_Members.csv", rows),
        ("Diagonal_Devices.csv", samples),
    ]:
        target = io.StringIO()
        writer = csv.DictWriter(
            target, fieldnames=list(records[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(records)
        write(out / filename, target.getvalue())
    write(out / "Diagonal_Chains.json", json.dumps(paths, allow_nan=False))
    write(out / "Diagonal.json", json.dumps(results, allow_nan=False, indent=2))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(audit(parser.parse_args().root.resolve()), indent=2))
