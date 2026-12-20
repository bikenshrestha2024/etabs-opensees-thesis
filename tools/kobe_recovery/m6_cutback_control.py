"""Compare full-step Newton budgets and optional isolated M6 accepted-grid replay.

[REF m6_header_control.py.md] [REF m6_direct_trial.py.md]
Only run in a separate process. Each trial wipes its own small native domain.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import struct
from itertools import islice
from pathlib import Path
from time import perf_counter

from . import m6_direct_trial as direct
from . import m6_header_control as header
from .m6_step_compare import digest, require

P = direct.PROFILE
SOURCES = {"576": "XY", "825": "YX", "586": "XY"}
# Rejection index, storey, bay, middle station and leading RY node, Direct XY.
TARGETS = {
    "699": (32, 24, "W37", (16985, 16986, 11922), 24839),
    "700": (33, 23, "W37", (16989, 16990, 11610), 24721),
    "701": (34, 22, "W37", (16993, 16994, 11298), 24603),
    "575": (35, 23, "W22", (16889, 16890, 11654), 24744),
    "586": (38, 12, "W22", (16933, 16934, 8806), 23446),
    "581": (39, 17, "W22", (16913, 16914, 8616), 24036),
    "831": (41, 17, "W42", (17113, 17114, 9370), 24055),
    "835": (42, 13, "W42", (17129, 17130, 9522), 23583),
}


GUARDED_TARGETS = {
    **TARGETS,
    "577": (65, 21, "W22", (16897, 16898, 11030), 24508),
    "578": (66, 20, "W22", (16901, 16902, 8502), 24390),
    "828": (68, 20, "W42", (17101, 17102, 9256), 24409),
    "829": (70, 19, "W42", (17105, 17106, 9294), 24291),
    "580": (71, 18, "W22", (16909, 16910, 8578), 24154),
}


def validate_leaders(path, *, guarded=False):
    end = 71 if guarded else 42
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(islice(csv.DictReader(f), 31, end))
    require(
        [int(r["failure_index"]) for r in rows] == list(range(32, end + 1)),
        "Missing XY rejections",
    )
    targets = GUARDED_TARGETS if guarded else TARGETS
    leaders = {v[0]: v[-1] for v in targets.values()}
    if guarded:
        leaders.update({67: 24409, 69: 24291})
    for index, node in leaders.items():
        r = rows[index - 32]
        half = index in (33, 35, 42, 68, 70)
        require(
            json.loads(r["node_dofs"]) == [{"node": node, "dof": 5}]
            and r["code"] == "-3"
            and r["algorithm"] == ("NewtonLineSearch" if half else "Newton")
            and abs(float(r["dt_s"]) - (0.005 if half else 0.01)) < 1e-10,
            f"Unexpected XY rejection {index}",
        )
    return rows


def targeted_inputs(folder, targets=TARGETS):
    from components.model import lintel_beam_hinge as lh

    # Verify the source, demand, slab properties and the common 586 reference.
    model, _, _, floor, hashes = header.inputs(folder, "586")
    plans = lh.lintel_beam_hinge_plan(
        model,
        "TBI",
        model_dir=folder / "model",
        demand_path=folder / "M6_Coupling_Research_Demand.json",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    for oid, (_, storey, bay, station, center) in targets.items():
        plan = plans[oid]
        x, y, z = model["nodes"][str(station[2])]
        patch = {
            int(n)
            for n, (a, b, c) in model["nodes"].items()
            if abs(a - x) <= 1 and abs(b - y) <= 1 and abs(c - z) < 1e-8
        }
        cells = [
            s
            for s in model["shells"]
            if s["category"] == "FLOOR" and patch.issuperset(s["nodes"])
        ]
        require(
            plan["story"] == f"Story{storey}"
            and plan["bay"] == bay
            and plan["object"] == oid
            and not plan.get("top_edge")
            and tuple(plan["header_stations"][1]) == station
            and abs(z - storey * 3.8) < 1e-8
            and abs(plan["z_top"] - z) < 1e-8
            and len(cells) == 8
            and sum(center in s["nodes"] for s in cells) == 3,
            f"Unexpected shared XY patch {oid}",
        )
        yield oid, (model, plan, cells, floor, hashes)


def state_digest(ops):
    values = header.kinematics(ops)
    require(all(map(math.isfinite, values)), "Nonfinite nodal state")
    return hashlib.sha256(struct.pack(f"<{len(values)}d", *values)).hexdigest()


def preload(ops, model, right, element):
    """Hold the right jamb at zero during a fresh, local source-gravity preload."""
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    loads = []
    for n in sorted(ops.getNodeTags()):
        for pattern in model["gravity"].values():
            if str(n) in pattern:
                load = pattern[str(n)]
                require(
                    len(load) == 6 and all(map(math.isfinite, load)),
                    "Invalid local gravity",
                )
                ops.load(n, *load)
                loads.append(load[2])
    for n in right:
        ops.fix(n, 0, 0, 1, 0, 0, 0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test(P["test"], P["tolerance"], P["max_iterations"], 0)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.1)
    ops.analysis("Static")
    require(
        ops.analyze(10) == 0 and abs(ops.getTime() - 1) < 1e-9, "Local gravity failed"
    )
    ops.loadConst("-time", 0.0)
    ops.wipeAnalysis()
    for n in right:
        ops.remove("sp", n, 3)
    v, u, kt = ops.eleResponse(element, "material", 1, "stressStrainTangent")
    gravity = math.fsum(loads)
    require(
        gravity < 0 and all(map(math.isfinite, (v, u, kt))), "Invalid local preload"
    )
    return {
        "gravity_kN": gravity,
        "shear_kN": v,
        "slip_m": u,
        "tangent_kN_m": kt,
        "work_kJ": 0.0,
        "state": state_digest(ops),
    }


def accepted_grid(attempts, count=160):
    """Validate dyadic alignment and complete coverage using integer ticks."""
    width = 2 ** P["max_depth"]
    grid = [[] for _ in range(count)]
    tick = 0
    for a in attempts:
        if a["code"]:
            continue
        d = a["depth"]
        require(0 <= d <= P["max_depth"], "Invalid replay depth")
        size = width >> d
        require(
            tick < count * width
            and tick % size == 0
            and abs(a["start_s"] - tick / width * P["dt_s"]) < 1e-9
            and a["dt_s"] == P["dt_s"] / 2**d
            and a["algorithm"] == ("NewtonLineSearch" if d else "Newton"),
            "Unexpected accepted grid",
        )
        grid[tick // width].append(d)
        tick += size
    require(tick == count * width, "Incomplete accepted grid")
    return grid


def budget(early, depth, *, guarded=False):
    limit = direct.GUARDED_LIMIT if guarded else direct.FULL_STEP_LIMIT
    return limit if early and depth == 0 else P["max_iterations"]


def configure(ops):
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test(P["test"], P["tolerance"], P["max_iterations"], 0)
    ops.algorithm(P["algorithm"])
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")


def attempt(ops, early, depth, algorithm, *, guarded=False):
    dt = P["dt_s"] / 2**depth
    limit = budget(early, depth, guarded=guarded)
    before, state = ops.getTime(), header.kinematics(ops)
    start = perf_counter()
    ops.test(P["test"], P["tolerance"], limit, 0)
    ops.algorithm(algorithm)
    code = ops.analyze(1, dt)
    elapsed = perf_counter() - start
    counter = int(ops.testIter())
    # Native 3.8.0 can report limit + 1 when the test exhausted its budget.
    norms = list(ops.testNorm()[: min(counter, limit)])
    require(
        norms and all(math.isfinite(n) and n >= 0 for n in norms),
        "Invalid convergence trace",
    )
    if code:
        require(
            code == -3
            and len(norms) == limit
            and min(norms) > P["tolerance"]
            and abs(ops.getTime() - before) < 1e-9
            and header.kinematics(ops) == state,
            "Unexpected rejection or changed committed state",
        )
        start = perf_counter()
        configure(ops)
        elapsed += perf_counter() - start
    else:
        require(
            0 < counter == len(norms) <= limit
            and norms[-1] <= P["tolerance"]
            and abs(ops.getTime() - before - dt) < 1e-9,
            "Invalid accepted step",
        )
    return {
        "start_s": before,
        "dt_s": dt,
        "depth": depth,
        "algorithm": algorithm,
        "limit": limit,
        "code": code,
        "iterations": len(norms),
        "counter": counter,
        "norms": json.dumps(norms),
        "compute_s": elapsed,
    }


def probe(
    ops, data, smooth, early, *, gravity=False, replay=None, carry=False, guarded=False
):
    if carry and replay is not None:
        raise ValueError("Do not mix replay and online cutbacks")
    left, right, slab, element, i, j = header.build(ops, data, True, False)
    initial = (
        preload(ops, data[0], right, element)
        if gravity
        else {"work_kJ": 0.0, "slip_m": 0.0, "shear_kN": 0.0, "gravity_kN": 0.0}
    )
    free = set(ops.getNodeTags()).difference(left, right)
    path = header.commands(0.005, 40, smooth)
    dt = P["dt_s"]
    values = path if smooth else path[::40]
    ops.timeSeries(
        "Path", 1, "-dt", dt if smooth else 0.4, "-values", *values, "-useLast"
    )
    ops.pattern("Plain", 1, 1)
    for n in right:
        ops.sp(n, 3, 1.0)
    configure(ops)
    attempts, records = [], []

    def record(k):
        t = ops.getTime()
        f = min(1.0, max(0.0, t / dt - (k - 1)))
        target = path[k - 1] + f * (path[k] - path[k - 1])
        v, u, tangent = ops.eleResponse(element, "material", 1, "stressStrainTangent")
        require(
            all(abs(ops.nodeDisp(n, 3) - target) < 1e-10 for n in right)
            and abs(v - ops.eleForce(element)[8]) < 1e-8
            and abs(u - (ops.nodeDisp(j, 3) - ops.nodeDisp(i, 3))) < 1e-11,
            "Imposed motion or endpoint response mismatch",
        )
        ops.reactions("-dynamic")
        rx = {n: ops.nodeReaction(n) for n in ops.getNodeTags()}
        supports = math.fsum(rx[n][2] for n in (*left, *right))
        inertia = math.fsum(ops.nodeMass(n, 3) * ops.nodeAccel(n, 3) for n in free)
        force = max(
            abs(rx[n][d]) for n in free for d in range(3) if n not in slab or d == 2
        )
        moment = max(
            abs(rx[n][d]) for n in free for d in range(3, 6) if n not in slab or d != 5
        )
        prev = records[-1] if records else initial
        work = prev["work_kJ"] + 0.5 * (v + prev["shear_kN"]) * (u - prev["slip_m"])
        row = {
            "time_s": t,
            "dt_s": attempts[-1]["dt_s"],
            "right_UZ_m": ops.nodeDisp(right[0], 3),
            "shear_kN": v,
            "slip_m": u,
            "tangent_kN_m": tangent,
            "work_kJ": work,
            "free_kN": force,
            "free_kNm": moment,
            "balance_kN": supports + initial["gravity_kN"] - inertia,
        }
        require(all(map(math.isfinite, row.values())), "Nonfinite component history")
        if gravity:
            row["state"] = state_digest(ops)
        records.append(row)

    def advance(k, depth):
        algorithms = (P["algorithm"],) if depth == 0 else ("NewtonLineSearch",)
        if depth == P["max_depth"]:
            algorithms += ("Newton", "KrylovNewton", "ModifiedNewton")
        for algorithm in algorithms:
            a = attempt(ops, early, depth, algorithm, guarded=guarded)
            attempts.append(a)
            if not a["code"]:
                record(k)
                return
        require(depth < P["max_depth"], "Cutback depth exhausted")
        advance(k, depth + 1)
        advance(k, depth + 1)

    start = perf_counter()
    split_next = False
    for k in range(1, len(path)):
        if replay is None:
            previous = len(records)
            if carry and split_next:
                advance(k, 1)
                advance(k, 1)
                split_next = len(records) - previous > 2
            else:
                advance(k, 0)
                split_next = len(records) - previous > 1
        else:
            for depth in replay[k - 1]:
                a = attempt(
                    ops,
                    early and guarded,
                    depth,
                    "NewtonLineSearch" if depth else "Newton",
                    guarded=guarded,
                )
                require(not a["code"], "Rejected replay step")
                attempts.append(a)
                record(k)
        require(abs(ops.getTime() - k * dt) < 1e-9, "Changed nominal time grid")
    return records, attempts, perf_counter() - start, initial


def summarize(records, attempts, elapsed):
    failed = [a for a in attempts if a["code"]]
    return dict(
        accepted=len(records),
        rejected=len(failed),
        iterations=sum(a["iterations"] for a in attempts),
        rejected_iterations=sum(a["iterations"] for a in failed),
        compute_s=math.fsum(a["compute_s"] for a in attempts),
        elapsed_s=elapsed,
        work_kJ=records[-1]["work_kJ"],
        **{
            f"peak_{k}": max(abs(r[k]) for r in records)
            for k in ("shear_kN", "slip_m", "free_kN", "free_kNm", "balance_kN")
        },
    )


def policies_for(targeted, guarded, guarded_reuse):
    if guarded_reuse:
        return ("guarded", "replay")
    policies = ("direct", "guarded" if guarded else "early")
    if targeted and not guarded:
        policies += ("replay",)
    return policies


def totals(rows, repeats, targeted, *, guarded=False, guarded_reuse=False):
    result = {}
    policies = policies_for(targeted, guarded, guarded_reuse)
    for policy in policies:
        runs = [
            [r for r in rows if r["policy"] == policy and r["run"] == run]
            for run in range(repeats)
        ]
        targets = GUARDED_TARGETS if guarded else TARGETS
        expected = 2 * len(targets if targeted else SOURCES)
        require(all(len(run) == expected for run in runs), "Incomplete suite")
        out = {}
        for key in ("accepted", "rejected", "iterations", "rejected_iterations"):
            counts = {sum(r[key] for r in run) for run in runs}
            require(len(counts) == 1, "Nonrepeatable iteration counts")
            out[key] = counts.pop()
        for key in ("compute_s", "elapsed_s"):
            values = [math.fsum(r[key] for r in run) for run in runs]
            out[key] = {"values": values, "median": statistics.median(values)}
        result[policy] = out
    return result


def save(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def benchmark(
    ops, source, output, repeats, *, targeted=False, guarded=False, guarded_reuse=False
):
    guarded = guarded or guarded_reuse
    targeted = targeted or guarded
    targets = GUARDED_TARGETS if guarded else TARGETS
    require(1 <= repeats <= 12, "Use 1 to 12 paired runs")
    require(
        P["dt_s"] == 0.01
        and P["algorithm"] == "Newton"
        and P["test"] == "NormDispIncr"
        and P["tolerance"] == 1e-7
        and P["max_iterations"] == 24
        and P["max_depth"] == 7
        and P["adaptive_halving"] is True
        and P["forced_microsteps"] is False
        and direct.FULL_STEP_LIMIT == 8
        and direct.GUARDED_LIMIT == 10,
        "Changed Direct profile",
    )
    require(
        all(
            not output.resolve().is_relative_to((source / axis).resolve())
            for axis in ("XY", "YX")
        ),
        "Keep the output outside both input orientations",
    )
    output.mkdir(parents=True, exist_ok=False)
    summary, histories, journal, hashes = [], [], [], {}
    leaders = (
        validate_leaders(source / "XY" / "Rejected_Iterations.csv", guarded=guarded)
        if targeted
        else []
    )
    datasets = (
        targeted_inputs(source / "XY", targets)
        if targeted
        else ((oid, header.inputs(source / axis, oid)) for oid, axis in SOURCES.items())
    )
    preloads = {}
    for oid, data in datasets:
        hashes[oid] = data[-1]
        for smooth in (False, True):
            reference = None
            grid = None
            for run in range(repeats):
                methods = policies_for(targeted, guarded, guarded_reuse)
                for method in reversed(methods) if run % 2 else methods:
                    meta = {
                        "object": oid,
                        "smooth": smooth,
                        "run": run,
                        "policy": method,
                    }
                    records, attempts, elapsed, initial = probe(
                        ops,
                        data,
                        smooth,
                        method in ("early", "guarded") or guarded_reuse,
                        guarded=guarded,
                        gravity=targeted,
                        replay=grid if method == "replay" else None,
                    )
                    require(
                        preloads.setdefault(oid, initial) == initial, "Changed preload"
                    )
                    # Compare the entire common trace even for the curtailed failures.
                    signature = [
                        (
                            a["start_s"],
                            a["dt_s"],
                            a["algorithm"],
                            a["code"],
                            json.loads(a["norms"])[
                                : budget(True, a["depth"], guarded=guarded)
                            ],
                        )
                        for a in attempts
                    ]
                    if reference is None:
                        reference = records, signature
                        if targeted:
                            grid = accepted_grid(attempts)
                    if guarded_reuse:
                        require(
                            accepted_grid(attempts) == grid
                            and all(
                                a["limit"] == budget(True, a["depth"], guarded=True)
                                for a in attempts
                            ),
                            f"Changed guarded grid or iteration limits at {meta}",
                        )
                    expected = reference[1]
                    if method == "replay":
                        expected = [item for item in expected if item[3] == 0]
                    require(
                        reference[0] == records and expected == signature,
                        f"Changed history at {meta}",
                    )
                    summary.append({**meta, **summarize(records, attempts, elapsed)})
                    histories.extend({**meta, **r} for r in records)
                    journal.extend({**meta, **a} for a in attempts)
        del data
    results = {
        "scope": "Isolated synthetic controls only",
        "native": ops.version(),
        "inputs": hashes,
        "profile": P,
        "full_step_max_iterations": budget(True, 0, guarded=guarded),
        "repeats": repeats,
        "identical_recorded_histories": True,
        "totals": totals(
            summary, repeats, targeted, guarded=guarded, guarded_reuse=guarded_reuse
        ),
    }
    if targeted:
        results.update(preloads=preloads, xy_rejections=leaders, targets=targets)
    if guarded_reuse:
        results.update(
            grid_source="First guarded 10/24 pass per opening and motion",
            identical_accepted_grids=True,
            identical_accepted_norms=True,
        )
    for name, rows in (
        ("Summary", summary),
        ("Accepted", histories),
        ("Attempts", journal),
    ):
        save(output / f"{name}.csv", rows)
    results["files"] = {p.name: digest(p) for p in output.glob("*.csv")}
    results["scripts"] = {
        p.name: digest(p)
        for p in (Path(__file__), Path(header.__file__), Path(direct.__file__))
    }
    with (output / "Results.json").open("x", encoding="utf-8") as stream:
        json.dump(results, stream, indent=2, allow_nan=False)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path, help="Direct folder containing XY and YX")
    parser.add_argument("output", type=Path, help="New private output folder")
    parser.add_argument("--repeats", type=int, default=6)
    cases = parser.add_mutually_exclusive_group()
    cases.add_argument(
        "--guarded-reuse",
        action="store_true",
        help="Compare 10/24 adaptive and 10/24 accepted-grid replay over thirteen XY openings",
    )
    cases.add_argument(
        "--guarded-xy",
        action="store_true",
        help="Compare 24/24 and 10/24 at thirteen XY openings through rejection 71",
    )
    cases.add_argument(
        "--xy-32-42",
        action="store_true",
        help="Run the eight XY RY targets including local gravity and accepted-grid replay",
    )
    args = parser.parse_args()
    import openseespy.opensees as ops

    try:
        result = benchmark(
            ops,
            args.direct,
            args.output,
            args.repeats,
            targeted=args.xy_32_42,
            guarded=args.guarded_xy,
            guarded_reuse=args.guarded_reuse,
        )
        print(json.dumps(result["totals"], indent=2))
    finally:
        ops.wipe()


if __name__ == "__main__":
    main()
