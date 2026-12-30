"""Build Trial 3 from Trial 1: smaller beams in storeys 14 to 24 and one wide beam at storeys 12, 13 and 25. No solver runs here.

    python -B docs/validation/20261230_FINAL_SIZES/build_sizes.py <outputs folder> [M0 M1 M2 M3 M4 M5 M6]

Nothing but beam sizes changes. All seven layouts get the same sizes. Trial 1 stays as it is.
[REF NBC105-2025 Annex A 4.1.1(c), printed p. 60; README.md beside this file]
"""
from __future__ import annotations

import collections
import json
import math
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
STUDY = "OutriggerBeamsT3"
UPPER, WIDE, MAIN = (650, 950), (950, 1150), (650, 1050)         # width and depth in mm
WIDE_LEVELS = (48., 51.8, 99.6)                                   # floors of storeys 12, 13 and 25 in m


def size_at(z, now):
    """Size of a beam at height ``z`` that has the size ``now`` in Trial 1."""
    if now != MAIN:
        if min(abs(z - level) for level in WIDE_LEVELS) > .01:
            raise ValueError(f"A wide beam at {z:g} m belongs to no outrigger, belt or cap storey.")
        return WIDE
    return UPPER if WIDE_LEVELS[1] + .01 < z < WIDE_LEVELS[2] - .01 else MAIN


def section_gate(text):
    """The size check of the Trial 1 engine with the new name and the depth of 950 mm. Every other rule stays."""
    for old, new in ((f'CURRENT_STUDY = "OutriggerBeamsT1"', f'CURRENT_STUDY = "{STUDY}"'), ("for d in (1050, 1150) for w in", "for d in (950, 1050, 1150) for w in"),
                     ("else (1050, 1150)) or widths[key] > d", "else (950, 1050, 1150)) or widths[key] > d")):
        if text.count(old) != 1:
            raise ValueError(f"The size check of the engine changed: {old}")
        text = text.replace(old, new)
    compile(text, "common_sections.py", "exec")
    return text


def compare(parent, data, sizes):
    """Only the beams of the list may differ from Trial 1. Returns how many frame pieces changed."""
    seen = 0
    for a, b in zip(parent["frames"], data["frames"], strict=True):
        if a["category"] != "BEAM" or a["object"] not in sizes:
            assert a == b, a["object"]
            continue
        w, h = (v / 1000 for v in sizes[a["object"]])
        p, q = a["properties"], b["properties"]
        assert (b["physical_width_m"], b["physical_depth_m"], q["section"]) == (w, h, "Beam {}*{}".format(*sizes[a["object"]]))
        assert all(math.isclose(q[k], v, rel_tol=1e-9) for k, v in dict(A=w * h, Iy=w * h ** 3 / 12, Iz=h * w ** 3 / 12).items()) and all(q[k] == p[k] for k in ("E", "G", "weight"))
        assert dict(a, properties=q, physical_width_m=w, physical_depth_m=h) == b
        seen += 1
    for key in ("nodes", "shells", "supports", "diaphragms", "added_wall_mesh_support_tags"):
        assert data[key] == parent[key], key
    return seen


