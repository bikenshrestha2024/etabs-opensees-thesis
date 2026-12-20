"""Separate fixed-cut Newmark replay using recorded story kinematics. Units kN, m, s.

[REF m6_pier_dynamic.py.md and components/nonlinear_time_history/runner_and_gui.py]
Stage next to m6_pier.py. No building solve, material changes or worker controls.
"""

import argparse
import csv
import hashlib
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

RETRY_LIMIT = 64


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def grid(samples, end):
    """Keep every original 10 ms knot. Never extrapolate through missing samples."""
    import numpy as np

    a = np.asarray(samples, dtype=float)
    check(
        np.isfinite(a).all() and (np.diff(a[:, 0]) > 0).all() and (a[0] == 0).all(),
        "History clock or origin",
    )
    ticks = np.rint(100 * a[:, 0])
    out = a[np.abs(ticks / 100 - a[:, 0]) < 1e-9]
    count = round(end * 100)
    check(
        abs(end - count / 100) < 1e-9
        and len(out) == count + 1
        and np.max(abs(out[:, 0] - np.arange(count + 1) / 100)) < 1e-9,
        "Missing input knot",
    )
    return out


def wall_masses(panels, ledger):
    """Isolate the selected walls' translational mass using their self-weight shares."""
    names = {"AREA:" + r["object"] for r in panels}
    weights = defaultdict(float)
    for row in ledger:
        if row["source"] in names and row["pattern"] == "Self Weight":
            weights[row["node"]] += row["downward_kN"]
    expected = math.fsum(
        p["area"] * p["properties"]["weight"] * p["properties"]["thickness"]
        for p in panels
    )
    check(
        abs(math.fsum(weights.values()) - expected) < 1e-6
        and min(weights.values()) > 0,
        "Wall weight mismatch",
    )
    return {n: w / 9.81 for n, w in weights.items()}


