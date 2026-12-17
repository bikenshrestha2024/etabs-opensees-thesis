"""Control the same local full-record FVD pilot from all linked applications.

[REF docs/source/components/ui/opensees_studio_pilot.py.md]
"""

from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.taylor_uls_pilot import CASES, FIVE_SECOND_CASES, RC_COUPLING_CASES, RC_MATERIALS


PILOT_ACTION = "TAYLOR_ULS_PILOT"
PILOT_LABEL = "ULS FVD pilot and solver check"
FULL_LABEL = "Full-record ULS"
FIVE_LABEL = "Five-second Kobe solver check"
RC_LABEL = "Five-second coupling-beam research pilot"
RC_FULL_LABEL = "Full-record coupling-beam research"
_CASE_FOLDERS = {FIVE_LABEL: "Five_Second", RC_LABEL: "RC_Coupling_5s", RC_FULL_LABEL: "RC_Coupling_Full"}
_WORKER_NAMES = (*CASES, *FIVE_SECOND_CASES)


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
    if not history and step >= 25 and isinstance(attempt[1], str) and attempt[1].startswith("Attempt_"):
        raw_time = attempt[1].removeprefix("Attempt_")
        if raw_time.isdecimal():
            started = int(raw_time) / 1e9
            if 0. < stamp - started < 86400.:
                history.append((attempt, 0, started))
    if not history or (step > history[-1][1] and stamp > history[-1][2]):
        history.append((attempt, step, stamp))
    if len(history) < 2:
        return "Measuring"
    delta_step = history[-1][1] - history[0][1]
    if delta_step < 25:
        return "Measuring"
    seconds_per_step = (history[-1][2] - history[0][2]) / delta_step
    expected = stamp + (goal-step) * seconds_per_step
    now = datetime.now().timestamp()
    if expected <= now or now - stamp > max(15 * 60, 4 * seconds_per_step * 25):
        return "Awaiting progress"
    return datetime.fromtimestamp(expected).strftime("%H:%M (%b %d)")


def _worker_is_alive(pid):
    if type(pid) is not int or pid < 1:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return False if ctypes.get_last_error() == 87 else None
        try:
            code = wintypes.DWORD()
            return code.value == 259 if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) else None
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return None
    return True


def _watched_progress(root, case):
    """Read worker receipts by folder and source identity, independent of launch mode.

    [REF docs/source/components/ui/opensees_studio_pilot.py.md]
    """
    direct = [(root, name, *_read_progress(root, name, case)) for name in _WORKER_NAMES]
    if any(row[2] for row in direct):
        return [row for row in direct if row[2]]
    found = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.is_symlink() or getattr(child, "is_junction", lambda: False)():
            continue
        for name in _WORKER_NAMES:
            record, stamp = _read_progress(child, name, case)
            if record:
                found.append((child, name, record, stamp))
    return found


def _pilot_run_title(record, root):
    trial = (record.get("rc_coupling") or {}).get("frame_detailing_trial") or {}
    if trial.get("beam_core"):
        return "Confined beams and columns"
    return "Confined columns" if trial else root.name


def _pilot_model_setup(root, name, record):
    """Describe assignments from the selected assembled attempt, independent of the launch form."""
    attempt = record.get("attempt") or ""
    materials = {}
    if re.fullmatch(r"Attempt_[0-9]+", attempt):
        try:
            path = require_unlinked_export_path(root / name / attempt / "model" / RC_MATERIALS)
            received = json.loads(path.read_bytes())
            if isinstance(received, dict) and received.get("serialized_model_sha256") == record.get("model_sha256"):
                materials = received
        except (OSError, ValueError):
            pass
    pending = "Awaiting material assignment"
    beam, column, wall, brace = pending, pending, pending, pending
    if materials:
        sections = materials.get("frame_sections", {})
        cores = materials.get("beam_core_confinement", {}).get("sections", {})
        models = sorted({sections.get(key, {}).get("core_model") for key in cores}
                        - {None, ""})
        beam = f"Confined fiber cores ({', '.join(models)})" if models else "Nonlinear fiber sections"
        core = materials.get("column_core_confinement", {})
        if core.get("core_model") and core.get("sections"):
            column = f"Confined fiber cores ({core['core_model']})"
            if (materials.get("frame_detailing_trial") or {}).get("column_core", {}).get("engage_perimeter_bars"):
                column += " with crossties"
        elif str(core.get("status", "")).startswith("UNCONFINED"):
            column = "Unconfined fiber cores"
        regions = materials.get("wall_regions", ())
        if regions:
            wall = "Nonlinear E-SFI-MVLEM-3D"
            if all(row.get("confinement") == "UNCONFINED WEB THROUGHOUT" for row in regions):
                wall += ", unconfined web concrete"
            elif materials.get("wall_boundary_fsam_tag") is not None:
                wall += ", unconfined web with mapped boundaries"
            if count := record.get("wall_corner_transfer_count"):
                wall += f", {count} corner transfers"
        brace = materials.get("brace_steel", {}).get("model") or pending
    hinges = record.get("coupling_hinge_count")
    dampers = "Awaiting assembly"
    if record.get("native_opensees"):
        dampers = "40 active Maxwell FVDs" if record.get("variant") == "FVD40" else "Brace-only reference"
    return {
        "Beams": beam, "Columns": column, "Shear walls": wall,
        "Coupling beams": f"{hinges} shear hinges" if hinges is not None else "Awaiting assembly",
        "Braces": brace, "Dampers": dampers,
    }