def build(outputs, layout):
    sys.path[:0] = [str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
    import build_trials as first

    sys.path.insert(0, str(first.SHARED))
    import build_pair as shared

    old, root = outputs / "OutriggerBeams/T1", outputs / "OutriggerBeams/T3"
    source, case, code = old / "Cases" / layout, root / "Cases" / layout, root / "Engine"
    receipt = shared.read(old / ("Built.json" if layout == "M5" else f"Built_{layout}.json"))
    assert shared.digest(source / first.MODEL) == receipt["model_sha256"] and shared.digest(source / first.CONFIG) == receipt["config_sha256"]
    case.mkdir(parents=True)
    cfg, parent = shared.read(source / first.CONFIG), shared.read(source / first.MODEL)
    sizes = {}
    for frame in parent["frames"]:
        if frame["category"] == "BEAM":
            name, now = str(frame["object"]), (round(1e3 * frame["physical_width_m"]), round(1e3 * frame["physical_depth_m"]))
            new = size_at(float(parent["nodes"][str(frame["nodes"][0])][2]), now)
            assert sizes.setdefault(name, new) == new
            if new != now:
                cfg["beam_widths_mm"][name], cfg["beam_depths_mm"][name] = new
                cfg["frame_property_overrides"][name] = dict(assigned_section="Beam {}*{}".format(*new), width_m=new[0] / 1000, depth_m=new[1] / 1000)
    changed = {k: v for k, v in sizes.items() if any(str(f["object"]) == k and (round(1e3 * f["physical_width_m"]), round(1e3 * f["physical_depth_m"])) != v
                                                     for f in parent["frames"] if f["category"] == "BEAM")}
    cfg["member_scope"].update(study=STUDY, parent=receipt["model_sha256"], status="LINEAR TRIAL. Not approved for nonlinear runs or design.")
    os.chdir(root)
    sys.path.insert(0, str(code))
    from components.model import assembly, outrigger_layout as places
    for name in (places.METADATA, places.ASSIGNMENTS, places.MATERIALS, places.TOPOLOGY, places.LOADS):
        if (source / name).is_file():
            shutil.copyfile(source / name, case / name)
    (case / first.CONFIG).write_text(json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n", "utf8", newline="")
    _, report = assembly.prepare_complete_export(case, runtime_dir=code)
    assert report.get("elastic_assembled"), str(report.get("assembly_errors"))[:900]
    data = shared.read(case / first.MODEL)
    pieces = compare(parent, data, changed)
    beams = sum(float(b["selected_weight_kN"]) - float(a["selected_weight_kN"]) for a, b in zip(shared.table(source / first.LEDGER), shared.table(case / first.LEDGER), strict=True))
    model = shared.digest(case / first.MODEL)
    assert math.isclose(data["total_downward_load_kN"] - parent["total_downward_load_kN"], beams, abs_tol=1e-3)
    (case / first.LAYOUT).write_text(json.dumps(dict(shared.read(source / first.LAYOUT), model_sha256=model, trial_parent=receipt["model_sha256"]), indent=2) + "\n", "utf8", newline="")
    (case / first.SITE).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / first.SITE, case / first.SITE)
    dampers = first.carry_dampers(source, case, receipt["model_sha256"], model, shared.digest(case / first.CONFIG), cfg)
    row = dict(trial="T3", study=STUDY, layout=layout, steel_legs=first.LEGS[layout], dampers=dampers, beams=len(changed), pieces=pieces,
               sizes_mm={"{} x {}".format(*k): n for k, n in sorted(collections.Counter(sizes.values()).items())}, brace_mm=receipt["brace_mm"], beam_weight_change_kN=beams,
               parent_total_kN=parent["total_downward_load_kN"], total_kN=data["total_downward_load_kN"], model_sha256=model, config_sha256=data["config_sha256"], parent=receipt["model_sha256"])
    (root / ("Built.json" if layout == "M5" else f"Built_{layout}.json")).write_text(json.dumps(row, indent=2) + "\n", "utf8")
    return row


def copy_engine(outputs):
    """The engine of Trial 1 with the new size check, copied once."""
    old, new = outputs / "OutriggerBeams/T1/Engine", outputs / "OutriggerBeams/T3/Engine"
    path = "components/model/common_sections.py"
    text = section_gate((old / path).read_text("utf8"))
    if not new.is_dir():
        shutil.copytree(old, new, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (new / path).write_text(text, "utf8", newline="")
    elif (new / path).read_text("utf8") != text:
        raise ValueError("The engine of Trial 3 is not the one of Trial 1 with the new size check.")


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    place, layouts = Path(sys.argv[1]).resolve(), sys.argv[2:] or [f"M{i}" for i in range(7)]
    copy_engine(place)
    with ProcessPoolExecutor(min(7, len(layouts)), max_tasks_per_child=1) as pool:
        for item in pool.map(build, [place] * len(layouts), layouts):
            print(json.dumps(item), flush=True)
