"""OpenSees Studio workbench for a selected saved ETABS-to-OpenSees export.

[REF docs/source/components/ui/opensees_studio_module.py.md]
"""
from __future__ import annotations

from importlib import import_module
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import webbrowser

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import inspect_case_manifest, iter_stage_case_runs
from components.inputs.output_layout import canonical_stage_folder, export_root_for
from components.inputs.project_workbooks import _source_edb_path, source_limit_state
from components.ui import opensees_studio
from components.ui.opensees_studio_case import StudioCase, load_case
from components.ui.output_folder import open_folder

_STAGES = {
    "GRAVITY": "Gravity",
    "MODAL": "Modal",
    "ESM": "Equivalent static (ESM)",
    "MRSM": "Response spectrum (MRSM)",
    "LTHA": "Linear time history",
    "NLTHA": "Nonlinear time history",
}
_BOUND_ANALYSES = {
    "GRAVITY": ("components.gravity.gui_and_reports", "GravityAnalysisGUI", "gravity_model_script", "win", None),
    "MODAL": ("components.modal.gui_and_reports", "ModalAuditGUI", "modal_model_script", "root", "limit_state"),
    "LTHA": ("components.linear_time_history.runner_and_gui", "LinearTimeHistoryGUI", "linear_model_script", "win", "ls"),
    "NLTHA": ("components.nonlinear_time_history.runner_and_gui", "NonlinearTimeHistoryGUI", "nonlinear_model_script", "win", "ls"),
}


def _selected_case(folder, expected_model_sha256=None) -> StudioCase:
    case = load_case(folder)
    if expected_model_sha256 and case.model_sha256 != expected_model_sha256:
        raise ValueError("The saved model changed after the Studio viewport opened. Select the current export to continue.")
    return case


def _same_case(case: StudioCase) -> StudioCase:
    current = load_case(case.root)
    identity_fields = ("root", "model_sha256", "config_sha256", "source_edb_sha256")
    if any(getattr(current, field) != getattr(case, field) for field in identity_fields):
        raise ValueError("The saved export changed. Select its folder again before continuing.")
    return current


def _launch_analysis(parent, case: StudioCase, stage):
    if not case.can_launch_analyses:
        raise ValueError("This saved export is view only. Select a complete, runnable export to open analysis controls.")
    require_unlinked_export_path(export_root_for(case.root) / canonical_stage_folder(stage))
    if stage == "ESM":
        from tkinter import Toplevel
        from components.equivalent_static.calculation_and_gui import ESMGui

        window = Toplevel(parent)
        try:
            return ESMGui(window, export_dir=case.root)
        except Exception:
            window.destroy()
            raise
    if stage == "MRSM":
        from components.response_spectrum.model_analysis import launch

        return launch(parent, case.root)

    from OpenSees_Complete_Export_V118 import autoselect_inputs

    module, class_name, role, window_attr, state_attr = _BOUND_ANALYSES[stage]
    gui = getattr(import_module(module), class_name)(parent)
    try:
        if stage == "GRAVITY":
            gui.etabs_edb_path.set(_source_edb_path(case.root))
        if state_attr:
            state, _ = source_limit_state(case.root)
            if state:
                getattr(gui, state_attr).set(state)
        if not autoselect_inputs(gui, case.root, role):
            raise ValueError(f"This export has no {_STAGES[stage]} model builder in its manifest.")
        if stage == "MODAL":
            gui.output.set(str(export_root_for(case.root) / canonical_stage_folder(stage)))
    except Exception:
        getattr(gui, window_attr).destroy()
        raise
    return gui


def _matching_saved_runs(case: StudioCase):
    # Rebuild analyses may write into their owning export's stage folders.
    # The assembled-model digest, rather than the shared directory, binds a run.
    root = export_root_for(case.root)
    matches = []
    for stage in _STAGES:
        folder = root / canonical_stage_folder(stage)
        for run, linked_level in iter_stage_case_runs(folder):
            if linked_level is not None:
                continue
            record = inspect_case_manifest(run, expected_stage=stage)
            if record["valid"] and record["model_sha256"] == case.model_sha256:
                matches.append(record)
    return matches