def open_pilot_controls(parent, case, *, monitor_folders=()):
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
    watched = {_selected_path(str(path)) for path in monitor_folders}
    info = tk.StringVar(value="")
    monitored = tk.StringVar(value="")
    energy_balance = tk.BooleanVar(value=prefs.get("energy_balance") is True)
    rc_demand = tk.StringVar(value=prefs.get("rc_demand", ""))
    replay = tk.StringVar(value=prefs.get("rc_replay_prefix", ""))
    replay_line_search = tk.BooleanVar(value=prefs.get("rc_replay_line_search") is True)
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

    columns = ("run", "case", "stage", "state", "time", "progress", "eta")
    estimates = {}
    selected_workers = {}
    table = ttk.Treeview(win, columns=columns, show="headings", height=7, selectmode="browse")
    headings = ("Run", "Case", "Stage", "Status", "Accepted / target (s)", "Progress", "Est. finish (local)")
    for col, heading, width in zip(columns, headings, (220, 100, 85, 140, 143, 147, 132), strict=True):
        table.heading(col, text=heading)
        table.column(col, width=width)
    table.tag_configure("active", foreground="#095D8C")
    table.tag_configure("ended", foreground="#9C2C24")
    table.tag_configure("complete", foreground="#256442")
    table.grid(row=4, column=0, columnspan=3, sticky="ew", padx=8, pady=8)

    setup = ttk.LabelFrame(win, text="Selected run model")
    setup.grid(row=5, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 8))
    setup_fields = {}
    for i, label in enumerate(("Beams", "Columns", "Shear walls", "Coupling beams", "Braces", "Dampers")):
        row, side = divmod(i, 2)
        ttk.Label(setup, text=label).grid(row=row, column=side * 2, sticky="nw", padx=8, pady=2)
        entry = ttk.Label(setup, wraplength=320)
        entry.grid(row=row, column=side * 2 + 1, sticky="nw", padx=(0, 12), pady=2)
        setup.columnconfigure(side * 2 + 1, weight=1)
        setup_fields[label] = entry

    def update_setup(_event=None):
        selected = table.selection()
        row = selected_workers.get(selected[0]) if selected else None
        if row is None or not row[2].get("rc_coupling"):
            setup.grid_remove()
            return
        for label, value in _pilot_model_setup(*row).items():
            setup_fields[label].configure(text=value)
        setup.grid()

    table.bind("<<TreeviewSelect>>", update_setup)

    def folder(*, base=False):
        root = _selected_path(output.get().strip())
        if root == case.root or case.root in root.parents:
            raise ValueError("Choose a working folder outside the converted export.")
        if base:
            return root
        child = _CASE_FOLDERS.get(mode.get())
        if replay.get().strip() and mode.get() in (RC_LABEL, RC_FULL_LABEL):
            child += "_Replay_LineSearch" if replay_line_search.get() else "_Replay"
        return require_unlinked_export_path(root / child) if child else root

    def displayed_cases():
        return {FIVE_LABEL: FIVE_SECOND_CASES, RC_LABEL: RC_COUPLING_CASES,
                RC_FULL_LABEL: RC_COUPLING_CASES}.get(mode.get(), CASES)

    def refresh():
        nonlocal token
        entries = {}
        monitored.set("")
        if watched:
            for watched_root in sorted(watched):
                try:
                    for root, name, record, stamp in _watched_progress(watched_root, case):
                        entries[root, name] = record, stamp
                except (OSError, ValueError):
                    continue
        else:
            try:
                root = folder()
            except ValueError:
                root = None
            if root:
                entries = {(root, name): _read_progress(root, name, case) for name in displayed_cases()}
        selected_workers.clear()
        live = 0
        row_order = []
        for (root, name), (record, stamp) in entries.items():
            key = str(root / name)
            state = record.get("status", "")
            active = state in ("RUNNING", "PAUSED_LIVE")
            if active and _worker_is_alive(record.get("pid")) is False:
                state = "WORKER EXITED"
                active = False
            live += int(active)
            estimate = _finish_estimate(estimates.setdefault(key, deque(maxlen=5)),
                                        dict(record, status=state), stamp, root)
            reached = record.get("reached_time_s")
            target = record.get("prescribed_steps", 0) * record.get("motion", {}).get("runtime_dt_s", 0)
            progress = elapsed = ""
            if target and reached is not None:
                fraction = min(1., max(0., reached / target))
                blocks = int(fraction * 10)
                progress = f"{'■' * blocks}{'□' * (10 - blocks)}  {fraction:.1%}"
                elapsed = f"{reached:.6g} / {target:.6g}"
            run = _pilot_run_title(record, root)
            phase = record.get("phase", "")
            replay_time = record.get("last_verified_replay_s")
            if (phase == "DYNAMIC" and record.get("accepted_replay")
                    and "replay_continuation_started_s" not in record
                    and (replay_time is None or reached is None or reached <= replay_time)):
                phase = "REPLAY"
            if state == "QUEUED":
                phase = "MEMORY QUEUE" if phase == "WAITING FOR MEMORY" else "WAITING"
            recoveries = record.get("maxwell_rollback_recoveries", 0)
            if phase == "DYNAMIC" and recoveries:
                phase = f"DYNAMIC ({recoveries} recovered)"
            style = ("active" if active else "complete" if state.startswith("COMPLETE") else
                     "ended" if state and state != "QUEUED" else "")
            values = (run, name, phase, state, elapsed, progress, estimate)
            row_order.append((0 if state == "RUNNING" else 1 if active or state == "QUEUED" else 2, key))
            selected_workers[key] = root, name, record
            if table.exists(key):
                table.item(key, values=values, tags=(style,))
            else:
                table.insert("", "end", iid=key, values=values, tags=(style,))
        for obsolete in set(table.get_children()) - set(selected_workers):
            table.delete(obsolete)
            estimates.pop(obsolete, None)
        for index, (_, key) in enumerate(sorted(row_order, key=lambda row: row[0])):
            if table.index(key) != index:
                table.move(key, "", index)
        if not table.selection() and table.get_children():
            table.selection_set(table.get_children()[0])
        update_setup()
        if watched:
            monitored.set(f"Watching {live} live workers across {len({root for root, _ in entries})} run folders."
                          if entries else "The selected folders have no worker receipts for this export.")
        if process is not None and process.poll() is not None:
            info.set(f"Pilot command finished with exit {process.returncode}. See the pilot folder for details.")
        token = win.after(1700, refresh)

    def start():
        nonlocal process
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
                                                rc_replay_line_search=replay_line_search.get(),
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
                if replay_line_search.get():
                    command.append("--rc-replay-line-search")
            if energy_balance.get():
                command.append("--energy-balance")
            process = subprocess.Popen(
                command, cwd=Path(__file__).resolve().parents[2], stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if watched:
            watched.add(root)
        info.set("Pilot command started. It checks for saved complete cases and releases the log on exit.")

    def watch():
        chosen = filedialog.askdirectory(parent=win)
        if chosen:
            watched.add(_selected_path(chosen))
            info.set("")

    def selected_folder():
        selected = table.selection()
        if selected:
            return selected_workers[selected[0]][0]
        if len(watched) == 1:
            return next(iter(watched))
        return folder()

    def toggle_pause(paused):
        current = _same_case(case)
        root = selected_folder()
        if not any(_read_progress(root, name, current)[0] for name in _WORKER_NAMES):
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
    controls.grid(row=6, column=0, columnspan=3, sticky="ew", padx=8)
    for text, command in (
            ("Start / Reuse", start), ("Pause", lambda: toggle_pause(True)),
            ("Resume live", lambda: toggle_pause(False)),
            ("Watch run folder…", watch),
            ("Open selected run", lambda: open_folder(selected_folder(), parent=win, title=PILOT_LABEL))):
        ttk.Button(controls, text=text, command=lambda cb=command: guarded(cb)).pack(side="left", padx=(0, 7))
    recording = ttk.Frame(win)
    recording.grid(row=7, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 0))
    ttk.Checkbutton(recording, text="Record full-domain energy balance",
                    variable=energy_balance).pack(side="left", padx=(0, 14))
    ttk.Checkbutton(recording, text="Try line search first after replay (48 iterations)",
                    variable=replay_line_search).pack(side="left")
    settings = ttk.Frame(win)
    settings.grid(row=8, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 0))
    ttk.Label(settings, text="Analysis").pack(side="left", padx=(0, 6))
    ttk.Combobox(settings, textvariable=mode, values=(FULL_LABEL, FIVE_LABEL, RC_LABEL, RC_FULL_LABEL),
                 state="readonly", width=43).pack(side="left", padx=(0, 16))
    ttk.Label(settings, text="Independent workers").pack(side="left", padx=(0, 6))
    ttk.Combobox(settings, textvariable=workers, values=(1, 2, 3, 4), state="readonly",
                 width=5).pack(side="left")
    ttk.Label(win, textvariable=info, wraplength=660).grid(row=9, column=0, columnspan=3,
                                                           sticky="w", padx=8, pady=8)
    ttk.Label(win, textvariable=monitored).grid(row=10, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 8))
    win.columnconfigure(1, weight=1)
    refresh()

    def cancel_timer(event):
        if event.widget is win and token is not None:
            win.after_cancel(token)
    win.bind("<Destroy>", cancel_timer, add="+")
    return win
