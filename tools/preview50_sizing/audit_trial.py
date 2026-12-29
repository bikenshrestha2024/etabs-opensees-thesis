"""Verify assembled geometry against the physical locations, frame cages and Preview50 receipts.

Read only. [REF tools/preview50_sizing/README.md]
"""

import csv
import gzip
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import psutil

if __package__:
    from . import rebuild as b
else:
    import rebuild as b


def _wall_graph(data, physical):
    # Incidence is measured from the actual meshed panels, without adding restraints.
    base = data["base_z_m"]
    assert len(physical) == 32 and set(map(str, physical)) <= set(data["supports"])
    assert all(data["nodes"][str(n)][2] == base for n in physical)
    graph = defaultdict(set)
    for s in data["shells"]:
        if s["category"] == "SHEAR WALL":
            for i in s["nodes"]:
                graph[i].update(s["nodes"])
    floor = {i for i in graph if math.isclose(data["nodes"][str(i)][2], base)}
    visited = set(graph).intersection(physical)
    todo = list(visited)
    while todo:
        more = graph[todo.pop()] - visited
        todo.extend(more)
        visited.update(more)
    if visited != set(graph):
        raise ValueError("Wall mesh disconnected from physical support set")
    return len(floor), len(floor & physical), len(graph)


def _verify(out, m, physical, frame):
    study = out / "Study33"
    root = study / "TrialF"
    case = root / "Cases" / m
    src = out / "Study28/Preview50"
    parent = b._read(src / "Build" / f"Built{m}.json")
    now = b._read(root / "Build" / f"Built{m}.json")
    cfg = case / "OpenSees_Complete_Model_Config_V118.json"
    model = case / "OpenSees_Complete_Model_Data_V118.json"
    assert now["layout"] == frame["layout"] == m
    assert b._sha(model) == now["model_sha256"] and b._sha(cfg) == now["config"]
    assert now["parent"] == parent["model_sha256"] == frame["preview50_model_sha256"]
    assert parent["config"] == frame["preview50_config_sha256"]
    assert frame["trial_sha256"] == now["trial_sha256"] == b.SCHEDULE
    gz = study / "Cages" / m / "FrameSections.json.gz"
    assert b._sha(gz) == frame["frame_sha256"]
    cage = json.loads(gzip.decompress(gz.read_bytes()))
    assert (
        cage["layout"] == m
        and cage["schedule_sha256"] == frame["schedule_sha256"]
        and not cage["approved"]
    )
    data = b._read(model)
    assert data["config_sha256"] == now["config"]
    assert (
        data["single_count_self_weight_audit"]["status"]
        == "SELF_WEIGHT_PATTERN_ACCOUNTING_PASS_NOT_JOINT_SOLID_VALIDATED"
    )
    wall, anchors, nodes = _wall_graph(data, physical)
    sections = {
        str(f["object"]): (1000 * f["physical_width_m"], 1000 * f["physical_depth_m"])
        for f in data["frames"]
        if f["category"] == "BEAM"
    }
    assert len(sections) == 750 and set(sections) == {j["beam"] for j in cage["beams"]}
    for j in cage["beams"]:
        assert (j["width_mm"], j["depth_mm"]) == sections[j["beam"]]
        assert j["fck_MPa"] == 45 and j["longitudinal_fy_MPa"] == 550
    assert len(cage["columns"]) == 450
    mass = math.fsum(data["nodal_mass"].values()) * 9.81
    assert abs(mass - now["model_D_03L_kN"]) < 1e-5
    assert abs(now["full_D_L_kN"] - now["dead_kN"] - 46800) < 1e-5
    assert abs(now["active_Table5_kN"] + now["removed_at_base_kN"] - mass) < 1e-5
    assert abs(now["net_change_kN"] - now["full_D_L_kN"] + parent["full_D_L_kN"]) < 1e-5
    return dict(
        **now,
        frame_sha256=frame["frame_sha256"],
        frame_schedule=frame["schedule_sha256"],
        base_wall_nodes=wall,
        wall_physical=anchors,
        mesh_nodes=nodes,
        reference_supports=len(physical),
        parent_DL_LL_kN=parent["full_D_L_kN"],
        gross_change_pct=100 * now["net_change_kN"] / parent["full_D_L_kN"],
        overlap_audit=data["joint_volume_weight_audit"]["policy"],
        frame_zones=len(cage["beams"]),
        decision="HELD",
    )


