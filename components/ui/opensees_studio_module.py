"""OpenSees Studio workbench for a selected saved ETABS-to-OpenSees export.

[REF docs/source/components/ui/opensees_studio_module.py.md]
"""
from __future__ import annotations

import csv
from importlib import import_module
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from threading import Event, Thread
import webbrowser

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import inspect_case_manifest
from components.inputs.output_layout import canonical_stage_folder, existing_export_root, export_root_for
from components.inputs.project_output_layout import has_incomplete_import
from components.inputs.project_workbooks import _source_edb_path, source_limit_state
from components.nbc105.linear_combination_schedule import FOUNDATION_STATES
from components.nonlinear_time_history import core_wall_history, coupled_wall_history
from components.nonlinear_time_history.taylor_uls_pilot import FIVE_SECOND_METRICS, FIVE_SECOND_STATE, PILOT_STATE
from components.ui import etabs_grid_display, opensees_studio, studio_workflow
from components.ui.nbc105_reference import desktop_references
from components.ui.opensees_studio_case import StudioCase, load_case
from components.ui.opensees_studio_exchange import exchange_revisions, write_revision_review
from components.ui.opensees_studio_fvd import link_fvd_placement, link_fvd_review, link_taylor_fvd_review
from components.ui.opensees_studio_inputs import (
    LINEAR_COMBINATIONS_ACTION, LINEAR_COMBINATIONS_LABEL, SLAB_TRANSFER_ACTION, SLAB_TRANSFER_LABEL,
    link_registered_motions, linked_gui_pairs,
)
from components.ui.opensees_studio_pilot import PILOT_ACTION, PILOT_LABEL, open_pilot_controls
from components.ui import opensees_studio_outrigger as outrigger
from components.ui import opensees_studio_wall_sets as wall_sets_ui
from components.ui import opensees_studio_run_all as run_all_ui
from components.ui import opensees_studio_sequence as sequence_ui
from components.ui import studio_device_workflow as devices_ui
from components.ui import opensees_studio_nbc_coverage as nbc_coverage_ui
from components.ui.opensees_studio_runs import (
    MODEL_CHECK_PREVIEWS, PHYSICAL_FOUNDATION_AUDIT_STATE, PHYSICAL_FOUNDATION_AUDIT_TABLE,
    PILOT_MODAL_STATE, RC_COUPLING_PILOT_STATE, RC_STARTUP_REACTIONS, RC_STARTUP_STATE, STAGES as _STAGES,
    matching_saved_runs as _matching_saved_runs,
    native_run_artifacts, publish_results_page, read_result_preview,
)
from components.ui.output_folder import open_folder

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


def link_signed_etabs_audit_dialog(parent, case):
    """Link one ETABS definition audit to the converter and both Studio result lists.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """
    from tkinter import filedialog
    from tools.publish_export_model_checks import link_signed_etabs_audit

    path = filedialog.askopenfilename(parent=parent, title="Select a read-only ETABS EQ and P-Delta audit",
                                      filetypes=[("ETABS audit JSON", "*.json")])
    if not path:
        return None
    current = _same_case(case)
    saved = link_signed_etabs_audit(current, path)
    publish_results_page(current)
    return saved


def _same_case(case: StudioCase) -> StudioCase:
    current = load_case(case.root)
    identity_fields = ("root", "model_sha256", "config_sha256", "source_edb_sha256")
    if any(getattr(current, field) != getattr(case, field) for field in identity_fields):
        raise ValueError("The saved export changed. Select its folder again before continuing.")
    return current


