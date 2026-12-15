"""Control the same local full-record FVD pilot from all linked applications.

[REF docs/source/components/ui/opensees_studio_pilot.py.md]
"""

import json
from pathlib import Path
import subprocess
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.taylor_uls_pilot import CASES


PILOT_ACTION = "TAYLOR_ULS_PILOT"
PILOT_LABEL = "Full-record ULS FVD pilot"


def _preferences(case):
    return require_unlinked_export_path(case.root / "09_SOFTWARE_DIAGNOSTICS" /
                                         "OpenSees_Studio" / case.model_sha256 / "Taylor_Pilot_Control.json")


def _settings(case):
    path = _preferences(case)
    if not path.is_file():
        return {}
    saved = json.loads(path.read_bytes())
    if (saved.get("config_sha256"), saved.get("source_edb_sha256")) != (case.config_sha256, case.source_edb_sha256):
        return {}
    return saved


def _selected_path(text):
    path = Path(text).expanduser()
    if not text or not path.is_absolute():
        raise ValueError("Select an absolute path.")
    return require_unlinked_export_path(path)


def _progress_path(folder, case_name):
    return require_unlinked_export_path(folder / case_name / "Progress.json")


def open_pilot_controls(parent, case):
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
    info = tk.StringVar(value="")
    energy_balance = tk.BooleanVar(value=prefs.get("energy_balance") is True)
    process = None
    token = None

    for i, (label, variable, picker) in enumerate((
            ("Taylor sizing workbook", workbook, filedialog.askopenfilename),
            ("Pilot working folder", output, filedialog.askdirectory))):
        def browse(var=variable, choose=picker):
            selected = choose(parent=win)
            if selected:
                var.set(selected)
        ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(win, textvariable=variable, width=70).grid(row=i, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(win, text="Browse…", command=browse).grid(row=i, column=2, padx=8)

    table = ttk.Treeview(win, columns=("case", "stage", "state", "time"), show="headings", height=4)
    for col, heading in zip(("case", "stage", "state", "time"), ("Case", "Stage", "Status", "Accepted time (s)")):
        table.heading(col, text=heading)
        table.column(col, width=145)
    for name in CASES:
        table.insert("", "end", iid=name, values=(name, "", "", ""))
    table.grid(row=2, column=0, columnspan=3, sticky="ew", padx=8, pady=8)

    def folder():
        root = _selected_path(output.get().strip())
        if root == case.root or case.root in root.parents:
            raise ValueError("Choose a working folder outside the converted export.")
        return root

    def refresh():
        nonlocal token
        try:
            root = folder()
        except ValueError:
            root = None
        for name in CASES:
            record = {}
            if root:
                try:
                    path = _progress_path(root, name)
                    if path.is_file():
                        loaded = json.loads(path.read_bytes())
                        if (loaded["model_sha256"], loaded["config_sha256"], loaded["source_edb_sha256"]) == (
                                case.model_sha256, case.config_sha256, case.source_edb_sha256):
                            record = loaded
                except (KeyError, OSError, ValueError):
                    pass
            table.item(name, values=(name, record.get("phase", ""), record.get("status", ""),
                                     record.get("reached_time_s", "")))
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
        root.mkdir(parents=True, exist_ok=True)
        atomic_json(_preferences(current), dict(workbook=str(book), output=str(root),
                                                energy_balance=energy_balance.get(),
                                                config_sha256=current.config_sha256,
                                                source_edb_sha256=current.source_edb_sha256))
        if process is not None and process.poll() is None:
            raise ValueError("This window already started the pilot.")
        with (root / "Pilot_Launch.log").open("ab") as log:
            command = [sys.executable, "-m", "components.nonlinear_time_history.taylor_uls_pilot",
                       str(current.root), str(book), str(root), "--publish"]
            if energy_balance.get():
                command.append("--energy-balance")
            process = subprocess.Popen(
                command, cwd=Path(__file__).resolve().parents[2], stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        info.set("Pilot command started. It checks for saved complete cases and releases the log on exit.")

    def toggle_pause(paused):
        _same_case(case)
        flag = require_unlinked_export_path(folder() / "PAUSE")
        if not flag.parent.is_dir():
            raise ValueError("Select the working folder of a started pilot.")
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
    controls.grid(row=3, column=0, columnspan=3, sticky="ew", padx=8)
    for text, command in (
            ("Start / Reuse", start), ("Pause", lambda: toggle_pause(True)),
            ("Resume live", lambda: toggle_pause(False)),
            ("Open pilot folder", lambda: open_folder(folder(), parent=win, title=PILOT_LABEL))):
        ttk.Button(controls, text=text, command=lambda cb=command: guarded(cb)).pack(side="left", padx=(0, 7))
    ttk.Checkbutton(win, text="Record full-domain energy balance",
                    variable=energy_balance).grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=(8, 0))
    ttk.Label(win, textvariable=info, wraplength=660).grid(row=5, column=0, columnspan=3,
                                                           sticky="w", padx=8, pady=8)
    win.columnconfigure(1, weight=1)
    refresh()

    def cancel_timer(event):
        if event.widget is win and token is not None:
            win.after_cancel(token)
    win.bind("<Destroy>", cancel_timer, add="+")
    return win
