"""Case-bound FVD sizing evidence, ground motions and solver checks.

[REF docs/source/components/ui/studio_device_workflow.py.md]
"""
from __future__ import annotations

from collections import defaultdict
import csv
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file
from components.ui import opensees_studio_inputs as inputs
from components.ui import studio_damped_nltha as damped
from components.ui import studio_kobe_replay as kobe
from components.ui import studio_outrigger_study as study
from components.ui import studio_own_checks as own
from components.ui import studio_results as saved
from components.ui.opensees_studio_fvd import load_fvd_overrides
from tools.kobe_recovery import inverted_design as design

ACTION = "FVD_MOTIONS"
LABEL = "FVD sizing, ground motions & damped NLTHA"


RUN_ACTION = "DAMPED_NLTHA"
RUN_LABEL = "Run damped-outrigger NLTHA with FVDs"
STUDY_ACTION = "OUTRIGGER_STOREY_STUDY"
STUDY_LABEL = "Outrigger storey sweep & FVD review"
OWN_ACTION = "MY_OWN_CHECKS"
OWN_LABEL = "My own checks (runs, walls, solver, braces, tests)"
RESULTS_ACTION = "RESULTS_AND_SOURCES"
RESULTS_LABEL = "Reports folder, curves, code clauses and literature"
ACTIONS = {ACTION: 0, RUN_ACTION: 3, STUDY_ACTION: 5, OWN_ACTION: 6, RESULTS_ACTION: 7}


def _receipt(case):
    return require_unlinked_export_path(inputs._motion_folder(case).parent / "Inverted_V_Review.json")


def _case_list(case):
    return require_unlinked_export_path(_receipt(case).with_name("Study_cases.json"))


def _link_cases(case, folder):
    """Discover only M0 through M6 and their verified parent. Never inherit the parent's device data."""
    from components.ui.opensees_studio_case import load_case

    choices = {}
    owner = None
    for n in range(7):
        name = f"M{n}"
        variant = load_case(Path(folder) / name)
        cfg = json.loads(variant.config_path.read_bytes())["outrigger_layout"]
        source = Path(cfg["source_export"])
        if owner is None:
            owner = load_case(source)
        if (cfg["variant"] != name or source.resolve() != owner.root.resolve()
                or cfg["source_sha256"]["OpenSees_Complete_Model_Data_V118.json"] != owner.model_sha256
                or cfg["source_sha256"]["OpenSees_Complete_Model_Config_V118.json"] != owner.config_sha256):
            raise ValueError(f"{name} has a different source or layout identity.")
        choices[name] = dict(root=str(variant.root), identity=inputs._identity(variant))
    choices["Source study"] = dict(root=str(owner.root), identity=inputs._identity(owner))
    atomic_json(_case_list(case), dict(identity=inputs._identity(case), choices=choices))
    return choices


def _layout_for_review(name, entry):
    from components.ui.opensees_studio_case import load_case

    variant = load_case(Path(entry["root"]))
    if inputs._identity(variant) != entry["identity"]:
        raise ValueError(f"{name} changed. Relink the study folder.")
    cfg = json.loads(variant.config_path.read_bytes())["outrigger_layout"]
    if cfg["variant"] != name:
        raise ValueError(f"Incorrect layout for {name}.")
    return variant


def _readiness_rows(choices):
    """Read seven independent input checks. Never infer sign-off from available files."""
    from components.model.readiness import diagnose_nonlinear_readiness, readiness_manifest_for_run
    from components.ui.opensees_studio_case import load_case

    owner = choices["Source study"]
    if inputs._identity(load_case(Path(owner["root"]))) != owner["identity"]:
        raise ValueError("Source study changed. Relink the study folder.")
    rows = {}
    for i in range(7):
        name = f"M{i}"
        variant = _layout_for_review(name, choices[name])
        cfg = json.loads(variant.config_path.read_bytes())["outrigger_layout"]
        hashes = cfg["source_sha256"]
        if (Path(cfg["source_export"]).resolve() != Path(owner["root"]).resolve()
                or hashes["OpenSees_Complete_Model_Data_V118.json"] != owner["identity"]["model_sha256"]
                or hashes["OpenSees_Complete_Model_Config_V118.json"] != owner["identity"]["config_sha256"]):
            raise ValueError(f"{name} belongs to another source study.")
        model = variant.root / "OpenSees_Complete_Nonlinear_Model.py"
        check = diagnose_nonlinear_readiness(dict(model_script=str(model), analysis_intent="THESIS_NLTHA"))
        path = require_unlinked_export_path(readiness_manifest_for_run(model))
        snapshot = json.loads(path.read_bytes()).get("available_project_values", {}) if path.is_file() else {}
        evidence = None
        if (snapshot.get("model_data_sha256") == variant.model_sha256
                and snapshot.get("source_files", {}).get(variant.config_path.name, {}).get("sha256")
                == variant.config_sha256):
            evidence = sum(bool(v["evidence_files"]) for v in snapshot["checklist_candidates"].values())
        codes = [item["code"] for item in check["blockers"]]
        preload = _preload_result(variant)
        rows[name] = dict(identity=inputs._identity(variant), candidate_checks=evidence, preload=preload,
                          unchecked=sum(c.startswith("check_false:") for c in codes),
                          blockers=check["blockers"], ready=check["ready"])
    return rows


