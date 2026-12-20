"""Check all joint equations in the pinned, massless M6 storey 13 cut.

[REF m6_joint_equilibrium.py.md]
[REF m6_joint_trial.py assemble]
[REF m6_joint_speed.py TOL CAP]
"""

import argparse
import csv
import json
import math
from pathlib import Path
from time import perf_counter

from . import m6_joint_speed as speed
from . import m6_joint_trial as joint
from .m6_fitted_kobe import DUAL, check_norms
from .m6_wall_audit import LOCK, MODEL, digest, require

ORIGIN = (9.0, 9.0, joint.LOW)
AXES = ("x", "y", "z")
DX = 1e-8
MIXED = 1e-5
CHECKS = (
    *speed.BALANCE,
    "node_force_kN",
    "node_moment_kNm",
    "end_check_kN",
    "end_check_kNm",
    *(f"cut_{a}_kN" for a in AXES),
    *(f"cut_{a}_kNm" for a in AXES),
)


def _cross(a, b):
    x, y, z = a
    i, j, k = b
    return y * k - z * j, z * i - x * k, x * j - y * i


def resultant(position, vector):
    """Translate a signed global nodal wrench to one common pole (kN, m)."""
    x, y, z = _cross(position, vector[:3])
    return (*vector[:3], x + vector[3], y + vector[4], z + vector[5])


def geometric(span, delta, force_j, kind):
    """Moment transported by end motion, in kN m, for this cut's two member models."""
    if kind == "ForceBeamColumn3d":
        # PDelta uses the projection along the undeformed chord. No end offsets.
        factor = math.sumprod(span, force_j) / math.sumprod(span, span)
        force_j = tuple(v * factor for v in span)
    else:
        require(kind == "CorotTruss", "Unsupported geometric term")
    return _cross(delta, force_j)


def balanced(peaks):
    """Check the pre-existing numerical limits separately for forces and moments."""
    return all(abs(peaks[k]) < (1e-3 if k.endswith("kNm") else 1e-4) for k in CHECKS)


