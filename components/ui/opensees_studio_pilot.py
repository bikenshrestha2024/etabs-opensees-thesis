"""Control the same local full-record FVD pilot from all linked applications.

[REF docs/source/components/ui/opensees_studio_pilot.py.md]
"""

from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.taylor_uls_pilot import CASES, FIVE_SECOND_CASES, RC_COUPLING_CASES


PILOT_ACTION = "TAYLOR_ULS_PILOT"
PILOT_LABEL = "ULS FVD pilot and solver check"
FULL_LABEL = "Full-record ULS"
FIVE_LABEL = "Five-second Kobe solver check"
RC_LABEL = "Five-second coupling-beam research pilot"
RC_FULL_LABEL = "Full-record coupling-beam research"
_CASE_FOLDERS = {FIVE_LABEL: "Five_Second", RC_LABEL: "RC_Coupling_5s", RC_FULL_LABEL: "RC_Coupling_Full"}


def _preferences(case):
    return require_unlinked_export_path(case.root / "09_SOFTWARE_DIAGNOSTICS" /
                                         "OpenSees_Studio" / case.model_sha256 / "Taylor_Pilot_Control.json")


def _settings(case):
    path = _preferences(case)
    if not path.is_file():
        return {}
    try:
        saved = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}
    if not isinstance(saved, dict) or (saved.get("config_sha256"), saved.get("source_edb_sha256")) != (
            case.config_sha256, case.source_edb_sha256):
        return {}
    return saved


def _selected_path(text):
    path = Path(text).expanduser()
    if not text or not path.is_absolute():
        raise ValueError("Select an absolute path.")
    return require_unlinked_export_path(path)


def _progress_path(folder, case_name):
    return require_unlinked_export_path(folder / case_name / "Progress.json")


def _read_progress(root, name, case):
    path = _progress_path(root, name)
    try:
        with path.open("rb") as source:
            stamp = os.fstat(source.fileno()).st_mtime
            record = json.load(source)
        if (record["model_sha256"], record["config_sha256"], record["source_edb_sha256"]) == (
                case.model_sha256, case.config_sha256, case.source_edb_sha256):
            return record, stamp
    except (KeyError, OSError, TypeError, ValueError):
        pass
    return {}, 0.


def _finish_estimate(history, record, stamp, root):
    """Estimate finish from published accepted-step intervals in one live attempt.

    [REF docs/source/components/ui/opensees_studio_pilot.py.md]
    Discard pauses, restarts and non-dynamic states. This is an elapsed-time
    projection and may move with convergence and worker contention.
    """
    if record.get("status") != "RUNNING" or record.get("phase") != "DYNAMIC":
        history.clear()
        return ""
    step = record.get("accepted_steps")
    goal = record.get("prescribed_steps")
    attempt = (root, record.get("attempt"))
    if type(step) is not int or type(goal) is not int or not 0 <= step < goal:
        history.clear()
        return ""
    if history and (history[-1][0] != attempt or step < history[-1][1]):
        history.clear()
    if not history or (step > history[-1][1] and stamp > history[-1][2]):
        history.append((attempt, step, stamp))
    if len(history) < 2:
        return "Measuring"
    delta_step = history[-1][1] - history[0][1]
    seconds_per_step = (history[-1][2] - history[0][2]) / delta_step
    expected = stamp + (goal-step) * seconds_per_step
    now = datetime.now().timestamp()
    if expected <= now or now - stamp > max(15 * 60, 4 * seconds_per_step * 25):
        return "Awaiting progress"
    return datetime.fromtimestamp(expected).strftime("%H:%M (%b %d)")


