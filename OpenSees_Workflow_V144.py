"""Numbered workflow and factual input inventory; no automatic calibration approval."""
from pathlib import Path
import json
from components.nbc105.constants import GRAVITY_M_S2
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
def inventory(folder):
    folder=Path(folder);cfgpath=folder/'OpenSees_Complete_Model_Config_V118.json';cfg=json.loads(cfgpath.read_text(encoding='utf-8-sig')) if cfgpath.is_file() else {}
    facts={'folder':str(folder),'config_file':str(cfgpath),'configuration':cfg}
    for name,key in [('OpenSees_Complete_Export_Report_V118.json','assembly'),('OpenSees_Complete_Gravity_Check_V118.json','gravity')]:
        path=folder/name
        if path.is_file():facts[key]=json.loads(path.read_text(encoding='utf-8-sig'))
    data=folder/'OpenSees_Complete_Model_Data_V118.json'
    if data.is_file():
        d=json.loads(data.read_text(encoding='utf-8-sig'));facts['model_counts']={k:len(d.get(k,[])) for k in ['nodes','frames','shells','diaphragms']};facts['gravity_by_pattern_kN']=d.get('gravity_by_pattern_kN');facts['total_downward_load_kN']=d.get('total_downward_load_kN')
    from OpenSees_Readiness_GUI_V134 import available_evidence
    facts['available_evidence']=available_evidence(folder/'OpenSees_Complete_Nonlinear_Model.py');facts['how_to_obtain_missing_values']=GUIDE
    # Reuse project inputs and cited PEER values directly, but do not infer a
    # review check, auto-approve NLTHA, or alter the configured material file.
    builder=folder/'OpenSees_Complete_Nonlinear_Model.py'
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
        if not base.is_dir() or base.is_symlink():
            continue
        for pattern in patterns:
            try:
                matches = sorted(base.glob(pattern))
            except (OSError, ValueError):
                continue
            for path in matches:
                if (path not in seen and path.is_file() and not path.is_symlink()
                        and not path.name.casefold().endswith(".processing.json")):
                    seen.add(path)
                    yield path


def _candidate_description(path):
    return ("CANDIDATE FILE FOUND - VALIDATION REQUIRED",
            f"Candidate: {path} | SHA, case status and completeness NOT checked.")


def workflow_status(folder):
    """[REF docs/source/OpenSees_Workflow_V144.py.md] Discover candidate filenames."""
    from components.inputs.output_layout import export_root_for

    selected = Path(folder).expanduser().resolve()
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
    if len(parts) < 6 or parts[0] != "RUNS" or parts[4] != "02_RESULTS":
        return 0, state, description + " | STAGE FILE NOT A CANONICAL SOLVER RESULT"
    result_dir = stage_dir.joinpath(*parts[:5])
    if any(item.is_symlink() for item in (path.parent, *path.parent.parents)
           if item.is_relative_to(result_dir)):
        return 0, state, description + " | LINKED RESULT PATH"

    identity = inspect_case_manifest(stage_dir.joinpath(*parts[:4]), expected_stage=stage)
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
    if solver_status != "COMPLETED_SOLVER_ONLY":
        return 2, "CANDIDATE - SOLVER COMPLETION NOT VERIFIED", (
            f"Candidate: {path} | MODEL SHA MATCHED. Manifest solver status={solver_status}. "
            "Numerical completeness requires independent evidence.")
    return 3, _COMPLETED_MANIFEST, (
        f"Candidate: {path} | MODEL SHA MATCHED. Manifest records COMPLETED_SOLVER_ONLY. "
        "Response completeness, convergence, structural equivalence and engineering "
        "acceptance require independent evidence.")


def _manifest_only_evidence(stage_dir, stage, source_sha):
    from components.inputs.output_contract import inspect_case_manifest

    if stage_dir.is_symlink():
        return None
    try:
        paths = sorted(stage_dir.glob("RUNS/*/*/*/00_INPUT_SOURCE/CASE_MANIFEST.json"),
                       key=lambda path: (path.parents[1].name, str(path)), reverse=True)
    except OSError:
        return None
    fallback = None
    for manifest in paths:
        if stage == "NLTHA":
            # Stage 16 writes this provenance. Unlabelled NLTHA manifests
            # cannot be assigned to the reviewed or research workflow row.
            history = manifest.with_name("HISTORY_INPUT_PROVENANCE.json")
            if not history.is_file() or history.is_symlink():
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

    selected = Path(folder).expanduser().resolve()
    root = export_root_for(selected)
    model = selected / "OpenSees_Complete_Model_Data_V118.json"
    source_sha = None
    if model.is_file() and not model.is_symlink():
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


