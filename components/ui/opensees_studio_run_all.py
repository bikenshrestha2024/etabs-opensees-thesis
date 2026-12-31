"""Run all checks window for the main GUI and both Studios.

[REF docs/source/components/ui/opensees_studio_run_all.py.md]

The normal workflow starts ``components.model.run_all_checks`` and reads its status file, so a run goes on when the
window closes and can be watched or stopped again later.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from components.model import run_all_checks as runner

ACTION = "RUN_ALL_CHECKS"
LABEL = "Run all checks (gravity, ESM, MRSM, steel design, LTHA, NLTHA)"
FIELDS = (("soil", "Soil"), ("Z", "Z"), ("I", "I"), ("rmu", "Rμ"), ("omegau", "Ωu"), ("omegas", "Ωs"),
          ("aw_x_m2", "Aw X m²"), ("aw_y_m2", "Aw Y m²"))
STALE_S = 60


def command(folder, site_file, *, stages, states, history_state, events, orientation, duration, workers, update_code,
            others=(), independent_axes=False, peak_window=False):
    """Build the command line of one run from the window choices.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    if not stages:
        raise ValueError("Tick at least one stage.")
    if not states:
        raise ValueError("Tick ULS, SLS or both.")
    if any(stage.startswith(("LTHA", "NLTHA")) for stage in stages) and not events:
        raise ValueError("Select at least one earthquake pair.")
    seconds = float(duration)
    if not 0 <= seconds < float("inf"):
        raise ValueError("History seconds must be zero for the full record or a positive number.")
    targets = [str(folder), *map(str, others)]
    if len(others) == 6 and set(stages) == set(runner.LINEAR_STAGES) and set(states) == set(runner.STATES):
        from components.model.outrigger_layout import PRESETS

        paths = list(map(Path, targets))
        if set(paths) == {paths[0].parent / name for name in PRESETS}:
            targets = [str(paths[0].parent), "--linear-layouts", "--only", *(p.name for p in paths)]
    args = [sys.executable, "-u", "-m", runner.__name__, *targets, "--stages", *stages, "--states", *states,
            "--history-state", history_state, "--orientation", orientation, "--duration", str(seconds),
            "--workers", str(int(workers))]
    for event in events:
        args += ["--event", event]
    if site_file:
        args += ["--site", str(site_file)]
    if independent_axes:
        args.append("--independent-axes")
    if peak_window:
        args.append("--peak-window")
    return args + (["--update-case-code"] if update_code else [])


def saved_results(root):
    """Verify the saved comparison and plan without starting another solver job.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    import csv
    from components.model.common_sections import CASES, FORMER_STUDY, SAME, note
    from components.model.outrigger_layout import MODEL, PRESETS
    from components.shared.file_hashing import sha256_file

    root = Path(root).resolve(strict=True)
    if not root.match(CASES[FORMER_STUDY]):
        raise ValueError(f"Select {CASES[FORMER_STUDY]} for the direct results.")
    if (found := note(root)) != SAME:
        raise ValueError(found)
    base = root.parent
    plan = base / "index.html"
    with (base / "Build" / "Comparison.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    expected = {(n, a, s) for n in PRESETS for a in "XY" for s in ("ULS", "SLS")}
    if len(rows) != len(expected) or {(r["layout"], r["axis"], r["state"]) for r in rows} != expected:
        raise ValueError("Incomplete M0–M6 comparison")
    hashes = {n: sha256_file(root / n / MODEL) for n in PRESETS}
    if any(r["model_sha256"] != hashes[r["layout"]] for r in rows):
        raise ValueError("The results refer to a different model")
    if sha256_file(plan) != (base / "Build" / "Plan.sha256").read_text().strip():
        raise ValueError("Regenerate the floor plan using Build/plan.py")
    return plan


def _study_preference():
    from components.ui.opensees_studio import _studio_preference
    path = _studio_preference()
    return path.with_name("linear-layouts.json") if path else None


def study_source(root):
    """Require all seven named variants of one template, including its loads.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    from components.model.outrigger_layout import CONFIG, LOADS, MODEL, PRESETS
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.file_hashing import sha256_file
    load_files = {}
    source = None
    for name in PRESETS:
        folder = Path(root) / name
        if not (folder / MODEL).is_file() or not (folder / LOADS).is_file():
            raise ValueError(f"Missing saved model or loads in {folder}")
        info = json.loads(require_unlinked_export_path(folder / CONFIG).read_bytes()).get("outrigger_layout", {})
        identity = info.get("source_sha256")
        if (info.get("variant") != name or not isinstance(identity, dict)
                or not identity.get(CONFIG) or not identity.get(LOADS)
                or (source is not None and identity != source)):
            raise ValueError(f"{name} does not match the layout study. Check its source and loads.")
        source = identity
        load_files[name] = sha256_file(require_unlinked_export_path(folder / LOADS))
    return dict(template=source, loads=load_files)


def linear_study(parent=None):
    """Share the pinned GUI study with headless launches. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    saved = None
    if parent is None:
        path = _study_preference()
        if not path or not path.is_file():
            raise ValueError("Choose Saved layouts in the GUI or pass the M0 through M6 study parent.")
        saved = json.loads(path.read_bytes())
        parent = saved["root"]
    root = Path(parent).resolve(strict=True)
    source = study_source(root)
    if saved is not None and source != saved["source"]:
        raise ValueError("The study or loads changed. Review and reselect the study in Saved layouts.")
    from components.model import common_sections
    common_sections.require_current_study(root)
    return root, source


def remember_study(root):
    """Only the local profile holds the private path. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    from components.inputs.output_contract import atomic_json
    from components.model import common_sections
    root = Path(root).resolve(strict=True)
    source = study_source(root)
    path = _study_preference()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(path, dict(root=str(root), source=source, sections=common_sections.note(root), explicit=True))
    return root, source


def saved_layout(root, name, source):
    """Load the actual saved domain and verify its own load file before switching.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    from components.model.outrigger_layout import PRESETS
    from components.ui.opensees_studio_case import load_case
    if name not in PRESETS or study_source(root) != source:
        raise ValueError("The study changed. Select its M0–M6 parent again.")
    case = load_case(root / name)
    if not case.can_launch_analyses:
        raise ValueError(f"{name} has no runnable assembly.")
    return case


def open_layout_project(case, edition):
    """Reopen a bound project or write a new, distinctly named review of this model.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    from components.ui import opensees_studio as studio
    from components.ui.studio_line_beams import beam_project
    from components.ui.p28_panel import _net_study
    if _net_study(case):
        from components.nbc105.chs406_report import asset
        project = asset(case, {"openseespy": "osmodel", "tcl": "ospj"}[edition])
        linked = studio.launch_native_review(project, case, edition)
        if linked is None:
            raise ValueError(f"Configure the linked {edition} Studio source or open {project} via File → Open.")
        return linked
    beam = beam_project(case, edition)
    if beam:
        return studio.reopen_linked_project(beam, edition=edition, export=case.root)
    label, suffix = {"openseespy": ("OpenSeesPy", ".osmodel"), "tcl": ("Tcl", ".ospj")}[edition]
    folder = case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
    prefix = f"Linear_{case.root.name}_{case.model_sha256[:8]}_"
    project = max(folder.glob(prefix + "*_" + label + suffix), default=None)
    if project is not None:
        from components.sections import retained_fvd
        from components.ui.studio_member_groups import complete
        meta = json.loads(project.with_suffix(".materials.json").read_bytes())
        if retained_fvd.study_layout(case) and not (complete(meta) and meta.get("linear_wall_mesh")):
            project = None
    if project is None:
        cmd = studio_command(case.root, case.model_sha256, time.strftime("%Y%m%d_%H%M%S"))
        if studio.main(cmd[3:]):
            raise RuntimeError("Could not create the linked Studio projects.")
        project = folder / (cmd[-1] + "_" + label + suffix)
    return studio.reopen_linked_project(project, edition=edition, export=case.root)


