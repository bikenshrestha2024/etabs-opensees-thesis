"""Numbered workflow and factual input inventory; no automatic calibration approval."""
from pathlib import Path
import json
import math
import re
from components.nbc105.constants import GRAVITY_M_S2
from components.inputs.export_mirror import require_unlinked_export_path
from components.shared.workflow_registry import OPERATIONS, resolve_launcher
STEPS=[
('1 Export',resolve_launcher('main_gui'),'Read source EDB; verify model hash, counts and physical units.'),
('2 Inputs',resolve_launcher('input_readiness'),'Verify source identity and incomplete section, load and diaphragm evidence.'),
('3 Gravity',resolve_launcher('gravity'),'Compare exactly matched gravity cases and support reactions with ETABS.'),
('4 Modal',resolve_launcher('modal_uls_sls'),'Run ULS/SLS; check X/Y/Rz mass and eigenperiods.'),
('5 Static',resolve_launcher('equivalent_static'),'Review NBC force profiles and ULS ESM eligibility.'),
('6 MRSM',resolve_launcher('response_spectrum'),'Review source-matched CQC ULS/SLS response.'),
('7 Linear history',resolve_launcher('linear_time_history'),'Check paired records, conversion and full duration.'),
('8 Building trial',resolve_launcher('building_nonlinear_trial'),'Short exploratory trials are not complete nonlinear history.'),
('9 Reviewed nonlinear',resolve_launcher('nonlinear_reviewed_model'),'Requires actual project reinforcement and material calibration.')
]
GUIDE={
'wall_nonlinear_materials_and_reinforcement_cited_calibrated':'Obtain wall thickness, web/boundary reinforcement ratios, bar grades, concrete strength, confinement and axial load from drawings/tests. Define ConcreteCM + SteelMPF + FSAM per wall region; benchmark cyclic force-drift and axial response against applicable experiments. Enter material file and property-to-FSAM tags in model config. Do not substitute specimen reinforcement for project data.',
'frame_concrete_and_rebar_materials_reviewed':'Read ETABS section dimensions/materials and project reinforcement schedules (bar count, diameter, cover, ties). Replace illustrative M35/Fe550 templates; verify stress units, confinement and cyclic parameters with tests/literature. Run section moment-curvature and a member cyclic benchmark.',
'is16700_initial_pdelta_plus_minus_cases_completed':'Use stability/case progression module to generate signed initial lateral PDelta cases. Solve both signs with stated gravity factors; save convergence and stability results for this exact model hash.',
'device_properties_cited_calibrated_or_devices_disabled':'If FVD/BRB is absent, document disabled scenario. Otherwise obtain manufacturer/test K,Cd,alpha or BRB core area, yield, hardening, overstrength and stroke limits; benchmark device response and check units.',
'rayleigh_damping_and_device_damping_not_double_counted':'Use nonlinear initial eigenperiods to calculate alphaM/betaK. Check modal damping over inspected modes and justify damping allocation with devices. Save coefficients, mode band and source.',
'single_element_and_wall_benchmark_checks_passed':'Run frame/member and wall cyclic tests with your selected constitutive parameters; compare strength, stiffness, pinching, degradation and energy. Attach actual benchmark output and acceptance rationale.',
'wall_opening_and_coupling_beam_mesh_reviewed':'Open 3D connectivity and wall-only view. Check each opening, pier, coupling beam, shared node and local axis against ETABS/drawings; perform mesh sensitivity.',
'area_and_frame_gravity_loads_reconciled_to_etabs':'Export ETABS story/pattern totals and reactions with matching gravity factors. Compare with Source load detail and slab formula workbook, including physical self-weight exactly once.',
'seismic_mass_reconciled_to_etabs_by_storey':'Export ETABS mass summary by story and diaphragm; compare independent total and directional masses with assembled ledger, including live-load fractions and roof treatment.',
'record_pair_units_scales_and_nbc_limits_reviewed':(
    'Use the record audit and site spectrum diagnostic. Confirm each component’s units, '
    'record time step (dt), sample count and duration, and the NBC matching/scaling band. '
    f'Convert Acc(g) to m/s² once using {GRAVITY_M_S2:g} m/s² per g. '
    'For input already in m/s², use a conversion factor of 1. '
    'Record the dimensionless motion scale separately.')}
