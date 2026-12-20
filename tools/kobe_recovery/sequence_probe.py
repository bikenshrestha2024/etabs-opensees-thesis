"""Two bounded spatial diagnostics for the registered motion suite.

[REF sequence_probe.py.md] Neither domain represents a whole tower.
"""

import argparse
import json
import math
from pathlib import Path
from time import perf_counter

from . import m6_joint_inertia as inertia
from . import m6_joint_reform as reform
from . import sequence_inputs, wall_runtime
from .m6_wall_audit import digest, require


def extent(case, patch):
    """Return inclusive source indices. A valid run needs at least one interval."""
    require(case.steps > 0 and 0 < case.dt_s < math.inf, "Invalid common motion clock")
    if patch:
        return 0, case.steps
    peak = max(
        range(case.steps + 1), key=lambda k: math.hypot(case.x_g[k], case.y_g[k])
    )
    radius = round(0.10 / case.dt_s)
    require(radius > 0, "Empty peak window")
    return max(0, peak - radius), min(case.steps, peak + radius)


def panel(op, d):
    """Isolate the actual four wall elements sharing 3967 and their source nodal masses."""
    op.wipe()
    op.model("basic", "-ndm", 3, "-ndf", 6)
    tags = reform.ADJACENT
    nodes = sorted({n for t in tags for n in d["shells"][t]["nodes"]})
    low = min(d["nodes"][n][2] for n in nodes)
    base = []
    for n in nodes:
        op.node(n, *d["nodes"][n])
        if abs(d["nodes"][n][2] - low) < 1e-8:
            base.append(n)
            op.fix(n, 1, 1, 1, 1, 1, 1)
    require(
        len(nodes) == 9
        and len(base) == 3
        and reform.NODE not in base
        and all(reform.NODE in d["shells"][tag]["nodes"] for tag in tags),
        "Different patch",
    )
    props = d["shells"][tags[0]]["properties"]
    web, parts = inertia.joint.walls.sections(
        op,
        props,
        d["peer"],
        d["assignment"],
        "fitted",
        {t: d["panels"][t] for t in tags if t in d["panels"]},
    )
    for t in tags:
        op.element("ShellMITC4", t, *d["shells"][t]["nodes"], parts.get(t, web))
    op.timeSeries("Linear", 1)
    op.pattern("Plain", 1, 1)
    for n in set(nodes) - set(base):
        op.load(n, *inertia.joint.gravity(d, n))
    return base, tags, None


def assembly(op, d, patch):
    if patch:
        base, tags, springs = panel(op, d)
    else:
        base, top, hinges, _ = inertia.joint.assemble(op, d, "fitted", 1.0)
        tags = tuple(sorted(d["shells"]))
        springs = dict(zip(inertia.joint.OPENINGS, hinges, strict=True))
        for n in top:
            for direction in (1, 2, 6):
                op.remove("sp", n, direction)
    free = set(op.getNodeTags()) - set(base)
    require(reform.NODE in free, "Missing free node 3967")
    for n in sorted(free):
        m = float(d["m"]["nodal_mass"].get(str(n), 0.0))
        require(
            math.isfinite(m) and (m > 0 or (m == 0 and n in (25038, 25039))),
            "Missing or invalid mass",
        )
        op.mass(n, m, m, m, 0.0, 0.0, 0.0)
        require(tuple(op.nodeMass(n)) == (m, m, m, 0.0, 0.0, 0.0), "Changed mass")
    require(set(base) == set(op.getFixedNodes()), "Unexpected restraints")
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("BandGeneral" if patch else "UmfPack")
    op.test(inertia.eq.DUAL, inertia.eq.DX, inertia.eq.MIXED, inertia.eq.speed.CAP, 0)
    op.algorithm("Newton")
    op.integrator("LoadControl", 0.2)
    op.analysis("Static")
    require(op.analyze(5) == 0, "Preload rejected")
    op.loadConst("-time", 0.0)
    op.wipeAnalysis()
    return tags, springs, free


def install(op, case, start, end, patch):
    for tag, samples in enumerate((case.x_g, case.y_g), 11):
        op.timeSeries(
            "Path",
            tag,
            "-dt",
            case.dt_s,
            "-values",
            *samples[start : end + 1],
            "-factor",
            9.81,
            "-useLast",
        )
        op.pattern("UniformExcitation", tag, tag - 10, "-accel", tag)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("BandGeneral" if patch else "UmfPack")
    op.test(inertia.eq.DUAL, inertia.eq.DX, inertia.eq.MIXED, inertia.eq.speed.CAP, 0)
    op.algorithm("Newton")
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")