def _preload_result(case):
    folder = require_unlinked_export_path(case.root / "02_GRAVITY" / "SLS_Edge_Check")
    for path in sorted(folder.glob("*/Check.json"), reverse=True):
        row = json.loads(require_unlinked_export_path(path).read_bytes())
        if (row.get("model_sha256") == case.model_sha256 and row.get("config_sha256") == case.config_sha256
                and row.get("scope") == "ELASTIC_SLS_SEISMIC_PRELOAD_ONLY"):
            return row
    return {}


def _check_suite(report, motions, layout, basis):
    expected = {(a["event"], orientation): order
                for a, b in zip(motions[::2], motions[1::2], strict=True)
                for orientation, order in (("XY", (a, b)), ("YX", (b, a)))}
    if len(expected) != 16:
        raise ValueError("Link all eight registered pairs for the common sizing check.")
    for row in report["inputs"]:
        pair = expected.pop((row["event"], row["assignment"]), None)
        if (not pair or row["layout"] != layout or row["basis"] != basis
                or [row["x_sha256"], row["y_sha256"]] != [m["source_sha256"] for m in pair]
                or row["ends"] != [m["duration"] for m in pair]
                or row["duration_s"] != min(row["ends"])):
            raise ValueError("Changed motion, clock, basis or repeated orientation in sizing evidence.")
    if expected:
        raise ValueError("Missing sizing orientations.")


def _project_legs(payload, original, plan, points, cd):
    """Map coordinates independently of mesh tags. Check the source member and both beam arms."""
    coords = payload["nodes"]
    index = defaultdict(list)
    for tag, xyz in coords.items():
        index[tuple(round(v, 7) for v in xyz)].append(int(tag))
    beams, braces = defaultdict(list), defaultdict(list)
    for frame in payload["frames"]:
        i, j = frame["nodes"]
        if frame["category"] == "BEAM":
            beams[i].append(coords[str(j)])
            beams[j].append(coords[str(i)])
        if frame["category"] == "BRACE":
            braces[str(frame["object"])].append({i, j})

    def target(tag):
        xyz = original["nodes"][str(tag)]
        matches = index[tuple(round(v, 7) for v in xyz)]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous work point at {xyz}.")
        return matches[0]

    rows = []
    for host, leg in zip(plan, design.legs(plan, points, cd), strict=True):
        i, other = map(target, host["nodes"])
        j = target(leg["node_j"])
        axis = "XY".index(leg["axis"])
        start, top, mid = (coords[str(t)] for t in (i, other, j))
        sides = {p[axis] > mid[axis] for p in beams[j]
                 if abs(p[axis]-mid[axis]) > 1e-7 and abs(p[1-axis]-mid[1-axis]) < 1e-7
                 and abs(p[2]-mid[2]) < 1e-7}
        if (braces[str(host["source_frame"])] != [{i, other}] or sides != {False, True}
                or abs(mid[axis] - (start[axis]+top[axis])/2) > 1e-7
                or abs(start[1-axis]-mid[1-axis]) > 1e-7 or abs(top[1-axis]-mid[1-axis]) > 1e-7
                or abs(mid[2]-top[2]) > 1e-7 or abs(mid[2]-start[2]-3.8) > 1e-7
                or abs(math.dist(start, mid) - design.LENGTH) > 1e-7):
            raise ValueError(f"Check host brace and beam arms at proposed apex {j}.")
        rows.append(dict(storey=leg["storey"], axis=leg["axis"], bay=leg["bay"],
                         source_frame=leg["source_frame"], node_i=i, node_j=j, parameters=leg["parameters"]))
    return rows