def _selected_folder(folder):
    """Validate the selected model directory before resolving its identity."""
    if not str(folder or "").strip():
        raise ValueError("Select an existing export directory")
    selected = require_unlinked_export_path(folder).resolve()
    if not selected.is_dir():
        raise ValueError("Select an existing export directory: " + str(selected))
    return selected


def _safe_candidate(path):
    try:
        require_unlinked_export_path(path)
        return path.is_file()
    except (OSError, ValueError):
        return False


def _read_input_object(path):
    require_unlinked_export_path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid JSON in selected export file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Expected JSON object in selected export: " + str(path))
    return value


def inventory(folder):
    """Read factual inventory only; never grant engineering readiness.

    [REF docs/source/OpenSees_Workflow_V144.py.md]
    """
    folder = _selected_folder(folder)
    cfgpath = folder / "OpenSees_Complete_Model_Config_V118.json"
    require_unlinked_export_path(cfgpath)
    cfg = _read_input_object(cfgpath) if cfgpath.is_file() else {}
    facts={'folder':str(folder),'config_file':str(cfgpath),'configuration':cfg}
    for name,key in [('OpenSees_Complete_Export_Report_V118.json','assembly'),('OpenSees_Complete_Gravity_Check_V118.json','gravity')]:
        path=folder/name
        require_unlinked_export_path(path)
        if path.is_file():
            facts[key] = _read_input_object(path)
    data=folder/'OpenSees_Complete_Model_Data_V118.json'
    require_unlinked_export_path(data)
    if data.is_file():
        d=_read_input_object(data);facts['model_counts']={k:len(d.get(k,[])) for k in ['nodes','frames','shells','diaphragms']};facts['gravity_by_pattern_kN']=d.get('gravity_by_pattern_kN');facts['total_downward_load_kN']=d.get('total_downward_load_kN')
    from OpenSees_Readiness_GUI_V134 import available_evidence
    builder = folder / "OpenSees_Complete_Nonlinear_Model.py"
    require_unlinked_export_path(builder)
    facts['available_evidence']=available_evidence(builder);facts['how_to_obtain_missing_values']=GUIDE
    # Reuse project inputs and cited PEER values directly, but do not infer a
    # review check, auto-approve NLTHA, or alter the configured material file.
    if builder.is_file():
        from components.model.readiness_available_values import collect_available_project_values
        try:
            facts['direct_available_values']=collect_available_project_values(builder)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            facts['direct_available_values_error']=str(exc)
    return facts

_RESULT_SEARCH = (
    ("SOURCE", "OpenSees_Complete_Export_Report_V118.json",
     "01_ETABS_EXPORT/**/OpenSees_Complete_Export_Report_V118.json"),
    ("SOURCE", "OpenSees_Complete_Model_Config_V118.json",
     "01_ETABS_EXPORT/**/OpenSees_Complete_Model_Config_V118.json"),
    ("GRAVITY", "**/OpenSees_Complete_Gravity_Check_V118.json",
     "**/*Gravity*Check*.json", "**/*Gravity*Result*.json"),
    ("MODAL", "**/NBC105_Modal_V111.json", "**/*Modal*Summary*.json"),
    ("ESM", "**/NBC105_ESM_Calculation_*.json", "**/*ESM*Summary*.json"),
    ("MRSM", "**/*MRSM*Summary*.json", "**/*MRSM*Result*.json",
     "**/MRSM_ULS/*.json", "**/MRSM_SLS/*.json"),
    ("LTHA", "**/LTH_*/*Summary*.json", "**/LTH_*/*Performance*.json",
     "**/NBC105_LTH_*_Case_Summary.json"),
    ("NLTHA", "**/EXPLORATORY_*/*Summary*.json", "**/BUILDING_TRIAL*/*Summary*.json",
     "**/DIRECT_EXISTING_NLTHA_STATUS.json"),
    ("NLTHA", "**/NLTH_*/*Summary*.json", "**/*Nonlinear*Summary*.json"),
)
_NO_CANDIDATE = (
    "NO FILE DISCOVERED IN SEARCHED LOCATIONS",
    "Another export/model/state folder may contain results; absence does not prove no run.",
)
_COMPLETED_MANIFEST = "MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED"
_EXPLORATORY_ROW = 7


