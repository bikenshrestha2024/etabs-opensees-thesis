"""Run serial, isolated elastic gravity cases for the Export 5 edge-beam alternative."""

import csv
import gc
import json
import os
import sys
import traceback
from collections import Counter, defaultdict
from pathlib import Path

import psutil

os.environ.update(
    KOBE_REVIEW_WORKER="1",
    OPENSEES_GRAVITY_PROFILE="GRAVITY_1.0D_1.0L",
    OPENSEES_SUPPORT_CASE="PHYSICAL_32",
    OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
    OPENSEES_LINTEL_BEAM_HINGE="TBI",
    OPENSEES_LINTEL_ELASTIC_FACTOR="",
)
import modal as m  # isort: skip
import itertools

import edge_beams
import numpy as np
from edge_model import SW, apply, close, integrate, require

from components.model.input_identity import geometry_sha256, input_identity
from components.model.outrigger_layout import RECEIPT
from components.nonlinear_time_history.taylor_case import _resolve
from components.nonlinear_time_history.taylor_native_research import _attach_devices
from components.shared.file_hashing import sha256_file

op = m.ops
REPORT = "OpenSees_Complete_Export_Report_V118.json"
MAP = "OpenSees_Complete_Element_Map_V118.json"
ROOT = m.OUT.parent / "Edge_Beams"


def write(path, data):
    with path.open("w", encoding="utf8") as f:
        json.dump(data, f, allow_nan=False, separators=(",", ":"))