def sizing(case, home):
    """Re-evaluate the common grid from archived reduced histories. No solver inputs are edited.

    [REF docs/source/components/ui/studio_device_workflow.py.md]
    """
    home = require_unlinked_export_path(Path(home).absolute())
    base = home / "Layouts_Study/Diagonal/Apex"
    motions = inputs._linked_motions(case)
    data, tests = design.shared(home)
    chosen = design.comparison(tests)
    cfg = json.loads(case.config_path.read_bytes())
    layout = (cfg.get("outrigger_layout") or {}).get("variant")
    proposed, grid, sources = [], [], {}
    for key, trials in tests.items():
        plan, points, basis = data[key]
        sources[key] = plan["model_sha256"]
        if key == layout:
            original = design.read(base / "Bases" / key / "model/OpenSees_Complete_Model_Data_V118.json")
            proposed = _project_legs(case.payload, original, plan["links"], points, chosen)
        for trial in trials:
            cd = trial["nominal"]
            report = base / key / design.folder(cd) / "Report.json"
            if sha256_file(report) != trial["source"]:
                raise ValueError("Sizing report changed during review.")
            _check_suite(design.read(report), motions, key, basis)
            force = design.reserve_force(trial)
            grid.append(dict(layout=key, cd=cd, drift=trial["checks"][0]["drift"],
                             force=trial["bound"]["force"], travel=trial["bound"]["stroke"],
                             reserve=force, margin=design.rating.FORCE_LIMIT-force,
                             eligible=trial["eligible"] and force <= design.rating.FORCE_LIMIT,
                             report_sha256=trial["source"]))
    params = dict(data["M2"][0]["links"][0]["parameters"], Cd=chosen)
    return dict(identity=inputs._identity(case), archive=str(home), sources=sources, layout=layout,
                selected=params, grid=grid, proposed=proposed, active=False,
                scope="Historical reduced study. Proposed work points only. No solver assignments.")


def save_review(case, result):
    """[REF docs/source/components/ui/studio_device_workflow.py.md]"""
    if result["identity"] != inputs._identity(case) or result["active"] is not False:
        raise ValueError("Reopen the model before saving a review.")
    path = _receipt(case)
    atomic_json(path, result)
    return path


def _benchmarks(case):
    """Compare complete prefixes at identical times and device IDs, excluding gravity time."""
    folder = case.root / "07_NONLINEAR_TIME_HISTORY" / kobe.STATE
    runs = {}
    for path in sorted(folder.glob("*/Completed.json"), key=lambda p: p.stat().st_mtime_ns):
        row = json.loads(require_unlinked_export_path(path).read_bytes())
        key = row["orientation"]
        method = tuple(row.get("algorithm", ["Newton"]))
        if (row.get("status") not in ("COMPLETE_PREFIX_ONLY", "COMPLETE_PEAK_WINDOW_ONLY")
                or row.get("model_sha256") != case.model_sha256 or row.get("accepted_steps") != 10
                or row.get("dt_s") != .01 or not math.isclose(row["accepted_s"], .1)
                or method not in (("Newton",), ("KrylovNewton", "-maxDim", 5))):
            continue
        card = json.loads(require_unlinked_export_path(path.parent / "Inputs.json").read_bytes())
        if card["orientation"] != key or card["model_sha256"] != case.model_sha256:
            raise ValueError("Replay input identity differs.")
        if tuple(card.pop("algorithm", ["Newton"])) != method or card["duration_s"] != .1:
            raise ValueError("Replay method or duration mismatch.")
        runs[key, method[0]] = path.parent, row, card
    lines = []
    for key in ("XY", "YX"):
        ref, alt = (runs.get((key, m)) for m in ("Newton", "KrylovNewton"))
        if not ref or not alt:
            lines.append(f"{key}   Run both 0.10 s methods to compare.")
            continue
        if ref[2] != alt[2]:
            raise ValueError(f"{key} replay cards differ. Repeat both methods.")
        force = drift = 0.
        for name, suffix, expected in (("Device", "_force_kN", 48), ("Story_and_Base", "_drift", 100)):
            def read(folder):
                path = require_unlinked_export_path(folder / f"Kobe_{name}_History.csv")
                with path.open(newline="") as stream:
                    return list(csv.DictReader(stream))
            a, b = read(ref[0]), read(alt[0])
            if len(a) != 10 or len(b) != 10:
                raise ValueError("Incomplete benchmark histories.")
            cols = [c for c in a[0] if c.endswith(suffix)]
            if len(cols) != expected or set(a[0]) != set(b[0]):
                raise ValueError("Benchmark channels differ.")
            for n, (x, y) in enumerate(zip(a, b), 1):
                if not all(math.isclose(float(r["time_s"]), n*.01, abs_tol=1e-9) for r in (x, y)):
                    raise ValueError("Benchmark clocks differ.")
                delta = [abs(float(x[c])-float(y[c])) for c in cols]
                if not all(map(math.isfinite, delta)):
                    raise ValueError("Nonfinite benchmark.")
                if name == "Device":
                    force = max(force, *delta)
                else:
                    drift = max(drift, *delta)
        t, u = ref[1]["solver_seconds"], alt[1]["solver_seconds"]
        if not (0 < t < math.inf and 0 < u < math.inf):
            raise ValueError("Invalid solver timings.")
        lines.append(f"{key}   Newton {t:.2f} s    Krylov {u:.2f} s    {t/u:.2f}×    "
                     f"max |ΔF| {force:.5f} kN    max |Δdrift| {drift:.3g}")
    return lines

