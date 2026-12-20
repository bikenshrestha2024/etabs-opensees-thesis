"""Signed local thin-plate sensitivity at the M6 shared header seats.

Run in a dedicated Python process. Only this process's small domains are wiped.
[REF components/model/assembly.py _add_thin_floor_panel]
[REF components/nonlinear_time_history/failure_evidence.py _last_iterate_correction]
[REF m6_opening_trial.py wrench]
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from .m6_end_transfer import FIELDS, need
    from .m6_opening_trial import wrench
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from m6_end_transfer import FIELDS, need
    from m6_opening_trial import wrench

TOL = 1e-8
CASES = {24706: (11578, 0), 23446: (8806, 1), 23465: (9560, 1), 23408: (7286, None)}
DOFS = (3, 4, 5)


def midpoint(values, a, b, axis):
    """Cubic Hermite midpoint on a unit edge ordered along positive X or Y."""
    rot, sign = (5, -1) if axis == 0 else (4, 1)
    normal = 9 - rot
    w0, w1 = (values.get((n, 3), 0.0) for n in (a, b))
    s0, s1 = (sign * values.get((n, rot), 0.0) for n in (a, b))
    return {
        3: (w0 + w1) * 0.5 + (s0 - s1) / 8,
        rot: sign * (1.5 * (w1 - w0) - (s0 + s1) / 4),
        normal: 0.5 * sum(values.get((n, normal), 0.0) for n in (a, b)),
    }


def resultant(xyz, actions, origin):
    transported = [wrench(xyz[n], v, origin) for n, v in actions.items()]
    return [math.fsum(column) for column in zip(*transported, strict=True)]


def patch(center, seat, panels, nodes):
    tags = {n for _, e in panels for n in e["nodes"]}
    need(
        len(tags) == 7 and seat in tags and len(panels) == 3, "Unexpected corner patch"
    )
    xyz = {n: nodes[str(n)] for n in sorted(tags)}
    origin = xyz[center]
    grid = {}
    determinants = []
    for n, (x, y, z) in xyz.items():
        key = (round(2 * (x - origin[0])), round(2 * (y - origin[1])))
        need(
            math.dist(
                (x, y, z),
                (origin[0] + 0.5 * key[0], origin[1] + 0.5 * key[1], origin[2]),
            )
            < 1e-8
            and max(map(abs, key)) <= 1
            and key not in grid,
            "Unexpected grid",
        )
        grid[key] = n
    for _, e in panels:
        need(
            e["category"] == "FLOOR" and e["properties"] == panels[0][1]["properties"],
            "Inconsistent slab properties",
        )
        pts = [xyz[n] for n in e["nodes"]]
        for i, (x, y, _) in enumerate(pts):
            u, v = pts[(i + 1) % 4], pts[i - 1]
            determinants.append(((u[0] - x) * (v[1] - y) - (u[1] - y) * (v[0] - x)) / 4)
    need(
        min(determinants) > 0 and abs(sum(determinants) - 1) < 1e-8,
        "Invalid quad Jacobian or area",
    )
    corners = [grid[x, y] for x in (-1, 1) for y in (-1, 1)]
    need(seat in corners, "Seat must be a corner")
    extra = {}
    for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        if (x, y) in grid:
            continue
        n = 9900001 + len(extra)
        grid[x, y] = n
        xyz[n] = [origin[0] + 0.5 * x, origin[1] + 0.5 * y, origin[2]]
        extra[n] = (
            (grid[-1, y], grid[1, y], 0) if x == 0 else (grid[x, -1], grid[x, 1], 1)
        )
    regular = {
        9800001 + i: [grid[x, y], grid[x + 1, y], grid[x + 1, y + 1], grid[x, y + 1]]
        for i, (x, y) in enumerate(((-1, -1), (0, -1), (0, 0), (-1, 0)))
    }
    return {
        "center": center,
        "seat": seat,
        "xyz": xyz,
        "corners": corners,
        "perimeter": sorted(tags - {center}),
        "extra": extra,
        "regular": regular,
        "actual": {tag: e["nodes"] for tag, e in panels},
        "properties": panels[0][1]["properties"],
        "corner_J_m2": determinants,
        "area_object": panels[0][1]["object"],
    }


def evidence(root):
    folder = root / "Load_Path/SharedPair/XY"
    hashes = {}

    def read(name):
        raw = (folder / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    model = "model/OpenSees_Complete_Model_Data_V118.json"
    data = read(model)
    mapping = read("model/OpenSees_Complete_Element_Map_V118.json")
    trial = read("Thin_Floor_Trial.json")
    scope = read("Native_Assembly_And_Gravity.json")["scope"]
    need(
        scope["model_sha256"] == hashes[model]
        and scope["orientation"] == "XY"
        and scope["layout"] == "M6"
        and scope["header_attachment"] == "SHARED_NODES"
        and trial["element"] == "ShellDKGQ"
        and trial["section"] == "ElasticMembranePlateSection"
        and trial["bending_factor"] == 0.25,
        "Wrong staged model",
    )
    count = Counter()
    found = {c: [] for c in CASES}
    for e in data["shells"]:
        key = "AREA:" + e["object"]
        for center in set(e["nodes"]).intersection(CASES):
            found[center].append((mapping[key][count[key]], e))
        count[key] += 1
    patches = [patch(c, CASES[c][0], rows, data["nodes"]) for c, rows in found.items()]
    events = []
    with gzip.open(folder / "Rejected_Scans.jsonl.gz", "rb") as stream:
        for t in (2.2, 2.42):
            line = next(stream)
            record = json.loads(line)
            scan = record["scan"]
            trace = scan["last_iterate_correction"]
            rows = trace["largest"]
            need(
                abs(scan["analysis_time_s"] - t) < 1e-9
                and scan["return_code"] == -3
                and trace["status"] == "RETAINED_SOLVER_CORRECTION"
                and trace["nonfinite_equations"] == 0
                and len(rows) == 12,
                "Unexpected rejected scan",
            )
            hashes[
                f"Rejected_Scans.jsonl.gz attempt {record['attempt']} decompressed line"
            ] = hashlib.sha256(line).hexdigest()
            events.append(
                {
                    "attempt": record["attempt"],
                    "committed_s": t,
                    "dt_s": scan["attempt_dt_s"],
                    "limit": min(abs(r["correction"]) for r in rows),
                    "largest": rows,
                }
            )
    return {"patches": patches, "events": events, "inputs": hashes, "trial": trial}


def equivalent(reactions, extra):
    """Apply the transpose of the same displacement map to the midpoint reactions."""
    out = {n: list(row) for n, row in reactions.items() if n not in extra}
    for n, edge in extra.items():
        for end in edge[:2]:
            for d in DOFS:
                basis = midpoint({(end, d): 1}, *edge)
                out[end][d - 1] += math.fsum(
                    basis[j] * reactions[n][j - 1] for j in DOFS
                )
    return out


def solve(ops, p, trial, mesh, boundary, imposed):
    from components.model.assembly import _add_thin_floor_panel

    center = p["center"]
    seat = p["seat"]
    panels = p[mesh]
    nodes = sorted({n for group in panels.values() for n in group})
    supports = set(p["corners"] if boundary == "corners" else p["perimeter"])
    values = imposed.copy()
    if mesh == "regular" and boundary == "perimeter":
        for n, edge in p["extra"].items():
            supports.add(n)
            for dof, v in midpoint(values, *edge).items():
                values[n, dof] = v
    need(all(n in supports and d in DOFS for n, d in values), "Invalid boundary motion")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in nodes:
        ops.node(n, *p["xyz"][n])
        mask = [1, 1, 0, 0, 0, 1]
        if n in supports:
            for d in DOFS:
                if not values.get((n, d)):
                    mask[d - 1] = 1
        ops.fix(n, *mask)
        for d in DOFS:
            if values.get((n, d)):
                ops.sp(n, d, values[n, d])
    used = {}
    for tag, ns in panels.items():
        e = {"category": "FLOOR", "nodes": ns, "properties": p["properties"]}
        _add_thin_floor_panel(ops, tag, e, used, trial)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-12, 12)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    need(ops.analyze(1) == 0 and abs(ops.getTime() - 1) < 1e-12, "Patch failed")
    ops.reactions()
    disps = {n: ops.nodeDisp(n) for n in nodes}
    reactions = {n: ops.nodeReaction(n) for n in nodes}
    generalized = equivalent(
        reactions, p["extra"] if mesh == "regular" and boundary == "perimeter" else {}
    )
    work = math.fsum(disps[n][d - 1] * reactions[n][d - 1] for n in nodes for d in DOFS)
    virtual = math.fsum(v * generalized[n][d - 1] for (n, d), v in imposed.items())
    need(abs(work - virtual) < 1e-12, "Boundary virtual work mismatch")
    errors = []
    ends = []
    totals = {n: [0.0] * 6 for n in nodes}
    for tag, ns in panels.items():
        f = ops.eleForce(tag)
        need(len(f) == 24, "Expected six resisting components at each panel corner")
        panel = {}
        for i, n in enumerate(ns):
            vector = f[6 * i : 6 * i + 6]
            panel[n] = vector
            totals[n] = [a + b for a, b in zip(totals[n], vector, strict=True)]
            ends.append(
                dict(element=tag, node=n, **dict(zip(FIELDS, vector, strict=True)))
            )
        errors.extend(resultant(p["xyz"], panel, p["xyz"][center]))
    joints = []
    for n in nodes:
        rxn = reactions[n]
        for d in DOFS:
            if n in supports:
                need(
                    abs(disps[n][d - 1] - values.get((n, d), 0)) < 1e-12,
                    "Missed target",
                )
            else:
                errors.append(rxn[d - 1])
        errors.extend(a - b for a, b in zip(totals[n], rxn, strict=True))
        joints.append(
            dict(
                node=n,
                controlled=n in supports,
                added=n in p["extra"],
                UZ_m=disps[n][2],
                RX_rad=disps[n][3],
                RY_rad=disps[n][4],
                equivalent_Fz_kN=generalized[n][2] if n in generalized else None,
                equivalent_Mx_kNm=generalized[n][3] if n in generalized else None,
                equivalent_My_kNm=generalized[n][4] if n in generalized else None,
                **dict(zip(FIELDS, rxn, strict=True)),
            )
        )
    errors.extend(resultant(p["xyz"], reactions, p["xyz"][center]))
    errors.extend(resultant(p["xyz"], generalized, p["xyz"][center]))
    need(all(abs(e) < TOL for e in errors), "Force or moment imbalance")
    result = {
        "center_UZ_m": disps[center][2],
        "center_RX_rad": disps[center][3],
        "center_RY_rad": disps[center][4],
        "seat_UZ_m": disps[seat][2],
        "seat_Fz_kN": reactions[seat][2],
        "seat_Mx_kNm": reactions[seat][3],
        "seat_My_kNm": reactions[seat][4],
        "equivalent_seat_Fz_kN": generalized[seat][2],
        "equivalent_seat_Mx_kNm": generalized[seat][3],
        "equivalent_seat_My_kNm": generalized[seat][4],
        "equilibrium_error": max(map(abs, errors)),
    }
    return result, joints, ends


def compare(ops, p, trial, mesh, event, record):
    center = p["center"]
    measured = {
        (q["node"], q["dof"]): r["correction"]
        for r in event["largest"]
        for q in r["node_dofs"]
    }
    known = {
        k: v for k, v in measured.items() if k[0] in p["perimeter"] and k[1] in DOFS
    }
    need((p["seat"], 3) in known and (center, 5) in measured, "Missing observed pair")
    baseline = record("perimeter", "reported", known)
    radius = 0.0
    coefficients = []
    for n in p["perimeter"]:
        for dof in DOFS:
            response, _, _ = solve(ops, p, trial, mesh, "perimeter", {(n, dof): 0.001})
            gain = response["center_RY_rad"] / 0.001
            value = known.get((n, dof))
            if value is None:
                radius += abs(gain) * event["limit"]
            coefficients.append(
                {
                    "center": center,
                    "mesh": mesh,
                    "node": n,
                    "dof": dof,
                    "observed": value,
                    "RY_per_unit": gain,
                }
            )
    predicted = baseline["center_RY_rad"]
    need(
        abs(
            predicted
            - math.fsum((r["observed"] or 0.0) * r["RY_per_unit"] for r in coefficients)
        )
        < 1e-12,
        "Superposition failed",
    )
    observed = measured[center, 5]
    return {
        "center": center,
        "seat": p["seat"],
        "mesh": mesh,
        "attempt": event["attempt"],
        "committed_s": event["committed_s"],
        "boundary_known": len(known),
        "unreported_limit": event["limit"],
        "seat_UZ_m": known[p["seat"], 3],
        "observed_RX_rad": measured[center, 4],
        "observed_RY_rad": observed,
        "observed_RY_per_m": observed / known[p["seat"], 3],
        "predicted_RX_rad": baseline["center_RX_rad"],
        "predicted_RY_rad": predicted,
        "lower_RY_rad": predicted - radius,
        "upper_RY_rad": predicted + radius,
        "within_static_box": abs(predicted - observed) <= radius + 1e-12,
    }, coefficients


def trials(ops, p, data, mesh):
    center = p["center"]
    seat = p["seat"]
    trial = data["trial"]

    def record(boundary, load, values):
        result, joints, ends = solve(ops, p, trial, mesh, boundary, values)
        fields = {
            "center": center,
            "seat": seat,
            "mesh": mesh,
            "boundary": boundary,
            "load": load,
        }
        data["cases"].append({**fields, **result})
        data["joints"].extend({**fields, **r} for r in joints)
        data["ends"].extend({**fields, **r} for r in ends)
        return result

    for boundary in ("corners", "perimeter"):
        i, j = len(data["joints"]), len(data["ends"])
        a = record(boundary, "positive", {(seat, 3): 0.001})
        b = record(boundary, "negative", {(seat, 3): -0.001})
        need(
            all(abs(a[f] + b[f]) < TOL for f in a if f != "equilibrium_error"),
            "Reversal mismatch",
        )
        for rows in (data["joints"][i:], data["ends"][j:]):
            half = len(rows) // 2
            for u, v in zip(rows[:half], rows[half:], strict=True):
                need(
                    u["node"] == v["node"]
                    and all(abs(u[f] + v[f]) < TOL for f in FIELDS),
                    "Signed end action failed to reverse",
                )
        # For a rigid plate dw/dx = -RY and dw/dy = RX.
        control = p["corners"] if boundary == "corners" else p["perimeter"]
        tilt = {}
        for n in control:
            x, y, _ = p["xyz"][n]
            xc, yc, _ = p["xyz"][center]
            tilt[n, 3] = 0.001 + 0.0002 * (y - yc) - 0.0004 * (x - xc)
            tilt[n, 4] = 0.0002
            tilt[n, 5] = 0.0004
        rigid, _, ends = solve(ops, p, trial, mesh, boundary, tilt)
        need(
            abs(rigid["center_UZ_m"] - 0.001) < 1e-12
            and abs(rigid["center_RY_rad"] - 0.0004) < 1e-12
            and abs(rigid["center_RX_rad"] - 0.0002) < 1e-12
            and all(abs(e[f]) < TOL for f in FIELDS for e in ends),
            "Rigid tilt test failed",
        )
    index = CASES[center][1]
    if index is not None:
        comparison, coefficients = compare(
            ops, p, trial, mesh, data["events"][index], record
        )
        data["comparisons"].append(comparison)
        data["coefficients"].extend(coefficients)


def run(root):
    import openseespy.opensees as ops

    data = evidence(root)
    data.update(
        cases=[],
        joints=[],
        ends=[],
        comparisons=[],
        coefficients=[],
        native_version=ops.version(),
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        tolerance=TOL,
        scope="Independent static patches only. The retained correction is a rejected solver iterate. "
        "Unknown boundary values are zero in reported cases and varied independently in the box.",
    )
    try:
        for p in data["patches"]:
            for mesh in ("actual", "regular"):
                trials(ops, p, data, mesh)
    finally:
        ops.wipe()
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="Private M6_Edge_Kobe directory")
    args = cli.parse_args()
    data = run(args.root)
    out = args.root / "Load_Path/Slab"
    out.mkdir(exist_ok=True)
    for k in ("cases", "joints", "ends", "comparisons", "coefficients"):
        rows = data.pop(k)
        dest = out / (k.title() + ".csv")
        with dest.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        data[k] = {
            "rows": len(rows),
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        }
    (out / "Checks.json").write_text(
        json.dumps(data, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Checked", data["cases"]["rows"], "signed trials in", out)


if __name__ == "__main__":
    main()