def inputs(h, pier, study, folder, level, east, end, *, committed=False):
    case = study / folder
    assembly = h.read(case / "Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    model = case / "model/OpenSees_Complete_Model_Data_V118.json"
    check(
        scope["layout"] == "M6"
        and scope["model_sha256"] == h.digest(model)
        and scope["orientation"] == case.name[:2]
        and scope["builder_sha256"] == h.digest(Path(h.__file__)),
        "Case or builder changed",
    )
    check(
        h.read(case / "Progress.json")["accepted_s"] >= end - 1e-9,
        "Unaccepted endpoint",
    )
    m = h.read(model)
    low, high, panels = pier.cross_section(m, level, east)
    masses = wall_masses(panels, m["load_provenance"])
    cages, zones = h.remap(SimpleNamespace(payload=m))
    xyz = {n: pier.np.array(m["nodes"][str(n)]) for n in sorted(masses)}
    check(set(xyz) == {n for p in panels for n in p["nodes"]}, "Mass node coverage")
    base = [n for n in xyz if abs(xyz[n][2] - low) < 1e-7]
    top = [n for n in xyz if abs(xyz[n][2] - high) < 1e-7]
    check(len(base) == len(top) == (15 if east == "centre" else 11), "Cut geometry")
    check(
        all(g["master_xyz"][:2] == [12.0, 9.0] for g in m["diaphragms"]),
        "Master coordinates",
    )
    mapping = h.read(case / "model/OpenSees_Complete_Element_Map_V118.json")
    assignments = h.read(case / "Confined_Wall_Panels.json")["panel_assignments"]
    tags = {
        tuple(p["nodes"]): t
        for k in {r["object"] for r in panels}
        for p, t in zip(
            [r for r in panels if r["object"] == k], mapping["AREA:" + k], strict=True
        )
    }
    path = study.parent / "Edge_Beams/Gravity/M6/Seismic_Storeys.csv"
    with path.open(encoding="utf-8-sig") as f:
        force = next(r for r in csv.DictReader(f) if int(r["storey"]) == level)
    loads = pier.section_load(panels, xyz, high, force)
    raw = pier.kinematics(case / "Storey_Centre_History.csv", level, end)
    motion = raw if committed else grid(raw, end)
    return SimpleNamespace(
        xyz=xyz,
        committed=committed,
        base=base,
        top=top,
        motion=motion,
        height=high - low,
        masses=masses,
        loads=loads,
        cages=cages,
        zones=zones,
        panels=panels,
        tags=tags,
        assignments=assignments,
        damping=assembly["damping"],
        model=scope["model_sha256"],
        input_sha256=hashlib.sha256(motion.astype("<f8").tobytes()).hexdigest(),
        extra=len(raw) - len(motion),
    )


def assemble(h, pier, d, damped, *, attachment=None):
    """Reproduce the native section assignments. Zero boundary motion during static preload."""
    import numpy as np

    api = h.ops
    api.wipe()
    api.model("basic", "-ndm", 3, "-ndf", 6)
    for n, p in d.xyz.items():
        api.node(n, *p)
        api.mass(n, *([d.masses[n]] * 3), 0.0, 0.0, 0.0)
    for n in d.base:
        api.fix(n, 1, 1, 1, 1, 1, 1)
    peer = h.layered.core.peer_single_source()
    h.layered.core._define_layered_wall(
        h.layered.LayeredSectionTags(), d.panels[0]["properties"], peer
    )
    confined = 0
    for p in d.panels:
        nodes = tuple(p["nodes"])
        tag = d.tags[nodes]
        saved = d.assignments.get(str(tag))
        section = h.layered.WALL_SECTION
        zone = d.zones.get(nodes)
        check(bool(zone) == bool(saved), f"Wrong boundary assignment {tag}")
        if zone:
            section = saved["section_tag"]
            actual = h.confined.section(
                api, section, p["properties"], d.cages[p["object"]], zone, peer
            )
            check(actual == saved, f"Changed FSAM section {tag}")
            confined += 1
        api.element("ShellMITC4", tag, *nodes, section)
    if attachment is None:
        check(confined == 40, "Unexpected confined count")
    else:
        attachment.build(api, d, confined)
    api.timeSeries("Path", 1, "-dt", 1.0, "-values", 0.0, 1.0, "-useLast")
    api.pattern("Plain", 1, 1)
    for n, w in d.loads.items():
        api.load(n, 0.0, 0.0, -w, 0.0, 0.0, 0.0)
    # The first second of the Path is reserved for the five static preload increments.
    series = []
    for i, n in enumerate(d.top):
        x, y, _ = d.xyz[n]
        values = np.asarray(pier.displacement(d.motion, x, y, d.height))
        series.append(values)
        for dof, vec in zip((1, 2, 6), values, strict=True):
            tag = 100 + 10 * i + dof
            if getattr(d, "committed", False):
                api.timeSeries(
                    "Path",
                    tag,
                    "-time",
                    0.0,
                    *(1 + d.motion[:, 0]).tolist(),
                    "-values",
                    0.0,
                    *vec.tolist(),
                    "-useLast",
                )
            else:
                api.timeSeries(
                    "Path",
                    tag,
                    "-dt",
                    0.01,
                    "-values",
                    *([0.0] * 100),
                    *vec.tolist(),
                    "-useLast",
                )
            api.pattern("Plain", tag, tag)
            api.sp(n, dof, 1.0)
    pier.setup(api, "NormDispIncr", 1e-8, "Newton")
    api.integrator("LoadControl", 0.2)
    check(api.analyze(5) == 0 and abs(api.getTime() - 1) < 1e-10, "Preload failed")
    if damped:
        check(
            d.damping["method"] == "INITIAL_STIFFNESS_STRUCTURAL_REGIONS",
            "Damping basis",
        )
        api.rayleigh(
            d.damping["alpha_mass_per_s"],
            0.0,
            d.damping["beta_initial_stiffness_s"],
            0.0,
        )
    h.driver._configure_nonlinear_transient(
        api, tolerance=1e-8, max_iterations=48, linear_solver="UmfPack"
    )
    return np.asarray(series)


def targets_at_commits(times, split):
    if (
        split not in (1, 2)
        or len(times) < 2
        or times[0] != 0
        or any(not a < b or b - a > 0.01000001 for a, b in zip(times, times[1:]))
    ):
        raise ValueError("Missing, unordered or coarse committed motion")
    return [
        b if i == split else a + (b - a) * i / split
        for a, b in zip(times, times[1:])
        for i in range(1, split + 1)
    ]


def trial_targets(end, seconds, tol, limit):
    """Independent local diagnostic. The prescribed Path still has all source knots."""
    check(
        seconds in (0.005, 0.01, 0.02)
        and tol in (1e-8, 1e-7, 1e-6)
        and limit in (12, 24, 48),
        "Unknown local trial",
    )
    check(math.isfinite(end) and end > 0, "Invalid endpoint")
    return [
        j * seconds
        for j in range(1, math.ceil(end / seconds))
        if j * seconds < end - 1e-10
    ] + [float(end)]


def replay(
    h,
    pier,
    d,
    dt,
    damped,
    corner=None,
    *,
    split=1,
    component=1,
    trbdf2=False,
    fallback=False,
    gross_force_kN=None,
    attachment=None,
    step_trial=None,
):
    import numpy as np

    api = h.ops
    path = (
        assemble(h, pier, d, damped)
        if attachment is None
        else assemble(h, pier, d, damped, attachment=attachment)
    )
    if trbdf2:
        api.integrator("TRBDF2")
    free = np.array(
        [
            [
                n not in d.base and (n not in d.top or j not in (0, 1, 5))
                for j in range(6)
            ]
            for n in d.xyz
        ]
    )
    rows, rejected = [], []
    committed = getattr(d, "committed", False)
    if committed:
        targets = targets_at_commits(d.motion[:, 0], split)
    else:
        targets = [step * dt for step in range(1, round(d.motion[-1, 0] / dt) + 1)]
    if step_trial is not None:
        seconds, tol, limit = step_trial
        check(committed and split == 1, "Clock trial needs committed Path data")
        targets = trial_targets(d.motion[-1, 0], seconds, tol, limit)
        api.test("NormDispIncr", tol, limit, 0)
    for target in targets:
        stop = 1 + float(target)
        while stop - api.getTime() > 1e-10:
            start = api.getTime()
            interval = stop - start
            # In this local cut, retain the seven original increments. Test
            # the extra tangent only on rejection, at the same committed state.
            methods = (
                ("Newton", "NewtonInitialThenCurrent", "NewtonLineSearch")
                if fallback
                else ("Newton", "NewtonLineSearch")
            )
            for b in range(21 if fallback else 8):
                method = (
                    methods[b % len(methods)]
                    if fallback
                    else ("NewtonLineSearch" if b else "Newton")
                )
                api.algorithm(method)
                if api.analyze(1, interval) == 0:
                    break
                check(abs(api.getTime() - start) < 1e-10, "Failed rollback")
                rejected.append([start - 1, interval, method])
                if len(rejected) >= RETRY_LIMIT:
                    return rows, rejected
                if method == "NewtonLineSearch":
                    interval /= 2
            else:
                return rows, rejected
            t = api.getTime() - 1
            check(abs(api.getTime() - start - interval) < 1e-9, "Committed clock")
            k = min(
                int(np.searchsorted(d.motion[:, 0], t, side="right")) - 1
                if committed
                else int(t * 100),
                path.shape[-1] - 2,
            )
            frac = (
                (t - d.motion[k, 0]) / (d.motion[k + 1, 0] - d.motion[k, 0])
                if committed
                else (t * 100 - k)
            )
            expected = path[:, :, k] + frac * (path[:, :, k + 1] - path[:, :, k])
            measured = np.asarray([api.nodeDisp(n) for n in d.top])[:, [0, 1, 5]]
            err = float(np.max(abs(measured - expected)))
            check(err < 1e-9, "Displacement prescription")
            rhs = max(map(abs, api.printB("-ret")))
            api.reactions("-dynamic")
            r = np.asarray([api.nodeReaction(n) for n in d.xyz])
            check(
                np.isfinite(r).all() and math.isfinite(rhs), "Nonfinite native response"
            )
            residual = np.where(free, r, 0.0)
            rows.append(
                [
                    t,
                    interval,
                    err,
                    api.testIter(),
                    rhs,
                    float(np.max(abs(residual[:, :3]))),
                    float(np.max(abs(residual[:, 3:]))),
                    *(
                        []
                        if corner is None
                        else [
                            float(residual[list(d.xyz).index(corner), component]),
                            float(api.nodeDisp(corner, component + 1)),
                        ]
                    ),
                    *r[[list(d.xyz).index(n) for n in d.base], :3].sum(axis=0).tolist(),
                ]
            )
            if attachment is not None:
                attachment.sample(api, t)
            # Preserve the offending row and exclude its descendants from the cut.
            if gross_force_kN is not None and rows[-1][5] > gross_force_kN:
                return rows, rejected
    return rows, rejected


def main(name, only, floor=None):
    import psutil

    check(psutil.virtual_memory().available > 1.5 * 2**30, "Insufficient free RAM")
    for k in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[k] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import edge_history as h
    import m6_pier as pier

    study = Path(__file__).resolve().parent / "M6_Edge_Kobe"
    folder, level, east, end = (
        ("YX", 4, False, 2.70) if name == "YX" else ("XY_02", 10, True, 2.80)
    )
    corner = None
    if floor:
        check(name == "YX", "The east corner test requires YX")
        level, east, end = floor, True, 2.74
        corner = {16: 4372, 18: 4311}[floor]
        name += f"_E{level}"
    d = inputs(h, pier, study, folder, level, east, end)
    if corner:
        check(
            corner in d.xyz
            and all(
                abs(v - w) < 1e-7
                for v, w in zip(
                    d.xyz[corner], (18.0, 12.0, (level - 1) * 3.8 + 2.3 / 3)
                )
            ),
            "Wrong corner coordinates",
        )
    head = [
        "t_s",
        "dt_s",
        "boundary_error",
        "iterations",
        "rhs_mixed",
        "free_force_kN",
        "free_moment_kNm",
        *([] if corner is None else ["corner_Y_kN", "corner_UY_m"]),
        "base_X_kN",
        "base_Y_kN",
        "base_Z_kN",
    ]
    for damped in (True, False):
        for dt in (0.01, 0.005):
            variant = f"{'rayleigh' if damped else 'mass'}_{int(1000 * dt)}ms"
            if only and variant not in only:
                continue
            check(psutil.virtual_memory().available > 2**30, "Low memory before run")
            out = study / "Load_Path" / f"Dynamic_{name}_{variant}"
            if out.with_suffix(".json").exists() or out.with_suffix(".csv").exists():
                raise FileExistsError(out)
            try:
                rows, rejected = replay(h, pier, d, dt, damped, corner)
            finally:
                h.ops.wipe()
            check(bool(rows), "No accepted dynamic step")
            info = {
                "case": folder,
                "watched": corner,
                "level": level,
                "east": east,
                "dt": dt,
                "version": h.ops.version(),
                "model_sha256": d.model,
                "motion_sha256": d.input_sha256,
                "skipped_substeps": d.extra,
                "confined_sections_verified": 40,
                "wall_objects": sorted({p["object"] for p in d.panels}),
                "wall_mass_t": sum(d.masses.values()),
                "proxy_kN": sum(d.loads.values()),
                "alpha_M": d.damping["alpha_mass_per_s"] if damped else 0.0,
                "beta_Kinit": d.damping["beta_initial_stiffness_s"] if damped else 0.0,
                "target_s": end,
                "accepted_s": rows[-1][0],
                "stop": "endpoint"
                if abs(rows[-1][0] - end) < 1e-9
                else "retry_budget"
                if len(rejected) >= RETRY_LIMIT
                else "cutback_exhausted",
                "steps": len(rows),
                "rejected": rejected,
                "peak_abs": dict(
                    zip(
                        head[2:],
                        pier.np.max(abs(pier.np.array(rows)[:, 2:]), axis=0).tolist(),
                        strict=True,
                    )
                ),
                "scope": "Local U only. Fixed lower cut. Prescribed relative drift and twist. No ground acceleration. Axial force proxy. Numerical sensitivity only.",
            }
            with out.with_suffix(".csv").open("x", newline="", encoding="utf8") as f:
                csv.writer(f).writerows([head, *rows])
            with out.with_suffix(".json").open("x", encoding="utf8") as f:
                json.dump(info, f, indent=2, allow_nan=False)
            print(out.name, rows[-1][0], len(rejected), info["peak_abs"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["YX", "XY"])
    parser.add_argument(
        "--only",
        nargs="+",
        choices=["rayleigh_10ms", "rayleigh_5ms", "mass_10ms", "mass_5ms"],
    )
    parser.add_argument("--yx-east", type=int, choices=[16, 18])
    args = parser.parse_args()
    main(args.case, args.only, args.yx_east)
