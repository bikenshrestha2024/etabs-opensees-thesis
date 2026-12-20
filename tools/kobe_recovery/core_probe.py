"""Short independent input checks on the 25-storey core. [REF core_probe.py.md]"""

import argparse
import json
import math
from pathlib import Path
from time import perf_counter

from . import assembly_scan, sequence_inputs, sequence_probe, wall_runtime
from . import m6_joint_equilibrium as eq
from . import m6_joint_trial as joint
from .m6_wall_audit import digest, require


def source(direct, worker):
    from components.model import lintel_beam_hinge as lh

    d = eq.cube_inputs(joint.walls.load_inputs(direct, worker))
    f = direct / "XY"
    m = joint.read(f / "model" / lh.DATA_FILENAME)
    plans = lh.lintel_beam_hinge_plan(
        m,
        "TBI",
        model_dir=f / "model",
        demand_path=f / "M6_Coupling_Research_Demand.json",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    require(
        len(plans) == 100 and len(d["shells"]) == 4250 and len(d["panels"]) == 3000,
        "Wrong core",
    )
    return dict(d, m=m, plans=plans)


def assemble(op, d):
    from components.model import lintel_beam_hinge as lh

    op.wipe()
    op.model("basic", "-ndm", 3, "-ndf", 6)
    wc = {n for e in d["shells"].values() for n in e["nodes"]}
    hn = {n for p in d["plans"].values() for pair in p["header_stations"] for n in pair}
    base = {n for n in wc if abs(d["nodes"][n][2]) < 1.0e-8}
    require(
        (len(wc), len(hn), len(hn - wc), len(base)) == (4662, 900, 300, 37),
        "Changed core nodes",
    )
    for n in sorted(wc | hn):
        op.node(n, *d["nodes"][n])
        if n in base:
            op.fix(n, 1, 1, 1, 1, 1, 1)
        else:
            m = float(d["m"]["nodal_mass"][str(n)])
            require(math.isfinite(m) and m > 0, "Missing core mass")
            op.mass(n, m, m, m, 0.0, 0.0, 0.0)
    props = next(iter(d["shells"].values()))["properties"]
    require(
        all(e["properties"] == props for e in d["shells"].values()),
        "Nonuniform wall properties",
    )
    web, parts = joint.walls.sections(
        op, props, d["peer"], d["assignment"], "fitted", d["panels"]
    )
    for tag, e in d["shells"].items():
        op.element("ShellMITC4", tag, *e["nodes"], parts.get(tag, web))
    _, labels = lh.build_lintel_beam_hinges(op, d["m"], d["plans"])
    free = sorted(set(op.getNodeTags()) - base)
    require(
        len(free) == 5025 and len(labels) == 900 and set(op.getFixedNodes()) == base,
        "Changed restraints or openings",
    )
    op.timeSeries("Linear", 1)
    op.pattern("Plain", 1, 1)
    for n in sorted((wc | hn) - base):
        op.load(n, *joint.gravity(d, n))
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test(eq.DUAL, eq.DX, eq.MIXED, 64, 0)
    op.algorithm("Newton")
    op.integrator("LoadControl", 0.2)
    op.analysis("Static")
    require(op.analyze(5) == 0, "Local core gravity rejected")
    op.loadConst("-time", 0.0)
    op.wipeAnalysis()
    return free


def bounds(case):
    peak = max(
        range(case.steps + 1), key=lambda k: math.hypot(case.x_g[k], case.y_g[k])
    )
    start = max(0, min(peak - 2, case.steps - 4))
    require(start + 4 <= case.steps and start < peak, "No valid peak interval")
    return start, peak, start + 4


def verify(op, scan, free, r):
    scan.capture(op)
    op.reactions("-dynamic")
    scan.verify(op)
    for n in free:
        values = op.nodeReaction(n)
        require(
            len(values) == 6 and all(map(math.isfinite, values)),
            "Invalid nodal reaction",
        )
        for k, v in enumerate(values):
            name = "force_kN" if k < 3 else "moment_kNm"
            if abs(v) > r[name]:
                r[name] = abs(v)
                r[name + "_peak"] = [n, k + 1, op.getTime(), v]
    require(
        r["force_kN"] <= 1e-4 and r["moment_kNm"] <= 1e-3, "Core equilibrium review"
    )


def experiment(op, d, case, folder, model):
    start, peak, end = bounds(case)
    folder.mkdir()
    tick = perf_counter()
    op.logFile(str((folder / "Native.log").resolve()), "-noEcho")
    r = {
        "scope": "isolated_core_peak",
        "input": case.metadata(),
        "runtime": wall_runtime.identity(),
        "first_knot": start,
        "peak_knot": peak,
        "last_knot": end,
        "verified_steps": 0,
        "status": "INCOMPLETE",
        "force_kN": 0.0,
        "moment_kNm": 0.0,
        "model_sha256": digest(model / joint.walls.wa.MODEL),
        "driver_sha256": digest(Path(__file__)),
    }
    try:
        free = assemble(op, d)
        scan = assembly_scan.AssemblyScan(folder)
        scan.bind(op, model)
        verify(op, scan, free, r)
        sequence_probe.install(op, case, start, end, False)
        for k in range(start + 1, end + 1):
            require(op.analyze(1, case.dt_s) == 0, f"Rejected knot {k}")
            eq.accepted_norms(op.testNorm(), op.testIter(), True)
            require(abs(op.getTime() - (k - start) * case.dt_s) < 1.0e-8, "Wrong clock")
            for i, g in enumerate((case.x_g[k], case.y_g[k]), 11):
                require(
                    abs(op.getLoadFactor(i) - 9.81 * g) < 1.0e-7, "Wrong acceleration"
                )
            verify(op, scan, free, r)
            r["verified_steps"] += 1
        r["status"] = "CORE_CHECK_COMPLETE"
    except Exception as error:
        r["failure"] = str(error)
        raise
    finally:
        r["elapsed_s"] = perf_counter() - tick
        (folder / "Report.json").write_text(json.dumps(r, indent=2, allow_nan=False))
        op.wipe()
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("direct", "worker-repo", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("indices", nargs="+", type=int, choices=range(16))
    a = parser.parse_args()
    cases = sequence_inputs.load_cases()
    require(
        len(cases) == 16
        and len(set(a.indices)) == len(a.indices)
        and wall_runtime.identity(),
        "Invalid core test",
    )
    op = joint.walls.native()
    d = source(a.direct, a.worker_repo)
    a.out.mkdir(exist_ok=True, parents=True)
    for index in a.indices:
        c = cases[index]
        r = experiment(
            op, d, c, a.out / f"{index:02d}_{c.orientation}", a.direct / "XY"
        )
        print(index, c.event, r["status"], round(r["elapsed_s"], 2), flush=True)


if __name__ == "__main__":
    main()