def table(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def assemble(layout, dest):
    case = m.checked(layout)
    ref = ROOT / layout
    profile = m.read(ref / "Shapes.json")
    require(
        profile["model_sha256"] == case.model_sha256
        and profile["config_sha256"] == case.config_sha256
        and profile["layout"] == layout
        and profile["mesh"] == "edge_beams",
        "Modal parent differs",
    )
    src = m.source_file_fingerprints(case.root)
    model = dest / "model"
    m.stage_existing_model_sources(case.root, model, expected_fingerprints=src)
    cfg = m.read(case.config_path)
    d = case.payload
    info = apply(d, cfg, ref, edge_beams.plan(case))
    meta = {
        "parent_sha256": case.model_sha256,
        "layout": layout,
        "option": "MAIN_BEAM_EDGES",
        "reference": {
            p: sha256_file(ref / p)
            for p in ("Shapes.json", "Node_Map.npz", "Edge_Beams.json")
        },
        "source_files": src,
        "scope": "Derived OpenSees research assembly. Original topology and load extraction remain parent evidence. Use the derived model data, element map, device list and Base_Transfer.json for this trial.",
        "section": "Beam 600*800",
        "x_m": [8, 16],
        "y_m": [6, 12],
        "step_m": 0.5,
        "storeys": 25,
        "edge_frame_objects": info["objects"],
    }
    cfg["core_edge_option"] = meta
    write(model / case.config_path.name, cfg)
    d["config_sha256"] = sha256_file(model / case.config_path.name)
    write(model / case.model_path.name, d)
    digest = sha256_file(model / case.model_path.name)
    report = m.read(model / REPORT)
    keep = (
        "version",
        "assembly_errors",
        "warnings",
        "elastic_assembled",
        "wall_base_restraint_policy",
        "added_wall_mesh_support_tags",
        "wall_base_support_count",
        "source_nodes",
        "area_objects",
        "regular_grid_m",
    )
    report = {k: report[k] for k in keep}
    report.update(
        analysis_ready=False,
        nonlinear_ready=False,
        elastic_scope=meta["scope"],
        core_edge_option=meta,
        input_identity=input_identity(d),
        model_geometry_sha256=geometry_sha256(d),
        mesh_nodes=len(d["nodes"]),
        frame_segments=len(d["frames"]),
        shell_mesh_cells=len(d["shells"]),
        frame_objects=len({e["object"] for e in d["frames"]}),
        gravity_by_pattern_kN=d["gravity_by_pattern_kN"],
        total_downward_load_kN=d["total_downward_load_kN"],
        total_seismic_weight_including_fixed_nodes_kN=sum(d["nodal_mass"].values())
        * 9.81,
    )
    write(model / REPORT, report)
    receipt = m.read(case.root / RECEIPT)
    receipt.update(
        model_sha256=digest,
        parent_sha256=case.model_sha256,
        core_edge_option=meta["option"],
    )
    write(model / RECEIPT, receipt)
    elements = defaultdict(list)
    for i, e in enumerate(d["frames"] + d["shells"], 100001):
        elements[
            ("FRAME:" if i <= 100000 + len(d["frames"]) else "AREA:") + e["object"]
        ].append(i)
    write(model / MAP, elements)
    require(
        src == m.source_file_fingerprints(case.root), "Parent changed during staging"
    )
    info.update(
        parent_sha256=case.model_sha256,
        model_sha256=digest,
        layout=layout,
        config_sha256=d["config_sha256"],
    )
    write(dest / "Edge_Assembly.json", info)
    return info


def domain(layout, dest, info, *, shared_header=False):
    model = dest / "model"
    report = m.build_complete_model(
        model,
        mode="elastic",
        preload=False,
        first_order=True,
        limit_state="ULS",
        lintel_top_edge_fractions=None if shared_header else m.FRACTIONS,
    )
    require(
        len(report["lintel_hinge_tags"]) == 100
        and len(report["lintel_top_edge_tags"]) == (0 if shared_header else 400),
        "Coupling replacement",
    )
    case = m.load_case(model)
    require(case.model_sha256 == info["model_sha256"], "Reopened assembly differs")
    stations = m.base(case, dest)
    require(len(stations) == 23, "Support transfer stations")
    proof = m.read(m.OUT / f"{layout}_Direct_Verified.json")
    devices = []
    if m.COUNTS[layout]:
        plan = _resolve(model, m.BOOK, "nominal", layout_trial=True)
        require(
            plan["model_sha256"] == case.model_sha256
            and sorted(r["tag"] for r in plan["links"]) == proof["tags"],
            "Device binding",
        )
        devices = _attach_devices(op, plan, expected_count=m.COUNTS[layout])
    require(
        sorted(t for t in op.getEleTags() if op.eleType(t) == "TwoNodeLink")
        == proof["tags"],
        "Physical link set",
    )
    lookup = {r["solver_tag"]: r for r in proof["links"]}
    for r in devices:
        v = lookup[r["tag"]]
        require(
            v["host"] in ("CT", "CO")
            and all(v[k] == r[k] for k in ("node_i", "node_j", "source_frame"))
            and all(v[k] == x for k, x in r["parameters"].items()),
            "Layout host or FVD changed",
        )
        r.update(bay=v["bay"], axis=v["axis"], storey=v["storey"], host=v["host"])
    write(
        dest / "Devices.json",
        {
            "model_sha256": case.model_sha256,
            "links": devices,
            "workbook_sha256": proof["workbook_sha256"],
        },
    )
    with np.load(ROOT / layout / "Node_Map.npz") as a:
        ii = a["slab"]
        ns = a["nodes"][ii]
        require(
            set(ns)
            == {n for g in case.payload["diaphragms"] for n in g["slave_node_tags"]},
            "Slab membership",
        )
        np.testing.assert_allclose(
            [op.nodeMass(int(n))[:3] for n in ns], a["mass"][ii], rtol=0, atol=1e-7
        )
    info["devices"] = len(devices)
    info["host_weight_kN"] = sum(
        e["length"] * e["properties"]["A"] * e["properties"]["weight"]
        for i, e in enumerate(case.payload["frames"], 100001)
        if i in proof["tags"]
    )
    return case.payload, stations, proof["tags"]


def element_groups(d, info):
    groups = defaultdict(list)
    base = []
    nodes = d["nodes"]
    edge = {n for row in info["chains"] for n in row}
    for t in op.getEleTags():
        ns = op.eleNodes(t)
        typ = op.eleType(t)
        ground = [
            (i, n)
            for i, n in enumerate(ns)
            if str(n) in nodes and abs(nodes[str(n)][2]) < 1e-7
        ]
        if ground:
            if typ == "ShellMITC4":
                group = (
                    "wall_X"
                    if np.ptp([nodes[str(n)][0] for n in ns]) > 1e-6
                    else "wall_Y"
                )
            else:
                require(
                    len(ns) == 2 and len(ground) == 1, "Unexpected foundation element"
                )
                group = "columns"
            base.append((t, group, ground))
        if edge.intersection(ns):
            if info["first_tag"] <= t < info["first_tag"] + 600:
                group = "beam"
            elif typ == "ShellMITC4":
                group = (
                    "slab"
                    if np.ptp([op.nodeCoord(n)[2] for n in ns]) < 1e-7
                    else "wall"
                )
            else:
                group = "other"
            for j, n in enumerate(ns):
                if n in edge:
                    groups[n].append((t, j, group))
    for i, row in enumerate(info["chains"]):
        for j, (a, b) in enumerate(itertools.pairwise(row)):
            require(
                list(op.eleNodes(info["first_tag"] + 12 * i + j)) == [a, b],
                "Wrong native beam node",
            )
        for n in row[1:-1]:
            kinds = Counter(k for t, j, k in groups[n])
            require(
                kinds["beam"] == 2 and kinds["slab"] >= 1 and len(kinds) == 2,
                "Interior edge contact",
            )
        for n in [row[0], row[-1]]:
            require(any(k == "wall" for t, j, k in groups[n]), "Beam end misses wall")
    return groups, base


def vertical_cuts(d, tags):
    """Trace loads above each cut, just above the next lower floor, in global Z."""
    from bisect import bisect_right

    levels = [d["base_z_m"]] + sorted(g["master_xyz"][2] for g in d["diaphragms"])
    planes = [z + 1e-5 for z in levels[:-1]]
    groups = [[] for _ in planes]
    xyz = {n: op.nodeCoord(n) for n in op.getNodeTags()}
    for t in op.getEleTags():
        ns = op.eleNodes(t)
        z = [xyz[n][2] for n in ns]
        for i in range(bisect_right(planes, min(z)), bisect_right(planes, max(z))):
            typ = op.eleType(t)
            if typ == "ShellMITC4":
                kind = "wall_X" if np.ptp([xyz[n][0] for n in ns]) > 1e-6 else "wall_Y"
            elif t in tags:
                kind = "FVD"
            elif len(ns) == 2 and 100001 <= t <= 100000 + len(d["frames"]):
                kind = d["frames"][t - 100001]["category"]
            else:
                kind = "other"
            indices = [j for j, h in enumerate(z) if h < planes[i]]
            groups[i].append((t, kind, indices))
    return planes, groups


def storey_balance(d, cuts, vectors, dest, name):
    from bisect import bisect_right

    planes, groups = cuts
    down = [0.0] * (len(planes) + 1)
    for n, v in vectors.items():
        down[bisect_right(planes, d["nodes"][n][2])] -= v[2]
    rows = []
    for i, group in enumerate(groups):
        shear = Counter()
        for t, k, indices in group:
            f = op.eleForce(t)
            shear[k] += sum(f[6 * j + 2] for j in indices)
        above = sum(down[i + 1 :])
        rows.append(
            {
                "storey": i + 1,
                "cut_above_z_m": planes[i] - 1.0e-5,
                "above_kN": above,
                "columns_kN": shear["COLUMN"],
                "wall_X_kN": shear["wall_X"],
                "wall_Y_kN": shear["wall_Y"],
                "steel_kN": shear["BRACE"],
                "FVD_kN": shear["FVD"],
                "other_kN": sum(
                    v
                    for k, v in shear.items()
                    if k not in ("COLUMN", "wall_X", "wall_Y", "BRACE", "FVD")
                ),
                "residual_kN": sum(shear.values()) - above,
            }
        )
    table(dest / f"{name}_Storeys.csv", rows)
    return max(abs(r["residual_kN"]) for r in rows)


def vertical_patterns(d):
    """Load the original slab pressures and physical slab self-weight separately."""
    slab = defaultdict(lambda: [0.0] * 6)
    for r in d["load_provenance"]:
        if r["component"] in ("area_load", "self_weight_floor"):
            slab[str(r["node"])][2] -= r["downward_kN"]
    return slab


def combine(patterns):
    result = defaultdict(lambda: [0.0] * 6)
    for vecs in patterns.values():
        for n, v in vecs.items():
            for i, x in enumerate(v):
                result[n][i] += x
    return result


def inspect_state(d, info, connections, stations, tags, name, loads, dest, cuts):
    groups, base = connections
    op.reactions()
    xyz = d["nodes"]
    supports = sorted(map(int, d["supports"]))
    ground = set(stations) | set(supports)
    raw = {n: np.asarray(op.nodeReaction(n)) for n in sorted(ground)}
    mapped = {n: raw[n].copy() for n in supports}
    for n, r in stations.items():
        for a, w in zip(r["supports"], r["operators"]):
            mapped[a] += np.asarray(w).T @ raw[n]
    for kind, values in [("Supports", mapped), ("Base_raw", raw)]:
        table(
            dest / f"{name}_{kind}.csv",
            [
                dict(
                    tag=n,
                    x_m=xyz[str(n)][0],
                    y_m=xyz[str(n)][1],
                    **dict(
                        zip(
                            ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"), v
                        )
                    ),
                )
                for n, v in values.items()
            ],
        )
    applied = integrate(xyz, loads)
    result = integrate(xyz, mapped)
    errors = np.add(applied, result)
    cut = Counter()
    for tag, k, indices in base:
        f = op.eleForce(tag)
        cut[k] += sum(f[6 * i + 2] for i, n in indices)
    cut["base_direct"] = -sum(loads.get(str(n), [0, 0, 0])[2] for n in ground)
    rows = []
    joints = []
    for i, row in enumerate(info["chains"]):
        ends = []
        interior = slab = 0.0
        for j, n in enumerate(row):
            f = Counter()
            for t, idx, k in groups[n]:
                f[k] += op.eleForce(t)[6 * idx + 2]
            load = loads.get(str(n), [0, 0, 0])[2]
            joints.append(
                {
                    "beam": info["objects"][i],
                    "node": n,
                    "station_m": j * 0.5,
                    "applied_Z_kN": load,
                    "edge_Z_kN": f["beam"],
                    "slab_Z_kN": f["slab"],
                    "wall_Z_kN": f["wall"],
                    "other_Z_kN": f["other"],
                    "residual_kN": sum(f.values()) - load,
                    "uz_mm": 1000 * op.nodeDisp(n, 3),
                }
            )
            if j in (0, 12):
                ends.append(f["beam"])
            else:
                interior -= load
                slab += f["slab"]
        rows.append(
            {
                "beam": info["objects"][i],
                "storey": i // 2 + 1,
                "x_m": 8 + 8 * (i % 2),
                "i_node": row[0],
                "j_node": row[-1],
                "i_Z_kN": ends[0],
                "j_Z_kN": ends[1],
                "interior_direct_down_kN": interior,
                "slab_net_down_kN": slab,
                "residual_kN": sum(ends) - interior - slab,
            }
        )
    table(dest / f"{name}_Transfers.csv", rows)
    table(dest / f"{name}_Joints.csv", joints)
    z = [
        (n, op.nodeReaction(int(n), 3), op.nodeDisp(int(n), 3))
        for n in xyz
        if int(n) not in ground
    ]
    require(np.isfinite(np.asarray(z, float)).all(), "Nonfinite nodal state")
    peak = max(z, key=lambda t: abs(t[2]))
    summary = {
        "max_storey_kN": storey_balance(d, cuts, loads, dest, name),
        "applied_kN": -applied[2],
        "reaction_kN": result[2],
        "cut_kN": dict(cut),
        "cut_error_kN": sum(cut.values()) + applied[2],
        "error_kN_kNm": errors.tolist(),
        "max_free_Z_kN": max(abs(v) for n, v, w in z),
        "max_edge_joint_kN": max(abs(r["residual_kN"]) for r in joints),
        "max_span_kN": max(abs(r["residual_kN"]) for r in rows),
        "peak_uz_mm": 1000 * peak[2],
        "peak_node": int(peak[0]),
        "slab_to_beams_kN": sum(r["slab_net_down_kN"] for r in rows),
        "end_sum_kN": sum(r["i_Z_kN"] + r["j_Z_kN"] for r in rows),
        "max_device_kN": max(
            (np.linalg.norm(op.eleForce(t)[:3]) for t in tags), default=0.0
        ),
    }
    print(name, summary, flush=True)
    write(dest / f"{name}.json", summary)
    for key in (
        "max_storey_kN",
        "cut_error_kN",
        "max_free_Z_kN",
        "max_edge_joint_kN",
        "max_span_kN",
        "max_device_kN",
    ):
        close(summary[key], 0, key, 1e-4)
    require(
        np.max(np.abs(errors[:3])) < 1e-4 and np.max(np.abs(errors[3:])) < 0.01,
        "Global equilibrium",
    )
    return summary


def run(layout, dest, *, shared_header=False):
    dest.mkdir(exist_ok=False, parents=True)
    try:
        info = assemble(layout, dest)
        gc.collect()
        d, stations, tags = domain(layout, dest, info, shared_header=shared_header)
        info["header_attachment"] = (
            "SHARED_NODES" if shared_header else "FOUR_INTERPOLATED_STATIONS"
        )
        connections = element_groups(d, info)
        patterns = d["unfactored_patterns"]
        full = combine(patterns)
        cuts = vertical_cuts(d, tags)
        op.wipeAnalysis()
        op.constraints("Transformation")
        op.numberer("RCM")
        op.system("UmfPack")
        op.algorithm("Linear", "-factorOnce")
        op.integrator("LoadControl", 1.0)
        op.analysis("Static")
        results = {}
        for i, (name, vectors) in enumerate(
            [
                ("Full", full),
                ("Self", patterns[SW]),
                ("Edge", info["loads"]),
                ("Slab", vertical_patterns(d)),
                ("Seismic", combine(d["gravity"])),
            ]
        ):
            if i:
                for pat in op.getPatterns():
                    op.remove("loadPattern", pat)
                op.timeSeries("Constant", 810000 + i)
                op.pattern("Plain", 810000 + i, 810000 + i)
                for n, v in vectors.items():
                    op.load(int(n), *v)
            require(op.analyze(1) == 0, f"{name} static analysis at {op.getTime()}")
            results[name] = inspect_state(
                d, info, connections, stations, tags, name, vectors, dest, cuts
            )
        close(
            results["Seismic"]["reaction_kN"],
            d["total_downward_load_kN"],
            "Preload",
            1e-4,
        )
        close(
            results["Slab"]["reaction_kN"],
            info["weights_kN"]["FLOOR"] + 84000.0,
            "Slab",
            1e-4,
        )
        close(results["Edge"]["reaction_kN"], info["added_kN"], "Edge reaction", 1e-4)
        close(
            results["Self"]["reaction_kN"],
            sum(info["weights_kN"].values()),
            "Gross weight",
            1e-4,
        )
        record = {
            k: v for k, v in info.items() if k not in ("loads", "objects", "chains")
        }
        artifacts = {
            str(p.relative_to(dest).as_posix()): sha256_file(p)
            for p in sorted(dest.rglob("*"))
            if p.is_file()
            and (
                p.parent == dest
                or p.name
                in (
                    REPORT,
                    MAP,
                    RECEIPT,
                    "OpenSees_Complete_Model_Config_V118.json",
                    "OpenSees_Complete_Model_Data_V118.json",
                )
            )
        }
        write(
            dest / "Verified.json",
            dict(
                **record,
                states=results,
                opensees=op.version(),
                supports=len(d["supports"]),
                mapped=len(stations),
                artifacts=artifacts,
                scripts={
                    p: sha256_file(Path(__file__).with_name(p))
                    for p in (
                        "edge_model.py",
                        Path(__file__).name,
                        "core_patch.py",
                        "edge_beams.py",
                        "modal.py",
                    )
                },
                seismic_preload_kN=d["total_downward_load_kN"],
            ),
        )
    except Exception:
        (dest / "Failure.txt").write_text(
            f"time {op.getTime()}\n" + traceback.format_exc(), encoding="utf8"
        )
        raise
    finally:
        op.wipe()


if __name__ == "__main__":
    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    layout = sys.argv[1]
    require(layout in m.COUNTS, "Layout")
    shared = sys.argv[3:] == ["--shared-header"]
    require(shared or len(sys.argv) == 3, "Use --shared-header or omit the flag")
    run(layout, Path(sys.argv[2]).resolve() / layout, shared_header=shared)