def open_pilot_controls(parent, case, *, monitor_folder=None):
    """Open the shared source-bound pilot controls in the existing GUI process.

    [REF docs/source/components/ui/opensees_studio_pilot.py.md]
    """
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from components.ui.opensees_studio_module import _same_case
    from components.ui.output_folder import open_folder

    prefs = _settings(case)
    win = tk.Toplevel(parent)
    win.title(PILOT_LABEL)
    workbook = tk.StringVar(value=prefs.get("workbook", ""))
    output = tk.StringVar(value=prefs.get("output", ""))
    watched = Path(monitor_folder) if monitor_folder else None
    info = tk.StringVar(value=f"Watching {watched}" if watched else "")
    energy_balance = tk.BooleanVar(value=prefs.get("energy_balance") is True)
    rc_demand = tk.StringVar(value=prefs.get("rc_demand", ""))
    replay = tk.StringVar(value=prefs.get("rc_replay_prefix", ""))
    saved_mode = prefs.get("mode") or (FIVE_LABEL if prefs.get("five_second") else FULL_LABEL)
    mode = tk.StringVar(value=RC_LABEL if watched else saved_mode)
    workers = tk.StringVar(value=str(prefs.get("workers", 2)))
    process = None
    token = None

    for i, (label, variable, picker) in enumerate((
            ("Taylor sizing workbook", workbook, filedialog.askopenfilename),
            ("Pilot working folder", output, filedialog.askdirectory),
            ("Coupling-beam research demand", rc_demand, filedialog.askopenfilename),
            ("Prior failed coupling run (optional)", replay, filedialog.askdirectory))):
        def browse(var=variable, choose=picker):
            selected = choose(parent=win)
            if selected:
                var.set(selected)
        ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(win, textvariable=variable, width=70).grid(row=i, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(win, text="Browse…", command=browse).grid(row=i, column=2, padx=8)

    columns = ("case", "stage", "state", "time", "progress", "eta")
    estimates = {name: deque(maxlen=5) for name in (*CASES, *FIVE_SECOND_CASES)}
    table = ttk.Treeview(win, columns=columns, show="headings", height=4)
    for col, heading in zip(columns, ("Case", "Stage", "Status", "Accepted / target (s)", "Progress", "Est. finish (local)")):
        table.heading(col, text=heading)
        table.column(col, width=130)
    table.grid(row=4, column=0, columnspan=3, sticky="ew", padx=8, pady=8)

    def folder(*, base=False):
        root = _selected_path(output.get().strip())
        if root == case.root or case.root in root.parents:
            raise ValueError("Choose a working folder outside the converted export.")
        if base:
            return root
        child = _CASE_FOLDERS.get(mode.get())
        if replay.get().strip() and mode.get() in (RC_LABEL, RC_FULL_LABEL):
            child += "_Replay"
        return require_unlinked_export_path(root / child) if child else root

    def displayed_cases():
        return {FIVE_LABEL: FIVE_SECOND_CASES, RC_LABEL: RC_COUPLING_CASES,
                RC_FULL_LABEL: RC_COUPLING_CASES}.get(mode.get(), CASES)

    def refresh():
        nonlocal token
        try:
            root = watched or folder()
        except ValueError:
            root = None
        names = displayed_cases()
        for obsolete in set(table.get_children()) - set(names):
            table.delete(obsolete)
            estimates[obsolete].clear()
        for name in names:
            record, stamp = _read_progress(root, name, case) if root else ({}, 0.)
            estimate = _finish_estimate(estimates[name], record, stamp, root)
            reached = record.get("reached_time_s")
            target = record.get("prescribed_steps", 0) * record.get("motion", {}).get("runtime_dt_s", 0)
            progress = f"{reached / target:.1%}" if target and reached is not None else ""
            elapsed = f"{reached:.6g} / {target:.6g}" if progress else ""
            values = (name, record.get("phase", ""), record.get("status", ""), elapsed, progress, estimate)
            if table.exists(name):
                table.item(name, values=values)
            else:
                table.insert("", "end", iid=name, values=values)
        if process is not None and process.poll() is not None:
            info.set(f"Pilot command finished with exit {process.returncode}. See the pilot folder for details.")
        token = win.after(1700, refresh)

    def start():
        nonlocal process, watched
        current = _same_case(case)
        root = folder()
        book = _selected_path(workbook.get().strip())
        if not book.is_file():
            raise ValueError("Select a completed Taylor sizing workbook.")
        demand = _selected_path(rc_demand.get().strip()) if mode.get() in (RC_LABEL, RC_FULL_LABEL) else None
        if demand is not None and not demand.is_file():
            raise ValueError("Select the source-bound coupling-beam research demand JSON.")
        prior = _selected_path(replay.get().strip()) if demand is not None and replay.get().strip() else None
        root.mkdir(parents=True, exist_ok=True)
        count = int(workers.get())
        if count not in (1, 2, 3, 4):
            raise ValueError("Select between one and four independent workers.")
        atomic_json(_preferences(current), dict(workbook=str(book), output=str(folder(base=True)),
                                                energy_balance=energy_balance.get(),
                                                mode=mode.get(), rc_demand=rc_demand.get(), workers=count,
                                                rc_replay_prefix=replay.get(),
                                                config_sha256=current.config_sha256,
                                                source_edb_sha256=current.source_edb_sha256))
        if process is not None and process.poll() is None:
            raise ValueError("This window already started the pilot.")
        with (root / "Pilot_Launch.log").open("ab") as log:
            command = [sys.executable, "-m", "components.nonlinear_time_history.taylor_uls_pilot",
                       str(current.root), str(book), str(root), "--publish", "--workers", str(count)]
            if mode.get() == FIVE_LABEL:
                command.append("--five-second")
            if demand is not None:
                command.extend(("--rc-coupling-demand", str(demand)))
            if mode.get() == RC_FULL_LABEL:
                command.append("--rc-full-record")
            if prior is not None:
                command.extend(("--rc-replay-prefix", str(prior)))
            if energy_balance.get():
                command.append("--energy-balance")
            process = subprocess.Popen(
                command, cwd=Path(__file__).resolve().parents[2], stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        watched = None
        info.set("Pilot command started. It checks for saved complete cases and releases the log on exit.")

    def watch():
        nonlocal watched
        chosen = filedialog.askdirectory(parent=win)
        if chosen:
            watched = _selected_path(chosen)
            info.set(f"Watching {watched}")

    def toggle_pause(paused):
        current = _same_case(case)
        root = watched or folder()
        if not any(_read_progress(root, name, current)[0] for name in displayed_cases()):
            raise ValueError("Choose a started pilot for this exact model, configuration and EDB.")
        flag = require_unlinked_export_path(root / "PAUSE")
        if paused:
            flag.touch()
            info.set("Pause requested at the next accepted record time.")
        else:
            flag.unlink(missing_ok=True)
            info.set("Resume requested for the live workers. Use Start / Reuse if the workers exited.")

    def guarded(action):
        try:
            action()
        except (KeyError, OSError, RuntimeError, ValueError) as error:
            messagebox.showerror(PILOT_LABEL, str(error), parent=win)

    controls = ttk.Frame(win)
    controls.grid(row=5, column=0, columnspan=3, sticky="ew", padx=8)
    for text, command in (
            ("Start / Reuse", start), ("Pause", lambda: toggle_pause(True)),
            ("Resume live", lambda: toggle_pause(False)),
            ("Watch existing run", watch),
            ("Open pilot folder", lambda: open_folder(watched or folder(), parent=win, title=PILOT_LABEL))):
        ttk.Button(controls, text=text, command=lambda cb=command: guarded(cb)).pack(side="left", padx=(0, 7))
    ttk.Checkbutton(win, text="Record full-domain energy balance",
                    variable=energy_balance).grid(row=6, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 0))
    settings = ttk.Frame(win)
    settings.grid(row=7, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 0))
    ttk.Label(settings, text="Analysis").pack(side="left", padx=(0, 6))
    ttk.Combobox(settings, textvariable=mode, values=(FULL_LABEL, FIVE_LABEL, RC_LABEL, RC_FULL_LABEL),
                 state="readonly", width=43).pack(side="left", padx=(0, 16))
    ttk.Label(settings, text="Independent workers").pack(side="left", padx=(0, 6))
    ttk.Combobox(settings, textvariable=workers, values=(1, 2, 3, 4), state="readonly",
                 width=5).pack(side="left")
    ttk.Label(win, textvariable=info, wraplength=660).grid(row=8, column=0, columnspan=3,
                                                           sticky="w", padx=8, pady=8)
    win.columnconfigure(1, weight=1)
    refresh()

    def cancel_timer(event):
        if event.widget is win and token is not None:
            win.after_cancel(token)
    win.bind("<Destroy>", cancel_timer, add="+")
    return win