def _candidates(root, stage, *patterns):
    from components.inputs.output_layout import STAGE_FOLDERS

    bases = (root,) if stage == "SOURCE" else (
        root / STAGE_FOLDERS[stage], root / "OpenSees_Analysis_Results")
    seen = set()
    for base in bases:
        try:
            require_unlinked_export_path(base)
        except (OSError, ValueError):
            continue
        if not base.is_dir():
            continue
        for pattern in patterns:
            try:
                matches = sorted(base.glob(pattern))
            except (OSError, ValueError):
                continue
            for path in matches:
                if (path not in seen
                        and not path.name.casefold().endswith(".processing.json")
                        and _safe_candidate(path)):
                    seen.add(path)
                    yield path


def _candidate_description(path):
    return ("CANDIDATE FILE FOUND - VALIDATION REQUIRED",
            f"Candidate: {path} | SHA, case status and completeness NOT checked.")


def _paired_trial_seconds(path, source_sha):
    try:
        outcome = _read_input_object(path)
    except (OSError, ValueError):
        return None
    histories = outcome.get('independently_checked_case_histories')
    if (outcome.get('status') != 'EXPLORATORY_TRUNCATED_TRIAL_ONLY'
            or outcome.get('analysis_intent') != 'RESEARCH_DIAGNOSTIC'
            or outcome.get('model_sha256') != source_sha
            or not isinstance(histories, dict) or set(histories) != {'XY', 'YX'}):
        return None
    endpoints = []
    for orientation in ('XY', 'YX'):
        case = histories[orientation]
        if (not isinstance(case, dict)
                or case.get('status') != 'TRUNCATED_PAIRED_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL'
                or case.get('source_model_sha256') != source_sha
                or type(case.get('accepted_states')) is not int or case['accepted_states'] < 2):
            return None
        last, requested, total = (case.get(key) for key in (
            'last_time_s', 'requested_duration_s', 'full_record_duration_s'))
        if (any(type(v) not in (int, float) or not math.isfinite(v) for v in (last, requested, total))
                or not 0 < requested < total or abs(last - requested) > 1e-7):
            return None
        endpoints.append(requested)
    return endpoints[0] if endpoints[0] == endpoints[1] else None


def workflow_status(folder):
    """[REF docs/source/OpenSees_Workflow_V144.py.md] Discover candidate filenames."""
    from components.inputs.output_layout import export_root_for

    selected = _selected_folder(folder)
    root = export_root_for(selected)
    results = []
    for stage, *patterns in _RESULT_SEARCH:
        path = next(_candidates(selected if stage == "SOURCE" else root, stage, *patterns), None)
        results.append(_candidate_description(path) if path else _NO_CANDIDATE)
    return results


def _result_evidence(path, stage_dir, stage, source_sha):
    from components.inputs.output_contract import inspect_case_manifest

    state, description = _candidate_description(path)
    if not path.is_relative_to(stage_dir):
        return 0, state, description + " | LEGACY LOCATION: no run manifest verification"

    relative = path.relative_to(stage_dir)
    if "REVIEW_SNAPSHOTS" in relative.parts or "07_EXPORT_ZIP" in relative.parts:
        return 0, "REVIEW SNAPSHOT ONLY - NOT EXECUTED", (
            f"Candidate: {path} | This is review/export evidence, not a solver run. "
            "Select completed stage RUNS evidence.")
    parts = relative.parts
    output_index = next((index for index in (3, 4)
                         if len(parts) > index + 1 and parts[index] == "02_RESULTS"), None)
    if output_index is None or parts[0] != "RUNS":
        return 0, state, description + " | STAGE FILE NOT A CANONICAL SOLVER RESULT"
    result_dir = stage_dir.joinpath(*parts[:output_index + 1])
    if any(item.is_symlink() for item in (path.parent, *path.parent.parents)
           if item.is_relative_to(result_dir)):
        return 0, state, description + " | LINKED RESULT PATH"

    identity = inspect_case_manifest(result_dir.parent, expected_stage=stage)
    if not identity["valid"]:
        return 0, "CANDIDATE - RUN MANIFEST INCOMPLETE", (
            f"Candidate: {path} | Manifest issues: {', '.join(identity['issues'])}")
    recorded = identity["model_sha256"]
    solver_status = identity["solver_status"]
    if not source_sha or not recorded:
        detail = ("Model script SHA recorded. " if identity["source_script_sha256_recorded"]
                  else "")
        return 1, "CANDIDATE - ASSEMBLED MODEL IDENTITY UNVERIFIED", (
            f"Candidate: {path} | {detail}Selected and recorded assembled model "
            f"SHAs are both required. Manifest solver status={solver_status}.")
    if recorded.lower() != source_sha:
        return 0, "CANDIDATE - MODEL IDENTITY MISMATCH", (
            f"Candidate: {path} | Assembled model SHA differs from the selected model.")
    if (stage == 'NLTHA' and solver_status == 'INCOMPLETE'
            and path.name == 'DIRECT_EXISTING_NLTHA_STATUS.json'):
        seconds = _paired_trial_seconds(path, source_sha)
        if seconds is not None:
            return 3, 'PAIRED RESEARCH TRIAL COMPLETE', (
                f'Candidate: {path} | MODEL SHA MATCHED. XY and YX reached {seconds:g} s. '
                'The full earthquake and engineering acceptance require separate evidence.')
    if solver_status != "COMPLETED_SOLVER_ONLY":
        return 2, "CANDIDATE - SOLVER COMPLETION NOT VERIFIED", (
            f"Candidate: {path} | MODEL SHA MATCHED. Manifest solver status={solver_status}. "
            "Numerical completeness requires independent evidence.")
    return 4, _COMPLETED_MANIFEST, (
        f"Candidate: {path} | MODEL SHA MATCHED. Manifest records COMPLETED_SOLVER_ONLY. "
        "Response completeness, convergence, structural equivalence and engineering "
        "acceptance require independent evidence.")


