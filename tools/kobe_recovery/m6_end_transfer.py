"""Read-only audit of end-force transfer on a committed shared-node M6 prefix.

[REF components/sections/devices.py add_fvd_link]
[REF components/nonlinear_time_history/device_recording.py _sample_on_axis]
[REF m6_joint_checks.py JointActions.record]
"""

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

if __package__:
    from .m6_joint_checks import WATCH_NODES
else:
    from m6_joint_checks import WATCH_NODES

FIELDS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def axis(a, b):
    length = math.dist(a, b)
    need(
        len(a) == len(b) == 3 and math.isfinite(length) and length > 0,
        "Invalid link chord",
    )
    return [(y - x) / length for x, y in zip(a, b, strict=True)]


def projected(direction, q, end):
    """Global resisting actions in kN and kN m, with i = 0 and j = 1."""
    need(end in (0, 1) and len(direction) == 3, "Invalid FVD endpoint")
    return [(2 * end - 1) * q * x for x in direction] + [0.0, 0.0, 0.0]


def check_projection(expected, recorded):
    errors = [abs(a - b) for a, b in zip(expected, recorded, strict=True)]
    need(
        len(errors) == 6 and all(e < 1.0e-8 for e in errors),
        "FVD end mismatch or nonfinite component",
    )
    return max(errors[:3]), max(errors[3:])


def verify_steps(steps):
    prior = 0.0
    for t, dt in steps:
        need(
            dt > 0 and t > prior and abs(t - prior - dt) < 1.0e-9,
            "Missing or reordered committed step",
        )
        prior = t


def blocks(path, stop, receipts):
    """Hash exactly the CSV rows consumed, including headers and line endings."""
    h = hashlib.sha256()
    size = 0

    def lines():
        nonlocal size
        with path.open("rb") as source:
            for i, line in enumerate(source):
                if not line.endswith(b"\n") or (
                    i and float(line.split(b",", 1)[0]) > stop + 1.0e-10
                ):
                    break
                h.update(line)
                size += len(line)
                yield line.decode("utf-8-sig")

    for t, group in groupby(csv.DictReader(lines()), lambda r: float(r["time_s"])):
        yield t, list(group)
    receipts[path.name] = {"bytes": size, "sha256": h.hexdigest()}


def inputs(folder):
    """Reconstruct native incident tags in source order, including replacement arms."""
    fingerprints = {}

    def read(name):
        data = (folder / name).read_bytes()
        fingerprints[name] = hashlib.sha256(data).hexdigest()
        return json.loads(data)

    file = "model/OpenSees_Complete_Model_Data_V118.json"
    data = read(file)
    mapping = read("model/OpenSees_Complete_Element_Map_V118.json")
    scope = read("Native_Assembly_And_Gravity.json")["scope"]
    planned = read("Native_Device_Assignment.json")
    manifest = read("M6_Coupling_Research_Demand.json")
    need(
        re.fullmatch(r"(XY|YX)(?:_[0-9]+)?", folder.name) is not None
        and scope["orientation"] == folder.name[:2]
        and scope["layout"] == "M6"
        and scope["model_sha256"]
        == planned["model_sha256"]
        == manifest["model_data_sha256"]
        == fingerprints[file]
        and scope["header_attachment"]
        == manifest["header_attachment"]
        == "SHARED_NODES"
        and manifest["seismic_mass_policy"] == "SOURCE_DISTRIBUTED"
        and "top_edge_transfer" not in manifest
        and scope["input_sha256"] == fingerprints["M6_Coupling_Research_Demand.json"],
        "Case identity mismatch",
    )
    need(
        scope["motion"]["opensees_path_unit_factor"] == 9.81,
        "Unexpected acceleration scale",
    )
    coords = {int(n): xyz for n, xyz in data["nodes"].items()}
    frames = {}
    expected = {}
    cursor = Counter()

    def add(tag, source, nodes):
        for n in WATCH_NODES.intersection(nodes):
            need((n, tag) not in expected, "Repeated incidence")
            expected[n, tag] = source

    headers = {r["object"]: set() for r in manifest["lintels"]}
    for kind, items in (("FRAME:", data["frames"]), ("AREA:", data["shells"])):
        for e in items:
            if kind == "AREA:" and e["object"] in headers:
                headers[e["object"]].update(e["nodes"])
                continue
            source = kind + e["object"]
            tag = mapping[source][cursor[source]]
            cursor[source] += 1
            add(tag, source, e["nodes"])
            if kind == "FRAME:":
                frames[tag] = e
    need(
        all(n == len(mapping[key]) for key, n in cursor.items()),
        "Incomplete native map",
    )
    gauges = read("Failure_Window_Gauges.json")
    for oid, ns in headers.items():
        key = "AREA:" + oid
        tags = mapping[key]
        need(
            len(ns) == 9 and len(tags) == 9, "Expected two halves and six original arms"
        )
        l, m, r = (
            [n for n in sorted(ns, key=lambda n: coords[n][2]) if coords[n][0] == x]
            for x in sorted({coords[n][0] for n in ns})
        )
        # None represents the generated second spring node, outside this source-node watch list.
        pairs = [
            (l[1], m[1]),
            (None, r[1]),
            (m[1], None),
            (l[0], l[1]),
            (l[1], l[2]),
            (r[0], r[1]),
            (r[1], r[2]),
            (m[1], m[2]),
            (m[0], None),
        ]
        for tag, ends in zip(tags, pairs, strict=True):
            add(tag, key, ends)
        if oid == "474":
            need(
                gauges["spandrel_474_hinge"] == tags[2]
                and gauges["hinge_nodes"][0] == m[1],
                "Unexpected hinge sign or ID",
            )
    need(
        {n for n, t in expected} == WATCH_NODES and len(WATCH_NODES) == 16,
        "Watch list mismatch",
    )
    links = {e["tag"]: e for e in planned["links"]}
    need(
        len(links) == len(planned["links"]) == 40
        and set(scope["active_fvd_tags"]) == set(links),
        "Device inventory mismatch",
    )
    for t, e in links.items():
        a, b = e["nodes"]
        need(
            t == e["solver_tag"]
            and frames[t]["nodes"] == [a, b]
            and frames[t]["object"] == e["source_frame"]
            and abs(math.dist(coords[a], coords[b]) * 1000 - e["chord_mm"]) < 1.0e-5,
            "FVD geometry mismatch",
        )
        e["direction"] = axis(coords[a], coords[b])
    floors = {
        n: g["storey_number"] for g in data["diaphragms"] for n in g["slave_node_tags"]
    }
    nodes = {
        n: {
            "xyz_m": coords[n],
            "floor": floors.get(n),
            "mass_t": data["nodal_mass"][str(n)],
            "gravity": [
                math.fsum(p.get(str(n), [0.0] * 6)[i] for p in data["gravity"].values())
                for i in range(6)
            ],
        }
        for n in WATCH_NODES
    }
    need(
        not set(map(int, data["supports"])).intersection(nodes),
        "Watch list includes restrained node",
    )
    return (
        nodes,
        links,
        expected,
        (gauges["hinge_nodes"][0], gauges["spandrel_474_hinge"]),
        fingerprints,
    )


