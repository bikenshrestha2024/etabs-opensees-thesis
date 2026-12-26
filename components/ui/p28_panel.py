"""Launch a verified, isolated whole-building comparison. No history solver.
[REF docs/validation/P28_LINEAR.md]
[REF docs/validation/P28_JOINT.md]
[REF docs/validation/P28_DETAIL.md]
[REF docs/validation/P28_MOVE.md]
"""

import os
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path


def _r84_study(case):
    return case.root.parent.name == "Common480_SHS350x16_R84x15_P28"


def _chs_study(case):
    return case.root.parent.name == "CHS457"


def _chs_controls(box, window, case):
    """Match either source ID to the independent study before opening a review."""
    from tkinter import messagebox, ttk

    from components.nbc105.chs457_report import page

    def choose(action):
        try:
            _check_case(case)
            index = page(case)
            if action == "results":
                webbrowser.open(index.as_uri())
            elif action in ("details", "rerun", "m45-bars"):
                if f'id="{action}"' not in index.read_text(encoding="utf-8"):
                    raise ValueError(
                        "This CHS457 report predates the requested trial. Rebuild the comparison tables first."
                    )
                webbrowser.open(index.as_uri() + "#" + action)
            elif action == "Revit":
                webbrowser.open((index.parent.parent / "Revit" / "index.html").as_uri())
            else:
                from components.ui.opensees_studio_case import load_case

                selected = load_case(index.parents[3] / case.root.name)
                if page(selected) != index:
                    raise ValueError("Reopen the matching CHS trial.")
                suffix = "osmodel" if action == "OpenSeesPy" else "ospj"
                project = (
                    selected.root
                    / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
                    / f"CHS457_{case.root.name}_P28_{action}.{suffix}"
                )
                if not project.is_file():
                    raise ValueError("Missing Studio project.")
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "components.ui.opensees_studio",
                        str(project),
                        "--detach",
                    ],
                    cwd=Path(__file__).resolve().parents[2],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except (OSError, KeyError, ValueError, RuntimeError) as error:
            messagebox.showerror("CHS 457", str(error), parent=window)

    trial = ttk.LabelFrame(
        box, text="CHS 457.2 × 19.05 mm  ·  No ribs  ·  P28", padding=10
    )
    trial.pack(fill="x", pady=(12, 0))
    ttk.Button(
        trial,
        text="Results, connection checks and R84 histories",
        command=lambda: choose("results"),
    ).pack(fill="x", pady=(0, 6))
    ttk.Button(
        trial,
        text="M45 · Common bars by storey",
        command=lambda: choose("m45-bars"),
    ).pack(fill="x", pady=(0, 6))
    ttk.Button(
        trial,
        text="M60 wall trial · both Studios & Revit",
        command=lambda: choose("rerun"),
    ).pack(fill="x", pady=(0, 6))
    for label, action in (
        ("Detail trials", "details"),
        (f"{case.root.name} · Studio Py", "OpenSeesPy"),
        (f"{case.root.name} · Studio Tcl", "Tcl"),
        ("Revit IFC", "Revit"),
    ):
        ttk.Button(trial, text=label, command=lambda key=action: choose(key)).pack(
            side="left", padx=2, expand=True, fill="x"
        )