def _manifest_only_evidence(stage_dir, stage, source_sha):
    from components.inputs.output_contract import inspect_case_manifest

    try:
        require_unlinked_export_path(stage_dir)
    except (OSError, ValueError):
        return None
    try:
        paths = sorted((path for location in ("RUNS/*/*", "RUNS/*/*/*")
                        for path in stage_dir.glob(location + "/00_INPUT_SOURCE/CASE_MANIFEST.json")),
                       key=lambda path: (path.parents[1].name, str(path)), reverse=True)
    except OSError:
        return None
    fallback = None
    for manifest in paths:
        if not _safe_candidate(manifest):
            continue
        if stage == "NLTHA":
            # Stage 16 writes this provenance. Unlabelled NLTHA manifests
            # cannot be assigned to the reviewed or research workflow row.
            history = manifest.with_name("HISTORY_INPUT_PROVENANCE.json")
            if not _safe_candidate(history):
                continue
        identity = inspect_case_manifest(manifest.parents[1], expected_stage=stage)
        if not identity["valid"]:
            continue
        recorded = identity["model_sha256"]
        status = identity["solver_status"]
        if source_sha and recorded:
            if recorded.lower() == source_sha:
                return (2, f"MANIFEST RECORDS {status} - RESULT FILE UNAVAILABLE",
                        f"Manifest: {manifest} | MODEL SHA MATCHED. Check the case log "
                        "for live progress or failure details.")
        elif fallback is None:
            fallback = (1, "SAVED RUN - ASSEMBLED MODEL IDENTITY UNVERIFIED",
                        f"Manifest: {manifest} | Manifest solver status={status}. "
                        "The assembled model identity and result file are unverified.")
    return fallback


def workflow_evidence_status(folder):
    """[REF docs/source/OpenSees_Workflow_V144.py.md]
    Prefer current-model run manifests while preserving weaker discovery evidence.
    """
    from components.inputs.output_layout import STAGE_FOLDERS, export_root_for
    from components.inputs.project_output_layout import sha256_file

    selected = _selected_folder(folder)
    root = export_root_for(selected)
    model = selected / "OpenSees_Complete_Model_Data_V118.json"
    source_sha = None
    if _safe_candidate(model):
        try:
            source_sha = sha256_file(model)
        except OSError:
            pass  # Unreadable model bytes leave model identity unverified.
    reviewed = []
    for index, (stage, *patterns) in enumerate(_RESULT_SEARCH):
        candidates = _candidates(selected if stage == "SOURCE" else root, stage, *patterns)
        if stage == "SOURCE":
            path = next(candidates, None)
            reviewed.append(_candidate_description(path) if path else _NO_CANDIDATE)
            continue
        best_rank, best_status, best_description = -1, *_NO_CANDIDATE
        for path in candidates:
            rank, state, description = _result_evidence(
                path, root / STAGE_FOLDERS[stage], stage, source_sha)
            if rank > best_rank:
                best_rank, best_status, best_description = rank, state, description
            if state == _COMPLETED_MANIFEST:
                break
        if best_rank < 2 and index != _EXPLORATORY_ROW:
            manifest = _manifest_only_evidence(root / STAGE_FOLDERS[stage], stage, source_sha)
            if manifest is not None and manifest[0] > best_rank:
                _, best_status, best_description = manifest
        reviewed.append((best_status, best_description))
    return reviewed


