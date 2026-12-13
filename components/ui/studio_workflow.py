"""Numbered operation routes and subprocess controls for the Studio workbench.

[REF docs/source/components/ui/studio_workflow.py.md]
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_layout import owned_run_destination
from components.shared.repository_paths import runtime_repo_root
from components.shared.workflow_registry import OPERATIONS, numbered_tool_files, resolve_launcher


@dataclass(frozen=True)
class _Route:
    title: str
    context: str = "independent"
    kind: str = "launcher"
    entry: str = ""


ROUTES = {
    "main_gui": _Route("ETABS import and main workbench", "conversion"),
    "input_readiness": _Route("Input readiness and Excel export", "export", "window", "OpenSees_Workflow_V144"),
    "organize_etabs_export": _Route("Organize ETABS export", "export", "command"),
    "audit_export_folders": _Route("Audit export folders", "export", "command"),
    "nbc105_input_sync": _Route("Synchronize NBC 105 inputs", "export", "command"),
    "material_parameter_setup": _Route("Material parameter setup", "optional", "window", "components.validation.parameter_gui"),
    "literature_material_profiles": _Route("Literature material profiles", "optional", "window", "components.validation.material_catalog"),
    "steel02_calibration": _Route("Steel02 calibration", "optional", "window", "components.validation.steel_calibration_gui"),
    "calibrate_fvd_from_test": _Route("Calibrate FVD from measured data", "explicit", "command"),
    "material_device_validation": _Route("Material and device validation", "optional", "window", "components.validation.visual_workbench"),
    "native_device_benchmark": _Route("Native device benchmarks", "explicit", "command"),
    "wall_validation": _Route("Wall validation"),
    "export_material_section_library": _Route("Export material and section library", "export", "command"),
    "component_results": _Route("Component results", "optional", "results", "components.validation.research_results_gui"),
    "literature_component_demo": _Route("Literature component demonstrations"),
    "audit_load_connections": _Route("Audit load connections", "assembly", "command"),
    "gravity": _Route("Gravity analysis", "runnable", "stage", "GRAVITY"),
    "modal_uls_sls": _Route("Modal analysis (ULS/SLS)", "runnable", "stage", "MODAL"),
    "nbc105_rc_dual_c_d_targets": _Route("NBC 105 RC dual Soil C/D targets", "explicit", "command"),
    "nbc105_pair_spectrum_audit": _Route("Paired motion spectrum audit", "explicit", "command"),
    "nbc105_vertical_applicability_review": _Route("Vertical action applicability", "explicit", "command"),
    "equivalent_static": _Route("Equivalent static analysis", "runnable", "stage", "ESM"),
    "response_spectrum": _Route("Response spectrum analysis", "runnable", "stage", "MRSM"),
    "linear_time_history": _Route("Linear time history", "runnable", "stage", "LTHA"),
    "trace_failed_element": _Route("Trace a failed element", "explicit", "command"),
    "nltha_triage": _Route("Nonlinear time-history triage", "explicit", "command"),
    "building_nonlinear_trial": _Route("Building nonlinear trial", "runnable", "window", "components.ui.building_exploratory_gui"),
    "nonlinear_reviewed_model": _Route("Reviewed nonlinear model", "runnable", "stage", "NLTHA"),
    "soil_c_nltha_preflight": _Route("Soil C nonlinear preflight", "explicit", "command"),
    "soil_c_nltha_run_matrix": _Route("Soil C M0–M6 run matrix", "explicit", "command"),
    "direct_existing_nltha": _Route("Direct existing-model nonlinear run", "assembly", "command"),
    "nonlinear_performance": _Route("Nonlinear performance", "export", "window", "components.validation.nonlinear_performance"),
    "outrigger_comparison": _Route("M0–M6 outrigger comparison", "explicit", "command"),
    "thesis_evidence_dashboard": _Route("Thesis evidence dashboard", "explicit", "command"),
    "verification_studio": _Route("Independent Verification Studio"),
    "ground_motion_provenance": _Route("Ground-motion provenance", "explicit", "command"),
    "opensees_studio": _Route("OpenSees Studio model and results", "independent", "local"),
}

_CONTEXT = {
    "conversion": "Import only · no case selected",
    "independent": "Standalone tool",
    "explicit": "Supply the tool’s inputs",
    "export": "Selected export",
    "optional": "Selected export when available",
    "assembly": "Selected assembly",
    "runnable": "Selected runnable assembly",
}
_POSITIONAL_FOLDER = {
    "organize_etabs_export", "audit_export_folders", "export_material_section_library", "audit_load_connections",
}


def command_arguments(module_id, folder, arguments):
    """Bind an export or assembly and parse one literal argument per line.

    [REF docs/source/components/ui/studio_workflow.py.md]
    """
    entered = tuple(line.strip() for line in arguments.splitlines() if line.strip())
    route = ROUTES[module_id]
    if route.context in ("export", "assembly") and folder is None:
        raise ValueError("Select an export or assembly before running this operation.")
    if module_id in _POSITIONAL_FOLDER:
        return (str(folder), *entered)
    locked = {
        "nbc105_input_sync": ("--export", ()),
        "direct_existing_nltha": ("--model-folder", ("--matrix-config", "--verify-package-results", "--package-results")),
    }.get(module_id)
    if locked is not None:
        option, alternate_modes = locked
        for token in entered:
            name = token.partition("=")[0]
            # argparse accepts unique option abbreviations such as --et.
            if (module_id == "nbc105_input_sync" and name.startswith("--")
                    and len(name) > 2 and "--etabs-fallback".startswith(name)):
                raise ValueError("Studio uses saved inputs only. Use standalone Module 05 for live ETABS fallback.")
            if name.startswith("--") and len(name) > 2 and any(
                reserved.startswith(name) for reserved in (option, *alternate_modes)
            ):
                raise ValueError(f"{option} is supplied from the selected {route.context}.")
        return (option, str(folder), *entered)
    return entered


def _launcher_path(module_id):
    root = runtime_repo_root(__file__)
    relative = resolve_launcher(module_id)
    for name in (relative, *numbered_tool_files(module_id)):
        path = require_unlinked_export_path(root / name)
        if not path.is_file():
            raise FileNotFoundError(f"This runtime is missing {name}. Use an updated export runtime or the complete repository.")
    return root / relative


def open_numbered_window(parent, module_id, folder):
    """Open the existing numbered GUI owner or its standalone launcher.

    [REF docs/source/components/ui/studio_workflow.py.md]
    """
    route = ROUTES[module_id]
    if route.context == "conversion" and folder is not None:
        raise ValueError("Use Import in a separate Module 01 window to convert a new ETABS source.")
    if route.kind == "launcher":
        path = _launcher_path(module_id)
        command = [sys.executable, str(path)]
        if module_id == "verification_studio" and folder is not None:
            destination = require_unlinked_export_path(owned_run_destination(folder, "SOFTWARE_DIAGNOSTICS", "VERIFICATION_STUDIO"))
            command.extend(("--output", str(destination)))
        return subprocess.Popen(command, cwd=path.parent)
    launch = import_module(route.entry).launch
    return launch(parent, project=folder) if route.kind == "results" else launch(parent, folder)


def command_help(module_id):
    """Read help from the canonical command with no model or output arguments.

    [REF docs/source/components/ui/studio_workflow.py.md]
    """
    path = _launcher_path(module_id)
    result = subprocess.run(
        [sys.executable, str(path), "--help"], cwd=path.parent, timeout=20,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONUTF8": "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise ValueError(result.stdout.strip() or f"Could not read {path.name} help.")
    return result.stdout


def start_numbered_command(module_id, folder, text, log_root):
    """Launch the canonical command and stream its output to a unique local log.

    [REF docs/source/components/ui/studio_workflow.py.md]
    """
    path = _launcher_path(module_id)
    arguments = command_arguments(module_id, folder, text)
    parent = None
    if log_root is not None:
        parent = require_unlinked_export_path(owned_run_destination(
            log_root, "SOFTWARE_DIAGNOSTICS", "STUDIO_WORKFLOW_LOGS") / module_id)
        parent.mkdir(parents=True, exist_ok=True)
        require_unlinked_export_path(parent)
    with NamedTemporaryFile(
        mode="wb", dir=parent, prefix=f"{path.stem}_{uuid4().hex[:8]}_", suffix=".log", delete=False,
    ) as stream:
        process = subprocess.Popen(
            [sys.executable, "-u", str(path), *arguments], cwd=path.parent,
            stdout=stream, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return process, Path(stream.name)


def build_operation_browser(parent, open_selected, *, review_selected=None):
    """Show registry operations with search and keyboard activation.

    [REF docs/source/components/ui/studio_workflow.py.md]
    """
    import tkinter as tk
    from tkinter import ttk

    parent.columnconfigure(0, weight=1)
    parent.rowconfigure(1, weight=1)
    header = ttk.Frame(parent)
    header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
    header.columnconfigure(1, weight=1)
    search = tk.StringVar(parent)
    ttk.Label(header, text="Find operation").grid(row=0, column=0, padx=(0, 8))
    ttk.Entry(header, textvariable=search).grid(row=0, column=1, sticky="ew")
    table = ttk.Treeview(parent, columns=("number", "title", "context"), show="headings", selectmode="browse")
    table.heading("number", text="Module")
    table.heading("title", text="Operation")
    table.heading("context", text="Inputs")
    table.column("number", width=75, stretch=False, anchor="center")
    table.column("title", width=365, minwidth=180)
    table.column("context", width=210, minwidth=125)
    table.grid(row=1, column=0, sticky="nsew")
    scroll = ttk.Scrollbar(parent, orient="vertical", command=table.yview)
    scroll.grid(row=1, column=1, sticky="ns")
    table.configure(yscrollcommand=scroll.set)

    def activate(_event=None):
        selection = table.selection()
        if selection:
            open_selected(selection[0])

    controls = ttk.Frame(parent)
    controls.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    button = ttk.Button(controls, text="Open selected operation", command=activate)
    button.pack(side="left")

    if review_selected:
        from components.ui.opensees_studio import STUDIO_LABELS

        review = ttk.Menubutton(controls, text="Review model in Studio")
        menu = tk.Menu(review, tearoff=False)
        def review_case(edition):
            selection = table.selection()
            if selection:
                review_selected(selection[0], edition)

        for edition, label in STUDIO_LABELS.items():
            menu.add_command(label=label, command=lambda edition=edition: review_case(edition))
        review.configure(menu=menu)
        review.pack(side="left", padx=6)

    def select(_event=None):
        selection = table.selection()
        button.configure(state="normal" if selection else "disabled")
        if review_selected:
            enabled = selection and ROUTES[selection[0]].context != "conversion"
            review.configure(state="normal" if enabled else "disabled")

    def filter_rows(*_):
        key = search.get().casefold().strip()
        table.delete(*table.get_children())
        for operation in OPERATIONS:
            route = ROUTES[operation.module_id]
            number = f"{operation.display_number:02d}"
            if key in f"{number} {route.title} {operation.launcher}".casefold():
                table.insert("", "end", iid=operation.module_id, values=(number, route.title, _CONTEXT[route.context]))
        select()

    table.bind("<<TreeviewSelect>>", select)
    table.bind("<Return>", activate)
    table.bind("<Double-1>", lambda event: activate() if table.identify_row(event.y) else None)
    search.trace_add("write", filter_rows)
    filter_rows()
    return controls
