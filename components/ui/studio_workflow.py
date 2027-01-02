"""Numbered operation routes and subprocess controls for the Studio workbench.

[REF docs/source/components/ui/studio_workflow.py.md]
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, safe_component
from components.inputs.output_layout import owned_run_destination
from components.shared.repository_paths import runtime_repo_root
from components.shared.workflow_registry import OPERATIONS, numbered_tool_files, resolve_launcher


CONTINUE_ACTION = "CONTINUE_SAVED_WORKFLOW"
CONTINUE_LABEL = "Continue saved workflow"

@dataclass(frozen=True)
class _Route:
    title: str
    context: str = "independent"
    kind: str = "launcher"
    entry: str = ""


ROUTES = {
    "main_gui": _Route("ETABS import and main workbench", "optional"),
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
    "stiffness_conditioning": _Route("Stiffness conditioning and weak directions", "explicit", "command"),
    "nodal_transfer": _Route("Node and element load transfer", "explicit", "command"),
    "stiffness_sensitivity": _Route("Stiffness modifier sensitivity", "export", "command"),
    "storey_stiffness": _Route("Storey stiffness and soft-storey review", "optional", "command"),
    "stiffness_change": _Route("Stiffness change in completed histories", "explicit", "command"),
    "fvd_layout_study": _Route("FVD layout study", "explicit", "command"),
    "coupled_wall_check": _Route("Coupled wall piers and coupling beams", "explicit", "command"),
    "my_own_checks": _Route("My own checks", "explicit", "command"),
    "main_nltha_run": _Route("Main NLTHA run, final building M0–M6"),
    "nbc_calculation_book": _Route("NBC 105 Calculation Book · gravity, ESM, MRSM and NLTHA"),
}

_CONTEXT = {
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


def _continuation_dir(case):
    return require_unlinked_export_path(
        case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" /
        case.model_sha256 / "Workflow_Continuation")


def _continuation_identity(case):
    return {
        "model_sha256": case.model_sha256,
        "config_sha256": case.config_sha256,
        "source_edb_sha256": case.source_edb_sha256,
    }


def remember_operation(case, *, entry, stage=False, arguments=""):
    """Save restorable controls and command options for the current model.

    [REF docs/source/components/ui/studio_workflow.py.md]
    The operation opens its existing owner. The saved data do not contain a
    solver domain, and command arguments are reviewed before a new launch.
    """
    if not stage and entry not in ROUTES:
        raise ValueError("Unknown numbered operation.")
    name = safe_component(("stage_" if stage else "operation_") + entry)
    path = require_unlinked_export_path(_continuation_dir(case) / f"{name}.json")
    atomic_json(path, dict(**_continuation_identity(case), entry=entry, stage=stage, arguments=arguments))
    return path


def most_recent_operation(case):
    """Recover the newest matching local operation.

    [REF docs/source/components/ui/studio_workflow.py.md]
    Check all three fingerprints. A modified export needs a new operation
    choice. Bad or missing history has no effect on ordinary controls.
    """
    root = _continuation_dir(case)
    identity = _continuation_identity(case)
    latest = None
    for candidate in root.glob("*.json"):
        try:
            path = require_unlinked_export_path(candidate)
            revision = (path.stat().st_mtime_ns, path.name)
            if latest is not None and revision <= latest[0]:
                continue
            record = json.loads(path.read_bytes())
            if not isinstance(record, dict) or any(record.get(key) != value for key, value in identity.items()):
                continue
            entry, stage, arguments = record["entry"], record["stage"], record["arguments"]
            if (not isinstance(entry, str) or not isinstance(stage, bool) or not isinstance(arguments, str)
                    or (not stage and entry not in ROUTES)):
                continue
            latest = revision, record
        except (KeyError, OSError, ValueError):
            continue
    return latest[1] if latest else None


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
    if module_id == "storey_stiffness":     # a typed table or case replaces the selected case
        typed = any(token.partition("=")[0] in ("--export", "--table") for token in entered)
        return entered if typed or folder is None else ("--export", str(folder), *entered)
    locked = {
        "nbc105_input_sync": ("--export", ()),
        "stiffness_sensitivity": ("--export", ()),
        "direct_existing_nltha": ("--model-folder", ("--matrix-config", "--verify-package-results", "--package-results")),
    }.get(module_id)
    if locked is not None:
        option, alternate_modes = locked
        for token in entered:
            name = token.partition("=")[0]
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
    if route.kind == "launcher":
        path = _launcher_path(module_id)
        command = [sys.executable, str(path)]
        if module_id == "main_gui" and folder is not None:
            return subprocess.Popen(command, cwd=path.parent, env={**os.environ, "OPENSEES_PROJECT_FOLDER": str(folder)})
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


def build_operation_browser(parent, open_selected):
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

    def select(_event=None):
        button.configure(state="normal" if table.selection() else "disabled")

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