def _saved_result_rows(path, state):
    """Read a verified saved CSV with the same row limits as the Studio viewers.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """
    preview, clipped = read_result_preview(path)
    if not preview:
        return [], [], clipped
    header, *rows = preview
    if state in FOUNDATION_STATES.values() and "support_tag" in header:
        columns = ("support_tag", "Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
        headings = ("Support", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)")
        numeric_start, precision = 1, ",.4f"
    elif path.name.endswith("_Comparison.csv"):
        active = "all_40_fvd" if state == PILOT_MODAL_STATE else "active_40_fvd"
        columns = ("orientation", "direction", "response", "original_braced", active, "change_percent")
        headings = ("Orientation", "Direction", "Response", "Original braced", "40 FVDs", "Change (%)")
        numeric_start, precision = 3, ",.5g"
    else:
        return header[:32], [row[:32] for row in rows], clipped or len(header) > 32

    indexes = [header.index(key) for key in columns]
    selected = []
    for row in rows:
        values = [row[index] for index in indexes]
        values[numeric_start:] = [format(float(value), precision) if value else ""
                                  for value in values[numeric_start:]]
        selected.append(values)
    return headings, selected, clipped


def _show_saved_reaction_or_pilot_results(parent, case, run):
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk

    from components.shared.component_transfer import HEIGHT_TABLES, component_figure, table_name
    from components.shared.member_actions import member_table_name

    current = _same_case(case)
    paths = native_run_artifacts(current, run)
    state = run["state"]
    files = {path.name: path for path in paths if path.suffix.casefold() == ".csv"}
    if run["stage"] == canonical_stage_folder("LTHA"):
        default = next((name for name in files if name.endswith("_history.csv")), None)
        if default is None:
            open_folder(Path(run["run"]) / "02_RESULTS", parent=parent, title="Linear time history")
            return
        scope = "Saved linear time history"
    elif state in MODEL_CHECK_PREVIEWS:
        default, scope = MODEL_CHECK_PREVIEWS[state]
        if default not in files:
            raise ValueError("The saved model-check table could not be verified.")
    elif state == PHYSICAL_FOUNDATION_AUDIT_STATE:
        default = PHYSICAL_FOUNDATION_AUDIT_TABLE
        if default not in files:
            raise ValueError("The saved foundation mapping table could not be verified.")
        scope = "Physical foundations · ETABS and OpenSees restraints"
    elif state in FOUNDATION_STATES.values():
        default = run["case_id"] + ".csv"
        if default not in files:
            raise ValueError("The saved reaction table could not be verified.")
        with files[default].open(encoding="utf-8-sig", newline="") as stream:
            scope = next(csv.DictReader(stream))["scope"]
    elif run["stage"] in (canonical_stage_folder("ESM"), canonical_stage_folder("MRSM")):
        equivalent_static = run["stage"] == canonical_stage_folder("ESM")
        preferred = "NBC105_ESM_OpenSees_Response_" if equivalent_static else "_CQC_Story_Response_Profile"
        default = next((name for name in files if preferred in name), next(iter(files), None))
        scope = "Saved equivalent static analysis" if equivalent_static else "Saved modal response spectrum analysis"
        if default is None:
            open_folder(Path(run["run"]) / "02_RESULTS", parent=parent, title=scope)
            return
    elif state == FIVE_SECOND_STATE:
        default = FIVE_SECOND_METRICS
        if default not in files:
            raise ValueError("The saved five-second metrics could not be verified.")
        scope = "Five-second Kobe solver check"
    elif state in (RC_STARTUP_STATE, RC_COUPLING_PILOT_STATE):
        default = RC_STARTUP_REACTIONS
        if state == RC_COUPLING_PILOT_STATE and default not in files:
            default = "Physical_32_Reactions.csv"
        if default not in files:
            raise ValueError("The saved research support reactions could not be verified.")
        scope = ("Preliminary Kobe startup (0.10 s)" if state == RC_STARTUP_STATE
                 else "Kobe coupling-beam research pilot")
    elif state in (coupled_wall_history.STATE, *core_wall_history.STATES):
        wall = core_wall_history if state in core_wall_history.STATES else coupled_wall_history
        default = wall.METRICS
        if default not in files:
            raise ValueError("The saved wall metrics could not be verified.")
        scope = wall.LABEL
    else:
        default = next((name for name in files if name.endswith("_Comparison.csv")), None)
        if default is None:
            raise ValueError("The saved comparison table could not be verified.")
        scope = "48-mode ULS screening" if state == PILOT_MODAL_STATE else "Full-domain ULS pilot"

    dialog = tk.Toplevel(parent)
    dialog.title(run.get("case_label", run["case_id"]))
    dialog.columnconfigure(0, weight=1)
    dialog.rowconfigure(1, weight=1)
    bar = ttk.Frame(dialog)
    bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
    ttk.Label(bar, text=scope).pack(side="left")
    choice = ttk.Combobox(bar, values=tuple(files), state="readonly", width=34)
    if len(files) > 1:
        choice.pack(side="right", fill="x", padx=(16, 0))
    choice.set(default)

    table = ttk.Treeview(dialog, show="headings", height=16)
    table.grid(row=1, column=0, sticky="nsew", padx=(8, 0))
    vertical = ttk.Scrollbar(dialog, orient="vertical", command=table.yview)
    vertical.grid(row=1, column=1, sticky="ns", padx=(0, 8))
    horizontal = ttk.Scrollbar(dialog, orient="horizontal", command=table.xview)
    horizontal.grid(row=2, column=0, sticky="ew", padx=(8, 0))
    table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)

    status = tk.StringVar(dialog)
    ttk.Label(dialog, textvariable=status).grid(row=3, column=0, sticky="w", padx=8, pady=4)
    if state not in FOUNDATION_STATES.values() or len(files) > 1:
        ttk.Button(dialog, text="Open run files", command=lambda: open_folder(
            Path(run["run"]) / "02_RESULTS", parent=dialog, title=scope)
        ).grid(row=4, column=0, sticky="w", padx=8, pady=(0, 8))

    if any(member_table_name(name) or table_name(name) in HEIGHT_TABLES for name in files):
        def diagrams():
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

            from components.ui.plot_utilities import frame_action_figure

            path, member = files[choice.get()], None
            if member_table_name(path.name):
                member = simpledialog.askstring("Native member diagrams", "ETABS source frame ID", parent=dialog)
                if not member:
                    return
            try:
                if member is None and table_name(path.name) not in HEIGHT_TABLES:
                    raise ValueError("Select a member-action, storey, floor, pier, coupling-beam or brace table first.")
                if path not in native_run_artifacts(current, run, verify=path):
                    raise ValueError("The saved result changed.")
                figure = component_figure(path) if member is None else frame_action_figure(path, member.strip())
            except (OSError, ValueError, KeyError) as error:
                messagebox.showerror("OpenSees diagrams", str(error), parent=dialog)
                return
            plots = tk.Toplevel(dialog)
            plots.title("OpenSees diagrams")
            canvas = FigureCanvasTkAgg(figure, master=plots)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True)

        ttk.Button(dialog, text="Diagrams…", command=diagrams).grid(
            row=4, column=0, sticky="e", padx=8, pady=(0, 8))

    def show(*_, recheck=True):
        table.delete(*table.get_children())
        table.configure(columns=())
        path = files[choice.get()]
        try:
            if recheck and path not in native_run_artifacts(current, run, verify=path):
                raise ValueError("The saved result changed. Reopen the run from the case list.")
            headings, rows, clipped = _saved_result_rows(path, state)
        except (OSError, ValueError, IndexError) as exc:
            status.set(str(exc))
            return
        columns = tuple(f"column_{i}" for i in range(len(headings)))
        table.configure(columns=columns)
        for column, heading in zip(columns, headings, strict=True):
            table.heading(column, text=heading)
            width = 240 if heading == "Response" else max(95, min(240, 9 * len(heading) + 18))
            table.column(column, width=width, stretch=False, anchor="w" if heading == "Response" else "e")
        for row in rows:
            table.insert("", "end", values=row)
        table.xview_moveto(0)
        status.set(f"Showing the first {len(rows)} data rows. Open run files for the whole table." if clipped
                   else f"{len(rows)} data rows.")

    choice.bind("<<ComboboxSelected>>", show)
    dialog.geometry("990x466")
    show(recheck=False)


def _review_table(parent, columns, height):
    from tkinter import ttk

    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=(0, 8))
    table = ttk.Treeview(frame, columns=columns, show="headings", height=height, selectmode="browse")
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    for name in columns:
        table.heading(name, text=name)
        table.column(name, width=max(78, 8 * len(name)), anchor="center")
    table.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    return table


def _show_slab_transfer(parent, case):
    from tkinter import Toplevel, ttk

    from components.model.load_audit_review import review_slab_transfer
    from components.model.load_and_diaphragm_audit import rigid_floor_check

    try:
        plan = rigid_floor_check(case.payload)
        report = review_slab_transfer(case.payload)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"The saved assembly has incomplete slab-transfer data ({error}).") from error
    window = Toplevel(parent)
    window.title(SLAB_TRANSFER_LABEL)
    window.geometry("1130x670")
    panel = ttk.Frame(window, padding=12)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text=f"Assembly {case.model_sha256[:12]} · {plan['masters']} rigid diaphragm groups · "
                         f"{plan['members']:,} assigned nodes").pack(anchor="w")
    if plan["masters"]:
        ttk.Label(panel, text="Transformation · Tie UX, UY and RZ. Keep slab UZ, RX and RY available. "
                             "Check the 10% flexibility limit separately (NBC 105 §2.2.4 D).").pack(anchor="w")
    grid = case.payload.get("regular_grid_m")
    if grid:
        dx, dy, dz = grid
        ttk.Label(panel, text=f"Slab grid {dx:g} × {dy:g} m · X walls {dx:g} m · Y walls {dy:g} m · "
                             f"Vertical spacing ≤ {dz:g} m with opening elevations retained").pack(anchor="w")
    mismatches = report["ledger_mismatch_nodes"]
    ledger_status = ("Vertical force provenance is unavailable in this saved assembly."
                     if mismatches is None else
                     f"Vertical ledger · {mismatches} mismatched pattern/node entries · "
                     f"maximum difference {report['ledger_max_error_kN']:.3g} kN")
    ttk.Label(panel, text=ledger_status).pack(anchor="w", pady=(3, 8))
    floors = _review_table(panel, ("Storey", "Z (m)", "Diaphragms", "Slab cells", "Slab area (m²)",
                                   "Slab nodes", "Tied in plane", "Beam nodes", "Column nodes",
                                   "Wall nodes", "Detached regions"), 12)
    for i, row in enumerate(report["floors"]):
        floors.insert("", "end", iid=str(i), values=(
            ", ".join(map(str, row['storeys'])), f"{row['elevation_m']:g}",
            ", ".join(row['diaphragms']), row['slab_cells'],
            f"{row['slab_area_m2']:.3f}", row['slab_nodes'], row['rigid_slab_nodes'], row['beam_nodes'],
            row['column_nodes'], row['wall_nodes'], row['detached_slab_components'],
        ))
    ttk.Label(panel, text="Selected floor · unfactored slab loads in kN, positive downward").pack(anchor="w")
    loads = _review_table(panel, ("Source pattern", "Assigned slab loads (kN)", "Slab self-weight (kN)"), 5)

    def select_floor(_event=None):
        loads.delete(*loads.get_children())
        selection = floors.selection()
        if selection:
            row = report["floors"][int(selection[0])]
            for pattern, parts in sorted(row['slab_loads'].items()):
                loads.insert("", "end", values=(pattern, f"{parts.get('area_load', 0):.3f}",
                                                f"{parts.get('self_weight_floor', 0):.3f}"))

    floors.bind("<<TreeviewSelect>>", select_floor)
    if report["floors"]:
        floors.selection_set("0")
    ttk.Label(panel, text="Shared nodes identify connections. Interface forces require a solved case and section cuts."
              ).pack(anchor="w")
    return window


