"""Build the two M5 trials with smaller beams above the steel braces. No solver runs here.

Trial 1 keeps the 406.4 x 20 mm round brace. Trial 2 uses 457 x 22.2 mm. Both keep every other part of the parent model L5R40.
Run from the repository root:  python -B docs/validation/20261230_OUTRIGGER_BEAMS/build_trials.py <outputs folder> <new folder> [T1 T2]
``--layouts M0 M1 M2 M3 M4 M6`` puts the beams of Trial 1 into the other layouts, beside the finished M5. They use the same size check.
[REF NBC105-2025 Annex A 4.1.1(c), printed p. 60; ANSI/AISC 341-22 F2.3(b), printed p. 9.1-69; README.md beside this file]
"""
import collections
import json
import math
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "20261230_REVIEW46/BuildPair"
CONFIG, MODEL = "OpenSees_Complete_Model_Config_V118.json", "OpenSees_Complete_Model_Data_V118.json"
LEDGER = "ETABS_OpenSees_Beam_Weight_Reconciliation.csv"
CODE = "components/model/common_sections.py"
RUNTIME = "OpenSees_Runtime_V118"
SITE = "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/Site_Values.json"
LAYOUT = "Outrigger_Layout.json"
DEPTH = 1150                                    # mm. A quarter of the clear span of 4.7 m is 1,175 mm
TRIALS = {"T1": (950, (406.4, 20)), "T2": (1100, (457, 22.2))}      # beam width in mm, outer diameter and wall of the brace in mm


LEGS = {"M0": 0, "M1": 20, "M2": 0, "M3": 56, "M4": 36, "M5": 112, "M6": 72}                 # steel tubes in the model, the dampers come on top


def parent_of(outputs, layout):
    """Folder and build receipt of the present building in one layout: plates 55 mm in storeys 1 to 5 and 36 mm above."""
    root = outputs / ("Study40/Lower5" if layout == "M5" else f"Study42/L5/{layout}")
    return root / "Cases" / layout, root / "Build" / f"Built{layout}.json"


def study(label):
    return "OutriggerBeams" + label


def section_gate(text, label):
    """The size check of the engine with the sizes of this trial. Every other rule in it stays as it is."""
    width, tube = TRIALS[label]
    changes = [('CURRENT_STUDY = "L5R40"', f'CURRENT_STUDY = "{study(label)}"'),
               ("if plates != {PLATE,.040,.045,.050,.055}:", "if plates != {PLATE,.055}:"),
               ("value not in ((REQUIRED[key],) if key in TRIAL_SPANS", f"value not in (({width},) if key in TRIAL_SPANS"),
               ("d not in ((REQUIRED[key],) if key in TRIAL_SPANS", f"d not in (({DEPTH},) if key in TRIAL_SPANS"),
               ("56 specific square section beams", f"56 beams of {width} x {DEPTH} mm above the braces")]
    if tube != (406.4, 20):
        changes.append(("ROUND_MM = 406.4, 20", f"ROUND_MM = {tube[0]}, {tube[1]}"))
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"The size check of the engine changed: {old}")
        text = text.replace(old, new)
    compile(text, CODE, "exec")
    return text


def changed_sizes(cfg, spans, width):
    """Put the new beam size into the configuration. Returns the old sizes."""
    old = {}
    for name in spans:
        old[name] = cfg["beam_widths_mm"][name], cfg["beam_depths_mm"][name]
        cfg["beam_widths_mm"][name], cfg["beam_depths_mm"][name] = width, DEPTH
        cfg["frame_property_overrides"][name] = dict(assigned_section=f"Beam {width}*{DEPTH}", width_m=width / 1000, depth_m=DEPTH / 1000)
    return old


def compare(parent, data, spans, width, tube, layout="M5"):
    """Only the listed beams and, in Trial 2, the braces may differ from the parent. Returns the brace weight change in kN."""
    d, t = (v / 1000 for v in tube)
    area, inertia = math.pi * (d - t) * t, math.pi / 64 * (d ** 4 - (d - 2 * t) ** 4)
    w, h, steel, seen = width / 1000, DEPTH / 1000, 0., collections.Counter()
    for a, b in zip(parent["frames"], data["frames"], strict=True):
        p, q = a["properties"], b["properties"]
        if a["category"] == "BEAM" and a["object"] in spans:
            want = dict(A=w * h, Iy=w * h ** 3 / 12, Iz=h * w ** 3 / 12)
            assert (b["physical_width_m"], b["physical_depth_m"], q["section"]) == (w, h, f"Beam {width}*{DEPTH}")
        elif a["category"] == "BRACE" and p.get("round_m") == [.4064, .02]:
            want = dict(A=area, Iy=inertia, Iz=inertia, J=2 * inertia)
            assert q["round_m"] == [d, t] and all(b[k] for k in ("hinged_brace", "release_i", "release_j"))
            steel += (q["A"] - p["A"]) * b["length"] * q["weight"]
        else:
            assert a == b
            continue
        seen[a["category"]] += 1
        assert all(math.isclose(q[k], v, rel_tol=1e-9) for k, v in want.items()) and all(q[k] == p[k] for k in ("E", "G", "weight"))
        assert dict(a, properties=q, physical_width_m=b["physical_width_m"], physical_depth_m=b["physical_depth_m"]) == b
    assert seen["BEAM"] == 248 and seen["BRACE"] == LEGS[layout]
    for key in ("nodes", "shells", "supports", "diaphragms", "added_wall_mesh_support_tags"):
        assert data[key] == parent[key], key
    return steel