def layout_bar(parent, select, *, checks=None, stacked=False, linked=None, on_load=None):
    """Shared one-click selector for the main GUI and Module 37.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from components.model import common_sections
    from components.model.outrigger_layout import PRESETS
    from components.ui import progress_board

    bar = ttk.Frame(parent)
    label = tk.StringVar(bar, value="Choose study…")
    sections = tk.StringVar(bar)
    path = _study_preference()
    current = {}
    saved = {}
    if path and path.is_file():
        try:
            saved = json.loads(path.read_bytes())
            current.update(root=Path(saved["root"]), source=saved["source"])
            label.set((current["root"].parent.name if current["root"].name == "Cases" else current["root"].name) + "…")
            sections.set(_section_label(saved.get("sections")))
        except (OSError, ValueError, KeyError, TypeError):
            current.clear()

    # Older automatically pinned launchers did not distinguish a deliberate
    # historical choice from their default. Never redirect a linked project.
    if not linked and (not current or not saved.get("explicit")):
        latest = progress_board.latest_study(current.get("root"))
        if latest and latest != current.get("root"):
            current.update(root=latest, source=None)
            label.set(latest.name + "…")
            sections.set("")
    if linked and current.get("root") != linked.parent:
        # Studio links have their own selection. Do not rewrite the user's pinned study.
        current.update(root=linked.parent, source=None)
        label.set(linked.parent.name + "…")
        sections.set("")

    def activate(name, *, browse=False, batch=False, opening=False):
        import gc
        from concurrent.futures import Future
        from threading import Thread

        if not current or browse:
            result = filedialog.askdirectory(parent=bar, title="Select the parent containing M0 through M6")
            if not result:
                return
            root, source = Path(result).resolve(), None
        else:
            root, source = current["root"], current["source"]
        buttons = [child for row in dict.fromkeys((study, layouts)) for child in row.winfo_children()
                   if isinstance(child, ttk.Button)]
        before = label.get()
        label.set("Loading " + name + "…")
        for button in buttons:
            button.state(["disabled"])
        if on_load:
            on_load(True)
        result_case = Future()

        def read():
            try:
                expected = source or study_source(root)
                case = saved_layout(root, name, expected)
                result_case.set_result((case, expected, _section_label(common_sections.note(root))))
            except Exception as exc:
                result_case.set_exception(exc)

        def display():
            if not result_case.done():
                bar.after(60, display)
                return
            label.set(before)
            if on_load:
                on_load(False)
            for button in buttons:
                button.state(["!disabled"])
            try:
                case, expected, note = result_case.result()
                if source is None:
                    if not opening and remember_study(root)[1] != expected:
                        raise ValueError("Study changed while opening. Select the study again.")
                    current.update(root=root, source=expected)
                    label.set(root.name + "…")
                sections.set(note)
                current["active"] = name
                if opening:
                    select(case, opening=True)
                else:
                    (checks if batch else select)(case)
            except Exception as exc:
                messagebox.showerror("Load saved layout", str(exc), parent=bar)

        # Collect closed Tk windows on their owning thread before loading a large model.
        bar.update_idletasks()
        gc.collect()
        Thread(target=read, daemon=True).start()
        bar.after(60, display)

    study = layouts = bar
    if stacked:
        study = ttk.Frame(bar)
        layouts = ttk.Frame(bar)
        study.pack(fill="x", pady=(0, 6))
        layouts.pack(fill="x")
    ttk.Label(study, text="Saved layouts").pack(side="left", padx=4)
    ttk.Button(study, textvariable=label, command=lambda: activate("M0", browse=True)).pack(side="left", padx=3)

    def open_progress():
        if current:
            progress_board.start(current["root"])
        else:
            messagebox.showinfo(progress_board.TITLE, "Choose a study first.", parent=bar)

    ttk.Button(study, text=progress_board.TITLE, command=open_progress).pack(side="left", padx=3)
    for name in PRESETS:
        ttk.Button(layouts, text=name, width=4, command=lambda n=name: activate(n)).pack(side="left", padx=1)
    if checks:
        ttk.Button(layouts, text="M0–M6 ESM / MRSM",
                   command=lambda: activate(current.get("active", "M0"), batch=True)).pack(side="left", padx=5)
    def review_saved():
        import webbrowser
        try:
            path = saved_results(current.get("root") or ".")
            if not webbrowser.open(path.as_uri()):
                raise OSError(f"Open {path}")
        except (OSError, KeyError, ValueError) as exc:
            messagebox.showerror("Saved results", str(exc), parent=bar)

    from components.model.common_sections import CASES, FORMER_STUDY
    direct_study = current.get("root") and current["root"].match(CASES[FORMER_STUDY])
    if direct_study:
        ttk.Button(study, text="Saved results", command=review_saved).pack(side="left", padx=3)

    def net_review():
        from components.nbc105.chs406 import SOURCE, SOURCE20
        from components.ui.opensees_studio_case import load_case
        from components.ui.p28_panel import open_panel
        try:
            root = current.get("root")
            from components.nbc105.slab550_setup import STUDY, REPORT
            if root and root.name == STUDY:
                import os
                output = root.parent / REPORT
                if not (output/"Setup.json").is_file():
                    raise ValueError("P36 model setup report is not available.")
                os.startfile(str(output))
                return
            # Keep an explicitly selected 19.05 mm comparison available.
            source = SOURCE if root and root.name == SOURCE else SOURCE20
            folder = root.with_name(source) if root else None
            if not folder or not folder.is_dir():
                folder = Path(__file__).resolve().parents[3] / "outputs" / source
            if not folder.is_dir():
                folder = Path.home() / "Documents" / "ChatGPT" / "Opensees" / "outputs" / source
            if not folder.is_dir():
                result = filedialog.askdirectory(parent=bar, title="Select " + source)
                if not result:
                    return
                folder = Path(result)
                if folder.name != source:
                    raise ValueError("Choose the CHS406 comparison folder.")
            open_panel(load_case(folder/current.get("active","M0")))
        except (OSError, RuntimeError, KeyError, ValueError) as exc:
            messagebox.showerror("M45 net-wall review", str(exc), parent=bar)
    def trial_review():
        from components.nbc105 import slab550_setup as qa
        try:
            qa.show_trial(current.get("root") or "")
        except (KeyError, OSError, ValueError, TypeError) as exc:
            messagebox.showerror(qa.REVIEW_TITLE, str(exc), parent=bar)

    if stacked and not direct_study:
        ttk.Button(study, text="Connections & Northridge", command=trial_review).pack(side="left", padx=3)
        ttk.Button(study,text="M45 review",command=net_review).pack(side="left",padx=4)
    ttk.Label(study, textvariable=sections).pack(side="left", padx=5)
    if linked:
        bar.after_idle(lambda: activate(linked.name, opening=True))
    return bar


def _section_label(note):
    """Short words beside the study name: the common sections, or the first thing that differs."""
    from components.model.common_sections import SAME
    if not note:
        return ""
    return "Current sections" if note == SAME else note if len(note) < 90 else note[:87] + "…"

def frame_quarter_command(folder):
    """Isolated solver for the linked study. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    return [sys.executable, "-u", "-X", "utf8", "-m", "components.nbc105.frame_quarter", str(folder), "--open"]


def beam480_command(folder):
    """Separate Size480 proposal. [REF docs/source/components/nbc105/size480_beams.py.md]"""
    return [sys.executable, "-u", "-X", "utf8", "-m", "components.nbc105.size480_beams", str(folder), "--open"]


