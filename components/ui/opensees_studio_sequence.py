"""Guided full-analysis sequence for the converter and both Studios.

[REF docs/source/components/ui/opensees_studio_sequence.py.md]
"""

from collections import Counter
import json
from pathlib import Path
import os
import subprocess
import sys
import time

from components.model import analysis_sequence as sequence
from components.model.readiness import diagnose_nonlinear_readiness
from components.inputs.project_workbooks import source_limit_state
from components.ui import studio_kobe_replay as kobe
from components.shared.file_hashing import sha256_file
from components.nbc105 import stage_checks
from components.ui.opensees_studio_inputs import LINEAR_COMBINATIONS_ACTION, LINEAR_COMBINATIONS_LABEL

ACTION = "ANALYSIS_SEQUENCE"
LABEL = "Full analysis sequence (gravity → nonlinear time history)"
_STATE_TEXT = {"SAVED": "Saved run", "READY": "Ready", "BLOCKED": "Blocked"}


def _model_review(case):
    from components.ui.opensees_studio_inputs import linked_gui_pairs, linked_linear_combinations

    counts = Counter(row["category"] for family in ("frames", "shells") for row in case.payload[family])
    state = source_limit_state(case.root)[0]
    config = json.loads(case.config_path.read_bytes())
    policy = case.payload.get("etabs_beam_weight_policy")
    lines = [f"{state} · {case.root} · {case.model_sha256[:12]}",
             "Segments and panels   " + "   ".join(f"{name} {n:,}" for name, n in sorted(counts.items())),
             f"{len(case.payload.get('unfactored_patterns', {}))} source patterns · "
             f"{len(linked_linear_combinations(case))} linear case rows · {len(linked_gui_pairs(case))} motion pairs",
             f"Beam weight {policy} · elastic wall-edge plan "
             + ("configured" if config.get("elastic_wall_edge_plan") else "absent")]
    if policy == "GROSS_SECTION_LENGTH":
        delta = case.payload.get("etabs_beam_weight_audit", {}).get("potential_offset_reduction_kN")
        if delta is not None:
            lines.append(f"Potential offset reduction {delta:,.2f} kN. Verify native quantities in Gravity before rebuilding.")
    check = diagnose_nonlinear_readiness({"model_script": str(case.root / "OpenSees_Complete_Nonlinear_Model.py"),
                                          "analysis_intent": "THESIS_NLTHA"})
    lines += ["NLTHA input check · " + ("ready for further checks" if check["ready"] else "blocked"),
              *(f"{b['code']} — {b['fix']}" for b in check["blockers"]),
              "Review confined frame cores, cover and reinforcement, wall piers, opening lintels and coupling shear.",
              "Check steel brace stability, FVD work points, common device properties, stroke and joint capacities.",
              "NBC 105:2025 §§5.2, 5.5.3, 9.3 · IS 16700:2023 §7.2(d) initial cases and Table 5 slab factors only."]
    return lines, check["ready"]