def workflow_snapshot(folder):
    """Collect the inventory and the exact nine displayed workflow statuses.

    [REF docs/source/OpenSees_Workflow_V144.py.md]
    This is an advisory snapshot, not a transactional capture of active runs.
    """
    selected = _selected_folder(folder)
    facts = inventory(selected)
    statuses = workflow_evidence_status(selected)
    facts["workflow_steps"] = [
        dict(label=label, launcher=launcher, guidance=guidance,
             status=status, description=description)
        for (label, launcher, guidance), (status, description) in zip(STEPS, statuses, strict=True)
    ]
    facts["engineering_acceptance"] = "NOT_VERIFIED"
    return facts


def _inventory_report_path(facts, suffix):
    from datetime import datetime
    from uuid import uuid4
    from components.inputs.output_layout import export_root_for

    selected = _selected_folder(facts["folder"])
    root = export_root_for(selected)
    target_dir = root / "01_ETABS_EXPORT" / "00_MANIFEST" / "INPUT_READINESS"
    require_unlinked_export_path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(target_dir)
    return target_dir / ("Available_Inputs_And_Steps_V144_"
                         + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                         + "_" + uuid4().hex[:8] + suffix)


def write_inventory_report(facts):
    """Create a local immutable report; never serialize nonfinite JSON values.

    [REF docs/source/OpenSees_Workflow_V144.py.md]
    """
    content = json.dumps(facts, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    target = _inventory_report_path(facts, ".json")
    with target.open("x", encoding="utf-8") as stream:
        stream.write(content)
    return target


def _launcher_rows():
    phase_names = {
        "A": "Initialization and source inputs",
        "B": "Materials and components",
        "C": "Structural model and gravity",
        "D": "Seismic inputs and linear analysis",
        "E": "Nonlinear preparation and diagnostics",
        "F": "Production nonlinear analysis",
        "G": "Results and thesis evidence",
        "H": "Independent verification and provenance",
        "I": "OpenSees Studio case workbench",
    }
    for op in OPERATIONS:
        yield f"{op.display_number:02d}", op.launcher, f"{op.phase} — {phase_names[op.phase]}"


def launcher_index_text():
    """Render the registry's live launchers without starting any analysis.

    [REF docs/source/OpenSees_Workflow_V144.py.md] Read-only navigation index.
    """
    lines = ["Launcher numbers are navigation labels, not mandatory analysis prerequisites.",
             "Run the desired file from the complete repository, or use tools/run_workflow.py."]
    phase = None
    for _, launcher, group in _launcher_rows():
        if group != phase:
            lines.extend(("", group))
            phase = group
        lines.append(launcher)
    return "\n".join(lines)


_INVALID_WORKBOOK_TEXT = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _inventory_cells(value, path=""):
    if isinstance(value, (dict, list)) and value:
        entries = value.items() if isinstance(value, dict) else enumerate(value)
        for key, item in entries:
            segment = str(key).replace("~", "~0").replace("/", "~1")
            yield from _inventory_cells(item, f"{path}/{segment}")
        return

    kind = type(value).__name__
    if value is None or isinstance(value, (dict, list)):
        value = json.dumps(value)
    elif type(value) is int and abs(value) >= 10**15:
        value = str(value)
    if _INVALID_WORKBOOK_TEXT.search(path):
        path = json.dumps(path, ensure_ascii=True)
    if isinstance(value, str):
        if _INVALID_WORKBOOK_TEXT.search(value):
            # Escape before splitting so every part stays below Excel's cell limit.
            value = json.dumps(value, ensure_ascii=True)
            kind = "str (JSON escaped)"
        # Leave room below the Excel cell limit, and preserve all long values.
        for part, offset in enumerate(range(0, len(value) or 1, 15000), start=1):
            yield path, kind, part, value[offset:offset + 15000]
    else:
        yield path, kind, 1, value


def write_inventory_workbook(facts):
    """Export the four workflow tabs from the displayed advisory snapshot.

    [REF docs/source/OpenSees_Workflow_V144.py.md]
    """
    from tempfile import NamedTemporaryFile
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils.cell import get_column_letter

    json.dumps(facts, allow_nan=False)
    target = _inventory_report_path(facts, ".xlsx")
    book = Workbook()
    book.remove(book.active)

    def sheet(title, columns, widths, rows):
        page = book.create_sheet(title)
        page.append(columns)
        for cell in page[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="22415A")
        for row_number, row in enumerate(rows, start=2):
            if row_number > 1_048_576:
                raise ValueError(f"{title} exceeds the Excel row limit. Use the inventory JSON export.")
            for column, value in enumerate(row, start=1):
                if isinstance(value, str):
                    literal = _INVALID_WORKBOOK_TEXT.sub(lambda match: ascii(match[0])[1:-1], value)
                    if len(literal) > 32767:
                        raise ValueError(f"{title} contains a value too large for Excel. Use the inventory JSON export.")
                    cell = page.cell(row_number, column, literal)
                    cell.data_type = "s"
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
                else:
                    page.cell(row_number, column, value)
        for column, width in enumerate(widths, start=1):
            page.column_dimensions[get_column_letter(column)].width = width
        page.freeze_panes = "A2"
        page.auto_filter.ref = page.dimensions

    evidence_keys = ("label", "launcher", "status", "description", "guidance")
    missing = facts["how_to_obtain_missing_values"]
    values = {key: value for key, value in facts.items()
              if key not in ("workflow_steps", "how_to_obtain_missing_values")}
    sheet("Evidence checks", ("Check", "Launcher", "Status", "Evidence", "Guidance"),
          (25, 35, 42, 75, 68), (tuple(row[key] for key in evidence_keys) for row in facts["workflow_steps"]))
    sheet("Launcher index", ("Number", "Launcher", "Phase"), (12, 48, 48), _launcher_rows())
    sheet("Available values", ("JSON pointer", "Type", "Part", "Value"), (72, 14, 9, 80),
          _inventory_cells(values))
    sheet("Obtain missing values", ("Evidence key", "How to obtain it"), (62, 100), missing.items())

    with NamedTemporaryFile(dir=target.parent, suffix=".xlsx", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        book.save(temporary)
        require_unlinked_export_path(target)
        temporary.rename(target)
    finally:
        book.close()
        temporary.unlink(missing_ok=True)
    return target



class _SnapshotWorker:
    """One daemon scanner; at most one pending request, no Tk calls."""

    def __init__(self, scan):
        import queue
        import threading
        self._queue = queue
        self._requests = queue.Queue(maxsize=1)
        self.results = queue.Queue(maxsize=1)
        self._closed = False
        self._thread = threading.Thread(target=self._run, args=(scan,),
                                        name="input-readiness-scan", daemon=True)
        self._thread.start()

    def _replace(self, queue, item):
        try:
            queue.get_nowait()
        except self._queue.Empty:
            pass
        queue.put_nowait(item)

    def submit(self, generation, folder):
        if not self._closed:
            self._replace(self._requests, (generation, folder))

    def close(self):
        self._closed = True
        self._replace(self._requests, None)

    def _run(self, scan):
        while True:
            job = self._requests.get()
            if job is None:
                return
            generation, folder = job
            try:
                result = (generation, scan(folder), None)
            except Exception as exc:
                result = (generation, None, str(exc))
            self._replace(self.results, result)


def _render_snapshot(folder):
    """Collect and serialize off the Tk thread; no solver or UI operations."""
    facts = workflow_snapshot(folder)
    payload = json.dumps(facts, indent=2, ensure_ascii=False, allow_nan=False)
    summary = (
        "Evidence checks 1–9 are review rows, not launcher numbers. "
        "The launcher index lists the current files. "
        "Workflow status checks canonical run identity where available, "
        "but numerical completion and engineering acceptance require independent evidence. "
        "Linear time history is optional for nonlinear execution.\n\n"
        + "\n\n".join(
            row["label"] + " — " + row["launcher"] + "\n" + row["status"] + " | "
            + row["description"] + "\n" + row["guidance"]
            for row in facts["workflow_steps"]))
    return facts, payload, summary


def launch(parent=None,folder=None):
    """Open the advisory readiness workbench.

    [REF docs/source/OpenSees_Workflow_V144.py.md]
    """
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    win=tk.Toplevel(parent) if parent else tk.Tk();win.title('Workflow | evidence checks and launcher index');win.geometry('1100x800')
    path=tk.StringVar(value=str(folder or ''));bar=ttk.Frame(win);bar.pack(fill='x');ttk.Entry(bar,textvariable=path).pack(side='left',fill='x',expand=True)
    def select_export():
        selected = filedialog.askdirectory(parent=win)
        if selected:
            path.set(selected)
            refresh()
    ttk.Button(bar,text='Select export',command=select_export).pack(side='left')
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True)
    def page(title):
        frame=ttk.Frame(tabs);tabs.add(frame,text=title);text=tk.Text(frame,wrap='word');scroll=ttk.Scrollbar(frame,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True);return text
    guide=page('Evidence checks (1–9)')
    launchers=page(f'Launcher index (01–{len(OPERATIONS):02d})')
    launchers.insert('end', launcher_index_text())
    launchers.configure(state='disabled')
    values=page('Available values / provenance');missing=page('Obtain missing values');missing.insert('end','\n\n'.join(k.replace('_',' ')+'\n'+v for k,v in GUIDE.items()))
    import queue
    from threading import Thread
    worker = _SnapshotWorker(_render_snapshot)
    excel_results = queue.SimpleQueue()
    state = {"generation": 0, "facts": None, "closed": False}

    def display_message(message):
        for widget in (guide, values):
            widget.delete("1.0", "end")
            widget.insert("end", message)

    def clear_display(*_):
        state["generation"] += 1
        state["facts"] = None
        for button in (export_button, excel_button):
            button.configure(state="disabled")
        display_message("Refresh the selected export to inspect current evidence.")

    def refresh():
        clear_display()
        selected = path.get()
        if selected.strip():
            display_message("Scanning selected export in background…")
            worker.submit(state["generation"], selected)

    def poll_results():
        if state["closed"]:
            return
        try:
            generation, result, error = worker.results.get_nowait()
        except queue.Empty:
            pass
        else:
            if generation == state["generation"]:
                if error is not None:
                    display_message("Inventory failed: " + error)
                else:
                    facts, payload, summary = result
                    values.delete("1.0", "end")
                    values.insert("end", payload)
                    guide.delete("1.0", "end")
                    guide.insert("end", summary)
                    state["facts"] = facts
                    export_button.configure(state="normal")
                    if not state.get("excel_pending"):
                        excel_button.configure(state="normal")
        try:
            target, error = excel_results.get_nowait()
        except queue.Empty:
            pass
        else:
            state["excel_pending"] = False
            excel_button.configure(state="normal" if state["facts"] is not None else "disabled")
            if error is None:
                messagebox.showinfo("Excel workbook saved", str(target), parent=win)
            else:
                messagebox.showerror("Excel export failed", str(error), parent=win)
        if not state["closed"]:
            win.after(100, poll_results)

    def export():
        # Export the exact displayed advisory snapshot; refresh explicitly to
        # observe subsequent edits. The selection guard is rechecked on write.
        facts = state["facts"]
        if facts is not None:
            try:
                target = write_inventory_report(facts)
                messagebox.showinfo("Saved", str(target), parent=win)
            except (OSError, ValueError, TypeError) as exc:
                messagebox.showerror("Inventory export", str(exc), parent=win)

    def export_excel():
        facts = state["facts"]
        if facts is None or state.get("excel_pending"):
            return
        state["excel_pending"] = True
        excel_button.configure(state="disabled")

        def save():
            try:
                excel_results.put((write_inventory_workbook(facts), None))
            except Exception as exc:
                excel_results.put((None, exc))

        Thread(target=save, daemon=True, name="input-readiness-excel").start()

    def on_destroy(event):
        if event.widget is win and not state["closed"]:
            state["closed"] = True
            worker.close()

    ttk.Button(bar, text="Refresh available data", command=refresh).pack(side="left")
    export_button = ttk.Button(bar, text="Export displayed inventory", command=export,
                               state="disabled")
    export_button.pack(side="left")
    excel_button = ttk.Button(bar, text="Export all to Excel", command=export_excel, state="disabled")
    excel_button.pack(side="left")
    def open_studio():
        from components.ui.opensees_studio_module import launch as studio_workbench

        studio_workbench(parent=win, folder=path.get().strip() or None)

    ttk.Button(bar, text="Studio workbench", command=open_studio).pack(side="left")
    path.trace_add("write", clear_display)
    win.bind("<Destroy>", on_destroy, add="+")
    refresh()
    win.after(100, poll_results)
    if parent is None:win.mainloop()
    return win