def _open_wall_diagnostic(parent, case, *, full_core=False):
    import subprocess
    import sys
    import tkinter as tk
    from tempfile import mkdtemp
    from tkinter import filedialog, messagebox, ttk

    window = tk.Toplevel(parent)
    worker = core_wall_history if full_core else coupled_wall_history
    window.title(worker.LABEL)
    window.columnconfigure(1, weight=1)
    choices = (
        ("Lintel", ("Explicit coupling beam", "Shell panels") if full_core else
         ("Shell panels", "Explicit coupling beam")),
        ("Orientation", ("XY", "YX")),
        ("Time step", ("0.01", "0.005", "0.0025")) if full_core else
        ("Duration", ("Full Kobe record", "1 s", "5 s")),
    )
    if full_core:
        choices += (("Wall mesh", ("Conforming wall seams", "Archived source mesh")),
                    ("Kobe duration", ("5.0 s", "3.5 s", "Full matched Kobe record")),
                    ("Wall formulation", tuple(core_wall_history.FORMULATIONS.values())),
                    ("Viscous damping", ("None", core_wall_history.DAMPING_SENSITIVITY)))
    selections = []
    for row, (name, options) in enumerate(choices):
        ttk.Label(window, text=name).grid(row=row, column=0, sticky="w", padx=8, pady=5)
        field = ttk.Combobox(window, values=options, state="readonly")
        field.current(0)
        field.grid(row=row, column=1, sticky="ew", padx=8, pady=5)
        selections.append(field)
    detail = ("25 storeys · 100 lintels · matched Kobe pair" if full_core else
              "Storey 17 W42 · local cut boundaries · 0.005 s · research diagnostic")
    ttk.Label(window, text=detail).grid(
        row=len(choices), column=0, columnspan=2, sticky="w", padx=8, pady=6)
    status = tk.StringVar(window)
    ttk.Label(window, textvariable=status, wraplength=510).grid(
        row=len(choices) + 2, column=0, columnspan=2, sticky="w", padx=8, pady=6)

    def start():
        target = filedialog.askdirectory(parent=window, initialdir=case.root.parent,
                                         title="Choose an output parent outside the selected export")
        if not target:
            return
        try:
            current = _same_case(case)
            root = require_unlinked_export_path(Path(target)).resolve()
            if root == current.root or current.root in root.parents:
                raise ValueError("Choose an output parent outside the selected export.")
            run_root = Path(mkdtemp(prefix="Core_" if full_core else "W42_", dir=root))
            log = run_root / "OpenSees.log"
            command = [sys.executable, "-B", "-u", "-m", worker.__name__,
                       str(current.root), str(run_root / "results"), "--publish", "--dt",
                       selections[2].get() if full_core else "0.005",
                       "--representation", worker.OPTIONS[selections[0].current()],
                       "--orientation", selections[1].get()]
            if full_core:
                duration = selections[4].get()
                command += ["--full-record"] if duration == "Full matched Kobe record" else ["--seconds", duration.split()[0]]
                if selections[3].current():
                    command.append("--source-mesh")
                formulation = tuple(core_wall_history.FORMULATIONS)[selections[5].current()]
                command += ["--wall-formulation", formulation]
                if selections[6].current():
                    command.append("--damping-sensitivity")
            elif selections[2].current():
                command += ["--seconds", selections[2].get().split()[0]]
            with log.open("wb") as stream:
                process = subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2],
                                           stdout=stream, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, ValueError) as error:
            messagebox.showerror(worker.LABEL, str(error), parent=window)
            return
        button.configure(state="disabled")
        status.set(f"OpenSees is running. Log file {log}")

        def finished():
            code = process.poll()
            if code is None:
                window.after(350, finished)
            else:
                button.configure(state="normal")
                status.set("Saved to Analysis and Results." if code == 0 else f"Run stopped. Review {log}")

        window.after(350, finished)

    button = ttk.Button(window, text="Run wall diagnostic", command=start)
    button.grid(row=len(choices) + 1, column=0, sticky="w", padx=8, pady=6)
    return window


def _offer_case_update(parent, case):
    """Ask before replacing old code inside a saved case. The old copy is archived in the case.

    [REF docs/source/components/model/case_runtime.py.md]
    """
    from components.model.case_runtime import outdated_files, update_case_runtime

    active = Path(__file__).resolve().parents[2]
    changed = outdated_files(case.root, active)
    if not changed:
        return
    from tkinter import messagebox
    if messagebox.askyesno(
            "Update case code", f"{case.root.name} carries an older copy of the analysis code "
            f"({len(changed)} files differ). Analyses started from this case use that copy.\n\n"
            "Update it now? The model is unchanged and the old copy is kept in the case.", parent=parent):
        update_case_runtime(case.root, active)