def sample(stream, t):
    stamp, rows = next(stream, (None, []))
    need(
        stamp is not None and abs(stamp - t) < 1.0e-10,
        f"Missing recorder group at {t:g} s",
    )
    return rows


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=rows[0])
        out.writeheader()
        out.writerows(rows)


def audit(folder, through=None):
    receipts = {}
    commits = list(
        blocks(
            folder / "Committed_Iterations.csv",
            through if through is not None else math.inf,
            receipts,
        )
    )
    need(
        commits and all(len(group) == 1 for _, group in commits),
        "Empty or duplicated time ledger",
    )
    steps = [(t, float(group[0]["dt_s"])) for t, group in commits]
    verify_steps(steps)
    end = steps[-1][0]
    if through is not None:
        need(abs(through - end) < 1e-9, "Requested time is not a committed state")
    nodes, links, expected, hinge, identity = inputs(folder)
    monitored = {k for k in expected if k[1] in links}
    need(monitored, "No FVD endpoint was recorded")
    joint, device, ground, storey, energy, gauge = streams = [
        blocks(folder / (name + ".csv"), end, receipts)
        for name in (
            "Joint_Actions",
            "Native_Device_History",
            "Ground_Acceleration",
            "Storey_Centre_History",
            "Accepted_Energy",
            "Failure_Window_405_474",
        )
    ]
    previous = {}
    for row in sample(device, 0.0):
        previous[int(row["element_tag"])] = [
            float(row[k])
            for k in (
                "signed_force_kN",
                "relative_displacement_m",
                "relative_velocity_m_s",
            )
        ]
    need(set(previous) == set(links), "Missing device initial state")
    for stream in (ground, storey, energy):
        sample(stream, 0.0)
    peak = defaultdict(float)

    def track(name, error, tolerance):
        need(abs(error) < tolerance, f"{name} error {error}")
        peak[name] = max(peak[name], abs(error))

    result = []
    projections = []
    work = 0.0
    for t, dt in steps:
        acts = sample(joint, t)
        actions = {(int(a["node"]), int(a["element"])): a for a in acts}
        need(
            len(acts) == len(expected) and set(actions) == set(expected),
            "Incomplete or duplicate incident set",
        )
        by_node = defaultdict(list)
        for key, row in actions.items():
            need(expected[key] == row["source"], "Wrong element source object")
            vector = [float(row[k]) for k in FIELDS]
            need(all(map(math.isfinite, vector)), "Nonfinite native action")
            by_node[key[0]].append(vector)
        (h,) = [
            g
            for g in sample(gauge, t)
            if g["group"] == "SPANDREL_474_HINGE" and g["response"] == "shear_kN"
        ]
        need(int(h["tag"]) == hinge[1], "Gauge belongs to a different spring")
        track(
            "hinge_474_sign_kN",
            float(actions[hinge]["Fz_kN"]) + float(h["value"]),
            1.0e-8,
        )
        (ag,) = sample(ground, t)
        sx, sy = (float(ag[f"ag_{a}_m_s2"]) for a in "XY")
        centres = sample(storey, t)
        need(
            len(centres) == 25
            and {int(row["storey"]) for row in centres} == set(range(1, 26)),
            "Incomplete floor set",
        )
        for row in centres:
            for a, acc in zip("XY", (sx, sy), strict=True):
                track(
                    "accel_identity_m_s2",
                    float(row[f"absolute_accel_{a}_m_s2"])
                    - float(row[f"relative_accel_{a}_m_s2"])
                    - acc,
                    1.0e-8,
                )
        for n in sorted(nodes):
            vector = [math.fsum(x) for x in zip(*by_node[n], strict=True)]
            mass = nodes[n]["mass_t"]
            result.append(
                {
                    "time_s": t,
                    "node": n,
                    "ends": len(by_node[n]),
                    "ground_load_X_kN": -mass * sx,
                    "ground_load_Y_kN": -mass * sy,
                    **dict(zip(FIELDS, vector, strict=True)),
                    "Fz_minus_gravity_kN": vector[2] - nodes[n]["gravity"][2],
                }
            )
        raw = sample(device, t)
        current = {int(r["element_tag"]): r for r in raw}
        need(len(raw) == 40 and set(current) == set(links), "Incomplete device group")
        for tag, row in current.items():
            e = links[tag]
            need(
                row["source_frame"] == e["source_frame"]
                and row["force_response_type"] == "basicForce"
                and row["device_kind"] == "FVD",
                "Wrong device source or response",
            )
            f, u, v = (
                float(row[k])
                for k in (
                    "signed_force_kN",
                    "relative_displacement_m",
                    "relative_velocity_m_s",
                )
            )
            of, ou, ov = previous[tag]
            track("displacement_increment_m", u - ou - 0.5 * (v + ov) * dt, 1.0e-8)
            work += 0.5 * (f + of) * (u - ou)
            previous[tag] = f, u, v
        (en,) = sample(energy, t)
        track("all_links_work_kJ", work - float(en["device_kJ"]), 1.0e-6)
        for n, tag in sorted(monitored):
            e = links[tag]
            which = e["nodes"].index(n)
            q = previous[tag][0]
            vector = projected(e["direction"], q, which)
            measured = [float(actions[n, tag][k]) for k in FIELDS]
            df, dm = check_projection(vector, measured)
            track("projection_kN", df, 1.0e-8)
            track("link_end_moment_kNm", dm, 1.0e-8)
            projections.append(
                {
                    "time_s": t,
                    "node": n,
                    "tag": tag,
                    "source_frame": e["source_frame"],
                    "end": "ij"[which],
                    "basic_kN": q,
                    **{
                        "projected_" + k: v
                        for k, v in zip(FIELDS[:3], vector[:3], strict=True)
                    },
                    **dict(zip(FIELDS, measured, strict=True)),
                    "error_kN": df,
                }
            )
    need(all(next(s, None) is None for s in streams), "Unexpected extra recorder group")
    summary = []
    for n, meta in sorted(nodes.items()):
        history = [r for r in result if r["node"] == n]
        summary.append(
            {
                "node": n,
                **dict(zip(("x_m", "y_m", "z_m"), meta["xyz_m"], strict=True)),
                "diaphragm_storey": meta["floor"],
                "mass_t": meta["mass_t"],
                "gravity_kN": meta["gravity"][2],
                "ends": history[0]["ends"],
                "FVD_ends": sum(key[0] == n for key in monitored),
                **{"max_abs_" + k: max(abs(r[k]) for r in history) for k in FIELDS},
            }
        )
    dest = (
        (
            folder.parent
            if folder.parent.name in {"PeakPair", "FallbackPair"}
            else folder.parent.parent
        )
        / "End_Transfer"
        / f"{folder.name}_{len(steps):06d}"
    )
    dest.mkdir(parents=True, exist_ok=False)
    write(dest / "Joint_Sums.csv", result)
    write(dest / "Joint_Summary.csv", summary)
    write(dest / "Projected_FVD.csv", projections)
    report = {
        "orientation": folder.name[:2],
        "through_s": end,
        "committed_steps": len(steps),
        "watched": len(nodes),
        "ends_per_step": len(expected),
        "checked_end_actions": len(expected) * len(steps),
        "projected_actions": len(projections),
        "device_work_kJ": work,
        "max_abs_errors": dict(peak),
        "device_channels": {tag: links[tag] for _, tag in sorted(monitored)},
        "hinge_474_node_tag": hinge,
        "csv_prefixes": receipts,
        "inputs": identity,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "output_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in dest.glob("*.csv")
        },
        "scope": "Global element resisting forces and moments. Joint sums exclude inertia, damping and constraint forces. "
        "No standalone dynamic equilibrium or design qualification.",
    }
    (dest / "Summary.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(dest, end, len(projections), dict(peak))
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="SharedPair/XY or SharedPair/YX")
    cli.add_argument(
        "--through", type=float, help="End of the desired committed prefix in seconds"
    )
    options = cli.parse_args()
    audit(options.folder.resolve(), options.through)