def _show_r84(window, case):
    """Keep the active R84 model separate from the CHS replay input."""
    from tkinter import messagebox, ttk

    from components.nbc105.p28_linear import rows
    from components.nbc105.p28_move_report import page
    from components.nbc105.p28_r84_review import LINEAR_FOLDER
    from components.ui.opensees_studio_case import load_case

    def browse(comparison):
        try:
            _check_case(case)
            base = case.root.parent
            if comparison:
                reference = load_case(
                    base.with_name("Common480_SHS350x16_R90x14_P28") / case.root.name
                )
                link = page(reference)
                if not link:
                    raise ValueError("A verified CHS comparison is unavailable.")
                source = [
                    p
                    for p in rows(link.parent / "R84/Layouts.csv")
                    if p["study"] == "R84" and p["layout"] == case.root.name
                ]
            else:
                link = base / "Linear_review" / LINEAR_FOLDER / "Review.html"
                source = [
                    p
                    for p in rows(link.parent / "Sources.csv")
                    if p["layout"] == case.root.name
                ]
            if (
                not link.is_file()
                or not source
                or any(
                    (p["model"], p["config"]) != (case.model_sha256, case.config_sha256)
                    for p in source
                )
            ):
                raise ValueError("No matching R84 evidence for this layout.")
            webbrowser.open(link.as_uri())
        except (KeyError, ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    window.title("P28 · Current R84 study")
    box = ttk.Frame(window, padding=18)
    box.pack(fill="both", expand=True)
    ttk.Label(
        box,
        text=f"{case.root.name}    /    84 × 15 mm ribs   ·   P28",
        font=("Segoe UI", 14, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        box,
        text="The 457.2 mm trial retains the R84 concrete sections. The older 323.9 mm trial uses R90 and movable beam levels.",
        wraplength=480,
        justify="left",
    ).pack(anchor="w", pady=12)
    for label, comparison in (
        ("R84 linear review", False),
        ("CHS 323.9 · R90, R84 & Revit", True),
    ):
        ttk.Button(box, text=label, command=lambda c=comparison: browse(c)).pack(
            fill="x", pady=3
        )

    _chs_controls(box, window, case)


def _net_study(case):
    from components.nbc105.chs406 import SOURCE, SOURCE20

    return case.root.parent.name in (SOURCE, SOURCE20)


def _show_net(window, case):
    """Open the matched analysis or a geometry review. [REF docs/validation/CHS406.md]"""
    from tkinter import messagebox, ttk
    from components.nbc105.chs406_report import asset
    from components.ui.opensees_studio_run_all import open_layout_project
    from components.ui.opensees_studio_case import load_case

    from components.nbc105.chs406 import SOURCE20
    current = case.root.parent.name == SOURCE20
    tube = "20" if current else "19.05"
    window.title(f"M45 · CHS 406.4 × {tube} · 28 mm wall plate")
    box = ttk.Frame(window, padding=18)
    box.pack(fill="both", expand=True)
    ttk.Label(
        box, text="Net wall stiffness   /   M0–M6", font=("Segoe UI", 15, "bold")
    ).pack(anchor="w")
    ttk.Label(
        box, text="M45   ·   572 mm concrete   +   28 mm steel   ·   Fixed openings"
    ).pack(anchor="w", pady=(4, 12))
    pick = ttk.Combobox(
        box, values=[f"M{i}" for i in range(7)], state="readonly", width=10
    )
    pick.set(case.root.name)
    pick.pack(anchor="w")

    def choose(key):
        try:
            name = pick.get()
            active = (
                case if name == case.root.name else load_case(case.root.parent / name)
            )
            _check_case(active)
            if key in ("ospj", "osmodel"):
                return open_layout_project(
                    active, "tcl" if key == "ospj" else "openseespy"
                )
            path = asset(active, key)
            if current and key in ("Parts", "Use"):
                from components.ui.revit406 import open_revit
                session = open_revit(active.root.parent, name, key, net_folder=path.parent)
                status.set(f"Revit launch requested for {name} · {key} · {session.name}")
                return
            if key == "ifc":
                os.startfile(path.parent)
            else:
                webbrowser.open(
                    path.as_uri() + "#" + (name if key in ("views", "results") else key)
                )
        except (KeyError, OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("Net M45", str(error), parent=window)

    from tkinter import StringVar
    status = StringVar(master=window, value=(
        "Net-wall results. Revit opens a new review model for the selected layout."
        if current else "The Studio projects show assignments. Use the saved net-wall run for forces."
    ))
    for caption, items in (
        (
            "Verified runs and design checks",
            (
                ("Gravity & seismic", "results"),
                ("Rebar & shear", "bars"),
                ("FVD sizing", "fvd"),
            ),
        ),
        (
            "3D assignment review",
            (
                ("3D view", "views"),
                ("Studio Py", "osmodel"),
                ("Studio Tcl", "ospj"),
                ("Revit IFC folder", "ifc"),
            ),
        ),
    ):
        group = ttk.LabelFrame(box, text=caption, padding=8)
        group.pack(fill="x", pady=(12, 0))
        for text, key in items:
            ttk.Button(group, text=text, command=lambda k=key: choose(k)).pack(
                side="left", fill="x", expand=True, padx=3
            )
    if current:
        revit = ttk.LabelFrame(box, text="Open in Revit 2027 · net-wall study", padding=8)
        revit.pack(fill="x", pady=(12, 0))
        for mode, label in (("Parts", "Colour by member"), ("Use", "Colour by demand ratio")):
            ttk.Button(revit, text=label, command=lambda k=mode: choose(k)).pack(
                side="left", fill="x", expand=True, padx=3
            )
    ttk.Label(
        box,
        wraplength=490,
        justify="left",
        textvariable=status,
    ).pack(anchor="w", pady=(14, 0))


def _check_case(case):
    from components.ui.opensees_studio_module import _same_case
    from components.ui.r90_plated_ifc import _matches

    active = _same_case(case)
    if _r84_study(active) or _chs_study(active) or _net_study(active):
        return
    if not _matches(active):
        raise ValueError("Open a current P28 / R90 layout first.")


def open_panel(case):
    """Open the comparison window of a case in its own process. [REF docs/validation/P28_LINEAR.md]"""
    _check_case(case)
    subprocess.Popen(
        [sys.executable, "-m", "components.ui.p28_panel", str(case.root)],
        cwd=Path(__file__).resolve().parents[2],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def show(window, case):
    """Build the comparison window. [REF docs/validation/P28_LINEAR.md]"""
    from tkinter import StringVar, messagebox, ttk

    from components.nbc105.p28_review import page
    from components.ui.r90_plated_ifc import page as ifc

    if _net_study(case):
        return _show_net(window, case)
    if _chs_study(case):
        window.title("CHS 457 · Linear trial")
        box = ttk.Frame(window, padding=18)
        box.pack(fill="both", expand=True)
        ttk.Label(
            box,
            text=f"{case.root.name}   /   CHS 457.2 × 19.05   ·   P28",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            box, text="Linear trial only. The recorded R84 histories use square braces."
        ).pack(anchor="w", pady=6)
        return _chs_controls(box, window, case)
    if _r84_study(case):
        return _show_r84(window, case)
    window.title("P28  /  M0–M6  •  Whole-building checks")
    outer = ttk.Frame(window, padding=18)
    outer.pack(fill="both", expand=True)
    ttk.Label(
        outer,
        text="P28   /   Pinned study and section trials",
        font=("Segoe UI", 14, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        outer,
        text=f"{case.root.name}   ·   {case.model_sha256[:12]}    |    Explicit coupling beams    |    Fixed openings",
    ).pack(anchor="w", pady=(4, 12))
    status = StringVar(
        value="Saved observations only. Open a report to check its run dates."
    )

    def joint_page(selected):
        from components.nbc105.p28_joint_report import page as report

        return report(selected)

    def detail_page(selected):
        from components.nbc105.p28_detail_report import page as report

        return report(selected)

    def move_page(selected):
        from components.nbc105.p28_move_report import page as report

        return report(selected)

    def link(get):
        try:
            report = get(case)
            if not report or not report.exists():
                raise ValueError(
                    "No complete report for the selected source. Rebuild the matching study."
                )
            webbrowser.open(report.as_uri())
        except (ValueError, OSError, KeyError, ImportError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    links = ttk.Frame(outer)
    links.pack(fill="x")
    for label, func in [
        ("Ribs & connectors", joint_page),
        ("Sizes & confinement", detail_page),
        ("Baseline results", page),
        ("Revit host and plates", ifc),
    ]:
        ttk.Button(links, text=label, command=lambda f=func: link(f)).pack(
            side="left", padx=(0, 8)
        )
    ttk.Label(
        outer,
        wraplength=510,
        justify="left",
        text="Study input · 90 × 14 mm ribs. Current 84 x 15 mm runs are shown separately.",
    ).pack(anchor="w", pady=14)
    box = ttk.LabelFrame(outer, text="New analysis  ·  all seven layouts", padding=12)
    box.pack(fill="x")
    ttk.Label(
        box,
        wraplength=480,
        justify="left",
        text=(
            "1. Run the M0–M6 baseline for full D + L, initial P–Δ, ULS and SLS "
            "ESM and MRSM, member checks and static recorders.\n\n"
            "2. Use the completed baseline for the joint study across M0–M6 "
            "and the M1 and M6 crossover trials.\n\n"
            "3. Check detailing against the pinned P28 force sets and read saved motion windows. These jobs never start time histories."
        ),
    ).pack(anchor="w")
    job = {}

    def poll():
        code = job["process"].poll()
        if code is None:
            with job["log"].open("rb") as f:
                f.seek(max(0, job["log"].stat().st_size - 4096))
                lines = f.read().decode("utf8", "replace").strip().splitlines()
            if not job["stop"].exists():
                progress = lines[-1][:160] if lines else "Preparing verified scripts…"
                status.set(f"{job['label']} · {progress}")
            window.after(1200, poll)
        else:
            run.configure(state="normal")
            joint.configure(state="normal")
            detail.configure(state="normal")
            move.configure(state="normal")
            stop.configure(state="disabled")
            if job["stop"].exists():
                result = "Stop requested. Check the log for the last completed job."
            elif code:
                result = f"Failed (exit {code}). Open the log for details."
            else:
                result = "Complete. Open the new results above."
            status.set(f"{job['label']} · {result}")

    def begin(study=False):
        try:
            _check_case(case)
            if study and not page(case):
                raise ValueError(
                    "Complete the matching M0–M6 baseline before the joint study."
                )
            if study == "detail" and not joint_page(case):
                raise ValueError("Open a matching completed joint study first.")
            levels = ()
            if study == "move":
                from tkinter import simpledialog

                from components.nbc105.p28_move import parse_levels

                if not detail_page(case):
                    raise ValueError("Complete the matching P28 detail checks first.")
                answer = simpledialog.askstring(
                    "CHS 323.9 × 35  /  Deeper beam levels",
                    "Five 480 × 1200 mm spans per selected storey, in all seven layouts.\n"
                    "Enter storeys separated by commas, or sweep for 3, 5, …, 23 and 25.\n"
                    "This changes beam depths only. Steel and FVD positions stay fixed.\n"
                    "OK starts seven linear analyses. Cancel leaves results untouched.",
                    initialvalue="13, 25",
                    parent=window,
                )
                if answer is None:
                    return
                levels = parse_levels(answer)
            launch(study, levels)
        except (ValueError, OSError, KeyError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    def launch(study, levels):
        folder = Path(tempfile.mkdtemp(prefix="P28-"))
        path = folder / "run.log"
        marker = folder / "stop"
        module = (
            "components.nbc105.p28_move_report"
            if study == "move"
            else "components.nbc105.p28_detail_report"
            if study == "detail"
            else "components.nbc105.p28_joint_report"
            if study
            else "components.nbc105.p28_pipeline"
        )
        env = dict(
            os.environ,
            PYTHONUTF8="1",
            MKL_THREADING_LAYER="SEQUENTIAL",
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        with path.open("wb") as stream:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    module,
                    str(case.root.parent),
                    *(["--levels", *map(str, levels)] if levels else []),
                    "--stop",
                    str(marker),
                ],
                cwd=Path(__file__).resolve().parents[2],
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        job.update(
            log=path,
            stop=marker,
            process=process,
            label="CHS trial"
            if study == "move"
            else "Detail checks"
            if study == "detail"
            else "Joint study"
            if study
            else "Baseline",
        )
        run.configure(state="disabled")
        joint.configure(state="disabled")
        detail.configure(state="disabled")
        move.configure(state="disabled")
        stop.configure(state="normal")
        log.configure(state="normal")
        poll()

    def request_stop():
        job["stop"].touch()
        stop.configure(state="disabled")
        status.set(f"{job['label']} · Stopping after the active jobs finish…")

    bar = ttk.Frame(box)
    bar.pack(anchor="w", pady=(10, 0))
    run = ttk.Button(bar, text="Run M0–M6 baseline", command=begin)
    joint = ttk.Button(bar, text="Run joint study", command=lambda: begin(True))
    detail = ttk.Button(bar, text="Check detailing", command=lambda: begin("detail"))
    stop = ttk.Button(
        bar, text="Stop after current jobs", command=request_stop, state="disabled"
    )
    log = ttk.Button(
        bar, text="Open log", command=lambda: os.startfile(job["log"]), state="disabled"
    )
    for button in (run, joint, detail, stop, log):
        button.pack(side="left", padx=4)
    trial = ttk.LabelFrame(
        outer, text="Alternative  ·  CHS 323.9 × 35 and 480 × 1200 beams", padding=10
    )
    trial.pack(fill="x", pady=(12, 0))
    ttk.Button(
        trial, text="CHS results, R84 & Revit", command=lambda: link(move_page)
    ).pack(side="left")
    move = ttk.Button(
        trial, text="Set beam levels and run…", command=lambda: begin("move")
    )
    move.pack(side="left", padx=8)
    ttk.Label(outer, textvariable=status, wraplength=510, foreground="#305773").pack(
        anchor="w", pady=(12, 0)
    )

    def close():
        if job.get("process") and job["process"].poll() is None:
            messagebox.showinfo(
                "P28",
                "Use Stop or wait for the current queue before closing.",
                parent=window,
            )
        else:
            window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)


if __name__ == "__main__":
    import tkinter as tk

    from components.ui.opensees_studio_case import load_case

    window = tk.Tk()
    show(window, load_case(Path(sys.argv[1])))
    window.mainloop()
