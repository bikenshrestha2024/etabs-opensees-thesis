"""Isolated M6 storey 13 cyclic connection test, in kN, m and s.

[REF m6_joint_trial.py.md]
[REF components/model/lintel_beam_hinge.py build_lintel_beam_hinges]
[REF components/model/assembly.py _add_thin_floor_panel]
"""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from time import perf_counter

from . import m6_wall_trial as walls
from .m6_wall_audit import read, require

PATCH = ("13", "614", "367", "392", "496", "520")
OPENINGS = ("462", "710")
LOW = 45.6
HIGH = 49.4
DURATION = 1.6
EPS = 1e-7


def motion(t, drift):
    """Smooth reversed displacement, velocity and acceleration at the upper cut."""
    w = 2 * math.pi / DURATION
    a = drift * (HIGH - LOW)
    s, c = math.sin(w * t), math.cos(w * t)
    return a * s**3, 3 * a * w * s * s * c, 3 * a * w * w * s * (2 * c * c - s * s)


def source(direct, worker):
    from components.model import lintel_beam_hinge as lh

    data = walls.load_inputs(direct, worker)
    f = direct / "XY"
    m = read(f / "model" / lh.DATA_FILENAME)
    devices = read(f / "Native_Device_Assignment.json")
    floor = read(f / "Thin_Floor_Trial.json")
    plans = lh.lintel_beam_hinge_plan(
        m,
        "TBI",
        model_dir=f / "model",
        demand_path=f / "M6_Coupling_Research_Demand.json",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    selected = {k: plans[k] for k in OPENINGS}
    require(
        all(
            p["story"] == "Story13"
            and p["axis"] == 0
            and len(p["header_stations"]) == 3
            for p in selected.values()
        ),
        "Expected storey 13 openings",
    )
    shells = {k: e for k, e in data["shells"].items() if e["object"] in PATCH}
    coords = data["nodes"]

    def at_slab(n):
        x, y, z = coords[n]
        return (
            abs(z - HIGH) < EPS
            and x <= 12 + EPS
            and (
                5 - EPS <= y <= 7 + EPS or (6 - EPS <= x and 11 - EPS <= y <= 13 + EPS)
            )
        )

    slab = [
        s
        for s in m["shells"]
        if s["category"] == "FLOOR" and all(map(at_slab, s["nodes"]))
    ]
    frames = {
        100001 + i: e
        for i, e in enumerate(m["frames"])
        if e["object"] in ("9", "1139", "379", "1197", "851", "857", "858", "929")
    }
    links = {
        e["solver_tag"]: e
        for e in devices["links"]
        if e["level"] == 13 and e["bay"] == "3-BC"
    }
    require(
        len(shells) == 100
        and len(frames) == 18
        and len(slab) == 50
        and len(links) == 2,
        "Changed patch geometry",
    )
    require(
        all(
            frames[k]["nodes"] == v["nodes"]
            and frames[k]["object"] == v["source_frame"]
            for k, v in links.items()
        ),
        "Changed device joints",
    )
    require(
        devices["active"] == 40
        and floor["element"] == "ShellDKGQ"
        and floor["bending_factor"] == 0.25,
        "Changed M6 inputs",
    )
    data.update(
        shells=shells,
        frames=frames,
        m=m,
        slab=slab,
        plans=selected,
        links=links,
        floor=floor,
        device=devices["selected"]["C"],
    )
    return data


def frame_elements(op, d, stiffness):
    from components.sections.definitions import _define_rc

    assignment = d["assignment"]
    cards = assignment["frame_sections"]
    keys = {"COLUMN": "RC_COLUMN_1100x1100_FIBER", "BEAM": "RC_BEAM_600x800_FIBER"}
    for key in keys.values():
        _define_rc(op, key, material_parameters=cards[key])
    b = assignment["brace_steel"]
    link = d["device"]
    for tag, f in d["frames"].items():
        kind = f["category"]
        if tag in d["links"]:
            require(
                kind == "BRACE" and d["links"][tag]["group"] == "C", "Changed FVD group"
            )
            op.uniaxialMaterial(
                "ViscousDamper", tag, stiffness * link["K"], link["Cd"], link["alpha"]
            )
            op.element("twoNodeLink", tag, *f["nodes"], "-mat", tag, "-dir", 1)
        elif kind == "BRACE":
            p = f["properties"]
            require(
                b["E_mpa_override"] is None and f["hinged_brace"],
                "Changed steel assumptions",
            )
            op.uniaxialMaterial(
                "Steel01", tag, b["fy_kN_m2"], p["E"], b["hardening_ratio"]
            )
            op.element("corotTruss", tag, *f["nodes"], p["A"], tag)
        else:
            card = cards[keys[kind]]
            require(
                abs(1000 * f["physical_depth_m"] - card["depth_mm"]) < EPS
                and abs(1000 * f["physical_width_m"] - card["width_mm"]) < EPS,
                "Unexpected member section",
            )
            op.geomTransf("PDelta", tag, *f["basis"][2])
            op.beamIntegration("Lobatto", tag, card["section_tag"], 5)
            op.element(
                "forceBeamColumn", tag, *f["nodes"], tag, tag, "-iter", 30, 1.0e-10
            )


GRAVITY_BASIS = "M6_SOURCE_FACTORED_ONCE_V2"


def gravity(d, n):
    """Use the same factored six-vector as the tower. [REF m6_joint_trial.py.md]"""
    model = d["m"]
    key = str(n)
    zero = (0.0,) * 6
    patterns = model["gravity"]
    raw = model.get("unfactored_patterns")
    if "Live" in patterns or raw is not None:
        require(raw and set(raw) == set(patterns), "Missing M6 preload patterns")
        for name, vectors in patterns.items():
            factor = {"Live": 0.30, "Roof Live": 0.0}.get(name, 1.0)
            factored = vectors.get(key, zero)
            original = raw[name].get(key, zero)
            require(
                len(factored) == len(original) == 6
                and all(
                    abs(x - factor * y) < 1e-9
                    for x, y in zip(factored, original, strict=True)
                ),
                f"Wrong M6 preload at node {n}, pattern {name}",
            )
    return tuple(
        math.fsum(v.get(key, zero)[k] for v in patterns.values()) for k in range(6)
    )


def assemble(op, d, variant, stiffness):
    from components.model import assembly
    from components.model import lintel_beam_hinge as lh

    op.wipe()
    op.model("basic", "-ndm", 3, "-ndf", 6)
    xyz = d["nodes"]
    selected = {
        n
        for e in [*d["frames"].values(), *d["shells"].values(), *d["slab"]]
        for n in e["nodes"]
    }
    selected.update(
        n
        for plan in d["plans"].values()
        for station in plan["header_stations"]
        for n in station
    )
    top = sorted(n for n in selected if abs(xyz[n][2] - HIGH) < EPS)
    base = sorted(n for n in selected if abs(xyz[n][2] - LOW) < EPS)
    for n in sorted(selected):
        op.node(n, *xyz[n])
        if n in base:
            op.fix(n, 1, 1, 1, 1, 1, 1)
        elif n in top:
            op.fix(n, 1, 1, 0, 0, 0, 1)
    require(len(base) == 24 and len(top) == 92, "Unexpected cut supports")
    frame_elements(op, d, stiffness)
    members = {k: r for k, r in d["panels"].items() if k in d["shells"]}
    props = next(iter(d["shells"].values()))["properties"]
    web, parts = walls.sections(op, props, d["peer"], d["assignment"], variant, members)
    for tag, e in d["shells"].items():
        op.element("ShellMITC4", tag, *e["nodes"], parts.get(tag, web))
    used = {}
    for tag, e in enumerate(d["slab"], 200001):
        assembly._add_thin_floor_panel(op, tag, e, used, d["floor"])
    _, labels = lh.build_lintel_beam_hinges(op, d["m"], d["plans"])
    hinges = [k for k, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE"]
    require(
        len(hinges) == 2
        and len(labels) == 18
        and len(op.getEleTags()) == 134 + len(d["links"]) + len(d["slab"]),
        "Unexpected element count",
    )
    op.timeSeries("Linear", 1)
    op.pattern("Plain", 1, 1)
    total = 0.0
    for n in sorted(selected - set(base)):
        vector = gravity(d, n)
        if any(vector):
            op.load(n, *vector)
            total += vector[2]
    require(total < 0, "Local vertical preload")
    return base, top, hinges, total


def setup(op, top, dt, drift):
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test("NormDispIncr", 1e-9, 24)
    op.algorithm("Newton")
    op.integrator("LoadControl", 0.2)
    op.analysis("Static")
    require(op.analyze(5) == 0, "Preload failed")
    op.loadConst("-time", 0.0)
    op.wipeAnalysis()
    for n in top:
        op.remove("sp", n, 1)
    for i, values in enumerate(
        zip(
            *(motion(k * dt, drift) for k in range(round(DURATION / dt) + 2)),
            strict=True,
        ),
        11,
    ):
        op.timeSeries("Path", i, "-dt", dt, "-values", *values)
    op.pattern("MultipleSupport", 2)
    op.groundMotion(1, "Plain", "-disp", 11, "-vel", 12, "-accel", 13)
    for n in top:
        op.imposedMotion(n, 1, 1)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test("NormDispIncr", 1.0e-8, 24)
    op.algorithm("Newton")
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")


JOINTS = {
    1304: {"column", "beam", "brace", "link", "slab"},
    1308: {"beam", "wall", "link", "slab"},
    1312: {"arm", "wall", "slab"},
    16824: {"arm", "wall", "coupling"},
    17031: {"arm", "wall", "coupling"},
}

INVERTED_JOINTS = {
    1204: {"column", "brace", "link"},
    1208: {"wall", "link"},
    4860: {"beam", "slab", "link"},
}


def check_inverted_ends(op, d, ends):
    """Require both original leg tags at the shared, two-sided beam node."""
    require(
        {k: tuple(v["nodes"]) for k, v in d["links"].items()}
        == {105009: (1204, 4860), 105010: (1208, 4860)},
        "Unexpected inverted leg assignment",
    )
    elements = {
        **d["frames"],
        **d["shells"],
        **dict(enumerate(d["slab"], 200001)),
    }
    for node in INVERTED_JOINTS:
        expected = {
            t: tuple(f["nodes"]) for t, f in elements.items() if node in f["nodes"]
        }
        actual = {t: tuple(op.eleNodes(t)) for _, t, _ in ends[node]}
        require(
            actual == expected and len(actual) == len(ends[node]),
            f"Changed inverted joint membership at {node}",
        )


def interfaces(op, d):
    """Resolve each vertical end force index on both transfer joints and the two jambs."""
    types = {
        "ShellMITC4": "wall",
        "ShellDKGQ": "slab",
        "CorotTruss": "brace",
        "TwoNodeLink": "link",
        "ElasticBeam3d": "arm",
        "ElasticTimoshenkoBeam3d": "coupling",
    }
    require(d.get("links"), "Joint membership requires a damper schedule")
    joints = JOINTS | INVERTED_JOINTS if d.get("inverted") else JOINTS
    ends = {n: [] for n in joints}
    for tag in op.getEleTags():
        for pos, n in enumerate(op.eleNodes(tag)):
            if n in ends:
                kind = op.eleType(tag)
                group = (
                    d["frames"][tag]["category"].lower()
                    if kind == "ForceBeamColumn3d"
                    else types[kind]
                )
                ends[n].append((group, tag, 6 * pos + 2))
    if d.get("inverted"):
        check_inverted_ends(op, d, ends)
    for n, groups in joints.items():
        expected = {tag for tag, item in d["links"].items() if n in item["nodes"]}
        actual = {tag for group, tag, _ in ends[n] if group == "link"}
        require(actual == expected, "Joint membership changed at " + str(n))
        if not expected:
            groups = groups - {"link"}
        require(
            {e[0] for e in ends[n]} == groups, "Joint membership changed at " + str(n)
        )
    # Base nodes have restraints and no applied gravity in assemble().
    return {
        n: (entries, 0.0 if n in (1204, 1208) else gravity(d, n)[2])
        for n, entries in ends.items()
    }


def sample(op, base, top, hinges, total, ends):
    op.reactions("-dynamic")
    reaction = {n: op.nodeReaction(n) for n in op.getNodeTags()}
    shear = -math.fsum(reaction[n][0] for n in base)
    free = [
        (i, abs(v), n)
        for n, r in reaction.items()
        if n not in base
        for i, v in enumerate(r)
        if n not in top or i in (2, 3, 4)
    ]
    row = {
        "t": op.getTime(),
        "dx_mm": op.nodeDisp(1308, 1) * 1000,
        "shear_kN": shear,
        "balance_x_kN": math.fsum(reaction[n][0] for n in top) - shear,
        "balance_z_kN": total + math.fsum(reaction[n][2] for n in base),
        "free_kNm": max(v for i, v, n in free if i >= 3),
    }
    force, n, dof = max((v, n, i + 1) for i, v, n in free if i < 3)
    row.update(free_kN=force, free_node=n, free_dof=dof)
    for n, (entries, gravity_z) in ends.items():
        forces = {}
        for group, tag, i in entries:
            forces[group] = forces.get(group, 0.0) + op.eleForce(tag)[i]
        row.update({f"n{n}_{group}_kN": f for group, f in forces.items()})
        row[f"n{n}_error_kN"] = math.fsum(forces.values()) - gravity_z
        if n in base:
            row[f"n{n}_reaction_kN"] = reaction[n][2]
            row[f"n{n}_error_kN"] -= reaction[n][2]
    for area, tag in zip(OPENINGS, hinges, strict=True):
        i, j = op.eleNodes(tag)
        row[f"h{area}_kN"] = op.eleForce(tag)[8]
        row[f"h{area}_mm"] = 1000 * (op.nodeDisp(j, 3) - op.nodeDisp(i, 3))
    for k in (105007, 105008):
        row[f"brace{k}_kN"] = op.eleResponse(k, "axialForce")[0]
    for k in sorted(
        {tag for rows, _ in ends.values() for group, tag, _ in rows if group == "link"}
    ):
        row[f"link{k}_kN"] = op.eleResponse(k, "basicForce")[0]
        row[f"link{k}_mm"] = 1000 * op.eleResponse(k, "basicDisplacement")[0]
    require(
        all(math.isfinite(x) for x in row.values())
        and all(math.isfinite(x) for r in reaction.values() for x in r),
        "Nonfinite accepted state",
    )
    return row


def trial(op, d, variant, dt, drift, stiffness=1.0, algorithm="Newton"):
    """Return only committed steps, charging failed attempts to elapsed time."""
    steps = round(DURATION / dt)
    require(
        dt in (0.01, 0.005, 0.0025)
        and drift > 0
        and stiffness > 0
        and algorithm in ("Newton", "KrylovNewton"),
        "Invalid control",
    )
    try:
        base, top, h, total = assemble(op, d, variant, stiffness)
        require([op.eleNodes(k)[0] for k in h] == [16823, 17030], "Header order")
        setup(op, top, dt, drift)
        if algorithm != "Newton":
            op.algorithm(algorithm)
        args = (op, set(base), set(top), h, total, interfaces(op, d))
        rows = [dict(sample(*args), iterations=0)]
        solve = 0.0
        start = perf_counter()
        for i in range(1, steps + 1):
            tic = perf_counter()
            code = op.analyze(1, dt)
            solve += perf_counter() - tic
            if code:
                break
            row = sample(*args)
            require(
                abs(row["t"] - i * dt) < 1e-9
                and abs(row["dx_mm"] - 1000 * motion(i * dt, drift)[0]) < 1e-7,
                "Imposed clock or displacement changed",
            )
            rows.append(dict(row, iterations=op.testIter()))
        elapsed = perf_counter() - start
        return {
            "variant": variant,
            "dt": dt,
            "drift": drift,
            "K_factor": stiffness,
            "algorithm": algorithm,
            "preload_kN": -total,
            "complete": len(rows) == steps + 1,
            "accepted_s": rows[-1]["t"],
            "code": code,
            "iterations": sum(r["iterations"] for r in rows),
            "solve_s": solve,
            "elapsed_s": elapsed,
        }, rows
    finally:
        op.wipe()


def describe(rows):
    worst = max(rows, key=lambda r: r["free_kN"])
    return {
        "at_s": worst["t"],
        "node": worst["free_node"],
        "dof": worst["free_dof"],
        "peak_abs": {
            k: max(abs(r[k]) for r in rows)
            for k in rows[0]
            if k.endswith(("_kN", "_kNm", "_mm"))
        },
    }


def suite():
    variants = ("direct", "matched", "fitted")
    for offset in range(3):
        for variant in variants[offset:] + variants[:offset]:
            yield variant, (variant, 0.01, 0.0002)
    for variant in variants:
        yield variant + "_half", (variant, 0.005, 0.0002)
    yield "fitted_soft", ("fitted", 0.01, 0.0002, 0.5)
    for variant in variants:
        yield variant + "_higher", (variant, 0.01, 0.0006)
    yield "fitted_higher_half", ("fitted", 0.005, 0.0006)


def solver_suite():
    """Pair algorithms without mixing a material change into a solver comparison."""
    for i in range(3):
        for v in ("direct", "fitted"):
            for method in (
                ("Newton", "KrylovNewton") if i % 2 == 0 else ("KrylovNewton", "Newton")
            ):
                yield v + "_" + method, (v, 0.01, 0.0002, 1.0, method)
    for v in ("direct", "fitted"):
        for dt in (0.01, 0.005):
            yield (
                v + "_high_" + str(round(1000 * dt)),
                (v, dt, 0.0006, 1.0, "KrylovNewton"),
            )


def stiffness_suite():
    """Distinguish a support stiffness change from solving on a finer grid."""
    for v in ("direct", "fitted"):
        for method in ("Newton", "KrylovNewton"):
            for dt in (0.01, 0.005):
                yield f"{v}_{method}_{dt}", (v, dt, 0.0006, 0.5, method)


def refinement_suite():
    """Retest both stiffnesses on a 2.5 ms grid with each material held fixed."""
    for v, method in (("fitted", "KrylovNewton"), ("direct", "Newton")):
        for factor in (1.0, 0.5):
            yield f"{v}_{method}_K{factor}", (v, 0.0025, 0.0006, factor, method)


def benchmark(op, d, folder, plan=None):
    results = {}
    path = folder / "History.csv"
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = None
        for case, params in suite() if plan is None else plan:
            meta, rows = trial(op, d, *params)
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=["case", "repeat", *rows[0]])
                writer.writeheader()
            info = results.setdefault(case, {"runs": []})
            info["runs"].append(dict(meta, **describe(rows)))
            writer.writerows(
                dict(case=case, repeat=len(info["runs"]), **r) for r in rows
            )
            stream.flush()
            print(case, meta["code"], meta["accepted_s"], meta["solve_s"], flush=True)
    for info in results.values():
        if all(r["complete"] for r in info["runs"]):
            for k in ("solve_s", "elapsed_s"):
                info["median_" + k] = statistics.median(r[k] for r in info["runs"])
    return results


def main():
    import hashlib

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("direct", type=Path)
    ap.add_argument("--worker-repo", required=True, type=Path)
    ap.add_argument("--run-name", required=True)
    controls = ap.add_mutually_exclusive_group()
    controls.add_argument(
        "--solver-study", action="store_const", dest="study", const=solver_suite
    )
    controls.add_argument(
        "--stiffness-study", action="store_const", dest="study", const=stiffness_suite
    )
    controls.add_argument(
        "--refine", action="store_const", dest="study", const=refinement_suite
    )
    ap.set_defaults(study=suite)
    args = ap.parse_args()
    require(
        args.run_name.isalnum() and len(args.run_name) <= 20,
        "Use a short alphanumeric name",
    )
    op = walls.native()
    d = source(args.direct, args.worker_repo)
    folder = args.direct / "Window_245_345" / "JointTrial" / args.run_name
    folder.mkdir(parents=True, exist_ok=False)
    report = {
        "scope": "Local prescribed cycle only. No tower adoption or capacity claim.",
        "opensees": op.version(),
        "results": benchmark(op, d, folder, args.study()),
    }
    report["history_sha256"] = hashlib.sha256(
        (folder / "History.csv").read_bytes()
    ).hexdigest()
    (folder / "Report.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
