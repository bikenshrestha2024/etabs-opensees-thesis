"""Bounded selected-device M6 tower test, both inputs from rest. [REF tower_steps.py.md]"""

import argparse
import csv
import math
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from . import (
    assembly_scan,
    damped_cut,
    nodal_devices,
    nodal_refresh,
    suite_inputs,
    wall_runtime,
)
from . import m6_direct_trial as direct
from . import m6_fitted_sections as sections
from . import nodal_phases as phases
from .m6_joint_equilibrium import DUAL, DX, MIXED, check_norms
from .m6_wall_audit import digest, require

ROOT = Path("Joint_Review/Consistency/NodePhases")


def residual(nodes, refs):
    """Use only independently owned equations, including slave resultants at masters."""
    reactions = {n: row["reaction"] for n, row in nodes.items()}
    masters = phases.diaphragms(nodes, refs, reactions)
    peaks = [0.0, 0.0]
    count = 0
    for n, r in refs.items():
        for k in r["owned"]:
            count += 1
            x = masters.get(n, reactions[n])[k]
            require(math.isfinite(x), "Nonfinite component")
            peaks[k // 3] = max(peaks[k // 3], abs(x))
    return count, peaks


def references(folder, report):
    rows = report["phases"][2]
    path = folder / rows["csv"]
    require(
        rows["csv"] == "3_Building.csv" and digest(path) == rows["csv_sha256"],
        "Changed node map",
    )
    with path.open(newline="") as f:
        return {
            int(r["node"]): {
                "role": r["role"],
                "retained": int(r["retained"] or 0),
                "owned": [i for i, k in enumerate(phases.AXES) if r["eq_" + k]],
            }
            for r in csv.DictReader(f)
        }


def run(axis, receipt, out, *, inverted=False):
    import psutil

    from .layout_native import verify_sections

    require(
        wall_runtime.identity()
        and direct.alongside_ready(
            psutil.virtual_memory().available / 2**30,
            direct.commit_gib(),
            direct.storage_gib(),
        ),
        "Runtime or headroom",
    )
    reference = ROOT / ("InvertedCommon" if inverted else "Selected")
    proof = direct.read(reference / "Report.json")
    schedule = nodal_devices.INVERTED if inverted else nodal_devices.SCHEDULE
    require(
        proof["status"] == "SCREEN_COMPLETE"
        and proof["runtime"] == wall_runtime.identity()
        and proof["schedule_sha256"] == digest(schedule)
        and (proof["selection"]["selected"] == "Inverted") == inverted
        and receipt.parent.name == axis,
        "Incomplete selected preload",
    )
    refs = references(reference, proof)
    tick = perf_counter()
    h, base, demand = direct.load_runtime(Path.cwd())
    op = h.ops
    require(not out.exists(), "Occupied pilot")
    dest = out / "Domain"
    dest.mkdir(parents=True)
    op.logFile(str((out / "Native.log").resolve()), "-noEcho")
    props, materials, coupons = sections.preflight(h, axis, base)
    with sections.fitted(h, props, materials, coupons):
        case, pair, _, total, _, assembly, _, scope, repair, recovered = h.build(
            dest,
            axis,
            target=direct.TARGET,
            layout="M6",
            layout_demand=demand,
            wall_flags=(),
            edge=True,
        )
    direct.same_model(scope, base, axis)
    verify_sections(dest, proof["model_sha256"], coupons)
    chosen = nodal_devices.install(op, out, inverted=inverted)
    require(
        chosen["schedule_sha256"] == proof["schedule_sha256"]
        and (not inverted or chosen == proof["selection"])
        and total == 4094
        and set(refs) == set(op.getNodeTags()),
        "Changed selection",
    )
    print(axis, "gravity", flush=True)
    gravity = h.driver.run_gravity_stage(
        op,
        scope["physical_supports"],
        assembly["applied_vertical_load_kN"],
        model_nodes=op.getNodeTags(),
        nsteps=5,
        adaptive=True,
        support_reaction=recovered,
        diagnostic_path=dest / "Gravity_Failure.json",
    )
    require(
        gravity["gravity_frozen"]
        and op.getTime() == 0
        and abs(
            gravity["support_vertical_reaction_kN"]
            - proof["gravity"]["support_vertical_reaction_kN"]
        )
        < 1e-4,
        "Changed preload",
    )
    h.gravity_check(op, repair)
    masters = [
        r["master_tag"]
        for r in sorted(case.payload["diaphragms"], key=lambda r: r["storey_number"])
    ]
    require(
        len(masters) == 25 and all(refs[n]["role"] == "MASTER" for n in masters),
        "Master inventory",
    )
    op.wipeAnalysis()
    damping = damped_cut.controls(receipt, proof["model_sha256"])
    damped_cut.assign(
        op,
        SimpleNamespace(xyz=refs, members={e: op.eleNodes(e) for e in op.getEleTags()}),
        damping,
    )
    require(len(damping["mass_only"]) == 100, "Unexpected mass-only damping nodes")
    from .layout_screen import DEFAULT_RECORDS

    m = suite_inputs.load_pair(DEFAULT_RECORDS, "Kobe", axis)
    require(
        m.dt_s == 0.01
        and m.duration_s == 40.94
        and (m.x_sha256, m.y_sha256)
        == tuple(pair["source_sha256_" + k] for k in ("AB" if axis == "XY" else "BA")),
        "Motion mismatch",
    )
    for dof, a in enumerate((m.x_m_s2, m.y_m_s2), 1):
        op.timeSeries("Path", 600 + dof, "-dt", m.dt_s, "-values", *a)
        op.pattern("UniformExcitation", 600 + dof, dof, "-accel", 600 + dof)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test(DUAL, DX, MIXED, 24, 0)
    op.algorithm("Newton")
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")
    scan = assembly_scan.AssemblyScan(out)
    scan.bind(op, dest)
    result = {
        "axis": axis,
        "gravity": gravity,
        "damping": damping,
        "selection": chosen,
        "scope": "Three initial steps only",
        "full_record": False,
        "runtime": wall_runtime.identity(),
        "driver": digest(Path(__file__)),
        "motion": pair,
        "rows": [],
        "setup_s": perf_counter() - tick,
    }
    for i in range(1, 4):
        start = perf_counter()
        require(
            op.analyze(1, 0.01) == 0 and abs(op.getTime() - i / 100) < 1e-10,
            "Unfinished initial step",
        )
        elapsed = perf_counter() - start
        dx, rhs = check_norms(op.testNorm(), op.testIter(), 24, DX, MIXED)
        scan.capture(op)
        op.reactions("-dynamic")
        nodes = {
            n: {
                "reaction": op.nodeReaction(n),
                "xyz": op.nodeCoord(n),
                "u": op.nodeDisp(n),
            }
            for n in refs
        }
        scan.verify(op)
        count, peaks = residual(nodes, refs)
        require(
            count == op.systemSize() == 74100 and peaks[0] < 1e-4 and peaks[1] < 1e-3,
            f"Free equations {count} {peaks}",
        )
        device_forces = [
            abs(op.eleResponse(t, "basicForce")[0]) for t in chosen["active_fvd_tags"]
        ]
        require(
            len(device_forces) == 40 and all(map(math.isfinite, device_forces)),
            "Device response",
        )
        row = {
            "t": op.getTime(),
            "force_kN": peaks[0],
            "moment_kNm": peaks[1],
            "iterations": op.testIter(),
            "norm": dx,
            "rhs": rhs,
            "solve_s": elapsed,
            "peak_device_kN": max(device_forces),
        }
        for k, axis_name in enumerate("XY"):
            u = [0.0] + [nodes[n]["u"][k] for n in masters]
            row["roof_" + axis_name + "_mm"] = 1000 * u[-1]
            row["drift_" + axis_name + "_pct"] = (
                100 * max(abs(x - y) for x, y in zip(u[1:], u[:-1], strict=True)) / 3.8
            )
            row["base_" + axis_name + "_kN"] = math.fsum(
                recovered(n, k + 1) for n in scope["physical_supports"]
            )
        result["rows"].append(row)
        phases.save(out / f"Step{i}.json", row)
        print(axis, row["t"], peaks, flush=True)
    raw = {
        "nodes": nodes,
        "elements": {
            e: {
                "kind": op.eleType(e),
                "nodes": op.eleNodes(e),
                "actions": op.eleForce(e),
            }
            for e in op.getEleTags()
        },
    }
    check = out / "Repeat"
    check.mkdir()
    result["refresh"] = nodal_refresh.compare(op, raw, check)
    with (out / "Nodes.csv").open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node", *nodal_refresh.CHANNELS])
        for n, r in nodes.items():
            w.writerow([n, *[r["refresh"][k] for k in nodal_refresh.CHANNELS]])
    result["nodes_sha256"] = digest(out / "Nodes.csv")
    result["elapsed_s"] = perf_counter() - tick
    result["changed"] = any(
        row["changed"] for row in result["refresh"]["channels"].values()
    )
    phases.save(out / "Report.json", result)
    require(not result["changed"], "Inspect same-state changes")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("axis", choices=("XY", "YX"))
    p.add_argument("receipt", type=Path)
    p.add_argument("attempt", type=int, choices=range(1, 100))
    p.add_argument(
        "--inverted",
        action="store_true",
        help="Use the inverted-V preload and schedule",
    )
    a = p.parse_args()
    name = "InvertedCommonDynamic" if a.inverted else "Dynamic"
    run(a.axis, a.receipt, ROOT / f"{name}{a.attempt}" / a.axis, inverted=a.inverted)


if __name__ == "__main__":
    main()