def carry_dampers(source, case, parent_hash, model_hash, config_hash, cfg):
    """The dampers keep their places, damping and stiffness. Their record is bound to the new model. Returns how many there are."""
    if not cfg["outrigger_layout"]["damped"]:
        return 0
    from components.inputs.output_contract import atomic_json
    from components.model import damper_hosts

    record = json.loads(damper_hosts.review_path(source, parent_hash).read_bytes())
    assert record["identity"]["model_sha256"] == parent_hash
    record["identity"] = dict(record["identity"], model_sha256=model_hash, config_sha256=config_hash)
    path = damper_hosts.review_path(case, model_hash)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, record)
    hosts = damper_hosts.trial_hosts(case, model_hash, config_hash, cfg)
    assert set(hosts) == {r["source_frame"] for r in record["proposed"]}
    return len(hosts)


def build(outputs, target, label, layout="M5"):
    sys.path.insert(0, str(SHARED))
    import build_pair as shared

    frozen = outputs / "Study40/Lower5"
    engine = frozen / "Engine"
    source, receipt = parent_of(outputs, layout)
    receipt = shared.read(receipt)
    parent_hash = receipt["model_sha256"]
    assert shared.digest(source / MODEL) == parent_hash and shared.digest(source / CONFIG) == receipt["config_sha256"]
    assert layout != "M5" or parent_hash == shared.PARENT
    width, tube = TRIALS[label]
    root = target / label
    code, case = root / "Engine", root / "Cases" / layout
    case.mkdir(parents=True)
    if layout == "M5":
        shutil.copytree(engine, code, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (code / CODE).write_text(section_gate((engine / CODE).read_text("utf8"), label), "utf8", newline="")
    elif (code / CODE).read_text("utf8") != section_gate((engine / CODE).read_text("utf8"), label):
        raise ValueError("The engine of the trial is not the one that built M5.")
    cfg, parent = shared.read(source / CONFIG), shared.read(source / MODEL)
    spans = {r["beam"] for r in shared.table(SHARED.parents[2] / "../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_46/Receivers.csv")}
    assert len(spans) == 56
    old = changed_sizes(cfg, spans, width)
    cfg["core_trial"]["steel_round_mm"] = [float(v) for v in tube]
    cfg["member_scope"].update(study=study(label), parent=parent_hash, status="LINEAR TRIAL. Not approved for nonlinear runs or design.")
    os.chdir(root)
    sys.path.insert(0, str(code))
    from components.model import assembly, outrigger_layout as places
    for name in (places.METADATA, places.ASSIGNMENTS, places.MATERIALS, places.TOPOLOGY, places.LOADS):
        if (source / name).is_file():
            shutil.copyfile(source / name, case / name)
    (case / CONFIG).write_text(json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n", "utf8", newline="")
    _, report = assembly.prepare_complete_export(case, runtime_dir=code)
    assert report.get("elastic_assembled"), str(report.get("assembly_errors"))[:900]
    data = shared.read(case / MODEL)
    steel = compare(parent, data, spans, width, tube, layout)
    beams = sum(float(b["selected_weight_kN"]) - float(a["selected_weight_kN"]) for a, b in zip(shared.table(source / LEDGER), shared.table(case / LEDGER), strict=True))
    model = shared.digest(case / MODEL)
    assert math.isclose(data["total_downward_load_kN"] - parent["total_downward_load_kN"], beams + steel, abs_tol=1e-3)
    (case / LAYOUT).write_text(json.dumps(dict(shared.read(source / LAYOUT), model_sha256=model, trial_parent=parent_hash), indent=2) + "\n", "utf8", newline="")
    (case / SITE).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / SITE, case / SITE)
    dampers = carry_dampers(source, case, parent_hash, model, shared.digest(case / CONFIG), cfg)
    row = dict(trial=label, study=study(label), layout=layout, steel_legs=LEGS[layout], dampers=dampers, beams=len(spans), width_mm=width, depth_mm=DEPTH, brace_mm=list(tube),
               former_mm=sorted({f"{a}x{b}" for a, b in old.values()}), beam_weight_change_kN=beams, brace_weight_change_kN=steel,
               parent_total_kN=parent["total_downward_load_kN"], total_kN=data["total_downward_load_kN"], model_sha256=model, config_sha256=data["config_sha256"], parent=parent_hash)
    (root / ("Built.json" if layout == "M5" else f"Built_{layout}.json")).write_text(json.dumps(row, indent=2) + "\n", "utf8")
    return row


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    place, new = (Path(v).resolve() for v in sys.argv[1:3])
    names = sys.argv[3:] or list(TRIALS)
    jobs = [("T1", m) for m in names[names.index("--layouts") + 1:]] if "--layouts" in names else [(n, "M5") for n in names]
    with ProcessPoolExecutor(min(3, len(jobs))) as pool:
        for item in pool.map(build, [place] * len(jobs), [new] * len(jobs), *zip(*jobs)):
            print(json.dumps(item), flush=True)
