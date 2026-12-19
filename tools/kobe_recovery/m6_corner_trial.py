"""XY roof wall corner replay at the actual accepted clocks. See m6_corner_trial.py.md."""

import argparse
import csv
import gzip
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

END = 2.8015625
CORNER = {2433, 2434, 2533, 2534}
FIELDS = [
    "time_s",
    "dt_s",
    "iterations",
    "max_err",
    "max_free_kN",
    "max_free_kNm",
    "r4080_y_kN",
    "r2434_z_kN",
    "uy4080_m",
    "uz2434_m",
    "edge_strain",
    "max_row_strain",
    "row_rank",
    "wall16_y_kN",
    "wall557_y_kN",
    "fvd2434_z_kN",
]


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def source_scans(case):
    """Retain corrections as corrections, including the last attempted algorithm per scan."""
    rows = []
    with gzip.open(case / "Rejected_Scans.jsonl.gz", "rt") as f:
        for line in f:
            s = json.loads(line)["scan"]
            items = s["last_iterate_correction"]["largest"]
            ranked = {
                (v["node"], v["dof"]): [i, r["correction"]]
                for i, r in enumerate(items, 1)
                for v in r["node_dofs"]
            }
            rows.append(
                {
                    "t": s["analysis_time_s"],
                    "dt": s["attempt_dt_s"],
                    "algorithm": s["algorithm"],
                    "y4080": ranked.get((4080, 2)),
                    "z2434": ranked.get((2434, 3)),
                }
            )
    check(
        len(rows) >= 4
        and all(
            r["t"] == END and r["y4080"][0] == 1 and r["z2434"][0] == 2
            for r in rows[-4:]
        ),
        "Different stopping state",
    )
    return rows