def _save(path, rows):
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _preview(source, m):
    ref = b._read(source / "Build" / f"Built{m}.json")
    case = source / "Cases" / m
    for kind, k in [("Data", "model_sha256"), ("Config", "config")]:
        assert b._sha(case / f"OpenSees_Complete_Model_{kind}_V118.json") == ref[k]
    result = {
        "layout": m,
        "model_sha256": ref["model_sha256"],
        "state": "WAITING",
        "stages": 0,
        "gravity_kN": None,
        "rz_kN": None,
        "supports": None,
        "balanced_terms": None,
        "modal_x_pct": None,
        "modal_y_pct": None,
        "modes": None,
        "modal_sha256": None,
        "MRSM_ULS": "WAITING",
        "MRSM_SLS": "WAITING",
        "progress_sha256": None,
    }
    status = source / "Build" / f"Solved{m}.json"
    if not status.exists():
        found = list(case.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json"))
        if not found:
            return result, []
        (status,) = found
    raw = status.read_bytes()
    state = json.loads(raw)
    assert (
        state["model_sha256"] == ref["model_sha256"]
        and state["config_sha256"] == ref["config"]
    )
    jobs = {j["key"]: j for j in state["jobs"]}
    assert len(jobs) == len(state["jobs"]) == 13
    result.update(
        state=state["status"],
        stages=sum(j["status"] == "DONE" for j in jobs.values()),
        progress_sha256=b.hashlib.sha256(raw).hexdigest(),
    )
    if state["status"] == "FINISHED":
        assert result["stages"] == 13
    for k in ["MRSM_ULS", "MRSM_SLS"]:
        result[k] = jobs[k]["status"]
    if all(jobs[k]["status"] == "DONE" for k in ("GRAVITY", "LOAD_PATH")):
        (r,) = (case / "02_GRAVITY").rglob("Gravity_Result_V110.json")
        (a,) = (case / "02_GRAVITY").rglob("Direct_OpenSees_Gravity_Summary.json")
        g = b._read(r)
        summary = b._read(a)
        assert (
            g["ok"]
            and summary["ok"]
            and summary["profile"] == "GRAVITY_1.0D_1.0L"
            and summary["support_case"] == "PHYSICAL_32"
        )
        assert (
            not g["added_wall_support_tags"]
            and len(g["reactions"]) == len(set(g["support_node_tags"])) == 32
        )
        assert set(g["support_node_tags"]) == {z["node_tag"] for z in g["reactions"]}
        assert all(
            b._sha(case / file) == digest
            for file, digest in g["model_input_sha256"].items()
        )
        total = math.fsum(z["rz_kN"] for z in g["reactions"])
        (path,) = case.rglob("Gravity_Load_Path.csv")
        loads = b._rows(path)
        assert len(loads) == 6 and all(
            i["status"] == "PASS"
            and abs(float(i["applied_kN"]) - float(i["supports_kN"])) < 1e-5
            for i in loads
        )
        assert (
            abs(total - ref["full_D_L_kN"]) < 1e-5
            and abs(total - sum(float(i["applied_kN"]) for i in loads)) < 1e-5
        )
        result.update(
            gravity_kN=ref["full_D_L_kN"],
            rz_kN=total,
            supports=32,
            balanced_terms=len(loads),
        )
    if jobs["MODAL_ULS"]["status"] == "DONE":
        (path,) = case.glob("04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.csv")
        modes = b._rows(path)
        assert [int(r["mode"]) for r in modes] == list(range(1, 97))
        for axis in ("X", "Y"):
            value = math.fsum(
                float(r[f"U{axis}_participation_percent"])
                for r in modes
                if float(r["frequency_Hz"]) < 33
            )
            assert value >= 90 and math.isclose(
                value, float(modes[-1][f"U{axis}_cumulative_percent"]), abs_tol=1e-6
            )
            result[f"modal_{axis.lower()}_pct"] = value
        result.update(modes=len(modes), modal_sha256=b._sha(path))
    details = []
    for k, j in jobs.items():
        text = " | ".join(j.get("results", []) or []) if j["status"] == "DONE" else ""
        if any(token in text for token in ("\\", "/Users/", "/home/")):
            text = ""
        details.append({"layout": m, "stage": k, "state": j["status"], "summary": text})
    return result, details


def _main(out, dest):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    src = out / "Study28/Preview50"
    frames = b._rows(out / "Study33/Cages/Summary.csv")
    assert len(frames) == 7 and len({f["schedule_sha256"] for f in frames}) == 1
    (path,) = (src / "Cases/M0/02_GRAVITY").rglob("Gravity_Result_V110.json")
    physical = set(b._read(path)["support_node_tags"])
    trials = []
    progress = []
    details = []
    for m in b.LAYOUTS:
        if psutil.virtual_memory().available < 1.35 * 2**30:
            raise MemoryError("Defer trial audit")
        trials.append(
            _verify(out, m, physical, next(r for r in frames if r["layout"] == m))
        )
        row, stages = _preview(src, m)
        progress.append(row)
        details.extend(stages)
        print(
            m,
            row["stages"],
            row["MRSM_ULS"],
            row["modal_x_pct"],
            row["modal_y_pct"],
            flush=True,
        )
    assert len({row["model_sha256"] for row in trials}) == 7
    dest.mkdir(parents=True, exist_ok=False)
    _save(dest / "TrialBuilds.csv", trials)
    _save(dest / "Preview50.csv", progress)
    _save(dest / "Stages.csv", details)


if __name__ == "__main__":
    _main(*map(Path, sys.argv[1:]))