def open_workflow(parent, case, *, tab=0):
    """[REF docs/source/components/ui/studio_device_workflow.py.md]"""
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    from components.ui.opensees_studio_module import _same_case, _launch_analysis
    from components.ui.opensees_studio_sequence import _kobe_panel
    from components.ui.output_folder import open_folder

    win = tk.Toplevel(parent)
    win.title(LABEL)
    win.geometry(f"{min(1060, win.winfo_screenwidth()-50)}x{min(740, win.winfo_screenheight()-100)}")
    ttk.Label(win, text=f"{case.root.name}   ·   {case.model_sha256[:12]}   ·   "
                        f"{case.payload.get('etabs_beam_weight_policy', 'Review units')}",
              font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=8)
    status = tk.StringVar(win)
    destinations = {}
    picker = ttk.Frame(win)
    picker.pack(fill="x", padx=12, pady=(0,5))
    target = ttk.Combobox(picker, state="readonly", width=16)
    target.pack(side="left")
    def list_cases():
        if _case_list(case).is_file():
            saved = json.loads(_case_list(case).read_bytes())
            if saved["identity"] != inputs._identity(case):
                raise ValueError("Relink the layout folder for this model.")
            destinations.clear()
            destinations.update(saved["choices"])
            target.configure(values=["Source study", *(f"M{i}" for i in range(7))])
            target.current(0)

    def link_cases():
        folder = filedialog.askdirectory(parent=win, title="Folder containing M0 through M6")
        if folder:
            status.set("Checking seven assemblies and their parent…")
            def ready(_):
                list_cases()
                status.set("Open a separate window for any review layout or its original source.")
            background(lambda: _link_cases(case, folder), ready)

    def visit():
        from components.ui.opensees_studio_case import load_case
        if not target.get():
            raise ValueError("Link a layout folder first.")
        entry = destinations[target.get()]
        other = load_case(Path(entry["root"]))
        if inputs._identity(other) != entry["identity"] or not other.can_launch_analyses:
            raise ValueError("The selected assembly changed. Relink the layout folder.")
        open_workflow(win, other)

    def workbench():
        from components.ui.opensees_studio_module import launch
        launch(win, case.root, expected_model_sha256=case.model_sha256)
    ttk.Label(win, textvariable=status, wraplength=930).pack(side="bottom", anchor="w", padx=12, pady=6)
    bar = ttk.Frame(win)
    bar.pack(side="bottom", fill="x", padx=10)
    tabs = ttk.Notebook(win)
    tabs.pack(expand=True, fill="both", padx=10, pady=5)
    sizing_tab, motion_tab, solver_tab, damped_tab = [ttk.Frame(tabs, padding=8) for _ in range(4)]
    for panel, title in ((sizing_tab, "1   Inverted-V sizing"), (motion_tab, "2   Ground motions"),
                         (solver_tab, "3   Kobe · Newton vs Krylov"), (damped_tab, damped.TITLE)):
        tabs.add(panel, text=title)
    readiness_tab = ttk.Frame(tabs, padding=8)
    tabs.add(readiness_tab, text="5   NLTHA readiness")
    study_tab = ttk.Frame(tabs, padding=8)
    tabs.add(study_tab, text=study.TITLE)
    own_tab = ttk.Frame(tabs, padding=8)
    tabs.add(own_tab, text=own.TITLE)
    saved_tab = ttk.Frame(tabs, padding=8)
    tabs.add(saved_tab, text=saved.TITLE)

    job = None
    def background(work, finish):
        from concurrent.futures import ThreadPoolExecutor
        nonlocal job
        if job is not None:
            raise ValueError("Please wait for the current review to finish.")
        pool = ThreadPoolExecutor(max_workers=1)
        job = pool.submit(work)
        pool.shutdown(wait=False)
        def poll():
            nonlocal job
            if not job.done():
                win.after(150, poll)
                return
            result, job = job, None
            guarded(lambda:finish(result.result()))()
        win.after(150, poll)

    def guarded(callback):
        def call():
            try:
                _same_case(case)
                return callback()
            except (ValueError, RuntimeError, OSError, KeyError, TypeError, IndexError, tk.TclError) as exc:
                status.set(str(exc))
                messagebox.showerror(LABEL, str(exc), parent=win)
        return call

    for text, fn in (("Open case", visit), ("Link M0–M6 folder…", link_cases),
                     ("Module 37 · both Studios", workbench)):
        ttk.Button(picker,text=text,command=guarded(fn)).pack(side="left",padx=4)
    try:
        list_cases()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        status.set(f"Check layout links. {exc}")

    def table(frame, fields, height):
        box = ttk.Frame(frame)
        box.pack(fill="both", expand=True, pady=5)
        t = ttk.Treeview(box, show="headings", columns=list(fields), height=height)
        for col, width in fields.items():
            t.heading(col, text=col)
            t.column(col, width=width, minwidth=54, anchor="center")
        scroll = ttk.Scrollbar(box, command=t.yview)
        scroll.pack(side="right", fill="y")
        t.configure(yscrollcommand=scroll.set)
        t.pack(expand=True, fill="both")
        return t

    from components.sections import retained_fvd
    retained = None
    try:
        retained = retained_fvd.selection(case)
    except (KeyError, ValueError, OSError) as exc:
        status.set(f"R90 sizing unavailable. {exc}")
    details = tk.StringVar(win, value="Link the study folder containing Layouts_Study to compare M2, M4 and M6.")
    ttk.Label(sizing_tab, textvariable=details, wraplength=940).pack(anchor="w")
    grid = table(sizing_tab, {"Layout":68, "Cd":74, "Drift %":82, "Bound kN":96, "Travel mm":94,
                             "1.30v kN":96, "Margin kN":96, "Screen":100}, 12)
    if retained:
        grid.heading("Travel mm", text="Design mm")
        grid.heading("1.30v kN", text="Design kN")
    grid.tag_configure("chosen", background="#d4efe8", foreground="#10453b")
    grid.tag_configure("fail", foreground="#9c2c24")
    ttk.Label(sizing_tab, text="Reduced centre drift · 0.85 / 1 / 1.15 Cd · 3,000 kN and 125 mm assumed limits · "
              "10 mm travel allowance. The speed sensitivity is a research check.").pack(anchor="w")
    note = tk.StringVar(win)
    ttk.Label(sizing_tab, textvariable=note, wraplength=940).pack(anchor="w")
    legs = table(sizing_tab, {"Storey":70,"Axis":60,"Bay":100,"Host brace":90,"Foot":85,"Beam apex":100}, 4)
    current = {}
    def show(result):
        if result["identity"] != inputs._identity(case) or result["active"] is not False:
            raise ValueError("Sizing review belongs to another case.")
        current.clear()
        current.update(result)
        grid.delete(*grid.get_children())
        legs.delete(*legs.get_children())
        p = result["selected"]
        details.set(f"Historical comparison   ·   576 reduced histories   ·   common Cd {p['Cd']:,} kN/(m/s)^α"
                    f"   ·   K {p['K']:,.2f} kN/m   ·   α {p['alpha']}\n"
                    "Smallest worst nominal drift among candidates passing all three layouts. Recheck to refresh.")
        if retained:
            details.set(retained_fvd.label(retained) + "\nR90 · eight pairs, XY and YX · maximum drift, design travel and force. "
                        "Cd 5200 uses the envelope of both time steps. Historical review kept separately.")
        for r in (retained_fvd.grid() if retained else result["grid"]):
            mark = "chosen" if r["cd"] == p["Cd"] else "pass" if r["eligible"] else "fail"
            grid.insert("", "end", tags=(mark,), values=(r["layout"], r["cd"], f"{r['drift']:.5f}",
                        *(f"{r[f]:,.2f}" for f in ("force", "travel", "reserve", "margin")), mark))
        for row in result["proposed"]:
            legs.insert("", "end", values=[row[k] for k in ("storey","axis","bay","source_frame","node_i","node_j")])
        active = sum(v["_active_file"] for v in load_fvd_overrides(case.root).values())
        note.set(f"{result['layout'] or 'Source case'}   ·   {len(result['proposed'])} proposed legs on this mesh   ·   "
                 f"{active} FVD entries in active override file. Review only. Joint and device capacities remain open.")
    def verify(browse):
        path = (filedialog.askdirectory(parent=win, title="Choose the folder containing Layouts_Study")
                if browse or not current else current["archive"])
        if not path:
            return
        status.set("Rechecking common properties, eight pairs, both directions and beam work points…")
        def ready(result):
            save_review(case, result)
            show(result)
            status.set("Rechecked against study files. The selected assembly and its solver assignments are unchanged.")
        background(lambda:sizing(case, path), ready)
    sizing_actions = ttk.Frame(sizing_tab)
    sizing_actions.pack(fill="x")
    def stage_resize():
        from components.sections.fvd_nonlinear_resize import launch
        launch(win, case.root)
    if retained:
        if not int(retained["legs"]):
            details.set(retained_fvd.label(retained) + " · see M2, M4 and M6 for the retained damper sizing.")
        ttk.Button(sizing_actions, text="R90 · Cd 5200", command=guarded(lambda: retained_fvd.open_report(case))).pack(side="left")
    historical = () if retained else (("Link sizing study…",lambda:verify(True)), ("Recheck sizing",lambda:verify(False)))
    for text, fn in (*historical,
                     ("View inverted V",lambda:draw_bay()),
                     ("Stage separate sizing…",stage_resize),
                     ("Review files", lambda:open_folder(_receipt(case).parent, parent=win, title=LABEL))):
        ttk.Button(sizing_actions,text=text,command=guarded(fn)).pack(side="left", padx=3)
    def draw_bay():
        if not current.get("proposed"):
            raise ValueError("Open M2, M4 or M6 with a linked sizing review and select a leg.")
        selected = legs.selection()
        leg = current["proposed"][legs.index(selected[0]) if selected else 0]
        pair = [r for r in current["proposed"] if r["node_j"] == leg["node_j"]]
        if len(pair) != 2:
            raise ValueError("Expected a shared beam midpoint with two legs.")
        coords = case.payload["nodes"]
        axis = "XY".index(leg["axis"])
        pair.sort(key=lambda r:coords[str(r["node_i"])][axis])
        diagram = tk.Toplevel(win)
        diagram.title(f"Proposed inverted V · {current['layout']} · {leg['bay']} · storey {leg['storey']}")
        canvas = tk.Canvas(diagram, width=550, height=385, background="#f7fafb")
        canvas.pack()
        canvas.create_line(65,305,65,39,485,39,485,305,width=9,fill="#29465a")
        canvas.create_text(275,17,text=f"Beam midpoint {leg['node_j']}    ·    6 m bay")
        for x, item in zip((65,485),pair):
            canvas.create_line(x,305,275,39,width=4,fill="#176c69")
            canvas.create_line(x*.65+275*.35,212,x*.35+275*.65,132,width=16,fill="#176c69")
            canvas.create_text(x,324,text=f"Node {item['node_i']}")
            canvas.create_text(x+35 if x==65 else x-35,145,text=f"Host {item['source_frame']}")
        canvas.create_text(275,354,text="3.8 m rise   ·   4.8415 m work line   ·   proposal only")
    if _receipt(case).is_file():
        try:
            show(json.loads(_receipt(case).read_bytes()))
        except (KeyError, TypeError, ValueError, OSError) as exc:
            status.set(f"Relink sizing evidence. {exc}")

    ttk.Label(motion_tab, text="Select complete pairs for LTHA and NLTHA. Ctrl-click for several. "
              "Both XY and YX run. The sizing grid always uses all eight pairs.").pack(anchor="w")
    motions = table(motion_tab, {"Event":130,"Field":120,"A dt (s)":80,"B dt (s)":80,"A end (s)":90,
                                "B end (s)":90,"PGA A (g)":90,"PGA B (g)":90}, 9)
    chosen = tk.StringVar(win)
    ttk.Label(motion_tab, textvariable=chosen, wraplength=930).pack(anchor="w", pady=6)
    def update(_event=None):
        ids = motions.selection()
        chosen.set(f"{len(ids)} pairs · {2*len(ids)} orientations   " + ", ".join(ids))
    motions.bind("<<TreeviewSelect>>", update)
    def refresh():
        motions.delete(*motions.get_children())
        records = inputs._linked_motions(case)
        pairs = inputs.linked_gui_pairs(case)
        if not pairs:
            chosen.set("Choose the folder containing the eight registered A/B motion pairs.")
            return
        for p, a, b in zip(pairs, records[::2], records[1::2], strict=True):
            peaks = [max(abs(float(s)) for s in Path(m["samples_path"]).read_text().splitlines()) for m in (a,b)]
            motions.insert("", "end", iid=p["pair_id"], values=(a["event"],p["field_type"],a["dt"],b["dt"],
                           a["duration"],b["duration"],*(f"{v:.5f}" for v in peaks)))
        motions.selection_set(inputs.motion_choice(case, pairs) or ["Kobe"])
        update()
    def register():
        path = filedialog.askdirectory(parent=win,title="Registered A/B waveform folder")
        if path:
            inputs.link_registered_motions(case,path)
            refresh()
    def save_pairs():
        pairs = inputs.linked_gui_pairs(case)
        ids = inputs.motion_choice(case, pairs, motions.selection())
        status.set(f"Saved {len(ids)} pairs for both history forms. Review scaling and trial mode before running.")
    row = ttk.Frame(motion_tab)
    row.pack(fill="x")
    for text, fn in (("Link records…",register), ("All eight",lambda:motions.selection_set(motions.get_children())),
                     ("Kobe",lambda:motions.selection_set("Kobe")), ("Save selection",save_pairs)):
        ttk.Button(row, text=text, command=guarded(fn)).pack(side="left",padx=3)
    def history(stage):
        save_pairs()
        return _launch_analysis(win, case, stage)
    for stage in ("LTHA","NLTHA"):
        ttk.Button(row, text="Open production "+stage if stage == "NLTHA" else "Open "+stage, command=guarded(lambda s=stage:history(s))).pack(side="left",padx=3)
    try:
        refresh()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        chosen.set(f"Check the registered records. {exc}")

    checks = {}
    notice = tk.StringVar(win, value="Check the seven linked layouts. Evidence counts indicate saved candidates only.")
    ttk.Label(readiness_tab, textvariable=notice, wraplength=930).pack(anchor="w")
    matrix = table(readiness_tab, {"Layout":65, "Model":125, "Evidence candidates":140,
                                   "Unchecked":95, "Input blockers":110, "Readiness":110, "SLS preload":160}, 7)
    matrix.tag_configure("blocked", foreground="#9c2c24")
    detail = tk.Text(readiness_tab, height=9, wrap="word", state="disabled")
    detail.pack(fill="both", expand=True)
    def selected():
        if not matrix.selection():
            raise ValueError("Check M0–M6 and select a layout first.")
        return matrix.selection()[0]
    def explain(_event):
        if matrix.selection():
            name = selected()
            detail.configure(state="normal")
            detail.delete("1.0", "end")
            detail.insert("end", f"{name} · input review only. A solver run still needs independent engineering checks.\n")
            preload = checks[name]["preload"]
            if preload.get("status") == "SOLVED_PRELOAD_ONLY":
                cover = preload["coverage"]
                g = preload["gravity"]
                detail.insert("end", f"Connected nodes · {cover['opening_nodes']} opening, {cover['wall_nodes']} wall, "
                              f"{cover['structural_nodes']} structural. {cover['linked_stations']} elastic links.\n"
                              f"32 supports · seismic weight {g['applied_vertical_load_kN']:,.2f} kN · "
                              f"global Fz error {g['equilibrium_error_percent']:.3g}%.\n")
            detail.insert("end", "Elastic wall returns and links apply only to the SLS check here. "
                          "Verify nonlinear boundary regions, spandrel transfer and device assignments separately.\n")
            for item in checks[name]["blockers"]:
                detail.insert("end", f"• {item['message']}  {item['fix']}\n")
            detail.configure(state="disabled")
    matrix.bind("<<TreeviewSelect>>", explain)
    def populate(rows):
        checks.clear()
        checks.update(rows)
        matrix.delete(*matrix.get_children())
        for name, item in rows.items():
            count = item["candidate_checks"]
            matrix.insert("", "end", iid=name, values=(name, item["identity"]["model_sha256"][:12],
                          "No snapshot" if count is None else count, item["unchecked"], len(item["blockers"]),
                          "Inputs only" if item["ready"] else "Blocked",
                          item["preload"].get("status", "No result").replace("SOLVED_PRELOAD_ONLY","Solved · elastic")),
                          tags=() if item["ready"] else ("blocked",))
        matrix.selection_set("M6")
        notice.set("Select a layout to inspect its blockers. Evidence candidates are saved references without approval.")
    def audit():
        list_cases()
        if not destinations:
            raise ValueError("Link the M0–M6 folder first.")
        saved = dict(destinations)
        notice.set("Checking model identities and nonlinear prerequisites…")
        background(lambda: _readiness_rows(saved), populate)
    def open_review(stage):
        from components.model import readiness_gui
        name = selected()
        other = _layout_for_review(name, destinations[name])
        if checks[name]["identity"] != inputs._identity(other):
            raise ValueError("Recheck the linked cases.")
        if stage:
            return _launch_analysis(win, other, stage)
        readiness_gui.launch(win, other.root / "OpenSees_Complete_Nonlinear_Model.py", tk.StringVar(win))
    actions = ttk.Frame(readiness_tab)
    actions.pack(fill="x", pady=6)
    def preload():
        import subprocess, sys, time
        from components.nonlinear_time_history.batch_execution import _native_worker_environment

        name = selected()
        other = _layout_for_review(name, destinations[name])
        if checks[name]["identity"] != inputs._identity(other) or not other.can_launch_analyses:
            raise ValueError("Recheck the linked cases.")
        if not messagebox.askyesno("Elastic check", f"Run {name} elastic SLS seismic preload with the exported braces? "
                                   "This excludes proposed dampers. Results go to 02_GRAVITY.", parent=win):
            return
        log = require_unlinked_export_path(other.root / "02_GRAVITY" / "SLS_Edge_Check" / f"{time.time_ns()}.log")
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("xb") as stream:
            p = subprocess.Popen([sys.executable, "-u", "-m", "tools.kobe_recovery.layout_preload",
                                  str(other.root), other.model_sha256], cwd=Path(__file__).resolve().parents[2],
                                 env=_native_worker_environment(), stdout=stream, stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        notice.set(f"{name} elastic preload · PID {p.pid} · recheck M0–M6 for results.")
        def poll():
            if p.poll() is None:
                win.after(2000, poll)
            else:
                notice.set(f"{name} worker exited with code {p.returncode}. Check M0–M6 again. Log {log.name}")
        poll()

    def preload_folder():
        other = _layout_for_review(selected(), destinations[selected()])
        open_folder(other.root / "02_GRAVITY" / "SLS_Edge_Check", parent=win, title="Elastic checks")

    for text, fn in (("Check M0–M6", audit), ("Review evidence", lambda:open_review(None)),
                     ("Inspect wall sets", lambda:open_review("WALL_SET_MODES")),
                     ("SLS preload", preload), ("Preload files", preload_folder),
                     ("Open NLTHA form", lambda:open_review("NLTHA"))):
        ttk.Button(actions, text=text, command=guarded(fn)).pack(side="left", padx=4)

    results = tk.StringVar(win)
    def compare():
        results.set("\n".join(_benchmarks(case)))
    ttk.Label(solver_tab,text="10 steps at 0.01 s · elapsed solver time only · full replay uses Newton",
              font=("Segoe UI",10,"bold")).grid(row=0,column=0,sticky="w",pady=8)
    ttk.Label(solver_tab,textvariable=results,wraplength=920).grid(row=1,column=0,sticky="w")
    ttk.Button(solver_tab,text="Compare latest prefixes", command=guarded(compare)).grid(row=2,column=0,sticky="w",pady=8)
    details9 = tk.StringVar(win, value="Compare from zero through the latest shared step. Speed requires 900 steps for both methods.")
    def compare_drift():
        current = kobe.drift_runs(case)
        summaries = []
        for key in ("XY", "YX"):
            if (key, "KrylovNewton") not in current:
                summaries.append(f"{key}   Start a Krylov 9.00 s replay first.")
                continue
            try:
                report = kobe.drift_comparison(case, key, current)
            except (ValueError, OSError, TypeError, KeyError) as exc:
                summaries.append(f"{key}   {exc}")
                continue
            metrics, timing = report["metrics"], report["timing"]
            label = "Partial · speed pending" if report["steps"] < 900 else "No matched solver time"
            if timing:
                label = f"Newton / Krylov {timing['newton_s']:.1f} / {timing['krylov_s']:.1f} s · {timing['speedup']:.2f}×"
            summaries.append(
                f"{key}   {report['steps']}/900   {label}   Y peaks {metrics['Y']['reference_peak']:.5%} / "
                f"{metrics['Y']['candidate_peak']:.5%}\n"
                f"Max |Δ|   drift {max(metrics[d]['max_delta'] for d in 'XY'):.3g}   "
                f"roof {1000*metrics['roof_m']['max_delta']:.4g} mm   base shear {metrics['shear_kN']['max_delta']:.4g} kN   "
                f"force {metrics['force_kN']['max_delta']:.4g} kN   stroke {metrics['stroke_m']['max_delta']*1000:.4g} mm")
            if report["steps"] == 900:
                atomic_json(require_unlinked_export_path(current[key, "KrylovNewton"][0] / "Comparison.json"), report)
        return "\n".join(summaries)
    ttk.Button(solver_tab,text="Compare up to 9.00 s",
               command=guarded(lambda:background(compare_drift, details9.set))).grid(row=3,column=0,sticky="w",pady=5)
    ttk.Label(solver_tab,textvariable=details9,wraplength=925).grid(row=4,column=0,sticky="w")

    if kobe.link_path(case).is_file():
        _kobe_panel(solver_tab,case)
        guarded(compare)()
    else:
        results.set("Open the linked Kobe SLS case for the 48-device replay. "
                    "This case has no matching Kobe study. Use Module 37 to link its own verified input cards.")
    for text, fn in (("Full workflow",lambda:_launch_analysis(win,case,"ANALYSIS_SEQUENCE")),
                     ("Cases & combinations",lambda:_launch_analysis(win,case,inputs.LINEAR_COMBINATIONS_ACTION)),
                     ("Layouts M0–M6",lambda:_launch_analysis(win,case,"OUTRIGGER_LAYOUT")),
                     ("Wall sets",lambda:_launch_analysis(win,case,"WALL_SET_MODES"))):
        ttk.Button(bar,text=text,command=guarded(fn)).pack(side="left",padx=3)
    damped.build_tab(damped_tab, case, lambda: destinations, guarded)
    study.build_tab(study_tab, case, lambda: destinations, guarded)
    own.build_tab(own_tab, case, lambda: destinations, guarded)
    saved.build_tab(saved_tab, case, lambda: destinations, guarded)
    tabs.select(tab)
    return win