class StudioModule:
    """Bind a local Studio viewport and existing analysis controls to a saved case.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """

    def __init__(self, parent=None, folder=None, *, expected_model_sha256=None):
        import tkinter as tk

        self.window = tk.Toplevel(parent) if parent is not None else tk.Tk()
        self.window.title("37 · OpenSees Studio")
        self.window.minsize(760, 540)
        self.case = None
        self._pending = None
        self._poll_token = None
        self._processes = []
        self._case_buttons = []
        self._analysis_buttons = []
        self._folder = tk.StringVar(self.window)
        self._identity = tk.StringVar(self.window)
        self._status = tk.StringVar(self.window, value="Select a saved ETABS export to inspect the converted model.")
        self.window.bind("<Destroy>", self._destroyed, add="+")
        self._build()
        self._update_buttons()
        if folder is not None:
            self._select(folder, expected_model_sha256=expected_model_sha256)

    def _build(self):
        from tkinter import ttk

        frame = ttk.Frame(self.window, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="OpenSees Studio", font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
        source = ttk.LabelFrame(frame, text="Saved ETABS export", padding=8)
        source.pack(fill="x", pady=(8, 4))
        source.columnconfigure(0, weight=1)
        ttk.Entry(source, textvariable=self._folder, state="readonly").grid(row=0, column=0, sticky="ew")
        self._choose_button = ttk.Button(source, text="Select folder…", command=self._browse)
        self._choose_button.grid(row=0, column=1, padx=(6, 0))
        ttk.Label(source, textvariable=self._identity, justify="left", wraplength=720).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(5, 0))

        view = ttk.LabelFrame(frame, text="Studio and source evidence", padding=8)
        view.pack(fill="x", pady=4)
        studio_actions = ttk.Frame(view)
        studio_actions.pack(fill="x")
        self._button(studio_actions, "View converted model in Studio", self._view_case, case_button=True)
        self._button(studio_actions, "Start Studio", self._start_studio)
        self._button(studio_actions, "Open Studio project…", self._choose_project)
        self._button(studio_actions, "Select Studio executable…", self._choose_executable)
        evidence = ttk.Frame(view)
        evidence.pack(fill="x", pady=(4, 0))
        self._button(evidence, "Assembly report", self._open_report, case_button=True)
        self._button(evidence, "Load conversion audit", self._open_assignments, case_button=True)
        self._button(evidence, "Export folder", self._open_export, case_button=True)

        runs = ttk.LabelFrame(frame, text="Thesis analysis and saved outputs", padding=8)
        runs.pack(fill="x", pady=4)
        for row, (stage, name) in enumerate(_STAGES.items()):
            ttk.Label(runs, text=name).grid(row=row, column=0, sticky="w", padx=(0, 12))
            control = ttk.Button(runs, text="Open controls", command=lambda stage=stage: self._open_analysis(stage))
            control.grid(row=row, column=1, sticky="ew")
            self._analysis_buttons.append(control)
            folder = ttk.Button(runs, text="Browse stage folder", command=lambda stage=stage: self._open_stage_folder(stage))
            folder.grid(row=row, column=2, sticky="ew", padx=(6, 0))
            self._case_buttons.append(folder)
        matched = ttk.Button(runs, text="Find saved runs for this model…", command=self._find_saved_runs)
        matched.grid(row=0, column=3, sticky="ne", padx=(8, 0))
        runs.columnconfigure(3, weight=1)
        self._case_buttons.append(matched)
        ttk.Label(frame, textvariable=self._status, justify="left", wraplength=720).pack(anchor="w", pady=(6, 0))

    def _button(self, parent, title, action, *, case_button=False):
        from tkinter import ttk

        button = ttk.Button(parent, text=title, command=action)
        button.pack(side="left", padx=(0, 5))
        if case_button:
            self._case_buttons.append(button)

    def _update_buttons(self):
        idle = self._pending is None
        self._choose_button.configure(state="normal" if idle else "disabled")
        for button in self._case_buttons:
            button.configure(state="normal" if idle and self.case is not None else "disabled")
        for button in self._analysis_buttons:
            allowed = idle and self.case is not None and self.case.can_launch_analyses
            button.configure(state="normal" if allowed else "disabled")

    def _browse(self):
        from tkinter import filedialog

        folder = filedialog.askdirectory(parent=self.window, title="Select the saved ETABS export folder", mustexist=True)
        if folder:
            self._select(folder)

    def _select(self, folder, *, expected_model_sha256=None):
        self.case = None
        self._folder.set(str(folder))
        self._identity.set("")
        self._background("Reading the saved export…",
                         lambda: _selected_case(folder, expected_model_sha256), self._show_case)

    def _show_case(self, case):
        self.case = case
        self._folder.set(str(case.root))
        nodes = len(case.payload["nodes"])
        frames = len(case.payload["frames"])
        shells = len(case.payload["shells"])
        edb = case.source_edb_sha256 or "Unavailable in this export"
        self._identity.set(f"{nodes:,} nodes  ·  {frames:,} frame segments  ·  {shells:,} shell panels\n"
                           f"Assembled model SHA-256  {case.model_sha256}\n"
                           f"Assembly config SHA-256  {case.config_sha256}\n"
                           f"Source EDB SHA-256  {edb}")
        self._status.set("The Studio view is read-only. Open the analysis controls to configure a run."
                         if case.can_launch_analyses else
                         "This saved export is view only. A complete model runtime is required to open analysis controls.")
        self._update_buttons()

    def _background(self, label, work, on_success):
        if self._pending is not None:
            return
        inbox = SimpleQueue()
        self._pending = (inbox, on_success)
        self._status.set(label)
        self._update_buttons()

        def worker():
            try:
                inbox.put((work(), None))
            except Exception as exc:
                inbox.put((None, exc))

        Thread(target=worker, daemon=True).start()
        self._schedule_poll()

    def _schedule_poll(self):
        if self._poll_token is None:
            self._poll_token = self.window.after(150, self._poll)

    def _poll(self):
        self._poll_token = None
        if self._pending is not None:
            inbox, on_success = self._pending
            try:
                result, error = inbox.get_nowait()
            except Empty:
                pass
            else:
                self._pending = None
                self._update_buttons()
                if error is None:
                    self._guard(lambda: on_success(result))
                else:
                    self._show_error(error)
        for process, label in self._processes[:]:
            status = process.poll()
            if status is not None:
                self._processes.remove((process, label))
                if status:
                    self._show_error(f"{label} exited with code {status}. See its terminal output for details.")
        if self._pending is not None or self._processes:
            self._schedule_poll()

    def _destroyed(self, event):
        if event.widget is self.window and self._poll_token is not None:
            self.window.after_cancel(self._poll_token)
            self._poll_token = None

    def _show_error(self, error):
        from tkinter import messagebox

        self._status.set(str(error))
        messagebox.showerror("OpenSees Studio", str(error), parent=self.window)

    def _guard(self, action):
        try:
            return action()
        except Exception as exc:
            self._show_error(exc)
            return None

    def _track(self, process, label):
        self._processes.append((process, label))
        self._status.set(f"Opened {label} in a separate window.")
        self._schedule_poll()

    def _use_case(self, on_success):
        if self.case is not None:
            case = self.case
            self._background("Verifying the selected export…", lambda: _same_case(case), on_success)

    def _view_case(self):
        if self.case is None:
            return
        selected = self.case

        def prepare():
            case = _same_case(selected)
            project = opensees_studio.write_portable_case_project(case) if opensees_studio.uses_portable_project() else None
            return case, project

        def start(result):
            case, project = result
            if project is not None:
                self._start_studio(project)
            else:
                process = opensees_studio.launch_case_view(case.root, expected_model_sha256=case.model_sha256)
                self._track(process, "the converted model in Studio")

        self._background("Verifying and preparing the selected export…", prepare, start)

    def _start_studio(self, project=None):
        def start():
            self._track(opensees_studio.launch(project), "Studio")
            if project and Path(project).suffix.casefold() == ".osmodel":
                self._status.set(opensees_studio.copy_portable_project_path(self.window, project))

        self._guard(start)

    def _choose_executable(self):
        from tkinter import filedialog

        executable = filedialog.askopenfilename(parent=self.window, title="Select OpenSeesStudio.exe",
                                                filetypes=[("Windows executables", "*.exe")])
        if executable:
            def save():
                path = opensees_studio.configure_executable(executable)
                self._status.set(f"Studio executable saved for this Windows account. {path}")

            self._guard(save)

    def _choose_project(self):
        from tkinter import filedialog

        project = filedialog.askopenfilename(parent=self.window, title="Open a Studio project",
                                              filetypes=opensees_studio.PROJECT_FILE_TYPES)
        if project:
            self._start_studio(project)

    def _open_report(self):
        self._use_case(lambda case: self._open_file(case.report_path))

    def _open_assignments(self):
        self._use_case(lambda case: self._open_file(case.root / "OpenSees_Load_Conversion_Audit.json"))

    def _open_file(self, path):
        if path is None:
            raise FileNotFoundError("This export does not contain an assembly report.")
        path = require_unlinked_export_path(path)
        if not path.is_file():
            raise FileNotFoundError(f"This export does not contain {path.name}.")
        if not webbrowser.open(path.resolve().as_uri()):
            raise OSError(f"Could not open {path}. Open the export folder to access this file.")
        self._status.set(f"Opened {path.name}.")

    def _open_export(self):
        self._use_case(lambda case: self._show_folder(case.root, "Export folder"))

    def _open_stage_folder(self, stage):
        # The parent stage can contain several model runs. The separate
        # SHA-matched list makes a specific model association explicit.
        self._use_case(lambda case: self._show_folder(
            export_root_for(case.root) / canonical_stage_folder(stage), _STAGES[stage] + " stage folder"))

    def _show_folder(self, target, label):
        opened = open_folder(require_unlinked_export_path(target), parent=self.window, title=label)
        self._status.set(f"Opened {label}." if opened else f"{label} folder is unavailable in this export.")

    def _open_analysis(self, stage):
        def start(case):
            _launch_analysis(self.window, case, stage)
            self._status.set(f"Opened {_STAGES[stage]} controls for {case.root.name}.")

        self._use_case(start)

    def _find_saved_runs(self):
        if self.case is not None:
            case = self.case
            self._background("Finding saved runs with the selected model SHA-256…",
                             lambda: _matching_saved_runs(_same_case(case)),
                             lambda runs: self._show_matching_runs(case, runs))

    def _show_matching_runs(self, case, runs):
        import tkinter as tk
        from tkinter import messagebox, ttk

        self._status.set(f"Found {len(runs)} saved runs with the selected model SHA-256.")
        if not runs:
            messagebox.showinfo("Saved runs", "No saved runs record this assembled model SHA-256.", parent=self.window)
            return
        dialog = tk.Toplevel(self.window)
        dialog.title(f"Saved runs · {case.root.name}")
        table = ttk.Treeview(dialog, columns=("stage", "state", "case", "status"), show="headings", selectmode="browse")
        for key, label, width in (("stage", "Stage", 160), ("state", "State", 60),
                                  ("case", "Case", 250), ("status", "Solver status", 165)):
            table.heading(key, text=label)
            table.column(key, width=width)
        scrollbar = ttk.Scrollbar(dialog, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        table.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        scrollbar.grid(row=0, column=1, sticky="ns", pady=8, padx=(0, 8))
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(0, weight=1)
        for index, run in enumerate(runs):
            table.insert("", "end", iid=str(index),
                         values=(run["stage"], run["state"], run["case_id"], run["solver_status"]))
        table.selection_set("0")

        def open_run():
            selection = table.selection()
            if not selection:
                return
            run = runs[int(selection[0])]
            current = inspect_case_manifest(run["run"], expected_stage=run["stage"])
            if not current["valid"] or current["model_sha256"] != case.model_sha256:
                raise ValueError("This saved run no longer matches the selected model.")
            self._show_folder(run["run"], "Saved run folder")

        ttk.Button(dialog, text="Open selected run folder", command=lambda: self._guard(open_run)).grid(
            row=1, column=0, sticky="w", padx=8, pady=(0, 8))


def launch(parent=None, folder=None, *, expected_model_sha256=None):
    """Open the numbered Studio workbench from this module or the main GUI.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """
    module = StudioModule(parent, folder, expected_model_sha256=expected_model_sha256)
    if parent is None:
        module.window.mainloop()
    return module