def vertical_forces(case, times):
    """Force of each link on the wall end under a tension-positive convention."""
    import numpy as np

    links = json.loads((case / "Native_Device_Assignment.json").read_text())["links"]
    ends = {}
    for r in links:
        a, b = r["nodes"]
        if {a, b} & CORNER:
            check(
                r["level"] == 25 and len({a, b} & CORNER) == 1, "Unexpected attachment"
            )
            length = r["chord_mm"] / 1000
            check(abs(length - (6**2 + 3.8**2) ** 0.5) < 1e-8, "Device angle")
            ends[r["solver_tag"]] = (
                str(r["source_frame"]),
                a if a in CORNER else b,
                (1 if a in CORNER else -1) * 3.8 / length,
            )
    check(len(ends) == 8, "Expected eight roof devices")
    force = {n: np.zeros(len(times)) for n in CORNER}
    counts = defaultdict(int)
    with (case / "Native_Device_History.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            tag = int(r["element_tag"])
            if tag not in ends:
                continue
            source, n, z = ends[tag]
            i = counts[tag]
            check(
                r["device_kind"] == "FVD"
                and r["source_frame"] == source
                and r["force_response_type"] == "basicForce"
                and float(r["time_s"]) == times[i],
                "Device recorder",
            )
            force[n][i] += z * float(r["signed_force_kN"])
            counts[tag] += 1
    check(
        all(counts[t] == len(times) for t in ends)
        and all(v[0] == 0.0 and np.isfinite(v).all() for v in force.values()),
        "Incomplete devices",
    )
    return force, ends


def load_case(h, pier, dyn, study):
    import numpy as np

    case = study / "XY_02"
    progress = h.read(case / "Progress.json")
    check(
        progress["accepted_s"] == END and progress["accepted_states"] == 299,
        "Unexpected XY endpoint",
    )
    parts = {}
    for k in (25, 24):
        part = dyn.inputs(h, pier, study, "XY_02", k, True, 2.8)
        part.motion = pier.kinematics(case / "Storey_Centre_History.csv", k, END)
        parts[k] = part
    top, lower = parts.values()
    times = top.motion[:, 0]
    check(
        len(times) == 299
        and np.array_equal(times, lower.motion[:, 0])
        and top.base == lower.top
        and 2434 in top.base
        and 4080 in top.xyz,
        "Different roof cut",
    )
    devices, ends = vertical_forces(case, times)
    return SimpleNamespace(
        top=top,
        lower=lower,
        times=times,
        devices=devices,
        ends=ends,
        scans=source_scans(case),
    )


def axial(parts):
    """Apply the upper cut load at the roof and the difference at the floor below."""
    loads = dict(parts[0].loads)
    if len(parts) == 2:
        top, lower = parts
        by_xy = {tuple(top.xyz[n][:2]): w for n, w in top.loads.items()}
        for n, w in lower.loads.items():
            loads[n] = w - by_xy[tuple(lower.xyz[n][:2])]
    check(
        min(loads.values()) > 0
        and abs(sum(loads.values()) - sum(parts[-1].loads.values())) < 1e-7,
        "Axial split",
    )
    return loads


def floor_patch(h, case):
    """Retain the three 2 m by 2 m floor quadrants next to joint 2434."""
    m = h.read(case / "model/OpenSees_Complete_Model_Data_V118.json")
    mapping = h.read(case / "model/OpenSees_Complete_Element_Map_V118.json")
    trial = h.read(case / "Thin_Floor_Trial.json")
    check(
        trial
        == h.read(case / "Native_Assembly_And_Gravity.json")["scope"]["slab_audit"]
        and trial["element"] == "ShellDKGQ"
        and trial["bending_factor"] == 0.25,
        "Slab source",
    )
    panels = {}
    masses = defaultdict(float)
    mu = m["nodal_mass"]["12028"]
    check(abs(mu - m["nodal_mass"]["13493"]) < 1e-10, "Unequal interior floor masses")
    for obj in ("219", "220", "263"):
        pieces = [
            s for s in m["shells"] if s["category"] == "FLOOR" and s["object"] == obj
        ]
        for panel, tag in zip(pieces, mapping["AREA:" + obj], strict=True):
            points = [m["nodes"][str(n)] for n in panel["nodes"]]
            if all(
                16 <= x <= 20 and 10 <= y <= 14 and abs(z - 91.2) < 1e-7
                for x, y, z in points
            ):
                check(
                    abs(panel["area"] - 1) < 1e-8
                    and panel["properties"]["thickness"] == 0.15,
                    "Slab mesh",
                )
                panels[tag] = panel
                for n in panel["nodes"]:
                    masses[n] += mu / 4
    check(
        len(panels) == 12
        and panels[113384]["nodes"] == [4074, 12028, 12029, 2434]
        and set(masses) <= set(m["diaphragms"][23]["slave_node_tags"]),
        "Corner patch geometry",
    )
    return SimpleNamespace(
        panels=panels,
        trial=trial,
        masses=masses,
        xyz={n: m["nodes"][str(n)] for n in masses},
    )


def build(h, pier, d, variant):
    import numpy as np

    api = h.ops
    api.wipe()
    api.model("basic", "-ndm", 3, "-ndf", 6)
    parts = [d.top] if variant == "fixed" else [d.top, d.lower]
    xyz = {n: x for p in parts for n, x in p.xyz.items()}
    extra = []
    if d.patch:
        extra = sorted(set(d.patch.xyz) - set(xyz))
        xyz.update(d.patch.xyz)
    for n, x in sorted(xyz.items()):
        api.node(n, *x)
        mass = sum(p.masses.get(n, 0) for p in parts)
        if d.patch:
            mass += d.patch.masses.get(n, 0.0)
        api.mass(n, mass, mass, mass, 0.0, 0.0, 0.0)
    base = parts[-1].base
    for n in base:
        api.fix(n, 1, 1, 1, 1, 1, 1)
    peer = h.layered.core.peer_single_source()
    h.layered.core._define_layered_wall(
        h.layered.LayeredSectionTags(), d.top.panels[0]["properties"], peer
    )
    incident = []
    for p in parts:
        count = 0
        for panel in p.panels:
            nodes = tuple(panel["nodes"])
            tag = p.tags[nodes]
            saved = p.assignments.get(str(tag))
            zone = p.zones.get(nodes)
            check(bool(saved) == bool(zone), "Boundary assignment")
            section = h.layered.WALL_SECTION
            if zone:
                section = saved["section_tag"]
                actual = h.confined.section(
                    api,
                    section,
                    panel["properties"],
                    p.cages[panel["object"]],
                    zone,
                    peer,
                )
                check(saved == actual, f"Changed section {tag}")
                count += 1
            api.element("ShellMITC4", tag, *nodes, section)
            if 4080 in nodes:
                incident.append((tag, panel["object"], 6 * nodes.index(4080) + 1))
        check(count == 40, "Unexpected number of sections")
    check(
        {t for t, _, _ in incident} == {106138, 106139, 119723, 119724},
        "Unexpected corner elements",
    )
    if d.patch:
        from components.model.assembly import _add_thin_floor_panel

        sections = {}
        for tag, panel in d.patch.panels.items():
            _add_thin_floor_panel(api, tag, panel, sections, d.patch.trial)
    api.timeSeries("Path", 1, "-dt", 1.0, "-values", 0.0, 1.0, "-useLast")
    api.pattern("Plain", 1, 1)
    loads = axial(parts)
    for n, w in loads.items():
        api.load(n, 0.0, 0.0, -w, 0.0, 0.0, 0.0)

    def path(tag, values):
        api.timeSeries(
            "Path",
            tag,
            "-time",
            0.0,
            *(1 + d.times).tolist(),
            "-values",
            0.0,
            *values.tolist(),
            "-useLast",
        )
        api.pattern("Plain", tag, tag)

    targets = {}
    motion = np.zeros_like(d.top.motion)
    for p in reversed(parts):
        check(abs(p.height - 3.8) < 1e-7, "Unequal heights")
        motion[:, 1:] += p.motion[:, 1:]
        for n in p.top + (extra if p is d.lower else []):
            targets[n] = np.array(pier.displacement(motion, *xyz[n][:2], p.height))
            for j, series in zip((1, 2, 6), targets[n], strict=True):
                path(10 * n + j, series)
                api.sp(n, j, 1.0)
    sign = {"devices": 1, "reverse": -1}.get(variant, 0)
    for n, force in d.devices.items():
        if sign:
            path(10 * n + 3, force)
            api.load(n, 0.0, 0.0, float(sign), 0.0, 0.0, 0.0)
    pier.setup(api, "NormDispIncr", 1e-8, "Newton")
    api.integrator("LoadControl", 0.2)
    check(api.analyze(5) == 0 and abs(api.getTime() - 1) < 1e-9, "Gravity")
    damp = d.top.damping
    api.rayleigh(damp["alpha_mass_per_s"], 0.0, damp["beta_initial_stiffness_s"], 0.0)
    h.driver._configure_nonlinear_transient(
        api, tolerance=1e-8, max_iterations=48, linear_solver="UmfPack"
    )
    nodes = sorted(xyz)
    mask = np.array(
        [
            [
                n not in base and (n not in targets or j not in (0, 1, 5))
                for j in range(6)
            ]
            for n in nodes
        ]
    )
    edges = sorted(
        {
            (r["nodes"][j], r["nodes"][3 - j])
            for r in d.top.panels
            for j in (0, 1)
            if r["nodes"][j] in d.top.base
        }
    )
    check(len(edges) == 11 and (2434, 4080) in edges, "Corner row")
    return SimpleNamespace(
        nodes=nodes,
        mask=mask,
        targets=list(targets),
        path=np.array(list(targets.values())),
        edges=edges,
        dz=xyz[4080][2] - xyz[2434][2],
        incident=incident,
        sign=sign,
        axial_kN=sum(loads.values()),
        mass_t=sum(sum(p.masses.values()) for p in parts)
        + (sum(d.patch.masses.values()) if d.patch else 0.0),
    )


def sample(api, d, m, k, dt):
    import numpy as np

    t = api.getTime() - 1
    x = (t - d.times[k - 1]) / (d.times[k] - d.times[k - 1])
    expect = m.path[:, :, k - 1] * (1 - x) + m.path[:, :, k] * x
    disps = {n: api.nodeDisp(n) for n in m.nodes}
    err = np.max(abs(np.array([disps[n] for n in m.targets])[:, [0, 1, 5]] - expect))
    check(err < 1e-9 and -1e-8 <= x <= 1 + 1e-8, "Boundary path")
    rhs = max(map(abs, api.printB("-ret")))
    api.reactions("-dynamic")
    residual = np.where(m.mask, np.array([api.nodeReaction(n) for n in m.nodes]), 0.0)
    check(abs(rhs - np.max(abs(residual))) < 1e-6, "Free equation check")
    strain = {(i, j): (disps[j][2] - disps[i][2]) / m.dz for i, j in m.edges}
    edge = strain[2434, 4080]
    rank = 1 + sum(1 for a in strain.values() if abs(a) > abs(edge))
    wall = defaultdict(float)
    for tag, obj, index in m.incident:
        wall[obj] += api.eleForce(tag)[index]
    values = [
        t,
        dt,
        api.testIter(),
        float(err),
        float(np.max(abs(residual[:, :3]))),
        float(np.max(abs(residual[:, 3:]))),
        float(residual[m.nodes.index(4080), 1]),
        float(residual[m.nodes.index(2434), 2]) if 2434 in m.targets else None,
        disps[4080][1],
        disps[2434][2],
        edge,
        max(map(abs, strain.values())),
        rank,
        wall["16"],
        wall["557"],
        float(m.sign * np.interp(t, d.times, d.devices[2434])),
    ]
    check(np.isfinite([a for a in values if a is not None]).all(), "Nonfinite step")
    return dict(zip(FIELDS, values, strict=True))


def trace_peak(api, d, m, row):
    """Locate the maximum translational residual and retain the participating shell responses."""
    import numpy as np

    forces = np.where(m.mask, np.array([api.nodeReaction(n) for n in m.nodes]), 0.0)[
        :, :3
    ]
    i, j = map(int, np.unravel_index(abs(forces).argmax(), forces.shape))
    n = m.nodes[i]
    check(abs(forces[i, j]) == row["max_free_kN"], "Updated peak before trace")
    elements = []
    for p in (d.top, d.lower):
        for panel in p.panels:
            nodes = tuple(panel["nodes"])
            if n not in nodes:
                continue
            tag = p.tags[nodes]
            if tag not in api.getEleTags():
                continue
            elements.append(
                {
                    "tag": tag,
                    "object": panel["object"],
                    "nodes": nodes,
                    "section": p.assignments.get(str(tag)),
                    "force_kN": api.eleForce(tag)[6 * nodes.index(n) + j],
                    "strains": api.eleResponse(tag, "strains"),
                    "stresses": api.eleResponse(tag, "stresses"),
                }
            )
    slab = {}
    if d.patch:
        for tag, panel in d.patch.panels.items():
            if 2434 in panel["nodes"]:
                slab[tag] = api.eleForce(tag)[6 * panel["nodes"].index(2434) + 2]
    return {
        "t": row["time_s"],
        "node": n,
        "dof": j + 1,
        "reaction_kN": forces[i, j],
        "xyz": api.nodeCoord(n),
        "velocity": api.nodeVel(n, j + 1),
        "acceleration": api.nodeAccel(n, j + 1),
        "test_norm": api.testNorms()[api.testIter() - 1],
        "elements": elements,
        "slab_2434_z_kN": slab,
        "slab_RX12028_RY12029_kNm": [
            api.nodeReaction(12028, 4),
            api.nodeReaction(12029, 5),
        ]
        if d.patch
        else [],
    }


def replay(h, pier, d, variant, split, guard, trace):
    api = h.ops
    m = build(h, pier, d, variant)
    m.trace = []
    rows, rejected = [], []
    for k in range(1, len(d.times)):
        guard()
        for i in range(1, split + 1):
            stop = 1 + d.times[k - 1] + (d.times[k] - d.times[k - 1]) * i / split
            while stop - api.getTime() > 1e-10:
                start = api.getTime()
                dt = stop - start
                for b in range(8):
                    method = "NewtonLineSearch" if b else "Newton"
                    api.algorithm(method)
                    if api.analyze(1, dt) == 0:
                        break
                    check(abs(api.getTime() - start) < 1e-9, "Failed rollback")
                    correction = api.printX("-ret")
                    eq = api.nodeDOFs(4080)[1]
                    check(0 <= eq < len(correction), "Corner equation")
                    rejected.append(
                        {
                            "t": start - 1,
                            "dt": dt,
                            "algorithm": method,
                            "uy4080_m": correction[eq],
                            "max_mixed": max(map(abs, correction)),
                        }
                    )
                    if len(rejected) >= 64:
                        return m, rows, rejected, "retry_budget"
                    if b:
                        dt /= 2
                else:
                    return m, rows, rejected, "cutback_exhausted"
                check(abs(api.getTime() - start - dt) < 1e-9, "Clock")
                rows.append(sample(api, d, m, k, dt))
                if trace and (
                    rows[-1]["max_free_kN"] > 1000
                    or rows[-1]["time_s"] >= 2.79
                    or (d.patch and abs(rows[-1]["time_s"] - 2.59) < 1e-9)
                ):
                    m.trace.append(trace_peak(api, d, m, rows[-1]))
    return m, rows, rejected, "accepted_history_end"


def main(root, variant, split, trace, repeat):
    import psutil

    proc = psutil.Process()
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    for name in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"

    def guard():
        check(
            psutil.virtual_memory().available > 1.5 * 2**30
            and proc.memory_info().peak_wset < 2**30,
            "Memory guard",
        )

    guard()
    sys.path.insert(0, str(root))
    import edge_history as h
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    study = root / "M6_Edge_Kobe"
    folder = study / "Load_Path/Corner"
    folder.mkdir(exist_ok=True)
    file = folder / (
        f"{variant}_{split}"
        + ("_trace" if trace else "")
        + ("_repeat" if repeat else "")
    )
    check(
        not any(file.with_suffix(ext).exists() for ext in (".json", ".csv")),
        "Output exists",
    )
    data = load_case(h, pier, dyn, study)
    data.patch = floor_patch(h, study / "XY_02") if variant == "slab" else None
    guard()
    try:
        model, rows, rejected, reason = replay(
            h, pier, data, variant, split, guard, trace
        )
    finally:
        h.ops.wipe()
    check(bool(rows), "No committed response")
    peaks = {
        key: max(
            (r for r in rows if r[key] is not None),
            key=lambda r: abs(r[key]),
            default=None,
        )
        for key in FIELDS[3:]
    }
    result = {
        "variant": variant,
        "split": split,
        "model_sha256": data.top.model,
        "original_scans": data.scans,
        "version": h.ops.version(),
        "top_objects": sorted({s["object"] for s in data.top.panels}),
        "incident": model.incident,
        "axial_kN": model.axial_kN,
        "mass_t": model.mass_t,
        "floor_tags": list(data.patch.panels) if data.patch else [],
        "floor_mass_t": sum(data.patch.masses.values()) if data.patch else 0.0,
        "devices": data.ends,
        "force_sign": model.sign,
        "observed_states": len(data.times),
        "target_s": END,
        "stop": reason,
        "accepted_s": rows[-1]["time_s"],
        "steps": len(rows),
        "rejected": rejected,
        "peak_abs": {k: [v["time_s"], v[k]] for k, v in peaks.items() if v},
        "last": rows[-1],
        "trace": model.trace,
        "peak_RSS_MiB": proc.memory_info().peak_wset / 2**20,
        "scope": "Roof U wall cuts with measured drift and twist, estimated axial loading and wall mass. FVD vertical end-force sign assumed. No inferred motion after the final accepted time.",
    }
    receipt = json.dumps(result, indent=2, allow_nan=False)
    with file.with_suffix(".csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with file.with_suffix(".json").open("x") as f:
        f.write(receipt)
    print(file, reason, len(rejected), result["peak_RSS_MiB"], rows[-1], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "variant", choices=["fixed", "free", "devices", "reverse", "slab"]
    )
    parser.add_argument("--split", type=int, choices=[1, 2], default=1)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument(
        "--repeat",
        action="store_true",
        help="Keep an independent repeat beside the first receipt",
    )
    args = parser.parse_args()
    main(args.root.resolve(), args.variant, args.split, args.trace, args.repeat)