def experiment(op, d, case, out, patch, *, model_sha256=None):
    from .wall_scan import WallScan

    start, end = extent(case, patch)
    out.mkdir()
    op.logFile(str((out / "Native.log").resolve()), "-noEcho")
    result = {
        "input": case.metadata(),
        "first_knot": start,
        "last_knot": end,
        "runtime": wall_runtime.identity(),
        "model_sha256": model_sha256,
        "driver_sha256": digest(Path(__file__)),
        "status": "INCOMPLETE",
        "verified_steps": 0,
        "scope": "node_3967_patch" if patch else "local_peak_window",
        "force_kN": 0.0,
        "moment_kNm": 0.0,
        "peak_displacement_m": 0.0,
        "jump_kPa": 0.0,
        "changed_layers": 0,
    }
    tick = perf_counter()
    try:
        tags, springs, free = assembly(op, d, patch)
        require(bool(springs) != patch, "Wrong coupling scope")
        scan = WallScan(op, out, tags=tags)
        if springs:
            from . import coupling_scan as cs

            groups = cs.inventory(op, springs)
        install(op, case, start, end, patch)
        for k in range(start + 1, end + 1):
            code = op.analyze(1, case.dt_s)
            if code:
                result.update(status="REJECTED", failed_knot=k, code=code)
                break
            inertia.eq.accepted_norms(op.testNorm(), op.testIter(), True)
            require(
                abs(op.getTime() - (k - start) * case.dt_s) < 1e-8,
                "Changed sample clock",
            )
            for tag, expected in ((11, case.x_g[k]), (12, case.y_g[k])):
                require(
                    abs(op.getLoadFactor(tag) - 9.81 * expected) < 1.0e-7,
                    "Changed acceleration",
                )
            scan.capture(op)
            if springs:
                old = cs.capture(op, groups)
            op.reactions("-dynamic")
            wall = scan.verify(op)
            result["jump_kPa"] = max(result["jump_kPa"], wall["max_stress_change_kPa"])
            result["changed_layers"] += wall["changed_vectors"]
            result["wall_nodes"] = wall["wall_nodes"]
            result["vectors"] = wall["vectors"]
            if springs:
                b = cs.compare(old, cs.capture(op, groups))
                result["coupling_nodes"] = b["nodes"]
                result["coupling_elements"] = b["elements"]
                result["coupling_openings"] = b["openings"]
                if not b["balanced"]:
                    result.update(status="COUPLING_REVIEW", failed_knot=k, beam=b)
                    break
            if not wall["passed"]:
                result.update(status="WALL_REVIEW", failed_knot=k)
                break
            for n in free:
                frame = op.nodeReaction(n)
                require(
                    len(frame) == 6 and all(map(math.isfinite, frame)),
                    "Invalid dynamic reaction",
                )
                result["force_kN"] = max(result["force_kN"], *map(abs, frame[:3]))
                result["moment_kNm"] = max(result["moment_kNm"], *map(abs, frame[3:]))
            disp = op.nodeDisp(reform.NODE)
            require(
                len(disp) == 6 and all(map(math.isfinite, disp)),
                "Invalid displacement at node 3967",
            )
            result["peak_displacement_m"] = max(
                result["peak_displacement_m"], *map(abs, disp[:3])
            )
            if result["force_kN"] > 1e-4 or result["moment_kNm"] > 1e-3:
                result.update(status="EQUILIBRIUM_REVIEW", failed_knot=k)
                break
            result["verified_steps"] += 1
        else:
            result["status"] = "LOCAL_CHECK_COMPLETE"
    except Exception as exc:
        result["failure"] = str(exc)
        raise
    finally:
        result["elapsed_s"] = perf_counter() - tick
        (out / "Report.json").write_text(json.dumps(result, indent=2, allow_nan=False))
        op.wipe()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("kind", choices=("patch", "joint"))
    p.add_argument("indices", nargs="+", type=int, choices=range(16))
    a = p.parse_args()
    cases = sequence_inputs.load_cases()
    require(
        len(cases) == 16
        and len(set(a.indices)) == len(a.indices)
        and wall_runtime.identity(),
        "Check isolated runtime or case selection",
    )
    op = inertia.joint.walls.native()
    model_sha256 = digest(a.direct / "XY" / inertia.eq.MODEL)
    d = inertia.eq.cube_inputs(inertia.joint.source(a.direct, a.worker_repo))
    a.out.mkdir(exist_ok=True, parents=True)
    passed = True
    for index in a.indices:
        case = cases[index]
        result = experiment(
            op,
            d,
            case,
            a.out / f"{index:02d}_{case.orientation}",
            a.kind == "patch",
            model_sha256=model_sha256,
        )
        print(
            index,
            case.event,
            result["status"],
            result["verified_steps"],
            round(result["elapsed_s"], 2),
            flush=True,
        )
        passed &= result["status"] == "LOCAL_CHECK_COMPLETE"
    require(passed, "Review partial sequence results")


if __name__ == "__main__":
    main()