def _diff(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


class Cut:
    """Independent end actions for zero nodal mass, zero element density and no Rayleigh damping."""

    def __init__(self, op, data, base, top, hinges):
        self.xyz = {n: tuple(op.nodeCoord(n)) for n in sorted(op.getNodeTags())}
        require(
            len(self.xyz) == 210 and all(not any(op.nodeMass(n)) for n in self.xyz),
            "Changed cut",
        )
        self.positions = {n: _diff(p, ORIGIN) for n, p in self.xyz.items()}
        self.loads = {
            n: (0.0,) * 6 if n in base else joint.gravity(data, n) for n in self.xyz
        }
        self.fixed = {
            n: tuple(n in base or (n in top and k in (0, 1, 5)) for k in range(6))
            for n in self.xyz
        }
        self.members = {e: tuple(op.eleNodes(e)) for e in sorted(op.getEleTags())}
        self.geo = {}
        edges = {}
        for e, nodes in self.members.items():
            kind = op.eleType(e)
            if kind in ("CorotTruss", "ForceBeamColumn3d"):
                i, j = nodes
                self.geo[e] = (i, j, _diff(self.xyz[j], self.xyz[i]), kind)
            if kind == "ElasticTimoshenkoBeam3d":
                edges[nodes] = e
        require(len(edges) == 4 and len(self.geo) == 16, "Changed cut geometry")
        self.beams = {}
        for area, tag in zip(joint.OPENINGS, hinges, strict=True):
            plan = data["plans"][area]
            left, _, right = (row[1] for row in plan["header_stations"])
            i, j = self.members[tag]
            require(
                self.xyz[i] == self.xyz[j] and self.xyz[right][0] > self.xyz[left][0],
                "Changed beam axis",
            )
            self.beams[area] = (
                left,
                right,
                edges[left, i],
                edges[j, right],
                plan["ln_m"],
            )

    def sample(self, op):
        """Call after joint.sample has assembled the dynamic reaction vector."""
        force = {e: op.eleForce(e) for e in self.members}
        disps = {n: op.nodeDisp(n) for n in self.xyz}
        ends = {n: [0.0] * 6 for n in self.xyz}
        for e, nodes in self.members.items():
            v = force[e]
            require(
                len(v) == 6 * len(nodes) and all(map(math.isfinite, v)),
                "Invalid element actions",
            )
            for i, n in enumerate(nodes):
                for k in range(6):
                    ends[n][k] += v[6 * i + k]
        external = []
        mismatch = [0.0, 0.0]
        free = [(0.0, 0, 0)] * 2
        row = {}
        jambs = {n for l, r, *_ in self.beams.values() for n in (l, r)}
        for n, applied in self.loads.items():
            reaction = op.nodeReaction(n)
            loads = list(applied)
            for k, fixed in enumerate(self.fixed[n]):
                net = ends[n][k] - applied[k]
                group = k // 3
                mismatch[group] = max(mismatch[group], abs(net - reaction[k]))
                if fixed:
                    loads[k] += reaction[k]
                else:
                    free[group] = max(free[group], (abs(net), n, k + 1))
                if n in jambs:
                    require(not fixed, "Jamb restraint changed")
                    row[f"n{n}_dof{k + 1}_{'kNm' if group else 'kN'}"] = net
            external.append(resultant(self.positions[n], loads))
        for k, units in enumerate(("kN", "kNm")):
            label = "moment" if k else "force"
            row[f"end_check_{units}"] = mismatch[k]
            row[f"node_{label}_{units}"], row[f"{label}_node"], row[f"{label}_dof"] = (
                free[k]
            )
        cut = [math.fsum(v) for v in zip(*external, strict=True)]
        corrections = [
            geometric(span, _diff(disps[j][:3], disps[i][:3]), force[e][6:9], kind)
            for e, (i, j, span, kind) in self.geo.items()
        ]
        for i, axis in enumerate(AXES):
            geo = math.fsum(x[i] for x in corrections)
            row[f"cut_{axis}_kN"] = cut[i]
            row[f"reference_{axis}_kNm"] = cut[3 + i]
            row[f"geometric_{axis}_kNm"] = geo
            row[f"cut_{axis}_kNm"] = cut[3 + i] + geo
        for area, (l, r, el, er, length) in self.beams.items():
            prefix = f"opening{area}"
            row[prefix + "_extension_mm"] = 1000 * (disps[r][0] - disps[l][0])
            row[prefix + "_chord_mrad"] = 1000 * (disps[r][2] - disps[l][2]) / length
            for side, n, actions in (
                ("left", l, force[el][:6]),
                ("right", r, force[er][6:]),
            ):
                key = prefix + "_" + side
                row[key + "_ry_mrad"] = 1000 * disps[n][4]
                row[key + "_Fx_kN"] = actions[0]
                row[key + "_Fz_kN"] = actions[2]
                row[key + "_My_kNm"] = actions[4]
        require(all(map(math.isfinite, row.values())), "Nonfinite committed balance")
        return row


def replay(advance, extended=False):
    """Retry one failed station with another Krylov restart dimension, from gravity."""
    attempts, previous, schedule = [], [], {}
    for dim in (3, 4, 2, 4, 2) if extended else (3, 4, 2):
        if attempts:
            failed = attempts[-1]["failure"]["step"]
            if schedule.get(failed) == 2:
                break  # No additional cycles at an exhausted station.
            schedule[failed] = dim
        start = perf_counter()
        failure, rows = advance(schedule)
        require(rows[: len(previous)] == previous, "Changed committed prefix")
        attempts.append(
            {
                "alternatives": dict(schedule),
                "failure": failure,
                "elapsed_s": perf_counter() - start,
            }
        )
        if failure is None:
            break
        previous = rows
    return attempts, rows


def accepted_norms(values, count, dual):
    """Check both norms separately in the coupled test and the increment in the control."""
    if dual:
        return check_norms(values, count, speed.CAP, DX, MIXED)
    require(
        0 < count <= speed.CAP and len(values) == speed.CAP, "Invalid increment count"
    )
    value = values[count - 1]
    require(0 <= value <= speed.TOL, "Invalid increment")
    return value, None


def retained(op, xyz, walls):
    """Locate the retained solver vector after rejection. It is outside the history."""
    values = op.printX("-ret")
    owners = {}
    for n in xyz:
        for dof, index in enumerate(op.nodeDOFs(n), 1):
            if index >= 0:
                require(index not in owners, "Shared equation in local cut")
                owners[index] = (n, dof)
    require(owners.keys() == set(range(len(values))), "Incomplete correction map")
    require(all(map(math.isfinite, values)), "Nonfinite retained correction")
    peaks = {}
    for index, (node, dof) in owners.items():
        key = "translation_m" if dof <= 3 else "rotation_rad"
        value = values[index]
        if key in peaks and abs(value) <= abs(peaks[key]["value"]):
            continue
        peaks[key] = {
            "node": node,
            "xyz_m": xyz[node],
            "equation": index,
            "dof": dof,
            "value": value,
            "wall_cells": {
                tag: e["object"] for tag, e in walls.items() if node in e["nodes"]
            },
        }
    return peaks


def run(op, data, wall, dt, drift, dual=False, extended=False):
    """Prescribe a single reversal and rebuild after any failed attempt."""

    def advance(schedule):
        try:
            base, top, hinges, total = joint.assemble(op, data, wall, 1.0)
            joint.setup(op, top, dt, drift)
            args = (op, set(base), set(top), hinges, total, joint.interfaces(op, data))
            cut = Cut(op, data, set(base), set(top), hinges)
            if dual:
                op.test(DUAL, DX, MIXED, speed.CAP, 0)
            else:
                op.test("NormDispIncr", speed.TOL, speed.CAP)
            current = None
            rows = []
            for i in range(round(joint.DURATION / dt) + 1):
                dim = schedule.get(i, 3)
                if dim != current:
                    op.algorithm("KrylovNewton", "-maxDim", dim)
                    current = dim
                if i:
                    code = op.analyze(1, dt)
                    if code:
                        return {
                            "step": i,
                            "target_s": i * dt,
                            "code": code,
                            "counter": op.testIter(),
                            "retained": retained(op, cut.xyz, data["shells"]),
                        }, rows
                count = op.testIter() if i else 0
                norm, rhs = (
                    accepted_norms(op.testNorm(), count, dual) if i else (0.0, None)
                )
                row = joint.sample(*args)
                require(
                    abs(row["t"] - i * dt) < 1e-9
                    and abs(row["dx_mm"] - 1000 * joint.motion(i * dt, drift)[0])
                    < 1e-7,
                    "Bad station",
                )
                rows.append(
                    dict(
                        row,
                        **cut.sample(op),
                        iterations=count,
                        norm=norm,
                        mixed_rhs=rhs,
                        max_dim=dim,
                    )
                )
            return None, rows
        finally:
            op.wipe()

    attempts, rows = replay(advance, extended)
    peaks = joint.describe(rows)
    return {
        "attempts": attempts,
        "wall": wall,
        "dt": dt,
        "drift": drift,
        "accepted_s": rows[-1]["t"],
        "complete": attempts[-1]["failure"] is None,
        "balanced": balanced(peaks["peak_abs"]),
        "response": peaks,
        "elapsed_s": sum(x["elapsed_s"] for x in attempts),
        "signed_work_kNm": {
            k: speed.work(rows, *args) for k, args in speed.WORK.items()
        },
    }, rows


def cube_inputs(data):
    """Use the same base tensile strength in the web and confined matrices."""
    from .m6_cube_wall import cylinder

    card = cylinder(data["assignment"])
    # sections() reads confined compression from the original panel inventory
    # but starts from the peer concrete when setting the tensile strength.
    peer = dict(data["peer"], wall_concrete=card["wall_concrete"])
    return dict(data, assignment=card, peer=peer)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("direct", type=Path)
    p.add_argument("--worker-repo", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument(
        "--dual",
        action="store_true",
        help="Check both increment and mixed residual in OpenSees",
    )
    p.add_argument(
        "--cube",
        action="store_true",
        help="Use M45 cube-grade conversion in the fitted cuts only",
    )
    p.add_argument(
        "--extended",
        action="store_true",
        help="Allow two extra fresh replays for the finer 0.060%% M45 dual trials",
    )
    args = p.parse_args()
    if args.extended and not (args.cube and args.dual):
        p.error("--extended requires --dual --cube")
    op = joint.walls.native()
    require(str(op.version()) == "3.8.0", "Unreviewed solver")
    data = joint.source(args.direct, args.worker_repo)
    fitted = cube_inputs(data) if args.cube else data
    folder = args.out.resolve()
    folder.mkdir(exist_ok=False, parents=True)
    report = {
        "scope": "Local prescribed cycle only. No tower, capacity or calibration claim.",
        "version": op.version(),
        "test": DUAL if args.dual else "NormDispIncr",
        "tol": DX if args.dual else speed.TOL,
        "mixed_rhs": MIXED if args.dual else None,
        "cap": speed.CAP,
        "origin_m": ORIGIN,
        "cube": args.cube,
        "extended": args.extended,
        "fitted_web": fitted["assignment"]["wall_concrete"],
        "model_sha256": digest(args.direct / "XY" / MODEL),
        "wall_audit_sha256": LOCK,
        "driver_sha256": digest(Path(__file__)),
        "joint_sha256": digest(Path(joint.__file__)),
        "wall_sha256": digest(Path(joint.walls.__file__)),
        "speed_sha256": digest(Path(speed.__file__)),
        "device_sha256": digest(args.direct / "XY/Native_Device_Assignment.json"),
        "floor_sha256": digest(args.direct / "XY/Thin_Floor_Trial.json"),
        "results": {},
        "comparison": {},
    }
    if args.cube:
        from . import m6_cube_wall

        report["conversion_sha256"] = digest(Path(m6_cube_wall.__file__))
    cases = (
        ("fit10", "fitted", 0.01, 0.0006),
        ("direct10", "direct", 0.01, 0.0006),
        ("fit5", "fitted", 0.005, 0.0006),
        ("fit2p5", "fitted", 0.0025, 0.0006),
        ("higher10", "fitted", 0.01, 0.001),
        ("higher5", "fitted", 0.005, 0.001),
        ("higher2p5", "fitted", 0.0025, 0.001),
        ("stress10", "fitted", 0.01, 0.003),
        ("stress2p5", "fitted", 0.0025, 0.003),
    )
    with (folder / "History.csv").open("x", newline="", encoding="utf8") as stream:
        writer = None
        for key, wall, dt, drift in cases:
            inputs = data if wall == "direct" else fitted
            extend = args.extended and key in ("fit5", "fit2p5")
            meta, rows = run(op, inputs, wall, dt, drift, args.dual, extend)
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=["case", *rows[0]])
                writer.writeheader()
            writer.writerows(dict(case=key, **row) for row in rows)
            stream.flush()
            report["results"][key] = meta
            print(
                key, meta["accepted_s"], meta["balanced"], meta["elapsed_s"], flush=True
            )
            if key == "fit10":
                baseline = rows
            if key in ("fit5", "fit2p5") and all(
                report["results"][c][k]
                for c in ("fit10", key)
                for k in ("complete", "balanced")
            ):
                report["comparison"][key] = speed.differences(baseline, rows)
    report["history_sha256"] = digest(folder / "History.csv")
    with (folder / "Report.json").open("x", encoding="utf8") as f:
        json.dump(report, f, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()