def _kobe_panel(win, case):
    import tkinter as tk
    from tkinter import messagebox, ttk
    from components.nonlinear_time_history.batch_execution import _native_worker_environment
    from components.ui.opensees_studio_module import _same_case
    from components.ui.output_folder import open_folder

    path = kobe.link_path(case)
    if not path.is_file():
        return
    panel = ttk.LabelFrame(win, text="Kobe SLS · elastic tower + 48 supplemental FVDs · separate from M0–M6")
    panel.grid(row=5, column=0, columnspan=2, sticky="ew", padx=10, pady=5)
    info = tk.StringVar(win)
    ttk.Label(panel, textvariable=info, wraplength=520).grid(row=0, column=0, rowspan=2, sticky="w")
    try:
        digest = sha256_file(path)
        link, _ = kobe.study(case)
    except (OSError, KeyError, ValueError, TypeError) as err:
        info.set(f"Unavailable · {err}")
        return
    worker, timer = None, None
    event = tk.StringVar(win, value="XY")
    settings = {"Newton 0.10 s": ("Newton", "0.1"), "Krylov 0.10 s": ("KrylovNewton", "0.1"),
                "Newton 9.00 s": ("Newton", "9"), "Krylov 9.00 s": ("KrylovNewton", "9"),
                "Newton 40.94 s": ("Newton", "40.94")}
    setting = tk.StringVar(win, value="Newton 0.10 s")
    status = tk.StringVar(win, value="Replay starts a new process. Original histories remain separate.")

    def refresh():
        nonlocal timer, worker
        try:
            lines = [kobe.progress(case, link)]
            for (key, method), (_, row) in sorted(kobe.drift_runs(case).items()):
                lines.append(f"{key}   {method}   {row.get('accepted_s', 0):.2f} / 9.00 s   {row['status']}")
            info.set("\n".join(lines))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            info.set(f"Study status unavailable · {exc}")
        if worker is not None and worker.poll() is not None:
            status.set(f"Replay exited with code {worker.returncode}. Check the log and saved run.")
            worker = None
            run.configure(state="normal")
        timer = win.after(10000, refresh)

    def start():
        nonlocal worker
        method, duration = settings[setting.get()]
        if duration == "9":
            try:
                previous = kobe.drift_runs(case).get((event.get(), method))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                messagebox.showerror("Kobe replay", str(exc), parent=win)
                return
            if previous and previous[1]["status"] in ("BUILDING", "RUNNING"):
                if not messagebox.askyesno("Possible duplicate",
                        "An unfinished replay exists for this direction and method. Start another anyway?", parent=win):
                    return
        if not messagebox.askyesno("Replay Kobe", f"Start a separate {setting.get()} {event.get()} analysis? "
                                   "A full record may take hours.", parent=win):
            return
        try:
            _same_case(case)
            if sha256_file(path) != digest:
                raise ValueError("The study changed. Reopen the saved export.")
            log = path.with_name(f"Kobe_Replay_{time.time_ns()}.log")
            with log.open("xb") as stream:
                worker = subprocess.Popen(
                    [sys.executable, "-u", "-m", kobe.__name__, str(case.root), digest, event.get(),
                     "--duration", duration, "--method", method], cwd=Path(__file__).resolve().parents[2],
                    env=_native_worker_environment(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    stdout=stream, stderr=subprocess.STDOUT)
            run.configure(state="disabled")
            status.set(f"Replay PID {worker.pid} · {log.name}")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Kobe replay", str(exc), parent=win)

    ttk.Combobox(panel, textvariable=event, values=["XY", "YX"], width=4, state="readonly").grid(row=0, column=1)
    ttk.Combobox(panel, textvariable=setting, values=list(settings), width=17, state="readonly").grid(row=0, column=2)
    run = ttk.Button(panel, text="Replay (s)", command=start)
    run.grid(row=0, column=3)
    ttk.Button(panel, text="Study files", command=lambda: open_folder(
        Path(link["XY"]["path"]).parent.parent, parent=win, title="Kobe study")).grid(row=1, column=1, columnspan=2)
    ttk.Button(panel, text="Logs", command=lambda: open_folder(
        path.parent, parent=win, title="Kobe replay logs")).grid(row=1, column=3)
    ttk.Label(panel, textvariable=status).grid(row=2, column=0, columnspan=4, sticky="w")
    refresh()
    win.bind("<Destroy>", lambda e: win.after_cancel(timer) if e.widget is win and timer else None, add="+")


def open_sequence(parent, case):
    """List the stages in run order with their saved runs, and open any stage's own form.

    [REF docs/source/components/ui/opensees_studio_sequence.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, ttk

    from components.ui import opensees_studio_outrigger as outrigger
    from components.ui import opensees_studio_wall_sets as wall_sets_ui
    from components.ui.opensees_studio_module import _launch_analysis, _same_case
    from components.ui.opensees_studio_pilot import PILOT_ACTION, PILOT_LABEL

    win = tk.Toplevel(parent)
    win.title(LABEL)
    win.geometry(f"{min(1080, win.winfo_screenwidth()-60)}x{min(720, win.winfo_screenheight()-110)}")
    setup, note = tk.StringVar(), tk.StringVar()
    ttk.Label(win, textvariable=setup, wraplength=860, justify="left").grid(
        row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 4))
    columns = ("step", "stage", "needs", "runs", "state", "purpose")
    table = ttk.Treeview(win, columns=columns, show="headings", height=7, selectmode="browse")
    for column, title, width in zip(columns, ("#", "Stage", "Needs", "Saved runs", "State", "Purpose"),
                                    (30, 250, 120, 80, 90, 420), strict=True):
        table.heading(column, text=title)
        table.column(column, width=width)
    table.tag_configure("SAVED", foreground="#256442")
    table.tag_configure("READY", foreground="#095D8C")
    table.tag_configure("BLOCKED", foreground="#9C2C24")
    table.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=10)
    from tkinter.scrolledtext import ScrolledText
    detail = ScrolledText(win, height=9, width=90, wrap="word", state="disabled")
    detail.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=10, pady=(0, 10))
    token = None
    current = {"next": None}

    def model_review():
        try:
            lines, ready = _model_review(_same_case(case))
        except (OSError, KeyError, ValueError) as err:
            lines, ready = [f"Check unavailable · {err}"], False
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("end", "\n".join(lines))
        detail.configure(state="disabled")
        current["ready"] = ready

    def show_checks(_event=None):
        picked = table.selection()
        if not picked:
            return
        try:
            result = stage_checks.stage_checks(case.root, picked[0])
        except (OSError, ValueError) as error:
            text = f"NBC checks could not be read: {error}"
        else:
            lines = [f"NBC 105:2025 checks for {picked[0]} (register clauses)"]
            lines += [f"  §{c['id']} p.{c['page']} {c['title']} [{c['approval']}{', test' if c['has_test'] else ''}]"
                      for c in result["clauses"]]
            lines += ["Receipt screens"] + [f"  §{s['clause']} {s['item']}: {s['value']} -> {s['state']}"
                                            for s in result["screens"]] if result["screens"] else \
                ["Receipt screens: none defined for this stage; clauses stay open."]
            text = "\n".join(lines + [result["disclaimer"]])
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("end", text)
        detail.configure(state="disabled")

    table.bind("<<TreeviewSelect>>", show_checks)

    def refresh():
        nonlocal token
        try:
            result = sequence.plan(case.root)
        except OSError as error:
            note.set(f"Could not read the export folders: {error}")
            return
        info = result["setup"]
        layout = info["layout"] if "no layout variant" not in info["layout"] else "source export"
        walls = info["wall_sets"] if "none saved" not in info["wall_sets"] else "no saved selection"
        setup.set(f"Layout · {layout}    Walls · {walls}    Production NLTHA inputs · "
                  + ("reviewed" if current.get("ready") else "blocked or unverified"))
        for row in result["rows"]:
            needs = ", ".join(row["needs"]) or "—"
            state = _STATE_TEXT[row["state"]]
            if row["stage"] == "NLTHA" and not current.get("ready"):
                state = "Blocked"
            values = (row["number"], row["title"], needs, row["saved_runs"], state, row["purpose"])
            if table.exists(row["stage"]):
                table.item(row["stage"], values=values, tags=(row["state"],))
            else:
                table.insert("", "end", iid=row["stage"], values=values, tags=(row["state"],))
        current["next"] = result["next"]
        later = [row for row in result["rows"] if row["recommended"] and row["state"] != "BLOCKED"]
        hint = f"Next stage: {result['next']}." if result["next"] else "Every stage has a saved run."
        if later:
            hint += " Recommended first: " + "; ".join(f"{row['stage']} after {', '.join(row['recommended'])}" for row in later[:2]) + "."
        note.set(hint + " “Saved run” means a stage folder has content. It is not a solver pass or acceptance.")
        token = win.after(5000, refresh)

    def open_stage(stage):
        try:
            case_now = _same_case(case)
            _launch_analysis(win, case_now, stage)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(LABEL, str(error), parent=win)

    def selected_stage():
        picked = table.selection()
        if not picked:
            messagebox.showinfo(LABEL, "Select a stage first.", parent=win)
            return None
        return picked[0]

    def open_selected():
        stage = selected_stage()
        if stage:
            open_stage(stage)

    def open_next():
        if current["next"]:
            open_stage(current["next"])

    actions = ttk.Frame(win)
    actions.grid(row=2, column=0, columnspan=2, sticky="w", padx=10, pady=6)
    for index, (text, command) in enumerate((("Run all checks", lambda: open_stage("RUN_ALL_CHECKS")), ("Open selected stage", open_selected), ("Open next stage", open_next),
                          ("Check model & readiness", model_review),
                          ("FVD sizing & motions", lambda: open_stage("FVD_MOTIONS")),
                          ("Run damped NLTHA", lambda: open_stage("DAMPED_NLTHA")),
                          (LINEAR_COMBINATIONS_LABEL, lambda: open_stage(LINEAR_COMBINATIONS_ACTION)),
                          (outrigger.LABEL, lambda: open_stage(outrigger.ACTION)),
                          (wall_sets_ui.LABEL, lambda: open_stage(wall_sets_ui.ACTION)),
                          (PILOT_LABEL, lambda: open_stage(PILOT_ACTION)),
                          ("Refresh", lambda: (win.after_cancel(token) if token else None, model_review(), refresh())))):
        ttk.Button(actions, text=text, command=command).grid(row=index // 3, column=index % 3, sticky="ew", padx=2)
    ttk.Label(win, textvariable=note, wraplength=860, justify="left").grid(
        row=3, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 10))
    win.columnconfigure(0, weight=1)
    win.rowconfigure(4, weight=1)
    win.bind("<Destroy>", lambda event: win.after_cancel(token) if event.widget is win and token else None)
    model_review()
    _kobe_panel(win, case)
    refresh()
    return win