def _launch_analysis(parent, case: StudioCase, stage):
    if stage == LINEAR_COMBINATIONS_ACTION:
        current = _same_case(case)
        return subprocess.Popen(
            [sys.executable, "-m", "components.ui.opensees_studio_native", "--linear-combinations",
             str(current.root), "--expected-source", current.model_sha256, current.config_sha256,
             current.source_edb_sha256 or ""],
            cwd=Path(__file__).resolve().parents[2],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if stage == etabs_grid_display.ACTION:
        return etabs_grid_display.open_grid_plan(parent, case)
    if stage == SLAB_TRANSFER_ACTION:
        return _show_slab_transfer(parent, case)
    if stage == nbc_coverage_ui.ACTION:
        return nbc_coverage_ui.open_coverage(parent, case)
    if not case.can_launch_analyses:
        raise ValueError("This saved export is view only. Select a complete, runnable export to open analysis controls.")
    if stage == PILOT_ACTION:
        _offer_case_update(parent, case)
        return open_pilot_controls(parent, case)
    if stage == outrigger.ACTION:
        return outrigger.open_layout(parent, case)
    if stage == wall_sets_ui.ACTION:
        return wall_sets_ui.open_sets(parent, case)
    if stage == sequence_ui.ACTION:
        return sequence_ui.open_sequence(parent, case)
    if stage == run_all_ui.ACTION:
        return run_all_ui.open_run_all(parent, case)
    if stage in devices_ui.ACTIONS:
        return devices_ui.open_workflow(parent, case, tab=devices_ui.ACTIONS[stage])
    if stage == coupled_wall_history.ACTION:
        return _open_wall_diagnostic(parent, case)
    if stage == core_wall_history.ACTION:
        return _open_wall_diagnostic(parent, case, full_core=True)
    require_unlinked_export_path(export_root_for(case.root) / canonical_stage_folder(stage))
    _offer_case_update(parent, case)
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
    pairs = linked_gui_pairs(case) if stage in ("LTHA", "NLTHA") else []
    options = {"peer_pairs": pairs} if pairs else {}
    gui = getattr(import_module(module), class_name)(parent, **options)
    try:
        if stage == "GRAVITY":
            gui.etabs_edb_path.set(_source_edb_path(case.root))
        if state_attr:
            state, _ = source_limit_state(case.root)
            if state:
                getattr(gui, state_attr).set(state)
        if not autoselect_inputs(gui, case.root, role):
            raise ValueError(f"This export has no {_STAGES[stage]} model builder in its manifest.")
        if pairs and hasattr(gui, "pair_selector"):
            from components.ui.opensees_studio_inputs import restore_motion_choice
            restore_motion_choice(gui, case, pairs)
            gui.output.set(str(export_root_for(case.root) / canonical_stage_folder(stage)))
        if stage == "MODAL":
            gui.output.set(str(export_root_for(case.root) / canonical_stage_folder(stage)))
        if stage == "NLTHA":
            from components.model.input_identity import geometry_sha256

            gui.expected_geometry_sha256 = geometry_sha256(case.payload)
    except Exception:
        getattr(gui, window_attr).destroy()
        raise
    return gui


class StudioModule:
    """Bind a local Studio viewport and existing analysis controls to a saved case.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """

    def __init__(self, parent=None, folder=None, *, expected_model_sha256=None, open_case_in_studio=False,
                 continue_saved=False):
        import tkinter as tk

        self.window = tk.Toplevel(parent) if parent is not None else tk.Tk()
        self.window.title("37 · OpenSees Studio")
        self.window.geometry("920x710")
        self.window.minsize(760, 540)
        self.case = None
        self.export = None
        self._last_operation_log = None
        self._continue_on_load = continue_saved
        self._pending = None
        self._poll_token = None
        self._results_stop = None
        self._results_open = False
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
            self._select(folder, expected_model_sha256=expected_model_sha256,
                         open_case_in_studio=open_case_in_studio)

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
        def show_layout(case, *, batch=False):
            if self._pending is not None:
                raise ValueError("Wait for the current Studio operation to finish before switching layouts.")
            export = existing_export_root(case.root)
            self._stop_results_refresh()
            self._results_open = False
            self.export = export
            self._show_case(case)
            run_all_ui.open_run_all(self.window, case, single=not batch, linear=batch)

        run_all_ui.layout_bar(source, show_layout, checks=lambda case: show_layout(case, batch=True)
                              ).grid(row=1, column=0, columnspan=2, sticky="w", pady=3)
        references = ttk.Frame(source)
        references.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for index, (label, module) in enumerate(desktop_references()):
            row, column = divmod(index, 5)
            ttk.Button(references, text=label, command=lambda review=module: review.launch(self.window)
                       ).grid(row=row, column=column, sticky="w", padx=(0, 5), pady=1)
        ttk.Label(source, textvariable=self._identity, justify="left", wraplength=720).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(5, 0))

        self._pages = ttk.Notebook(frame)
        self._pages.pack(fill="both", expand=True, pady=(6, 0))
        self._model_tab = page = ttk.Frame(self._pages)
        self._pages.add(page, text="Model and results")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)
        from tkinter import Canvas
        canvas = Canvas(page, highlightthickness=0)
        canvas.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        horizontal = ttk.Scrollbar(page, orient="horizontal", command=canvas.xview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        canvas.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
        self._model_page = ttk.Frame(canvas, padding=8)
        canvas.create_window(0, 0, window=self._model_page, anchor="nw")
        self._model_page.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))

        def wheel(event):
            if str(event.widget).startswith(str(canvas)):
                canvas.yview_scroll(-int(event.delta / 120), "units")

        self.window.bind("<MouseWheel>", wheel, add="+")
        self._operations_page = ttk.Frame(self._pages, padding=8)
        self._pages.add(self._operations_page, text="Numbered operations")
        controls = studio_workflow.build_operation_browser(self._operations_page, self._open_operation)
        resume = ttk.Button(controls, text=studio_workflow.CONTINUE_LABEL,
                            command=self._continue_workflow)
        resume.pack(side="left", padx=6)
        self._case_buttons.append(resume)
        self._operation_log = ttk.Button(controls, text="Open latest command log", state="disabled",
                                         command=lambda: self._guard(lambda: self._open_file(self._last_operation_log)))
        self._operation_log.pack(side="right")
        self._pages.enable_traversal()

        view = ttk.LabelFrame(self._model_page, text="Studio and source evidence", padding=8)
        view.pack(fill="x", pady=4)
        builds = ttk.Frame(view)
        builds.pack(fill="x")
        quick = ttk.Frame(view)
        quick.pack(fill="x", pady=3)
        for title, stage in (("Run all checks", run_all_ui.ACTION), ("My own checks", devices_ui.OWN_ACTION),
                             ("Reports & sources", devices_ui.RESULTS_ACTION),
                             ("Analysis & readiness", sequence_ui.ACTION),
                             ("FVD sizing & motions", devices_ui.ACTION),
                             ("Run damped NLTHA", devices_ui.RUN_ACTION),
                             ("Outrigger storey study", devices_ui.STUDY_ACTION),
                             ("Cases & combinations", LINEAR_COMBINATIONS_ACTION),
                             ("Production NLTHA", "NLTHA")):
            action = ttk.Button(quick, text=title, command=lambda key=stage: self._open_analysis(key))
            action.pack(side="left", padx=3)
            self._analysis_buttons.append(action)
        for row, (edition, label) in enumerate(opensees_studio.STUDIO_LABELS.items()):
            ttk.Label(builds, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12))
            try:
                linked = opensees_studio.native_studio_source(edition) is not None
            except (OSError, ValueError):
                linked = False
            caption = ("Open linked case" if linked else
                       "Prepare project…" if edition == "openseespy" else "Open selected case")
            inspect = ttk.Button(builds, text=caption,
                                 command=lambda edition=edition: self._view_case(edition))
            inspect.grid(row=row, column=1, sticky="ew", padx=(0, 5), pady=2)
            self._case_buttons.append(inspect)
            ttk.Button(builds, text="Start blank", command=lambda edition=edition: self._start_studio(edition=edition)).grid(
                row=row, column=2, sticky="ew", padx=(0, 5), pady=2)
            ttk.Button(builds, text="Set executable…", command=lambda edition=edition: self._choose_executable(edition)).grid(
                row=row, column=3, sticky="ew", pady=2)
        studio_actions = ttk.Frame(view)
        studio_actions.pack(fill="x", pady=(4, 0))
        self._button(studio_actions, "Open converted model in Studio",
                     lambda: self._guard(self._view_linked_case), case_button=True)
        self._button(studio_actions, "Open saved Studio project…", self._choose_project)
        self._button(studio_actions, etabs_grid_display.LABEL,
                     lambda: self._use_case(lambda case: etabs_grid_display.open_grid_plan(self.window, case)),
                     case_button=True)
        self._button(studio_actions, "Open this case in main GUI",
                     lambda: self._open_operation("main_gui"), case_button=True)
        evidence = ttk.Frame(view)
        evidence.pack(fill="x", pady=(4, 0))
        self._button(evidence, "Assembly report", self._open_report, case_button=True)
        self._button(evidence, "Load conversion audit", self._open_assignments, case_button=True)
        self._button(evidence, "Link signed ETABS audit…", self._choose_signed_etabs_audit, case_button=True)
        self._button(evidence, "Export folder", self._open_export, case_button=True)
        self._button(evidence, "Link FVD review…", self._choose_fvd_review, case_button=True)
        self._button(evidence, "Link FVD locations…", self._choose_fvd_placement, case_button=True)
        self._button(evidence, "Link Taylor FVD assignments…", self._choose_taylor_fvd, case_button=True)
        self._button(evidence, "Link registered ground motions…", self._choose_motions, case_button=True)
        self._button(evidence, "Link Kobe SLS study…", self._choose_kobe, case_button=True)
        self._button(evidence, "Link ETABS grid capture…", self._choose_etabs_grid, case_button=True)

        runs = ttk.LabelFrame(self._model_page, text="Thesis analysis and saved outputs", padding=8)
        runs.pack(fill="x", pady=4)
        for row, (stage, name) in enumerate(_STAGES.items()):
            ttk.Label(runs, text=name).grid(row=row, column=0, sticky="w", padx=(0, 12))
            control = ttk.Button(runs, text="Open controls", command=lambda stage=stage: self._open_analysis(stage))
            control.grid(row=row, column=1, sticky="ew")
            self._analysis_buttons.append(control)
            folder = ttk.Button(runs, text="Browse stage folder", command=lambda stage=stage: self._open_stage_folder(stage))
            folder.grid(row=row, column=2, sticky="ew", padx=(6, 0))
            self._case_buttons.append(folder)
        matched = ttk.Button(runs, text="Linked analysis and results", command=self._open_linked_results)
        matched.grid(row=0, column=3, sticky="ne", padx=(8, 0))
        runs.columnconfigure(3, weight=1)
        self._case_buttons.append(matched)
        saved = ttk.Button(runs, text="Find saved runs and revisions…", command=self._find_saved_runs)
        saved.grid(row=1, column=3, sticky="ne", padx=(8, 0))
        self._case_buttons.append(saved)
        pilot = ttk.Button(runs, text=PILOT_LABEL,
                           command=lambda: self._open_analysis(PILOT_ACTION))
        pilot.grid(row=2, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(pilot)
        slab = ttk.Button(runs, text=SLAB_TRANSFER_LABEL, command=lambda: self._open_analysis(SLAB_TRANSFER_ACTION))
        slab.grid(row=3, column=3, sticky="ne", padx=(8, 0))
        self._case_buttons.append(slab)
        wall = ttk.Button(runs, text=coupled_wall_history.LABEL,
                          command=lambda: self._open_analysis(coupled_wall_history.ACTION))
        wall.grid(row=4, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(wall)
        core = ttk.Button(runs, text=core_wall_history.LABEL,
                          command=lambda: self._open_analysis(core_wall_history.ACTION))
        core.grid(row=5, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(core)
        layout = ttk.Button(runs, text=outrigger.LABEL, command=lambda: self._open_analysis(outrigger.ACTION))
        layout.grid(row=6, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(layout)
        sets = ttk.Button(runs, text=wall_sets_ui.LABEL, command=lambda: self._open_analysis(wall_sets_ui.ACTION))
        sets.grid(row=7, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(sets)
        full = ttk.Button(runs, text=sequence_ui.LABEL, command=lambda: self._open_analysis(sequence_ui.ACTION))
        full.grid(row=8, column=3, sticky="ne", padx=(8, 0))
        self._analysis_buttons.append(full)
        nbc = ttk.Button(runs, text=nbc_coverage_ui.LABEL, command=lambda: self._open_analysis(nbc_coverage_ui.ACTION))
        nbc.grid(row=9, column=3, sticky="ne", padx=(8, 0))
        combinations = ttk.Button(runs, text=LINEAR_COMBINATIONS_LABEL,
                                  command=lambda: self._open_analysis(LINEAR_COMBINATIONS_ACTION))
        combinations.grid(row=10, column=3, sticky="ne", padx=(8, 0))
        self._case_buttons.append(combinations)
        ttk.Label(frame, textvariable=self._status, justify="left", wraplength=720).pack(anchor="w", pady=(6, 0))

    def _button(self, parent, title, action, *, case_button=False):
        from tkinter import ttk

        button = ttk.Button(parent, text=title, command=action)
        row, column = divmod(len(parent.winfo_children()) - 1, 4)
        button.grid(row=row, column=column, sticky="ew", padx=(0, 5), pady=1)
        if case_button:
            self._case_buttons.append(button)

    def _choose_etabs_grid(self):
        from tkinter import filedialog

        path = filedialog.askopenfilename(parent=self.window, title="Select native ETABS grid capture",
                                          filetypes=[("ETABS grid capture", "*.json")])
        if path:
            def link(case):
                etabs_grid_display.link_native_grid(case, path)
                self._status.set("ETABS grid linked. New Studio projects include the grid overlay.")
            self._use_case(link)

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

    def _select(self, folder, *, expected_model_sha256=None, open_case_in_studio=False):
        self._stop_results_refresh()
        self._results_open = False
        self.case = None
        self.export = None
        self._folder.set(str(folder))
        self._identity.set("")

        def read_selection():
            export = existing_export_root(folder)
            try:
                return export, _selected_case(folder, expected_model_sha256), None
            except (OSError, ValueError) as exc:
                if expected_model_sha256 is not None:
                    raise
                return export, None, str(exc)

        def display(selection):
            self.export, case, error = selection
            if case is not None:
                self._show_case(case)
                if open_case_in_studio:
                    self._view_linked_case()
                elif self._continue_on_load:
                    self._continue_on_load = False
                    self._continue_workflow()
            else:
                self._identity.set("Saved assembly unavailable.")
                self._status.set(error)

        self._background("Reading the saved export…", read_selection, display)

    def _show_case(self, case):
        self.case = case
        self._folder.set(str(case.root))
        nodes = len(case.payload["nodes"])
        frames = len(case.payload["frames"])
        shells = len(case.payload["shells"])
        edb = case.source_edb_sha256 or "Unavailable in this export"
        basis = case.payload.get("etabs_beam_weight_policy", "Beam basis unavailable")
        self._identity.set(f"{nodes:,} nodes  ·  {frames:,} frame segments  ·  {shells:,} shell panels  ·  {basis}\n"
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
        for process, label, log in self._processes[:]:
            status = process.poll()
            if status is not None:
                self._processes.remove((process, label, log))
                if log is not None:
                    self._status.set(f"{label} exited with code {status}. See the command log for details.")
                elif status:
                    self._show_error(f"{label} exited with code {status}. See its terminal output for details.")
        if self._pending is not None or self._processes:
            self._schedule_poll()

    def _destroyed(self, event):
        if event.widget is self.window:
            self._stop_results_refresh()
            if self._poll_token is not None:
                self.window.after_cancel(self._poll_token)
                self._poll_token = None

    def _stop_results_refresh(self):
        stop = getattr(self, "_results_stop", None)
        if stop is not None:
            stop.set()
            self._results_stop = None

    def _start_results_refresh(self, case):
        if self._results_stop is not None:
            return
        stop = self._results_stop = Event()

        def refresh():
            while not stop.wait(6):
                try:
                    _same_case(case)
                except (OSError, ValueError):
                    publish_results_page(case, stale=True)
                    return
                try:
                    publish_results_page(case)
                except OSError:
                    # A browser or another Studio window may be reading this file.
                    continue

        Thread(target=refresh, daemon=True).start()

    def _open_linked_results(self):
        case = self.case
        if case is None:
            return

        def show(page):
            self._start_results_refresh(case)
            self._results_open = bool(webbrowser.open(page.as_uri()))
            if not self._results_open:
                raise OSError(f"Could not open linked results at {page}")

        self._background("Reading results for the selected assembly…",
                         lambda: publish_results_page(_same_case(case)), show)

    def _choose_fvd_review(self):
        from tkinter import filedialog

        case = self.case
        if case is None:
            return
        source = filedialog.askdirectory(parent=self.window, title="Select the saved FVD review case",
                                         mustexist=True)
        if not source:
            return

        def prepare():
            selected = _same_case(case)
            saved = link_fvd_review(selected, load_case(source))
            publish_results_page(selected)
            return saved

        self._background("Checking the FVD review against the selected assembly…", prepare,
                         lambda saved: self._status.set(
                             f"Linked the inactive FVD review. Reopen either Studio project to see its devices. {saved.name}"))

    def _choose_fvd_placement(self):
        from tkinter import filedialog

        case = self.case
        if case is None:
            return
        workbook = filedialog.askopenfilename(
            parent=self.window, title="Select the Taylor workbook containing the Storey 13 locations",
            filetypes=[("Excel workbook", "*.xlsx")])
        if workbook:
            self._background("Checking FVD locations against the selected trusses…",
                             lambda: link_fvd_placement(_same_case(case), workbook),
                             lambda _: self._status.set(
                                 "FVD locations linked. Reopen the case in either Studio to select the groups."))

    def _choose_taylor_fvd(self):
        from tkinter import filedialog

        case = self.case
        if case is None:
            return
        workbook = filedialog.askopenfilename(
            parent=self.window, title="Select the sized Taylor FVD workbook",
            filetypes=[("Excel workbook", "*.xlsx")])
        if not workbook:
            return

        def prepare():
            from components.ui.opensees_studio_fvd import studio_fvd_locations

            selected = _same_case(case)
            link_taylor_fvd_review(selected, workbook)
            publish_results_page(selected)
            locations = studio_fvd_locations(selected)
            return tuple(sum(item["axis"] == axis for item in locations) for axis in ("X", "Y"))

        self._background("Verifying Taylor Maxwell assignments against the assembly…", prepare,
                         lambda counts: self._status.set(
                             f"Linked {sum(counts)} Maxwell FVDs ({counts[0]} X, {counts[1]} Y) "
                             "for research review in the converter and both Studios."))

    def _choose_kobe(self):
        from tkinter import filedialog, messagebox
        from components.ui import studio_kobe_replay as replay

        case = self.case
        if case is None:
            return
        paths = {}
        for key, name in (("XY", "Inputs.json"), ("YX", "Inputs.json"), ("modal", "Corrected_Modal_Verification.json")):
            selected = filedialog.askopenfilename(parent=self.window, title=f"Select {key} {name}",
                                                  filetypes=[("Study receipt", name)])
            if not selected:
                return
            paths[key] = selected
        if replay.link_path(case).exists() and not messagebox.askyesno(
                "Kobe SLS", "Replace the saved study link after checking all three files?", parent=self.window):
            return
        self._background("Checking Kobe SLS study…", lambda: replay.bind(_same_case(case), paths),
                         lambda _: self._status.set("Kobe linked. Open Analysis & readiness to check or replay."))

    def _choose_motions(self):
        from tkinter import filedialog

        case = self.case
        if case is None:
            return
        source = filedialog.askdirectory(parent=self.window, mustexist=True,
                                         title="Select the folder containing the registered matched records")
        if source:
            self._background(
                "Verifying the registered ground motion pairs…",
                lambda: link_registered_motions(_same_case(case), source),
                lambda _: self._status.set("Linked eight pairs. Reopen the case in either Studio to view the time series."),
            )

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

    def _track(self, process, label, *, log=None):
        self._processes.append((process, label, log))
        if log is None:
            self._status.set(f"Opened {label} in a separate window.")
        else:
            self._last_operation_log = log
            self._operation_log.configure(state="normal")
            self._status.set(f"{label} is running. Use Open latest command log to see its output.")
        self._schedule_poll()

    def _use_case(self, on_success):
        if self.case is not None:
            case = self.case
            self._background("Verifying the selected export…", lambda: _same_case(case), on_success)

    def _view_linked_case(self):
        # Use native project opening where available. The older ogunc build
        # requires its File → Open dialog, which remains available in its row.
        try:
            direct_open = (opensees_studio.native_studio_source("tcl") is not None
                           or opensees_studio.case_project_suffix("tcl") == ".ospj")
        except FileNotFoundError:
            direct_open = False
        self._view_case("tcl" if direct_open else None)

    def _view_case(self, edition=None):
        if self.case is None:
            return
        selected = self.case

        def prepare():
            case = _same_case(selected)
            native = edition is not None and opensees_studio.native_studio_source(edition) is not None
            page = publish_results_page(case)
            suffix = {"openseespy": ".osmodel", "tcl": ".ospj"}[edition] if native else (
                opensees_studio.case_project_suffix(edition))
            project = None
            if suffix == ".ospj":
                from components.ui.opensees_studio_project import write_installed_case_project
                project = write_installed_case_project(case, linked_results=page)
            elif suffix == ".osmodel":
                project = opensees_studio.write_portable_case_project(case, linked_results=page)
            return case, project, page, native

        def start(result):
            case, project, page, native = result
            if native:
                process, log = opensees_studio.launch_native_review(project, case, edition)
                self._track(process, opensees_studio.STUDIO_LABELS[edition], log=log)
                return
            self._start_results_refresh(case)
            if not self._results_open:
                self._results_open = bool(webbrowser.open(page.as_uri()))
            if project is not None:
                self._start_studio(project, edition=edition)
            else:
                process = opensees_studio.launch_case_view(case.root, expected_model_sha256=case.model_sha256)
                self._track(process, "the converted model in Studio")

        self._background("Verifying and preparing the selected export…", prepare, start)

    def _start_studio(self, project=None, *, edition=None):
        def start():
            label = opensees_studio.STUDIO_LABELS.get(edition, "Studio")
            if project and Path(project).suffix.casefold() == ".osmodel":
                instructions = opensees_studio.copy_portable_project_path(self.window, project)
                from tkinter import messagebox

                messagebox.showinfo("Open the converted model in OpenSeesPy Studio", instructions, parent=self.window)
                self._track(opensees_studio.launch(project, edition=edition), label)
                self._status.set(f"{instructions} Project: {project}")
            else:
                self._track(opensees_studio.launch(project, edition=edition), label)
                if project and Path(project).with_suffix(".materials.json").is_file():
                    self._status.set(f"Sent the selected model to Studio. Its material definitions and source trace are beside {project}.")

        self._guard(start)

    def _choose_executable(self, edition):
        from tkinter import filedialog

        label = opensees_studio.STUDIO_LABELS[edition]
        executable = filedialog.askopenfilename(parent=self.window, title=f"Select {label}",
                                                filetypes=[("Windows executables", "*.exe")])
        if executable:
            def save():
                path = opensees_studio.configure_executable(executable, edition=edition)
                self._status.set(f"Saved {label} for this Windows account. {path}")

            self._guard(save)

    def _choose_project(self):
        from tkinter import filedialog

        project = filedialog.askopenfilename(parent=self.window, title="Open a Studio project",
                                              filetypes=opensees_studio.PROJECT_FILE_TYPES)
        if project:
            def open_saved():
                result = opensees_studio.reopen_linked_project(project)
                if result is None:
                    self._start_studio(project)
                else:
                    process, log = result
                    self._track(process, "linked Studio review", log=log)
                    self._status.set(f"Opened the saved Studio project with its linked analyses. {project}")

            self._guard(open_saved)

    def _open_report(self):
        self._use_case(lambda case: self._open_file(case.report_path))

    def _open_assignments(self):
        self._use_case(lambda case: self._open_file(case.root / "OpenSees_Load_Conversion_Audit.json"))

    def _choose_signed_etabs_audit(self):
        def link(case):
            if link_signed_etabs_audit_dialog(self.window, case):
                self._status.set("Linked the signed ETABS audit to this model and both Studio results lists.")

        self._use_case(link)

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

    def _remember_operation(self, case, entry, *, stage=False, arguments=""):
        if case is not None:
            try:
                studio_workflow.remember_operation(case, entry=entry, stage=stage, arguments=arguments)
            except (OSError, ValueError) as exc:
                self._status.set(f"Could not save continuation. {exc}")

    def _continue_workflow(self):
        def open_saved(case):
            saved = studio_workflow.most_recent_operation(case)
            if saved is None:
                self._pages.select(self._operations_page)
                self._status.set("No saved operation matches this model. Select an operation to begin.")
            elif saved["stage"]:
                if saved["entry"] not in (*_STAGES, PILOT_ACTION, SLAB_TRANSFER_ACTION, LINEAR_COMBINATIONS_ACTION,
                                          coupled_wall_history.ACTION,
                                          core_wall_history.ACTION, outrigger.ACTION, wall_sets_ui.ACTION,
                                          sequence_ui.ACTION, run_all_ui.ACTION, *devices_ui.ACTIONS, nbc_coverage_ui.ACTION):
                    raise ValueError("The saved analysis stage is unavailable in this runtime.")
                self._open_analysis(saved["entry"])
            else:
                self._open_operation(saved["entry"], arguments=saved["arguments"])

        self._use_case(open_saved)

    def _open_analysis(self, stage):
        def start(case):
            _launch_analysis(self.window, case, stage)
            labels = {**_STAGES, PILOT_ACTION: PILOT_LABEL, SLAB_TRANSFER_ACTION: SLAB_TRANSFER_LABEL,
                      LINEAR_COMBINATIONS_ACTION: LINEAR_COMBINATIONS_LABEL,
                      coupled_wall_history.ACTION: coupled_wall_history.LABEL,
                      core_wall_history.ACTION: core_wall_history.LABEL, outrigger.ACTION: outrigger.LABEL,
                      wall_sets_ui.ACTION: wall_sets_ui.LABEL, sequence_ui.ACTION: sequence_ui.LABEL,
                      run_all_ui.ACTION: run_all_ui.LABEL,
                      devices_ui.ACTION: devices_ui.LABEL, devices_ui.RUN_ACTION: devices_ui.RUN_LABEL,
                      devices_ui.STUDY_ACTION: devices_ui.STUDY_LABEL, devices_ui.OWN_ACTION: devices_ui.OWN_LABEL,
                      devices_ui.RESULTS_ACTION: devices_ui.RESULTS_LABEL,
                      nbc_coverage_ui.ACTION: nbc_coverage_ui.LABEL}
            self._status.set(f"Opened {labels[stage]} for {case.root.name}.")
            self._remember_operation(case, stage, stage=True)

        self._use_case(start)

    def _open_operation(self, module_id, *, arguments=""):
        def dispatch():
            route = studio_workflow.ROUTES[module_id]
            if route.kind == "local":
                self._pages.select(self._model_tab)
                return
            if self._pending is not None:
                self._status.set("Wait for the selected export check to finish.")
                return
            if route.context in ("runnable", "assembly"):
                if self.case is None:
                    raise ValueError("Select a saved assembly for this operation.")
                if route.context == "runnable" and not self.case.can_launch_analyses:
                    raise ValueError("Select a complete, runnable export to open these analysis controls.")
            if route.context == "export" and self.export is None:
                raise ValueError("Select a saved export for this operation.")
            if route.kind == "stage":
                self._open_analysis(route.entry)
            elif route.kind == "command":
                self._configure_command(module_id, route, initial_arguments=arguments)
            elif route.context == "runnable" or (module_id == "main_gui" and self.case is not None):
                self._use_case(lambda case: self._open_numbered_window(module_id, route, case.root))
            else:
                self._open_numbered_window(module_id, route, self.export)

        self._guard(dispatch)

    def _open_numbered_window(self, module_id, route, folder):
        result = studio_workflow.open_numbered_window(self.window, module_id, folder)
        if route.kind == "launcher":
            self._track(result, route.title)
        else:
            self._status.set(f"Opened {route.title}.")
        self._remember_operation(self.case, module_id)

    def _configure_command(self, module_id, route, *, initial_arguments=""):
        import tkinter as tk
        from tkinter import ttk

        selected_export = self.export
        checkpoint_case = self.case
        selected_case = checkpoint_case if route.context == "assembly" else None
        folder = selected_case.root if selected_case is not None else selected_export if route.context in ("export", "optional") else None
        dialog = tk.Toplevel(self.window)
        dialog.title(route.title)
        dialog.geometry("780x585")
        dialog.transient(self.window)
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        if folder is not None:
            ttk.Label(body, text=str(folder), wraplength=710).pack(anchor="w", pady=(0, 6))
        help_frame = ttk.Frame(body)
        help_frame.pack(fill="both", expand=True)
        help_text = tk.Text(help_frame, width=65, height=13, wrap="word")
        scroll = ttk.Scrollbar(help_frame, orient="vertical", command=help_text.yview)
        scroll.pack(side="right", fill="y")
        help_text.configure(yscrollcommand=scroll.set)
        help_text.pack(side="left", fill="both", expand=True)
        help_text.insert("1.0", "Reading available options…")
        help_text.configure(state="disabled")
        ttk.Label(body, text="Enter one flag or value per line. Paths with spaces can go on a single line without quotes.").pack(
            anchor="w", pady=(8, 3),
        )
        arguments = tk.Text(body, width=65, height=5, wrap="word")
        arguments.insert("1.0", initial_arguments)
        arguments.pack(fill="x")
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(8, 0))

        def ready(help_output):
            if dialog.winfo_exists():
                help_text.configure(state="normal")
                help_text.delete("1.0", "end")
                help_text.insert("1.0", help_output)
                help_text.configure(state="disabled")
                self._status.set(f"Review the options for {route.title}.")
                run_button.configure(state="normal")

        def run():
            text = arguments.get("1.0", "end-1c")
            if selected_export != self.export or (selected_case is not None and selected_case is not self.case):
                raise ValueError("The selection changed. Reopen the operation for the current export.")
            if self._pending is not None:
                raise ValueError("Wait for the current workbench action to finish.")
            if any(log and title == route.title and process.poll() is None
                   for process, title, log in self._processes):
                raise ValueError("This operation is already running. Open its command log to check progress.")

            def prepare():
                if selected_case is not None:
                    _same_case(selected_case)
                if folder is not None and has_incomplete_import(folder):
                    raise ValueError("Complete the ETABS import before running this operation.")
                return studio_workflow.start_numbered_command(module_id, folder, text, selected_export)

            def started(result):
                self._track(result[0], route.title, log=result[1])
                self._remember_operation(checkpoint_case, module_id, arguments=text)
                if dialog.winfo_exists():
                    dialog.destroy()

            self._background(f"Starting {route.title}…", prepare, started)

        run_button = ttk.Button(actions, text="Run command", command=lambda: self._guard(run), state="disabled")
        run_button.pack(side="left")

        def save_for_later():
            if checkpoint_case is not self.case:
                raise ValueError("The selected export changed. Reopen the operation for the current model.")
            current = _same_case(checkpoint_case)
            studio_workflow.remember_operation(current, entry=module_id, arguments=arguments.get("1.0", "end-1c"))
            self._status.set(f"Saved {route.title} options for continuation.")
            dialog.destroy()

        if checkpoint_case is not None:
            ttk.Button(actions, text="Save for later",
                       command=lambda: self._guard(save_for_later)).pack(side="left", padx=6)
        ttk.Button(actions, text="Close", command=dialog.destroy).pack(side="right")
        self._background("Reading numbered command options…", lambda: studio_workflow.command_help(module_id), ready)

    def _find_saved_runs(self):
        if self.case is not None:
            case = self.case

            def find():
                verified = _same_case(case)
                return _matching_saved_runs(verified) + exchange_revisions(verified)

            self._background("Finding runs and Studio revisions for the selected export…", find,
                             lambda runs: self._show_matching_runs(case, runs))

    def _show_matching_runs(self, case, runs):
        import tkinter as tk
        from tkinter import ttk

        self._status.set(f"Found {len(runs)} saved runs and revisions for this export.")
        dialog = tk.Toplevel(self.window)
        dialog.title(f"Saved runs and revisions · {case.root.name}")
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
        status = ttk.Label(dialog)
        status.grid(row=2, column=0, sticky="w", padx=8, pady=8)
        current = {}

        def render(records):
            active = table.selection()
            current.clear()
            for index, record in enumerate(records):
                current[record["run"]] = record
                producer = {"openseespy": "OpenSeesPy Studio", "tcl": "Tcl-capable Studio"}.get(
                    record.get("producer"))
                values = (producer or record["stage"], record["state"],
                          record.get("case_label", record["case_id"]), record["solver_status"])
                if table.exists(record["run"]):
                    table.item(record["run"], values=values)
                    table.move(record["run"], "", index)
                else:
                    table.insert("", index, iid=record["run"], values=values)
            obsolete = [key for key in table.get_children() if key not in current]
            if obsolete:
                table.delete(*obsolete)
            if current and (not active or active[0] not in current):
                table.selection_set(next(iter(current)))
            status.configure(text=f"{len(current)} saved runs and revisions" if current
                             else "New runs and revisions will appear here.")

        def open_run():
            selection = table.selection()
            if not selection:
                return
            run = current[selection[0]]
            if (run["stage"] in (canonical_stage_folder("ESM"), canonical_stage_folder("MRSM"),
                                 canonical_stage_folder("LTHA")) or run["state"] in (
                    *FOUNDATION_STATES.values(), PILOT_STATE, PILOT_MODAL_STATE, FIVE_SECOND_STATE,
                    PHYSICAL_FOUNDATION_AUDIT_STATE, RC_STARTUP_STATE, RC_COUPLING_PILOT_STATE,
                    coupled_wall_history.STATE, *MODEL_CHECK_PREVIEWS,
                    *core_wall_history.STATES)):
                _show_saved_reaction_or_pilot_results(dialog, case, run)
                return
            if run["stage"] == "STUDIO_REVISION":
                def prepare():
                    verified = _same_case(case)
                    if opensees_studio.native_studio_source(run["producer"]) is None:
                        raise ValueError("Configure the owning Studio source edition before opening the linked revision.")
                    return verified, write_revision_review(verified, run)

                def launch(result):
                    verified, project = result
                    process, log = opensees_studio.launch_native_review(project, verified, run["producer"])
                    self._track(process, "the linked Studio revision", log=log)

                self._background("Verifying the saved Studio model revision…", prepare, launch)
                return
            if run["stage"] == "STUDIO":
                native_run_artifacts(_same_case(case), run)
                self._show_folder(run["run"], "Studio run folder")
                return
            checked = inspect_case_manifest(run["run"], expected_stage=run["stage"])
            if not checked["valid"] or checked["model_sha256"] != case.model_sha256:
                raise ValueError("This saved run no longer matches the selected model.")
            self._show_folder(run["run"], "Saved run folder")

        ttk.Button(dialog, text="Open selected run or model", command=lambda: self._guard(open_run)).grid(
            row=1, column=0, sticky="w", padx=8, pady=(0, 8))
        render(runs)
        inbox = SimpleQueue()
        token = None

        def get_updates():
            def read():
                try:
                    verified = _same_case(case)
                    records = _matching_saved_runs(verified) + exchange_revisions(verified)
                    inbox.put((records, None))
                except (OSError, ValueError) as error:
                    inbox.put(([], error))

            nonlocal token
            Thread(target=read, daemon=True).start()
            token = dialog.after(250, poll_updates)

        def poll_updates():
            nonlocal token
            try:
                records, error = inbox.get_nowait()
            except Empty:
                token = dialog.after(250, poll_updates)
                return
            render(records)
            if error is not None:
                status.configure(text=str(error))
            token = dialog.after(5000, get_updates)

        def close(event):
            if event.widget is dialog and token is not None:
                dialog.after_cancel(token)

        dialog.bind("<Destroy>", close, add="+")
        token = dialog.after(5000, get_updates)


def launch(parent=None, folder=None, *, expected_model_sha256=None, show_operations=False,
           open_case_in_studio=False, continue_saved=False):
    """Open the numbered Studio workbench from this module or the main GUI.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """
    options = {"open_case_in_studio": True} if open_case_in_studio else {}
    if continue_saved:
        options["continue_saved"] = True
    module = StudioModule(parent, folder, expected_model_sha256=expected_model_sha256, **options)
    if show_operations:
        module._pages.select(module._operations_page)
    if parent is None:
        module.window.mainloop()
    return module


def main(argv=None):
    """Open an existing thesis analysis form from either linked Studio edition.

    [REF docs/source/components/ui/opensees_studio_module.py.md]
    """
    import argparse
    import tkinter as tk
    from tkinter import messagebox

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--model-sha256", required=True)
    parser.add_argument("--config-sha256")
    parser.add_argument("--source-edb-sha256")
    direct = parser.add_mutually_exclusive_group()
    direct.add_argument("--single-layout", action="store_true",
                        help="Show sizes and direct checks for the selected layout without starting a solver")
    direct.add_argument("--linear-layouts", action="store_true",
                        help="Select the seven-layout linear preset without starting a solver")
    parser.add_argument("--stage", choices=(*_STAGES, PILOT_ACTION, SLAB_TRANSFER_ACTION,
                                             coupled_wall_history.ACTION, core_wall_history.ACTION,
                                             outrigger.ACTION, wall_sets_ui.ACTION, sequence_ui.ACTION, run_all_ui.ACTION, *devices_ui.ACTIONS,
                                             nbc_coverage_ui.ACTION, etabs_grid_display.ACTION,
                                             studio_workflow.CONTINUE_ACTION), required=True)
    args = parser.parse_args(argv)
    root = tk.Tk()
    root.withdraw()
    try:
        case = _selected_case(args.export, args.model_sha256)
        if ((args.config_sha256 is not None and args.config_sha256 != case.config_sha256)
                or (args.source_edb_sha256 is not None and args.source_edb_sha256 != (case.source_edb_sha256 or ""))):
            raise ValueError("The configuration or ETABS source changed. Reopen the current Studio case.")
        if args.linear_layouts or args.single_layout:
            if args.stage != run_all_ui.ACTION:
                raise ValueError("Use the direct layout options with RUN_ALL_CHECKS.")
            if args.single_layout:
                run_all_ui.open_run_all(root, case, single=True)
            else:
                run_all_ui.open_run_all(root, case, linear=True)
        elif args.stage == studio_workflow.CONTINUE_ACTION:
            launch(root, case.root, expected_model_sha256=case.model_sha256,
                   show_operations=True, continue_saved=True)
        else:
            _launch_analysis(root, case, args.stage)
            try:
                if args.stage != etabs_grid_display.ACTION:
                    studio_workflow.remember_operation(case, entry=args.stage, stage=True)
            except (OSError, ValueError) as error:
                messagebox.showwarning("Saved continuation", str(error), parent=root)
    except (OSError, ValueError, RuntimeError) as error:
        messagebox.showerror("OpenSees Studio", str(error), parent=root)
        root.destroy()
        return 1

    def close_if_finished(event):
        if not isinstance(event.widget, tk.Toplevel):
            return

        def check():
            if not any(isinstance(child, tk.Toplevel) for child in root.winfo_children()):
                root.destroy()

        root.after_idle(check)

    root.bind_all("<Destroy>", close_if_finished, add="+")
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