def anchored480_command(folder):
    """Repeat the loaded stub and bar checks. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    return [sys.executable, "-u", "-X", "utf8", "-m", "components.nbc105.anchored_review", str(folder), "--open"]


def anchored480_report(folder, page):
    """Link a saved report only to the same input and solution snapshot. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    import csv
    from components.shared.file_hashing import sha256_file
    manifest = max((folder/"REPORTS"/"Anchored480").glob("*/Snapshot.json"), default=None)
    if not manifest:
        return None
    item = json.loads(manifest.read_bytes())
    report = manifest.with_name("Anchored480.html")
    if item["sources"] != sha256_file(page.with_name("Sources.csv")) or item["report"] != sha256_file(report):
        return None
    if item["sections"] != sha256_file(manifest.with_name("Sections.csv")):
        return None
    with manifest.with_name("Sections.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 7 or {r["layout"] for r in rows} != {f"M{i}" for i in range(7)}:
        return None
    if any(sha256_file(folder/r["layout"]/"SourceBars480.json") != r["frozen_design"] for r in rows):
        return None
    return report


def cages480_command(folder):
    """[REF docs/source/components/nbc105/size480_cages.py.md]"""
    return [sys.executable, "-u", "-X", "utf8", "-m", "components.nbc105.size480_cages", str(folder), "--open"]


def detail480_command(folder):
    """[REF docs/source/components/nbc105/size480_detail.py.md]"""
    return [sys.executable, "-u", "-X", "utf8", "-m", "components.nbc105.size480_detail", str(folder), "--open"]


def schedule_command(folder, output, *, grade_review=False):
    """The sizing schedule of all layouts in a folder. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    return [sys.executable, "-m", "components.nbc105.sizing_schedule", str(folder),
            *(["--grade-review"] if grade_review else []), "--output", str(output)]


def coupling_report(folder, name, model_sha256, config_sha256):
    """Find the latest completed grade report for the active layout and configuration. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    from components.model.outrigger_layout import PRESETS
    if name not in PRESETS:
        raise ValueError("Choose M0 through M6 before opening a coupling schedule.")
    directory = Path(folder) / "REPORTS" / "Grade_review"
    reports = sorted(directory.glob("*/Sizing_Schedule.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
    for card in reports:
        trial = card.with_name(f"Trial_{name}.json")
        schedule = card.with_name("Coupling_schedule.csv")
        if not trial.is_file() or not schedule.is_file():
            continue
        data = json.loads(trial.read_bytes())
        if (data.get("model_sha256") == model_sha256 and data.get("config_sha256") == config_sha256
                and set(json.loads(card.read_bytes())["layouts"]) == set(PRESETS)):
            return schedule
    raise ValueError("Run Fe500 / Fe550 + SHS trials for this study to create the coupling schedule.")


def studio_command(folder, digest, stamp):
    """[REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    from components.model.outrigger_layout import PRESETS
    label = folder.name if folder.name in PRESETS else "Case"
    name = f"Linear_{label}_{digest[:8]}_{stamp}"
    return [sys.executable, "-m", "components.ui.opensees_studio", "--save-case-projects", str(folder),
            "--project-name", name]


def check_linear_snapshot(page):
    """[REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    import csv
    from components.model.outrigger_layout import PRESETS
    for filename in ("Review.html", "Recorders.xlsx", "Recorders.docx", "SectionRanges.csv", "PinActions.csv"):
        if not page.with_name(filename).is_file():
            raise ValueError(f"Missing {filename}. Build the M0–M6 recorder dashboard first.")
    with page.with_name("Sources.csv").open(encoding="utf-8-sig", newline="") as stream:
        keys = [(r["layout"], r["state"], r["axis"]) for r in csv.DictReader(stream)]
    if sorted(keys) != sorted((n, s, a) for n in PRESETS for s in ("ULS", "SLS") for a in ("X", "Y")):
        raise ValueError("Expected all 28 direct layout, limit state and axis checks.")


def save_linear_projects(root):
    """Use the existing safe two-project writer for each layout. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    from components.model.outrigger_layout import PRESETS
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_runs import matched_linear_review
    from components.ui.opensees_studio import main as studio_main
    page = max((root / "Linear_review").glob("*/Review.html"), default=None)
    if page is None:
        raise ValueError("Build the M0–M6 recorder dashboard first.")
    check_linear_snapshot(page)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    from components.sections import retained_fvd
    retained_rows = []
    saved = []
    for name in PRESETS:
        case = load_case(root / name)
        if matched_linear_review(case) != page:
            raise ValueError(f"Check the model and configuration for {name} before saving.")
        command = studio_command(case.root, case.model_sha256, stamp)
        row = retained_fvd.selection(case)
        if row:
            retained_rows.append(row)
            command[-1] += "_R90x14_Cd5200"
        if "anchored480" in json.loads(case.config_path.read_bytes()):
            command[-1] += "_Common480_Anchored"
        if studio_main(command[3:]):
            raise RuntimeError(f"Studio project generation failed for {name}")
        directory = case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
        for edition, suffix in (("Tcl", ".ospj"), ("OpenSeesPy", ".osmodel")):
            project = directory / (command[-1] + "_" + edition + suffix)
            launch = project.with_suffix(".cmd") if os.name == "nt" else project
            if not project.is_file() or not launch.is_file():
                raise FileNotFoundError(launch)
            saved.append((name, edition, launch))
    index = page.with_name(f"Studios_{stamp}.html")
    anchored = anchored480_report(root, page)
    grade_root = root / "REPORTS" / "Grade_review"
    with index.open("x", encoding="utf-8") as stream:
        stream.write('<!doctype html><meta charset="utf-8"><title>M0–M6 projects</title>'
                     '<style>body{font:17px/1.65 system-ui;max-width:960px;margin:4% auto;color:#19354b}'
                     'a{color:#076859}td{padding:6px 18px;border-bottom:1px solid #dae3e7}</style>'
                     '<h1>OpenSees Studio projects</h1><p>Open the folder and double-click the listed launcher. '
                     'Use Direct OpenSeesPy → Run all checks for the solver model. The Studio tree is a review copy.</p>'
                     '<p><a href="Review.html">Linear results</a> · <a href="Recorders.xlsx">Excel</a> · '
                     '<a href="Recorders.docx">Word</a></p>')
        if len(retained_rows) == len(PRESETS):
            from components.model.r90_workflow import rows as mesh_rows
            from components.model.linear_domain import verified_script
            from components.nbc105.r90_fixed_detail import snapshot
            detail = snapshot(case, beam=True)
            if detail:
                stream.write(f'<p><a href="{Path(detail["page"]).as_uri()}">R90 member checks and fixed-size trials</a>'
                             f' · <a href="{Path(detail["schedule"]).as_uri()}">Proposed reinforcement schedule</a>'
                             f' · <a href="{Path(detail["detailing"]).as_uri()}">Detailing and remaining flags</a>'
                             f' · <a href="{Path(detail["opening_paths"]).as_uri()}">Opening anchorage</a></p>')
            scripts = [verified_script(load_case(root / n)) for n in PRESETS]
            if all(scripts) and len({s.parent for s in scripts}) == 1:
                script_index = scripts[0].with_name("Mesh.html")
                with scripts[0].open("rb") as source:
                    if script_index.is_file() and b"--run" in source.read(800):
                        stream.write(f'<p><a href="{script_index.as_uri()}">Standalone Python and Tcl scripts</a>'
                                     ' · Open Run scripts in the linked checks window for gravity, ESM and MRSM.</p>')
            mesh = max((root / "OpenSees_mesh").glob("*/Domains.csv"), default=None)
            if mesh and mesh.with_name("Mesh.html").is_file() and {
                (q["layout"], q["model"], q["config"]) for q in mesh_rows(mesh)
            } == {(q["layout"], q["model"], q["config"]) for q in retained_rows}:
                stream.write(f'<p><a href="{mesh.with_name("Mesh.html").as_uri()}">Gravity, ULS and SLS mesh</a></p>')
            stream.write(f'<p><a href="{(retained_fvd.REPORT / "Review.html").as_uri()}">R90 · ESM, MRSM and Cd 5200 sizing</a></p>')
            stream.write(f'<p><a href="{(retained_fvd.REPORT / "Checks.html").as_uri()}">Diagonal bars, Annex B, IS shear and pinching</a></p>')
        if anchored:
            stream.write(f'<p><a href="{anchored.as_uri()}">Revised reinforcement and confinement</a> · '
                         'Use Recheck bars and ties in either linked Studio to repeat.</p>')
        stream.write("<table>")
        if grade_root.is_dir():
            stream.write(f'<caption><a href="{grade_root.as_uri()}/">Grade and diagonal trials</a>'
                         ' · Match the report to the current models before use.</caption>')
        for layout, edition, path in saved:
            stream.write(f'<tr><td>{layout}</td><td>{edition}</td><td><a href="{path.parent.as_uri()}/">'
                         f'Open folder</a></td><td>{path.name}</td></tr>')
        stream.write("</table>")
    return index


def site_values(texts):
    """Checked site values, or None when every field is empty and the matched workbook is to be used.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    from components.nbc105.linear_foundation_combinations import entered_site

    given = {key: text.strip() for key, text in texts.items() if text.strip()}
    if not given:
        return None
    values = {key: text if key == "soil" else float(text) for key, text in given.items()}
    entered_site(values)
    return values


def read_status(folder):
    """Latest run folder with its status table. [REF docs/source/components/ui/opensees_studio_run_all.py.md]"""
    run = runner.latest_run(folder)
    if run is None:
        return None, None
    status = json.loads((run / runner.STATUS).read_text(encoding="utf-8"))
    if status["status"] == "RUNNING" and time.time() - status["updated"] > STALE_S:
        status["status"] = "NO RECENT UPDATE"
    return run, status


def _layout_results(case, statuses, batch):
    """Show which table is on screen, separately from the next run selection."""
    name = case.root.name
    status = statuses.get(name)
    label = (f"{name} · Live results" if status and status["status"] == "RUNNING"
             else f"{name} · Saved results" if status else f"{name} · No saved run")
    if not batch:
        return label
    return label + "     |     Latest runs    " + "    ".join(
        f"{n} {(s or {}).get('status', '—').replace('_', ' ').title()}" for n, s in sorted(statuses.items()))


def _stage_preview(lines, width, measure):
    """Fit the first message to the column. Leave full data in the stage detail pane."""
    if not lines:
        return ""
    first = lines[0].removeprefix("[RESULT] ").replace("\n", " ")
    more = f"  (+{len(lines) - 1})" if len(lines) > 1 else ""
    if measure(first + more) <= width:
        return first + more
    lo, hi = 0, len(first)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(first[:mid] + "…" + more) <= width:
            lo = mid
        else:
            hi = mid - 1
    return first[:lo].rstrip() + "…" + more


def _direct_page(book, title):
    """Scroll just the settings or tools when the window is small or fonts are large."""
    import tkinter as tk
    from tkinter import ttk

    page = ttk.Frame(book)
    book.add(page, text=title)
    page.rowconfigure(0, weight=1)
    page.columnconfigure(0, weight=1)
    canvas = tk.Canvas(page, highlightthickness=0, width=1, height=1,
                       background=ttk.Style(book).lookup("TFrame", "background") or "SystemButtonFace")
    canvas.grid(row=0, column=0, sticky="nsew")
    vertical = ttk.Scrollbar(page, command=canvas.yview)
    horizontal = ttk.Scrollbar(page, orient="horizontal", command=canvas.xview)
    canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    body = ttk.Frame(canvas, padding=14)
    item = canvas.create_window(0, 0, anchor="nw", window=body)

    def resize(_event):
        width, height = canvas.winfo_width(), canvas.winfo_height()
        # Before a tab is first mapped the canvas is one pixel wide. Fitting the
        # content to its own wrapped width at this point can oscillate forever.
        if width <= 1 or height <= 1:
            return
        w, h = body.winfo_reqwidth(), body.winfo_reqheight()
        canvas.itemconfigure(item, width=max(w, width))
        canvas.configure(scrollregion=canvas.bbox(item))
        if h > height:
            vertical.grid(row=0, column=1, sticky="ns")
        else:
            vertical.grid_remove()
        if w > width:
            horizontal.grid(row=1, column=0, sticky="ew")
        else:
            horizontal.grid_remove()

    def wheel(event):
        if str(event.widget).startswith(str(canvas)) and event.widget.winfo_class() != "TCombobox":
            canvas.yview_scroll(-int(event.delta / 120), "units")

    body.bind("<Configure>", resize)
    canvas.bind("<Configure>", resize)
    book.winfo_toplevel().bind("<MouseWheel>", wheel, add="+")
    return body


def _tool_group(parent, title):
    """Place related commands on their own lines and wrap at button boundaries."""
    from tkinter import ttk

    section = ttk.LabelFrame(parent, text=title, padding=6)
    section.pack(fill="x", pady=(0, 10))
    row = ttk.Frame(section)
    row.pack(fill="x")
    row.pack_propagate(False)

    def arrange(event):
        x = y = height = 0
        for button in row.winfo_children():
            w, h = button.winfo_reqwidth(), button.winfo_reqheight()
            if x and x + w > event.width:
                x, y = 0, y + height + 5
                height = 0
            button.place(x=x, y=y)
            x += w + 6
            height = max(height, h)
        if row.winfo_reqheight() != y + height:
            row.configure(height=y + height)

    row.bind("<Configure>", arrange)
    return row


def _wrapped(parent, **kwargs):
    from tkinter import ttk

    label = ttk.Label(parent, justify="left", width=1, wraplength=500, **kwargs)
    label.pack(fill="x", pady=4)
    def wrap(event):
        width = max(200, event.width - 4)
        if label.winfo_pixels(label.cget("wraplength")) != width:
            label.configure(wraplength=width)

    label.bind("<Configure>", wrap)
    return label


def open_run_all(parent, case, *, linear=False, single=False, beam_engine=None):
    """Open the form, start or stop a run and show the live table.

    [REF docs/source/components/ui/opensees_studio_run_all.py.md]
    """
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from components.inputs.project_workbooks import source_limit_state
    from components.model.case_runtime import outdated_files
    from components.nonlinear_time_history.batch_execution import _native_worker_environment
    from components.ui.opensees_studio_inputs import linked_gui_pairs
    from components.ui.opensees_studio_module import _same_case
    from components.ui.output_folder import open_folder

    direct = linear or single
    name = case.root.name
    scope = "M0–M6" if linear else f"{name} only"
    key = (case.root, case.model_sha256, case.config_sha256, scope)
    if direct:
        for child in parent.winfo_children():
            if getattr(child, "_direct_layout", None) == key:
                child.deiconify()
                child.lift()
                child.focus_set()
                return child
    win = tk.Toplevel(parent)
    if direct:
        win._direct_layout = key
        win.minsize(min(780, win.winfo_screenwidth() - 60), min(500, win.winfo_screenheight() - 110))
    win.title(f"Direct OpenSeesPy · {scope} · {case.root.parent.name} · Gravity / ESM / MRSM" if direct else LABEL)
    width, height = (1080, 700) if direct else (1240, 790)
    win.geometry(f"{min(width, win.winfo_screenwidth() - 60)}x{min(height, win.winfo_screenheight() - 110)}")
    label = source_limit_state(case.root)[0]
    source = label if label in runner.STATES else None
    settings = json.loads(case.config_path.read_bytes())
    trial = settings.get("core_trial")
    from components.sections import retained_fvd
    retained = None
    if trial and not direct:
        try:
            retained = retained_fvd.selection(case)
        except (OSError, KeyError, ValueError) as error:
            ttk.Label(win, text=f"History unavailable · {error}").pack(anchor="w")
    independent = tk.BooleanVar(win, value=False)
    if direct:
        heading = ttk.Frame(win)
        heading.pack(fill="x", padx=10, pady=(8, 2))
        ttk.Label(heading, text=f"Direct OpenSeesPy   /   {scope}", font=("Segoe UI", 12, "bold")).pack(side="left")

        def show_project(edition):
            try:
                open_layout_project(_same_case(case), edition)
            except Exception as exc:
                messagebox.showerror("Linked Studio", str(exc), parent=win)

        for title, edition in (("Studio · Tcl", "tcl"), ("Studio · Py", "openseespy")):
            ttk.Button(heading, text=title, command=lambda e=edition: show_project(e)).pack(side="right", padx=3)
        ttk.Label(heading, text=f"Open {name} in 3D").pack(side="right", padx=6)
        style = ttk.Style(win)
        style.configure("Direct.TNotebook.Tab", padding=(14, 6))
        book = ttk.Notebook(win, style="Direct.TNotebook")
        result_page = ttk.Frame(book, padding=10)
        book.add(result_page, text="Results")
        setup = _direct_page(book, "Run setup")
        model = _direct_page(book, "Model & sizes")
        tools = _direct_page(book, "More tools")
        # Reserve run controls even if a page needs scrolling.
        bar = ttk.Frame(win)
        bar.pack(side="bottom", fill="x", padx=12, pady=10)
        book.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        feedback = ttk.Label(win, foreground="#144d6c", wraplength=720)
        data = case.payload
        _wrapped(model, text=f"{case.root.parent.name} / {name}   ·   Model {case.model_sha256[:10]}",
                 font=("Segoe UI", 11, "bold"))
        _wrapped(model, text=f"{len(data['nodes']):,} nodes   ·   {len(data['frames']):,} frame segments   ·   "
                 f"{len(data['shells']):,} shell panels")
    else:
        ttk.Label(win, wraplength=1060, justify="left", text=(
            f"{case.root.name}  ·  32 physical supports  ·  NBC 105 ULS and SLS  ·  First-order reaction combinations\n"
            "Run IS initial and ULS drift together to save eight signed P-Delta cases in both Studio projects. "
            "Review design flags separately.")).pack(anchor="w", padx=10, pady=(10, 4))

    if trial and direct:
        from components.ui import element_sizes
        strip = ttk.LabelFrame(model, text="Sections and retained sizing", padding=10)
        strip.pack(fill="x", pady=10)
        sizing = _tool_group(model, "Sizes and design reports")
        try:
            from components.sections import retained_fvd
            inventory = element_sizes.inventory(case)
            def open_sizes():
                try:
                    element_sizes.show(_same_case(case), inventory)
                except (OSError, ValueError, RuntimeError) as error:
                    messagebox.showerror("Element sizes", str(error), parent=win)
            ttk.Button(sizing, text="All element sizes", command=open_sizes).pack(side="right", padx=4)
            lines = list(element_sizes.lines(inventory))
            plate_mm = element_sizes.embedded_plate(case)
            if plate_mm:
                lines.append(f"Embedded plate {plate_mm} mm · single wall mid-plane · P25 comparisons excluded")
                def plated_ifc():
                    try:
                        element_sizes.open_plated_ifc(case)
                    except (KeyError, OSError, ValueError, RuntimeError) as error:
                        messagebox.showerror("Wall plate IFC", str(error), parent=win)
                ttk.Button(sizing, text=f"Plate {plate_mm} mm · Revit", command=plated_ifc).pack(side="left", padx=4)
                if str(plate_mm) == "28":
                    from components.ui.p28_panel import open_panel, _net_study
                    title = "Net M45 · 3D and results" if _net_study(case) else "P28 · Whole building"
                    ttk.Button(sizing, text=title, command=lambda: open_panel(case)).pack(side="left", padx=4)
            retained = retained_fvd.selection(case)
            if retained:
                lines.append(retained_fvd.label(retained))
                lines.append(retained_fvd.check_label(retained))
                def open_retained(checks=False):
                    try:
                        retained_fvd.open_report(_same_case(case), checks=checks)
                    except (KeyError, ValueError, OSError, RuntimeError) as exc:
                        messagebox.showerror("R90 sizing", str(exc), parent=win)
                caption = "R90 · M5 columns 90 / 110" if retained["layout"] == "M5" else "R90 · Cd 5200"
                ttk.Button(sizing, text="Diagonals · Annex B · IS", command=lambda: open_retained(True)).pack(side="right")
                ttk.Button(sizing, text=caption, command=open_retained).pack(side="right", padx=4)

                def show_mesh():
                    from components.model import r90_wall_mesh
                    try:
                        r90_wall_mesh.show(_same_case(case))
                    except (KeyError, OSError, ValueError, RuntimeError) as error:
                        messagebox.showerror("Wall mesh", str(error), parent=win)

                ttk.Button(sizing, text="Wall and coupling mesh", command=show_mesh).pack(side="left")
            for line in lines:
                _wrapped(strip, text=line, foreground="#07546B")
        except (KeyError, TypeError, ValueError, OSError) as error:
            ttk.Label(strip, text=f"Element sizes unavailable · {error}").pack(anchor="w")

    if direct:
        scripts_group = _tool_group(model, "Scripts and separate analyses")
        projects = _tool_group(model, "Studio projects")
    form = ttk.Frame(setup if direct else win)
    form.pack(fill="x", padx=0 if direct else 10)
    if direct:
        form.columnconfigure(0, weight=1)
    stages = ttk.LabelFrame(form, text="Stages", padding=6)
    stages.grid(row=0, column=0, sticky="nsew")
    if direct:
        stages.columnconfigure((0, 1), weight=1)
    ticks = {}
    visible = 0
    for key, title in runner.STAGES.items():
        ticks[key] = tk.BooleanVar(win, value=key in (runner.LINEAR_STAGES if trial or direct else runner.DEFAULT_STAGES))
        if direct and key not in runner.LINEAR_STAGES:
            continue
        i = visible
        visible += 1
        disabled = trial and not retained and key.startswith(("LTHA", "NLTHA"))
        ttk.Checkbutton(stages, text=title, variable=ticks[key], state="disabled" if disabled else "normal").grid(
            row=i // 2, column=i % 2, sticky="w", padx=4, pady=3 if direct else 0)
    states = {}
    for i, state in enumerate(runner.STATES):
        states[state] = tk.BooleanVar(win, value=source in (None, state))
        ttk.Checkbutton(stages, text=state, variable=states[state],
                        state="normal" if source in (None, state) else "disabled").grid(row=len(runner.STAGES), column=i, sticky="w", padx=4)

    site = ttk.LabelFrame(form, text="NBC 105 site and system values", padding=6)
    if direct:
        site.grid(row=1, column=0, sticky="ew", pady=12)
        site.columnconfigure((1, 3), weight=1)
    else:
        site.grid(row=0, column=1, sticky="nsew", padx=8)
    texts = {}
    area_note = "Leave all empty to use the matched workbook."
    try:
        known = runner.study_site_values(case.root)
        if trial and trial.get("wall_line_lengths_m"):
            area_note = "Aw uses two 12 m X lines and three 6 m Y lines. Verify wall continuity."
    except (OSError, ValueError) as exc:
        area_note = str(exc)
        known = {}
    for i, (key, title) in enumerate(FIELDS):
        texts[key] = tk.StringVar(win, value=str(known.get(key, "")))
        ttk.Label(site, text=title).grid(row=i % 4, column=2 * (i // 4), sticky="w")
        ttk.Entry(site, textvariable=texts[key], width=22 if direct else 10,
                  state="readonly" if trial and key.startswith("aw_") else "normal").grid(
                      row=i % 4, column=2 * (i // 4) + 1, padx=8 if direct else 4, pady=2 if direct else 0, sticky="w")
    ttk.Label(site, text=area_note, wraplength=640 if direct else 350).grid(row=4, column=0, columnspan=4, sticky="w")

    history = ttk.LabelFrame(form, text="Time histories", padding=6)
    if not direct:
        history.grid(row=0, column=2, sticky="nsew")
    try:
        if retained and not direct:
            from components.ui.opensees_studio_inputs import _linked_motions
            events = list(dict.fromkeys(record["event"] for record in _linked_motions(case)))
        else:
            events = [] if direct else [pair["pair_id"].replace("-", " ") for pair in linked_gui_pairs(case)]
    except (OSError, ValueError):
        events = []
    pairs = tk.Listbox(history, selectmode="extended", height=4, width=20, exportselection=False)
    pairs.insert("end", *events)
    if events:
        from components.nbc105.slab550_setup import preferred_event
        primary = preferred_event(case.root.parent)
        pairs.selection_set(events.index(primary) if primary in events else 0)
    pairs.grid(row=0, column=0, rowspan=4)
    chosen = dict(state=tk.StringVar(win, value=source or "ULS"), direction=tk.StringVar(win, value="BOTH"),
                  seconds=tk.StringVar(win, value="0"), workers=tk.StringVar(win, value="2"))
    for i, (key, title, values) in enumerate((("state", "Limit state", (source,) if source else runner.STATES),
                                              ("direction", "Direction", ("XY", "YX", "BOTH")),
                                              ("seconds", "Seconds, 0 = full record", None),
                                              ("workers", "Runs at the same time", ("1", "2", "3", "4", "5", "6")))):
        ttk.Label(history, text=title).grid(row=i, column=1, sticky="w", padx=(8, 2))
        box = (ttk.Combobox(history, textvariable=chosen[key], values=values, width=7, state="readonly") if values
               else ttk.Entry(history, textvariable=chosen[key], width=9))
        box.grid(row=i, column=2, sticky="w")
    near_peak = tk.BooleanVar(win, value=False)
    ttk.Checkbutton(history, variable=near_peak, text="Quick check: nonlinear building only around its largest demands\n(short sizing trials, no full record)").grid(
        row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

    others = runner.layout_folders(case.root)[1:]
    every = tk.BooleanVar(win, value=False)
    if direct:
        row = ttk.Frame(setup)
        row.pack(fill="x", pady=(2, 8))
        run_order = " → ".join(p.name for p in (case.root, *others)) if linear else name
        ttk.Label(row, text=f"Run order   {run_order}     ·     No time histories").pack(side="left")
        from components.nbc105 import slab550_setup as qa
        if case.root.parent.name == qa.STUDY:
            def joint_report():
                try:
                    qa.show_trial(case.root.parent, case.root.name, case.model_sha256)
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    messagebox.showerror(qa.REVIEW_TITLE, str(exc), parent=win)
            ttk.Button(row, text=qa.REVIEW_TITLE, command=joint_report).pack(side="left", padx=6)
        if retained:
            def histories():
                try:
                    open_run_all(win, _same_case(case))
                except (KeyError, OSError, ValueError, RuntimeError) as exc:
                    messagebox.showerror(LABEL, str(exc), parent=win)
            ttk.Button(scripts_group, text="LTHA / NLTHA controls", command=histories).pack(side="left", padx=8)
        ttk.Combobox(row, textvariable=chosen["workers"], values=("1", "2", "3", "4", "5", "6"),
                     width=3, state="readonly").pack(side="right")
        ttk.Label(row, text="Parallel jobs per layout  ").pack(side="right")
    else:
        ttk.Checkbutton(win, variable=every, state="normal" if others else "disabled", text=(
            "Then run the same stages for " + ", ".join(p.name for p in others) if others
            else "No other M0–M6 folders lie next to this one")).pack(anchor="w", padx=10, pady=(6, 0))

    from components.model.outrigger_layout import MODEL, PRESETS

    def layouts():
        folder = case.root.parent
        if case.root.name not in PRESETS or len(others) != 6:
            selected = filedialog.askdirectory(parent=win, title="Choose the folder containing M0 through M6")
            if not selected:
                return None
            folder = Path(selected)
        if any(not (folder / name / MODEL).is_file() for name in PRESETS):
            messagebox.showerror(LABEL, "Choose a parent folder with all seven exported layouts.", parent=win)
            return None
        return folder

    def preset():
        from components.ui.opensees_studio_case import load_case
        folder = layouts()
        if not folder:
            return
        if folder != case.root.parent or case.root.name not in PRESETS:
            open_run_all(win, load_case(folder / "M0"), linear=True)
            return
        if source:
            messagebox.showerror(LABEL, f"This export is restricted to {source}. Choose a dual-state layout.", parent=win)
            return
        for key, tick in ticks.items():
            tick.set(key in runner.LINEAR_STAGES)
        for tick in states.values():
            tick.set(True)
        # Retain the user's worker choice. Runner still applies memory and writer limits.
        every.set(True)
        if not direct:
            detail.set("M0–M6 · both states · no histories. Verify site inputs and press Start to run.")

    def report(core=False, compare=False, reports=False, history=False, tool=None, transfer=False, openings=False, scripts=False):
        folder = layouts()
        if not folder:
            return
        baseline = None
        if compare:
            basis = ("Fixed G" if trial.get("resize") else "NBC beam-shell"
                     if trial.get("guided_header") or trial.get("compatibility_candidates") else "original wall-shell")
            baseline = filedialog.askdirectory(parent=win, title=f"Choose the {basis} M0–M6 parent folder")
            if not baseline:
                return
        options = ["--reports"] if reports else []
        if scripts:
            options.append("--scripts")
        if openings:
            path = filedialog.askdirectory(parent=win, title="Select the matching 2 m M0–M6 study with recorder reports")
            if not path:
                return
            options.extend(["--opening-reference", path])
        if transfer:
            while True:
                path = filedialog.askdirectory(parent=win, title="Select a separate M3 sizing study parent")
                if not path:
                    return
                options.extend(["--m3-trial", path])
                if not messagebox.askyesno(LABEL, "Include another M3 trial? Include column-control for enlarged columns.", parent=win):
                    break
        if compare and trial.get("resize") and messagebox.askyesno(LABEL, "Include separate M5 section pilots?", parent=win):
            while True:
                path = filedialog.askdirectory(parent=win, title="Choose the study folder containing M5")
                if not path:
                    return
                options.extend(["--m5-trial", path])
                if not messagebox.askyesno(LABEL, "Include another M5 pilot?", parent=win):
                    break
        if history:
            while True:
                path = filedialog.askopenfilename(parent=win, title="Choose the recorder index in the run or XY / YX folder",
                                                  filetypes=[("Recorder index", "Full_Recorder_Index.json")])
                if not path:
                    return
                options.extend(["--history", str(Path(path).parent)])
                if not messagebox.askyesno(LABEL, "Include another history in this report?", parent=win):
                    break
        log = Path(tempfile.mkdtemp(prefix="linear-review-")) / "review.log"
        module = tool or "components.model.linear_layout_matrix"
        with log.open("wb") as stream:
            process = subprocess.Popen(
                [sys.executable, "-m", module, str(folder), "--open",
                 *(["--core"] if core else []), *(["--baseline", baseline] if baseline else []), *options],
                cwd=runner.ROOT, env={**_native_worker_environment(), "PYTHONUTF8": "1"}, stdout=stream,
                stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        review.configure(state="disabled", text="Checking files…")

        def poll():
            if process.poll() is None:
                win.after(500, poll)
                return
            review.configure(state="normal", text="Compare M0–M6")
            if process.returncode:
                messagebox.showerror(LABEL, log.read_text(encoding="utf-8", errors="replace")[-500:] + f"\n{log}", parent=win)

        poll()

    def background(make, button, busy, finished, accepted=(0,)):
        """Run one command without blocking the window, then call ``finished`` with the command."""
        try:
            _same_case(case)
            args, text = make(), button.cget("text")
            log = Path(tempfile.mkdtemp(prefix="studio-task-")) / "task.log"
            with log.open("wb") as stream:
                process = subprocess.Popen(args, cwd=runner.ROOT,
                                           env={**_native_worker_environment(), "PYTHONUTF8": "1"},
                                           stdout=stream, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror(LABEL, str(exc), parent=win)
            return
        button.configure(state="disabled", text=busy)

        def poll():
            if process.poll() is None:
                win.after(500, poll)
                return
            button.configure(state="normal", text=text)
            output = log.read_text(encoding="utf-8", errors="replace")
            if process.returncode not in accepted:
                messagebox.showerror(LABEL, output[-500:] + f"\n{log}", parent=win)
                return
            finished(args, [line[9:] for line in output.splitlines() if line.startswith("[RESULT] ")])

        poll()

    def report_feedback(text):
        if direct:
            feedback.configure(text=text)
            feedback.pack(fill="x", padx=12, pady=3, before=book)
        else:
            detail.set(text)

    def save_studios():
        def finished(args, _):
            report_feedback(f"Saved {args[-1]} · use the .cmd beside each project for the linked workflow.")
            open_folder(case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio", parent=win, title=LABEL)
        background(lambda: studio_command(case.root, case.model_sha256, time.strftime("%Y%m%d_%H%M%S")), save_pair, "Saving projects…", finished)

    def schedule(grade_review=False):
        folder = layouts()
        if folder is None:
            return

        def finished(args, lines):
            if not (Path(args[-1]) / "Sizing_Schedule.json").is_file():
                messagebox.showerror(LABEL, "Sizing report incomplete. Check the log.\n" + "\n".join(lines[-3:]), parent=win)
                return
            report_feedback("  ".join(lines[:2]))
            open_folder(Path(args[-1]), parent=win, title=LABEL)
        # The command returns 1 when a member or a drift is above its limit. The files are written in both cases.
        target = folder / "REPORTS" / ("Grade_review" if grade_review else "Sizing_schedule") / time.strftime("%Y%m%d_%H%M%S")
        background(lambda: schedule_command(folder, target, grade_review=grade_review),
                   grades if grade_review else sizes, "Checking all layouts…", finished, (0, 1))

    def placements():
        from components.ui import studio_device_workflow as devices
        devices.open_workflow(win, case, tab=5)

    def nonlinear():
        from components.ui import studio_device_workflow as devices
        devices.open_workflow(win, case, tab=3)

    def show_coupling():
        import webbrowser
        try:
            _same_case(case)
            path = coupling_report(case.root.parent, case.root.name, case.model_sha256, case.config_sha256)
            report_feedback(f"{path.parent.name} · {case.root.name} matches. Verify other layouts and dates before using common bars.")
            webbrowser.open(path.resolve().as_uri())
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            messagebox.showerror(LABEL, str(exc), parent=win)

    def saved(section=None):
        import webbrowser
        from components.ui.opensees_studio_runs import matched_linear_review
        folder = layouts()
        if folder:
            if case.root.name in PRESETS and folder.resolve() == case.root.parent.resolve():
                try:
                    _same_case(case)
                except (OSError, ValueError, RuntimeError) as exc:
                    messagebox.showerror(LABEL, str(exc), parent=win)
                    return
                page = matched_linear_review(case)
            else:
                page = max((folder / "Linear_review").glob("*/Review.html"), default=None)
            if page is None or (section and not page.with_name(section + ".csv").is_file()):
                messagebox.showinfo(LABEL, "Build the M0–M6 recorder dashboard after completing both linear states.", parent=win)
            elif section:
                webbrowser.open(page.as_uri() + "#" + section)
            else:
                os.startfile(page)

    if direct:
        actions = _tool_group(tools, "Layout comparison and results")
    else:
        actions = ttk.Frame(win)
        actions.pack(fill="x", padx=10, pady=4)
    if single:
        ttk.Button(bar, text="M0–M6 ESM / MRSM", command=lambda: open_run_all(parent, case, linear=True)).pack(side="right")
    elif not linear:
        ttk.Button(actions, text="Select M0–M6 linear stages", command=preset).pack(side="left")
    review = ttk.Button(actions, text="Compare M0–M6", command=report)
    review.pack(side="left", padx=5)
    ttk.Button(actions, text="Last saved review", command=saved).pack(side="left", padx=4)
    ttk.Button(actions, text="Storeys 3–23", command=placements).pack(side="left")
    ttk.Button(actions, text="Piers, loads & recorders", command=lambda: report(True)).pack(side="left", padx=4)
    if "anchored480" in settings:
        replay = ttk.Button(actions, text="Recheck bars and ties",
                            command=lambda: frame_check(anchored480_command, replay))
        replay.pack(side="left", padx=4)
    if not direct:
        tools = ttk.Frame(win)
        tools.pack(fill="x")

    def command_row(title):
        if direct:
            return _tool_group(tools, title)
        frame = ttk.Frame(tools)
        frame.pack(anchor="w", padx=10)
        return frame

    exports = command_row("Reports and references")
    ttk.Button(exports, text="Code clauses and papers", command=lambda: saved("References")).pack(side="left", padx=4)
    ttk.Button(exports, text="M0–M6 recorder dashboard · Excel + Word", command=lambda: report(True, reports=True)).pack(side="left")
    sizes = ttk.Button(exports, text="Sizes and load combinations · Excel + Word", command=schedule)
    sizes.pack(side="left", padx=4)
    grades = ttk.Button(exports, text="Fe500 / Fe550 + SHS trials", command=lambda: schedule(True))
    grades.pack(side="left", padx=4)
    if not direct:
        ttk.Button(exports, text="Include a separate history…", command=lambda: report(True, reports=True, history=True)).pack(side="left")

    def frame_check(make, button):
        folder = layouts()
        if folder:
            background(lambda: make(folder), button, "Checking frames…",
                       lambda args, lines: report_feedback(lines[-1] if lines else "See REPORTS"))

    beam_tools = command_row("Independent frame and saved cages")
    quarter = ttk.Button(beam_tools, text="25% independent frame", command=lambda: frame_check(frame_quarter_command, quarter))
    quarter.pack(side="left", padx=4)
    if not direct:
        ttk.Label(beam_tools, text="Saved cages").pack(side="left", padx=4)
    proposal = ttk.Button(beam_tools, text="Size480 beam redesign", command=lambda: frame_check(beam480_command, proposal))
    proposal.pack(side="left", padx=4)
    detail_button = ttk.Button(beam_tools, text="Size480 detail & stability",
                               command=lambda: frame_check(detail480_command, detail_button))
    detail_button.pack(side="left", padx=4)
    cages_button = ttk.Button(beam_tools, text="Size480 bars & anchorage",
                              command=lambda: frame_check(cages480_command, cages_button))
    cages_button.pack(side="left", padx=4)
    if retained:
        def check_members():
            from components.validation.report_folder import TOGETHER, reports_root

            out = reports_root(case.root) / TOGETHER / "Member_review" / str(time.time_ns())
            background(lambda: [sys.executable, "-m", "components.nbc105.r90_checks",
                                 str(case.root.parent), str(out), "--common"],
                       members_button, "Checking M0–M6…",
                       lambda args, lines: open_folder(out, parent=win, title=LABEL))

        member_tools = command_row("R90 member design")
        members_button = ttk.Button(member_tools, text="Shell reference · M0–M6 member checks", command=check_members)
        members_button.pack(side="left", padx=4)

        def open_members(*, beam=direct):
            import webbrowser
            from components.nbc105.r90_fixed_detail import snapshot
            try:
                detail = snapshot(_same_case(case), beam=beam)
                if not detail:
                    messagebox.showinfo(LABEL, "Run M0–M6 member checks to create a matching report.", parent=win)
                    return
                webbrowser.open(Path(detail["page"]).as_uri())
            except (OSError, ValueError, RuntimeError) as exc:
                messagebox.showerror(LABEL, str(exc), parent=win)

        ttk.Button(member_tools, text="Open bar schedule and flags", command=open_members).pack(side="left", padx=4)

        if direct:
            from components.ui.studio_member_groups import group_dialog
            ttk.Button(heading, text="Member groups", command=lambda: group_dialog(
                win, case, show_project)).pack(side="right", padx=3)

        def standalone():
            from components.model.linear_domain import verified_script
            from components.ui.opensees_studio_case import load_case

            panel = tk.Toplevel(win)
            panel.title("Standalone linear analysis")
            if beam_engine is None:
                panel.transient(win)
            else:
                win.withdraw()
                panel.bind("<Destroy>", lambda event: parent.quit() if event.widget == panel else None)
            form = ttk.Frame(panel, padding=14)
            form.pack(fill="both", expand=True)
            ttk.Label(form, text="R90  /  Timoshenko coupling beams · TBI stiffness", font=("Segoe UI", 12, "bold")).pack(anchor="w")
            ttk.Label(form, text="Uses the exported site values and sections. Form edits do not change these files.\n"
                      "All runs D + L, ULS and SLS. Each state includes ESM, P-Delta and scaled MRSM.\n"
                      "ULS ESM is a comparison. IS initial cases are separate. No time histories.").pack(anchor="w", pady=8)
            choices = ttk.Frame(form)
            choices.pack(anchor="w")
            def option(title, items, index=0):
                box = ttk.LabelFrame(choices, text=title, padding=4)
                box.pack(side="left", padx=3)
                field = ttk.Combobox(box, values=items, state="readonly", width=16)
                field.current(index)
                field.pack()
                return field
            engine = option("Engine", ["OpenSeesPy", "OpenSees Tcl"], int(beam_engine == "tcl"))
            target = option("Layout", ["M0–M6", *[f"M{i}" for i in range(7)]], 0 if linear else int(name[1])+1)
            stage = option("Run", ["All", "Gravity", "ULS", "SLS"])
            section = option("Wall", ["RC reference", "25 mm plate"])
            status = tk.StringVar(value="Tcl solves 67 modes with ARPACK. Both engines use 40 for mass and response.")
            ttk.Label(form, textvariable=status, wraplength=520).pack(anchor="w", pady=10)
            actions_row = ttk.Frame(form)
            actions_row.pack(fill="x")
            queue, active = [], []
            log = Path(tempfile.mkdtemp(prefix="standalone-")) / "run.log"

            def finish(text):
                status.set(text)
                queue.clear()
                start.configure(state="normal")
                stop.configure(state="disabled")
                for field in (engine, target, stage, section):
                    field.configure(state="readonly")

            def advance():
                try:
                    if active:
                        process = active[0]
                        if process.poll() is None:
                            panel.after(900, advance)
                            return
                        active.clear()
                        if process.returncode:
                            finish(f"Solver stopped with code {process.returncode}. Check the log and completion file.")
                            return
                    if not queue:
                        finish("Queue finished. Review the drift, mass and scaling results in each output folder.")
                        return
                    script, command, env = queue.pop(0)
                    status.set(f"Running {script.name} · {len(queue)} queued")
                    with log.open("ab") as stream:
                        active.append(subprocess.Popen(command, cwd=script.parent, env=env, stdin=subprocess.DEVNULL,
                            stdout=stream, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
                    panel.after(900, advance)
                except OSError as error:
                    finish(str(error))

            def launch():
                try:
                    tcl = engine.current() == 1
                    env = {**_native_worker_environment(), "PYTHONUTF8": "1", "OMP_NUM_THREADS": "1",
                           "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
                    exe = sys.executable
                    if tcl:
                        prefix = Path(sys.prefix)
                        native = prefix / "native-opensees/04ed155c/bin/OpenSees.exe"
                        exe = str(native) if native.is_file() else filedialog.askopenfilename(
                            title="Choose OpenSees executable", parent=panel)
                        if not exe:
                            return
                        if (prefix / "Library/lib/tcl8.6").is_dir():
                            env["PATH"] = str(prefix / "Library/bin") + os.pathsep + env.get("PATH", "")
                            env["TCL_LIBRARY"] = str(prefix / "Library/lib/tcl8.6")
                    selected = [target.get()] if target.current() else [f"M{i}" for i in range(7)]
                    current = _same_case(case)
                    plated = section.current() == 1
                    if plated:
                        from datetime import datetime, UTC
                        from components.validation.report_folder import TOGETHER, reports_root
                        folder = reports_root(current.root) / TOGETHER / datetime.now(UTC).strftime("Script25_%Y%m%d_%H%M%S_%f")
                    for layout in selected:
                        other = current if current.root.name == layout else load_case(current.root.parent/layout)
                        script = verified_script(other)
                        if not script or not other.can_launch_analyses:
                            raise ValueError(f"{layout} needs a reviewed export. Use Write beam scripts + Studios.")
                        if plated:
                            # Generate fresh inputs in the queue. Never execute a downloaded report script.
                            task = Path(__file__).resolve().parents[2] / (layout + "-P25-export")
                            queue.append((task, [sys.executable, "-X", "utf8", "-m", "components.nbc105.p25",
                                                str(current.root.parent), str(folder), layout, "--write"], env))
                            script = folder / layout / (layout + (".tcl" if tcl else ".py"))
                            queue.append((script, [exe, str(script), "--run", stage.get().lower()], env))
                            queue.append((task.with_name(layout + "-compress"), [sys.executable, "-X", "utf8", "-m",
                                          "components.nbc105.p25", str(current.root.parent), str(folder), layout, "--compress"], env))
                            continue
                        if tcl:
                            script = script.with_suffix(".tcl")
                        with script.open("rb") as source:
                            if b"--run" not in source.read(800):
                                raise ValueError("Older model-only export. Use Write beam scripts + Studios.")
                        if queue and queue[0][0].parent != script.parent:
                            raise ValueError("Mixed exports. Write all seven layouts again.")
                        queue.append((script, [exe, str(script), "--run", stage.get().lower()], env))
                    if not plated:
                        folder = queue[0][0].parent
                    if not messagebox.askyesno("Run standalone scripts",
                            f"Run {len(selected)} local {engine.get()} script(s) · {section.get()} in sequence from\n{folder}?", parent=panel):
                        queue.clear()
                        return
                    results.configure(state="normal", command=lambda: open_folder(folder))
                    for field in (engine, target, stage, section):
                        field.configure(state="disabled")
                    start.configure(state="disabled")
                    stop.configure(state="normal")
                    advance()
                except (OSError, KeyError, ValueError, RuntimeError) as error:
                    finish(str(error))

            def cancel():
                queue.clear()
                if active and active[0].poll() is None:
                    active[0].terminate()
                    status.set("Stopping solver…")

            start = ttk.Button(actions_row, text="Run scripts", command=launch)
            stop = ttk.Button(actions_row, text="Stop queue", command=cancel, state="disabled")
            results = ttk.Button(actions_row, text="Output folder", state="disabled")
            for button in (start, stop, results, ttk.Button(actions_row, text="Log folder", command=lambda: open_folder(log.parent))):
                button.pack(side="left", padx=4)
            def beam_checks(plated=False, sensitivity=False, boundary=False):
                if boundary:
                    from components.nbc105.p25_boundary_run import queue_plan as plan
                elif sensitivity:
                    from components.nbc105.p25_sensitivity import queue_plan as plan
                elif plated:
                    from components.nbc105.p25_review import queue_plan as plan
                else:
                    from components.nbc105.r90_beam_review import plan
                if active or queue:
                    return
                if not messagebox.askyesno("M0–M6 · OpenSeesPy",
                        ("Run the boundary weight trial with fixed P25 stiffness, native Tcl gravity, rib checks and IFC export? " if boundary else "Run 21 plate sensitivity analyses? This keeps the P25 analysis, saves separate 20, 30 and reduced-stiffness 25 mm results, and refreshes the detail reports and Revit25 exports. " if sensitivity else "Run all seven 25 mm plate models with updated mass and check the saved bars? " if plated
                         else "Run all seven beam models and both limit states, then check the saved common bars? ") +
                        "This uses OpenSeesPy and the saved R90 inputs. No time histories.", parent=panel):
                    return
                try:
                    folder, jobs = plan(_same_case(case) if sensitivity else _same_case(case).root.parent)
                    env = {**_native_worker_environment(), "PYTHONUTF8": "1", "OMP_NUM_THREADS": "1",
                           "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "MKL_THREADING_LAYER": "SEQUENTIAL"}
                    for label, args in jobs:
                        queue.append((Path(__file__).resolve().parents[2]/label, [sys.executable, "-X", "utf8", "-u", *args], env))
                    results.configure(state="normal", command=lambda: open_folder(folder))
                    for field in (engine, target, stage, section):
                        field.configure(state="disabled")
                    start.configure(state="disabled")
                    stop.configure(state="normal")
                    advance()
                except (OSError, KeyError, ValueError, RuntimeError) as error:
                    finish(str(error))

            checks = ttk.LabelFrame(form, text="M0–M6 · Explicit beams and common reinforcement", padding=5)
            checks.pack(fill="x", pady=8)
            ttk.Button(checks, text="Run all + member checks (Py)", command=beam_checks).pack(side="left")
            ttk.Button(checks, text="Open beam report", command=lambda: open_members(beam=True)).pack(side="right")
            from components.nbc105.r90_plate_static import plate_page
            if plate_page(case):
                def open_plate():
                    import webbrowser
                    page = plate_page(_same_case(case))
                    if page:
                        webbrowser.open(page.as_uri())
                    else:
                        messagebox.showinfo(LABEL, "Regenerate the matching wall plate comparison.", parent=win)
                ttk.Button(checks, text="Wall plate · fixed forces", command=open_plate).pack(side="right")
            def open_p25(details=False):
                import webbrowser
                from components.nbc105.p25_review import page
                report = page(_same_case(case))
                if details and report:
                    from components.nbc105.p25_detail_report import current
                    report = current(report.parent)
                if report:
                    webbrowser.open(report.as_uri())
                else:
                    messagebox.showinfo(LABEL, "Finish the matching P25 study and sensitivity review first.", parent=win)
            study = ttk.LabelFrame(form, text="25 mm embedded plate · updated mass · separate study", padding=5)
            study.pack(fill="x", pady=4)
            ttk.Button(study, text="Run M0–M6 + member checks (Py)", command=lambda: beam_checks(True)).pack(side="left")
            ttk.Button(study, text="P25 results · Python / Tcl · IFC", command=open_p25).pack(side="right")
            detail_row = ttk.Frame(form)
            detail_row.pack(fill="x", pady=3)
            ttk.Button(detail_row, text="Run plate sensitivity…", command=lambda: beam_checks(sensitivity=True)).pack(side="left")
            boundary_row = ttk.Frame(form)
            boundary_row.pack(fill="x", pady=3)
            ttk.Button(boundary_row, text="Run boundary trial…", command=lambda: beam_checks(boundary=True)).pack(side="left")
            def open_boundary():
                import webbrowser
                from components.nbc105.p25_boundary_review import page
                report = page(_same_case(case))
                if report:
                    webbrowser.open(report.as_uri())
                else:
                    messagebox.showinfo(LABEL, "No matching Boundary25 review. See docs/validation/P25_BOUNDARY.md.", parent=win)
            ttk.Button(boundary_row, text="Plate & ribs · C-H6.2 · Revit", command=open_boundary).pack(side="right")
            ttk.Button(detail_row, text="Plate sensitivity · H6 · details", command=lambda: open_p25(True)).pack(side="right")
            panel.protocol("WM_DELETE_WINDOW", lambda: status.set("Stop the queue before closing.") if active else panel.destroy())
            panel.bind("<Destroy>", lambda event: cancel() if event.widget == panel else None, add="+")

        if not direct:
            ttk.Button(actions, text="Run beam model…", command=standalone).pack(side="left", padx=4, before=review)
        def native_code():
            from components.model.linear_domain import verified_script
            try:
                script = verified_script(_same_case(case))
                if script:
                    open_folder(script.parent)
                elif messagebox.askyesno("Standalone OpenSeesPy", "Write seven Python and Tcl models and verify Python replay? "
                                         "This takes a few minutes and starts no analyses.", parent=win):
                    report(tool="components.model.linear_domain", scripts=True)
            except (OSError, KeyError, ValueError, RuntimeError) as error:
                messagebox.showerror("Standalone OpenSeesPy", str(error), parent=win)
        ttk.Button(scripts_group if direct else actions, text="Python / Tcl models", command=native_code).pack(side="left", padx=4, before=None if direct else review)
        ttk.Button(scripts_group if direct else exports, text="Write beam scripts + Studios", command=lambda: report(
            tool="components.model.linear_domain", scripts=True)).pack(side="left", padx=4)
    mesh_tools = command_row("Mesh, forces and storeys")
    ttk.Button(mesh_tools, text="Section forces", command=lambda: saved("SectionRanges")).pack(side="left", padx=4)
    ttk.Button(mesh_tools, text="FVD pins", command=lambda: saved("PinActions")).pack(side="left", padx=4)
    ttk.Button(mesh_tools, text="Check shell reference mesh · M0–M6" if retained else "Check OpenSees mesh · M0–M6",
               command=lambda: report(tool="components.model.linear_domain")).pack(side="left", padx=4)
    ttk.Button(projects if direct else mesh_tools, text="Save all 14 Studio projects",
               command=lambda: report(tool="components.ui.opensees_studio_run_all")).pack(side="left", padx=4)
    ttk.Button(mesh_tools, text="Storey sizes", command=lambda: saved("StoreySizes")).pack(side="left", padx=4)
    ttk.Button(mesh_tools, text="M3 transfer study", command=lambda: report(True, reports=True, transfer=True)).pack(side="left", padx=4)
    if trial:
        if trial.get("inner_jamb_opening_m") == 1.5:
            doors = command_row("Opening comparisons")
            ttk.Button(doors, text="Compare 1.5 m with 2 m · Excel + Word",
                       command=lambda: report(True, reports=True, openings=True)).pack(side="left")
            for title, key in (("Members", "OpeningMembers"), ("Shear", "OpeningDetail"), ("Demands", "OpeningDemands"), ("Brace joints", "OpeningTransfer"),
                               ("Drift", "OpeningResponse"), ("Combinations", "OpeningGroups"), ("FVD hosts", "OpeningPins")):
                ttk.Button(doors, text=title, command=lambda k=key: saved(k)).pack(side="left", padx=3)
        steel_tools = command_row("Braces and coupling beams")
        ttk.Button(steel_tools, text="Coupling cages · CSV", command=show_coupling).pack(side="left", padx=4)
        for title, section in (("Steel legs §6.1", "SteelBraces"), ("Adjoining members §6.2", "AdjacentCapacity"),
                               ("Trial bars", "TrialBars"), ("Axial and moment demands", "BraceNeighbours")):
            ttk.Button(steel_tools, text=title, command=lambda key=section: saved(key)).pack(side="left", padx=4)
        if trial.get("inverted_v_steel") or trial.get("v_steel") or trial.get("steel_width_mm"):
            shape = "V" if trial.get("v_steel") else "Inverted V" if trial.get("inverted_v_steel") else "X"
            ribs = trial.get("steel_rib_mm")
            rib_text = f" · ribs {ribs[0]:g} × {ribs[1]:g} mm" if ribs else ""
            tube = f"SHS {trial.get('steel_width_mm', 400)} mm · {trial.get('steel_wall_mm', 20)} mm wall"
            if trial.get("steel_round_mm"):
                tube = "CHS {:g} mm · {:g} mm wall".format(*trial["steel_round_mm"])
            ttk.Label(steel_tools, text=f"{shape} · {tube} where active{rib_text}").pack(side="left")
        if "centre_y_m" in trial:
            x, _, outer, _ = trial["widths_m"]
            ttk.Label(tools, text=f"All storeys  ·  X walls and coupling beams {x*1000:g} mm  ·  "
                      f"Y outer {outer*1000:g} mm  ·  Y centre {trial['centre_y_m']*1000:g} mm  ·  "
                      "Check coupling cages and rotation in the grade report.").pack(anchor="w", padx=10)
        if trial.get("guided_header") or trial.get("compatibility_candidates"):
            ttk.Checkbutton(setup if direct else tools, text="MRSM verification run · solve modes separately for X and Y (slower)",
                            variable=independent).pack(anchor="w", padx=10)
        if "beam_shell_objects" in trial:
            if trial.get("resize"):
                ttk.Label(tools, text=trial["resize"]["review"], wraplength=640 if direct else 950).pack(anchor="w", padx=10)
            label = ("Compare sections with Fixed G · Excel + Word…" if trial.get("resize")
                     else "Compare 10% J with NBC beam trial…" if trial.get("compatibility_candidates")
                     else "Compare guided shells with NBC beam trial…" if trial.get("guided_header")
                     else "Compare header shear with original M0–M6…")
            ttk.Button(tools, text=label,
                       command=lambda: report(True, True, reports=bool(trial.get("resize")))).pack(anchor="w", padx=10)
            from components.model.lintel_beam_hinge import coupling_beam_basis
            ttk.Label(tools, wraplength=950, text=(
                "Coupling beams are beam elements in every analysis (PEER 2017/06 Table 4-3, ASCE/SEI 41-23 §7.5.1)."
                if coupling_beam_basis(dict(core_trial=trial), "elastic") else
                "Coupling beams are wall shells in the linear analysis. Use this for a comparison only.")).pack(anchor="w", padx=10)
        def history_case():
            from components.ui.opensees_studio_case import load_case
            path = filedialog.askdirectory(parent=win, title="Choose a separately prepared history export")
            if path:
                try:
                    other = load_case(Path(path))
                    if json.loads(other.config_path.read_bytes()).get("core_trial"):
                        raise ValueError("This section trial has no verified history assignments. Choose a history model.")
                    open_run_all(win, other)
                except (OSError, ValueError, KeyError, RuntimeError) as exc:
                    messagebox.showerror(LABEL, str(exc), parent=win)
        if not direct and retained:
            ttk.Button(actions, text="NLTHA · pinching", command=nonlinear).pack(side="left")
        elif not direct:
            ttk.Button(actions, text="Open history model…", command=history_case).pack(side="left")
    elif not direct:
        ttk.Button(actions, text="Nonlinear M0–M6", command=nonlinear).pack(side="left", padx=4)
    note = tk.StringVar(win)
    detail = tk.StringVar(win)
    if direct:
        summary = tk.StringVar(win, value=f"{name} · Reading saved results…")
        _wrapped(result_page, textvariable=summary, foreground="#144d6c")
        links = ttk.Frame(result_page)
        links.pack(side="bottom", fill="x", pady=(6, 0))
        preview = ttk.LabelFrame(result_page, text="Stage details", padding=6)
        preview.pack(side="bottom", fill="x")
        full = tk.Text(preview, height=4, width=1, wrap="word", font="TkDefaultFont",
                       relief="flat", padx=6, pady=3, state="disabled")
        scroll = ttk.Scrollbar(preview, command=full.yview)
        scroll.pack(side="right", fill="y")
        full.configure(yscrollcommand=scroll.set)
        full.pack(fill="x", expand=True)

        def show_detail(*_):
            full.configure(state="normal")
            full.delete("1.0", "end")
            full.insert("1.0", detail.get())
            full.configure(state="disabled")

        detail.trace_add("write", show_detail)
        detail.set("Select a stage to read its full result here.")
        # Keep the run identifier and current status above the table.
        _wrapped(result_page, textvariable=note)
        from tkinter import font
        body_font = font.nametofont("TkDefaultFont")
        style.configure("Direct.Treeview", rowheight=body_font.metrics("linespace") + 8)
        short_titles = {"IS_INITIAL": "Initial P-Delta", "COMBINATIONS": "Load combinations",
                        "DESIGN": "Reinforcement design", "RAYLEIGH": "Rayleigh period",
                        "MRSM": "MRSM spectrum"}
        columns = dict(stage=body_font.measure("Reinforcement design") + 30, state=62,
                       status=body_font.measure("RUNNING") + 30, time=68, result=420)
    else:
        result_page = win
        bar = links = ttk.Frame(win)
        bar.pack(fill="x", padx=10, pady=6)
        columns = dict(stage=230, state=50, status=90, time=70, result=600)
    results = ttk.Frame(result_page)
    table = ttk.Treeview(results, columns=tuple(columns), show="headings", height=12, selectmode="browse")
    for (key, width), title in zip(columns.items(), ("Stage", "State", "Status", "Time s", "Result"), strict=True):
        table.heading(key, text=title, anchor="w" if direct and key in ("stage", "result") else "center")
        table.column(key, width=width, stretch=key == "result")
    if direct:
        table.configure(style="Direct.Treeview")
        table.heading("result", text="Result preview")
        table.column("result", minwidth=150)
        table.tag_configure("alternate", background="#f2f6fa")
        for key in ("state", "status", "time"):
            table.column(key, anchor="center")
        horizontal = ttk.Scrollbar(results, orient="horizontal", command=table.xview)

        def scroll_if_needed(first, last):
            horizontal.set(first, last)
            if float(first) > 0 or float(last) < 1:
                if not horizontal.winfo_manager():
                    horizontal.pack(side="bottom", fill="x", before=table)
            elif horizontal.winfo_manager():
                horizontal.pack_forget()
        table.configure(xscrollcommand=scroll_if_needed)
    for status, colour in (("DONE", "#256442"), ("RUNNING", "#095D8C"), ("FAILED", "#9C2C24"), ("BLOCKED", "#9C2C24")):
        table.tag_configure(status, foreground="#23384b" if direct and status == "DONE" else colour)
    scrollbar = ttk.Scrollbar(results, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    results.pack(fill="both", expand=True, padx=0 if direct else 10, pady=6 if direct else 0)
    if not direct:
        ttk.Label(win, textvariable=note, wraplength=1060, justify="left").pack(anchor="w", padx=10, pady=6)
        ttk.Label(win, textvariable=detail, wraplength=1060, justify="left").pack(anchor="w", padx=10, pady=(0, 8))
    live = dict(run=None, jobs={}, process=None, log=None, timer=None)


    if direct:
        def preview_text(job):
            return _stage_preview(job["results"], table.column("result", "width") - 10, body_font.measure)

        def resize_previews():
            for key, job in live["jobs"].items():
                if table.exists(key):
                    table.set(key, "result", preview_text(job))

        # Tk finalizes the stretch column after the Configure event.
        table.bind("<Configure>", lambda _: table.after_idle(resize_previews))
        table.bind("<ButtonRelease-1>", lambda _: table.after_idle(resize_previews))

    def refresh(*, initial=False):
        live["timer"] = win.after(2000, refresh)
        process = live["process"]
        try:
            run, status = read_status(case.root)
            other_active = []
            statuses = {name: status}
            for other in others:
                current = read_status(other)[1]
                statuses[other.name] = current
                if current and current["status"] == "RUNNING":
                    keys = [j["key"] for j in current["jobs"] if j["status"] == "RUNNING"]
                    other_active.append(other.name + " " + ", ".join(keys))
        except (OSError, ValueError, KeyError) as error:
            note.set(f"Status not readable yet: {error}")
            return
        if process is not None and process.poll() is not None:
            live["process"] = None
            if process.returncode and (run is None or run == live["before"]):
                lines = live["log"].read_text(encoding="utf-8", errors="replace").strip().splitlines()
                messagebox.showerror(LABEL, lines[-1] if lines else "The run did not start.", parent=win)
        active = live["process"] is not None or (status or {}).get("status") == "RUNNING"
        start_button.configure(state="disabled" if active or (every.get() and other_active) else "normal")
        stop_button.configure(state="normal" if active else "disabled")
        elsewhere = ("  ·  Running " + " / ".join(other_active)) if other_active else ""
        if direct:
            summary.set(("Shell reference · " if retained else "") + _layout_results(case, statuses, linear))
            if status and (status.get("model_sha256"), status.get("config_sha256")) != (case.model_sha256, case.config_sha256):
                table.delete(*table.get_children())
                live.update(run=None, jobs={})
                detail.set("")
                summary.set(f"{name} · Previous results belong to a different model or configuration.")
                note.set("Run the current model to see matching results.")
                return
        if status is None:
            table.delete(*table.get_children())
            live.update(run=None, jobs={})
            if direct:
                if initial:
                    book.select(1)
                detail.set("Choose stages in Run setup, then press Start.")
            note.set(case.root.name + " has no run yet." + elsewhere)
            return
        if run != live["run"]:
            table.delete(*table.get_children())
        live.update(run=run, jobs={job["key"]: job for job in status["jobs"]})
        for index, (key, job) in enumerate(live["jobs"].items()):
            seconds = job.get("seconds") or (time.time() - job["started"] if job["status"] == "RUNNING" else "")
            history_name = key.removeprefix(job["stage"]).strip("_").removesuffix(job["state"]).strip("_").replace("_", " ")
            values = (f"{job['title']} {history_name}".strip(), job["state"], job["status"],
                      f"{seconds:.0f}" if seconds != "" else "", "  |  ".join(job["results"]))
            if direct:
                title = short_titles.get(job["stage"], job["title"])
                values = (f"{title} {history_name}".strip(), *values[1:4], preview_text(job))
            tags = (job["status"], "alternate") if direct and index % 2 else (job["status"],)
            if table.exists(key):
                table.item(key, values=values, tags=tags)
            else:
                table.insert("", "end", iid=key, values=values, tags=tags)
        note.set(f"{case.root.name}: {status['status']}  ·  {run.name}  ·  double-click a stage to open its result folder"
                 + elsewhere)
        show_selected()

    def show_selected(_event=None):
        job = live["jobs"].get(next(iter(table.selection()), None))
        text = "\n".join(job["results"]) if job else "Select a stage to read its full result here."
        if direct and job:
            text = f"{job['title']}  {job['state']}  ·  {job['status']}\n{text}"
        if text != detail.get():
            detail.set(text)

    def start():
        try:
            current = _same_case(case)
            values = site_values({key: text.get() for key, text in texts.items()})
            if direct and ticks["DESIGN"].get() and not (states["ULS"].get() and ticks["COMBINATIONS"].get()):
                raise ValueError("Select ULS and load combinations for design, or clear Reinforcement design.")
            also = others if every.get() else []
            if also and trial and len(also) == 6:
                study_source(current.root.parent)
            busy = [p.name for p in (current.root, *also) if (read_status(p)[1] or {}).get("status") == "RUNNING"]
            if busy:
                raise ValueError("Already running in " + ", ".join(busy) + ". Open the pier and load review for progress.")
            old = [name for root in (current.root, *also) for name in outdated_files(root, runner.ROOT)]
            if old and not messagebox.askyesno(LABEL, f"The selected exports hold older analysis code ({len(old)} files). "
                                               "Update it first? The model does not change and the old copy is kept.",
                                               parent=win):
                return
            work = Path(tempfile.mkdtemp(prefix="run-all-window-"))
            site_file = work / "site.json" if values else None
            if values:
                site_file.write_text(json.dumps(values), encoding="utf-8")
            line = command(current.root, site_file, stages=[k for k, v in ticks.items() if v.get()],
                           states=[k for k, v in states.items() if v.get()], history_state=chosen["state"].get(),
                           events=[events[i] for i in pairs.curselection()], orientation=chosen["direction"].get(),
                           duration=chosen["seconds"].get(), workers=chosen["workers"].get(), update_code=bool(old),
                           others=also, independent_axes=independent.get(), peak_window=near_peak.get())
            live["before"], live["log"] = runner.latest_run(case.root), work / "Run_All.log"
            with live["log"].open("xb") as stream:
                live["process"] = subprocess.Popen(
                    line, cwd=runner.ROOT, env={**_native_worker_environment(), "PYTHONUTF8": "1"}, stdout=stream,
                    stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            start_button.configure(state="disabled")
            if direct:
                book.select(result_page)
            note.set("Starting…")
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(LABEL, str(error), parent=win)

    def stop():
        if live["run"] and messagebox.askyesno(LABEL, "Stop this run? Finished stages stay saved.", parent=win):
            (live["run"] / runner.STOP).touch()
            note.set("Stopping…")

    def open_selected(_event=None):
        job = live["jobs"].get(next(iter(table.selection()), None))
        if job:
            folder = Path(job.get("output") or live["run"] / job["key"])
            open_folder(folder if folder.is_dir() else live["run"], parent=win, title=job["title"])

    def open_log():
        job = live["jobs"].get(next(iter(table.selection()), None))
        if job and Path(job["log"]).is_file():
            os.startfile(job["log"])
        else:
            messagebox.showinfo(LABEL, "Select a stage that has started.", parent=win)

    if direct and retained:
        ttk.Button(bar, text="Run beam model…", command=standalone).pack(side="left", padx=(0, 6))
    start_label = ("Run shell reference" if retained else f"Start {scope}") if direct else "Start"
    start_button = ttk.Button(bar, text=start_label, command=start)
    stop_button = ttk.Button(bar, text="Stop", command=stop, state="disabled")
    save_pair = ttk.Button(projects if direct else bar, text="Save shell reference" if retained else "Save both Studio projects", command=save_studios)
    save_pair.pack(side="right")
    for button in (start_button, stop_button, ttk.Button(links, text="Open result folder", command=open_selected),
                   ttk.Button(links, text="Open log", command=open_log),
                   ttk.Button(links, text="Open run folder", command=lambda: live["run"] and open_folder(
                       live["run"], parent=win, title=LABEL))):
        button.pack(side="left", padx=(0, 6))
    if direct:
        if not scripts_group.winfo_children():
            scripts_group.master.pack_forget()
        plan = ttk.Label(bar, foreground="#144d6c")
        plan.pack(side="left", padx=8)

        def show_plan(*_):
            selected = " + ".join(k for k, v in states.items() if v.get()) or "No limit state"
            count = sum(tick.get() for tick in ticks.values())
            plan.configure(text=f"{count} stages   ·   {selected}   ·   {chosen['workers'].get()} jobs per layout")

        for variable in (*ticks.values(), *states.values(), chosen["workers"]):
            variable.trace_add("write", show_plan)
        show_plan()
    table.bind("<Double-1>", open_selected)
    table.bind("<<TreeviewSelect>>", show_selected)
    win.bind("<Destroy>", lambda event: win.after_cancel(live["timer"]) if event.widget is win and live["timer"] else None)
    refresh(initial=True)
    if linear:
        preset()
        if not every.get():
            win.destroy()
            return None
    if beam_engine is not None:
        standalone()
        return win
    if direct:
        win.lift()
        win.focus_set()
    return win


if __name__ == "__main__":
    import argparse
    import webbrowser
    parser = argparse.ArgumentParser(description="Save both Studio projects for each reviewed layout.")
    parser.add_argument("layouts", type=Path)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--beam-runner", choices=("openseespy", "tcl"))
    args = parser.parse_args()
    if args.beam_runner:
        import tkinter as tk
        from components.ui.opensees_studio_case import load_case
        root = tk.Tk()
        root.withdraw()
        open_run_all(root, load_case(args.layouts.resolve()), single=True, beam_engine=args.beam_runner)
        root.mainloop()
        root.destroy()
        raise SystemExit(0)
    index = save_linear_projects(args.layouts.resolve())
    print(index, flush=True)
    if args.open:
        webbrowser.open(index.as_uri())