def launcher_index_text():
    """Render the registry's live launchers without starting any analysis.

    [REF docs/source/OpenSees_Workflow_V144.py.md] Read-only navigation index.
    """
    phase_names = {
        "A": "Initialization and source inputs",
        "B": "Materials and components",
        "C": "Structural model and gravity",
        "D": "Seismic inputs and linear analysis",
        "E": "Nonlinear preparation and diagnostics",
        "F": "Production nonlinear analysis",
        "G": "Results and thesis evidence",
    }
    lines = ["Launcher numbers are navigation labels, not mandatory analysis prerequisites.",
             "Run the desired file from the complete repository, or use tools/run_workflow.py."]
    phase = None
    for operation in OPERATIONS:
        if operation.phase != phase:
            phase = operation.phase
            lines.extend(("", f"{phase} — {phase_names[phase]}"))
        lines.append(operation.launcher)
    return "\n".join(lines)


def launch(parent=None,folder=None):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    win=tk.Toplevel(parent) if parent else tk.Tk();win.title('Workflow | evidence checks and launcher index');win.geometry('1100x800')
    path=tk.StringVar(value=str(folder or ''));bar=ttk.Frame(win);bar.pack(fill='x');ttk.Entry(bar,textvariable=path).pack(side='left',fill='x',expand=True)
    ttk.Button(bar,text='Select export',command=lambda:path.set(filedialog.askdirectory(parent=win))).pack(side='left')
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True)
    def page(title):
        frame=ttk.Frame(tabs);tabs.add(frame,text=title);text=tk.Text(frame,wrap='word');scroll=ttk.Scrollbar(frame,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True);return text
    guide=page('Evidence checks (1–9)')
    launchers=page(f'Launcher index (01–{len(OPERATIONS):02d})')
    launchers.insert('end', launcher_index_text())
    launchers.configure(state='disabled')
    values=page('Available values / provenance');missing=page('Obtain missing values');missing.insert('end','\n\n'.join(k.replace('_',' ')+'\n'+v for k,v in GUIDE.items()))
    def refresh():
        if not path.get():return
        try:
            facts=inventory(path.get());values.delete('1.0','end');values.insert('end',json.dumps(facts,indent=2))
            statuses=workflow_evidence_status(path.get());guide.delete('1.0','end');guide.insert('end','Evidence checks 1–9 are review rows, not launcher numbers. The launcher index lists the current files. Workflow status checks canonical run identity where available, but numerical completion and engineering acceptance require independent evidence. Linear time history is optional for nonlinear execution.\n\n'+'\n\n'.join(a+' — '+b+'\n'+statuses[i][0]+' | '+statuses[i][1]+'\n'+c for i,(a,b,c) in enumerate(STEPS)));return facts
        except Exception as exc:messagebox.showerror('Inventory',str(exc),parent=win)
    def export():
        facts=refresh()
        if facts:
            from datetime import datetime
            from uuid import uuid4
            from components.inputs.output_layout import export_root_for
            root=export_root_for(path.get())
            stage=root/'01_ETABS_EXPORT'
            manifest=stage/'00_MANIFEST'
            target_dir=manifest/'INPUT_READINESS'
            if any(p.is_symlink() for p in (stage,manifest,target_dir)):
                raise ValueError('Refusing linked workflow output folder')
            target_dir.mkdir(parents=True,exist_ok=True)
            target=target_dir/('Available_Inputs_And_Steps_V144_'
                +datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid4().hex[:8]+'.json')
            with target.open('x',encoding='utf-8') as stream:
                json.dump(facts,stream,indent=2)
            messagebox.showinfo('Saved',str(target),parent=win)
    ttk.Button(bar,text='Refresh available data',command=refresh).pack(side='left');ttk.Button(bar,text='Export inventory + steps',command=export).pack(side='left');refresh()
    if parent is None:win.mainloop()
    return win
