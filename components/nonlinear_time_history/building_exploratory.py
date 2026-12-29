# THESIS NLTHA NOTE: This runner is EXPLORATORY until independently verified.
# 0.005-s diagnostic success is not completion of a paired full earthquake history.
# Ensure separate fresh runs, input hash, accepted-step log, XY/YX and dt refinement.
# Model-physics benchmark: PEER 2015/12; E-SFI formulation DOI:10.1016/j.engstruct.2023.116700.
# Never infer initiation of failure solely from post-failure nonfinite element forces.
"""Own building geometry with explicitly assumed research constitutive models.
This does not approve or modify the calibrated production-model workflow.
[REF R01 PEER 2015/12 Appendix B.3 (research wall steel and concrete inputs)]
[REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804) (optional confined column core; default unconfined)]
[REF NBC105-2025 §9.3.2.4, printed p. 47 (time-step bound), §8.1.1, printed p. 42 (damping, repo citation); L046 PEER TBI 2017; LATBSDC 2020 (2.5% inherent damping default)]
[REF L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581); L301 Zareian & Medina 2010, doi:10.1016/j.compstruc.2009.08.001 (Rayleigh damping on the structural region only)]
[REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108; L300 Christopoulos & Filiatrault 2006 (optional energy balance)]
[REF OpenSees documentation: UniformExcitation pattern, Path time series, system command]
"""
from components.nbc105.constants import GRAVITY_M_S2
from components.shared.shell_actions import ELASTIC_SHELLS
from components.nonlinear_time_history.thesis_quality import (
    DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE, validate_convergence_settings,
)
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import json,math,time,csv,shutil,hashlib,datetime
import traceback
import numpy as np
PROFILE='LITERATURE_FRAME_NL_ELASTIC_WALL_V138'
TRANSIENT_SYSTEMS=('UmfPack','SparseGeneral','Pardiso')


def _frame_model_label(model, design_hash, full_wall, overrides):
    """Identify the installed frame cores and steel before the first transient step."""
    if design_hash:
        from components.nonlinear_time_history.designed_reinforcement import REPORT
        installed = json.loads((model / REPORT).read_bytes())
        if installed["design_sha256"] != design_hash or not installed["frame_elements"]:
            raise ValueError("Installed frame sections do not match the selected reinforcement design.")
        laws = sorted({row["core_law"][0] for row in installed["layouts"] if "core_law" in row})
        fy = float(installed["steel_fy_MPa"])
        if not laws or not math.isfinite(fy) or fy <= 0:
            raise ValueError("Missing core law or invalid bar grade in installed design.")
        return f"DESIGNED_{'_'.join(laws)}_Fe{fy:g}"
    if overrides:
        return "RESEARCH_CONCRETE01_STEEL02_WITH_OVERRIDES"
    return "LITERATURE_CONCRETE01_NOMINAL_FE500" if full_wall else "NONLINEAR_ILLUSTRATIVE_RC_FIBERS"


def exploratory_convergence_test(config):
    """Resolve the test independently of displacement tolerance.

    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    """
    energy = config.get('diagnostic_energy_incr_tolerance')
    displacement = config.get('diagnostic_norm_disp_incr_tolerance')
    if energy is None and displacement is None:
        return 'NormDispIncr', config.get('convergence_tolerance', DEFAULT_CONVERGENCE_TOLERANCE)
    if energy is not None and displacement is not None:
        raise ValueError('Select only one diagnostic convergence test')
    duration = config.get('duration_s')
    if (config.get('analysis_intent') == 'THESIS_NLTHA' or config.get('final_relaxed_tolerance') is not None
            or type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0):
        raise ValueError('A diagnostic convergence test requires a bounded research trial with no final relaxed tolerance')
    if displacement is not None:
        if type(displacement) not in (int, float) or displacement != 1e-5:
            raise ValueError('diagnostic_norm_disp_incr_tolerance must be 1e-5')
        return 'NormDispIncr', float(displacement)
    if type(energy) not in (int, float) or not math.isfinite(energy) or energy <= 0:
        raise ValueError('diagnostic_energy_incr_tolerance must be a positive finite number')
    return 'EnergyIncr', float(energy)

def same_length(records, end_s):
    """Leave out the samples that only one component has, when the run ends before them. No sample is added.

    [REF docs/source/components/nonlinear_time_history/peak_window.py.md]
    """
    shortest = min(len(r[0]) for r in records)
    if all(len(r[0]) == shortest for r in records):
        return records
    if end_s > (shortest - 1) * records[0][1] + 1e-9:
        raise ValueError('The run ends after the shorter component of the pair')
    return [(values[:shortest], dt, unit) for values, dt, unit in records]


def window_records(records, start_s):
    """Cut the same first seconds from both records. Zero keeps the records as they are.

    [REF docs/source/components/nonlinear_time_history/peak_window.py.md]
    """
    start = float(start_s or 0.0)
    if start == 0:
        return records
    first = round(start / records[0][1]) if math.isfinite(start) else -1
    if not 0 < first < min(len(r[0]) for r in records) - 1:
        raise ValueError("The start must lie inside the record")
    return [(values[first:], dt, unit) for values, dt, unit in records]


_RUN_CONTEXT={}


def _deformed_geometry(ops, data, w42_labels):
    nodes = dict(data['nodes'])
    edges = [e['nodes'] for e in data['frames'] + data['shells']
             if not (w42_labels and e['category']=='SHEAR WALL' and e['object']=='831')]
    for entry in w42_labels.values():
        edges.append(entry['nodes'])
        for tag in entry['nodes']:
            if str(tag) not in nodes:
                nodes[str(tag)] = list(ops.nodeCoord(tag))
    return nodes, edges


def _window_step(now, end, nominal, refine_from, divisions=2):
    """Land on the refinement boundary before a half- or quarter-step sensitivity trial."""
    if refine_from is None:
        return min(nominal, end-now)
    _validate_window_divisions(divisions)
    if now < refine_from-1e-10:
        return min(nominal, refine_from-now, end-now)
    return min(nominal/divisions, end-now)


def _validate_window_divisions(divisions):
    if type(divisions) is not int or divisions not in (2, 4):
        raise ValueError('Window refinement requires 2 or 4 divisions')


def _safe_print(*args, **kwargs):
    """Print without letting a closed/invalid stdout (Windows OSError 22) raise.

    [REF 2026-11-24 run: an OSError from print() in the failure path replaced
    the real solver RuntimeError in INCOMPLETE.json]
    """
    try:
        kwargs.setdefault('flush',True)
        print(*args,**kwargs)
    except (OSError,ValueError):
        pass


def _capture_history_writer(stream, capture, rows, timing):
    """Flush the baseline and each validated substep before the next solve."""
    capture()
    start = time.perf_counter()
    writer = csv.DictWriter(stream, fieldnames=list(rows[-1]))
    writer.writeheader()
    writer.writerow(rows[-1])
    stream.flush()
    timing['csv_s'] += time.perf_counter() - start

    def accept():
        capture()
        start = time.perf_counter()
        writer.writerow(rows[-1])
        stream.flush()
        timing['csv_s'] += time.perf_counter() - start

    return accept


def _initial_nonlinear_mode_audit(periods, props, *, model_sha256=None):
    """Document initial-tangent eigenperiods and exact per-axis 90% mass mode.

    [REF NBC 105:2025 §7.3, printed pp. 40–41; OpenSees modalProperties -return]
    This is the gravity-preloaded NONLINEAR domain, not static Rayleigh T1,
    an elastic modal response source, or an experimentally fitted period.
    """
    n=len(periods)
    def cumulative(key):
        raw=props.get(key,[]) if isinstance(props,dict) else []
        try:
            return [float(v) if v is not None and math.isfinite(float(v)) else None
                    for v in list(raw)[:n]]
        except (TypeError,ValueError):
            return []
    result=dict(status='INITIAL_NONLINEAR_MODAL_AUDIT',
        model_sha256=model_sha256,
        model_period_T1_s=float(periods[0]) if periods else None,
        mode_count=n,periods_s=list(map(float,periods)),
        note=('OpenSees eigen() on freshly gravity-preloaded nonlinear model. '
              'T1 here is modal, not NBC §5.1.1 Rayleigh equivalent-static '
              'period. The highest requested mode is NOT automatically Tn90.'))
    for axis in ('X','Y'):
        ratios=cumulative('partiMassRatiosCumuM'+axis)
        found=next(((i+1,periods[i],v) for i,v in enumerate(ratios)
                    if v is not None and v>=90.0),None)
        result['cumulative_'+axis+'_percent']=ratios
        result['Tn90_'+axis+'_s']=(float(found[1]) if found else None)
        result['Tn90_'+axis+'_mode']=(int(found[0]) if found else None)
        result['Tn90_'+axis+'_mass_percent']=(float(found[2]) if found else None)
    result['ninety_percent_both_axes']=(
        result['Tn90_X_s'] is not None and result['Tn90_Y_s'] is not None)
    if not result['ninety_percent_both_axes']:
        result['acceptance']='INCOMPLETE: 90% directional mass not established among inspected modes'
    else:
        result['acceptance']='NUMERICAL 90% MASS SCREEN ONLY: physical model qualification still required'
    return result


def _damper_recovery(ops,diag,devices,system):
    """Let a rejected step of a model with FVDs be retried.

    The rollback uses a zero time increment, so each ViscousDamper reports NaN until the next positive step.
    [REF OpenSees Domain::revertToLastCommit and ViscousDamper::setTrialStrain; failure_evidence.is_maxwell_rollback_response]
    """
    tags=sorted(d['tag'] for d in devices if d['kind']=='FVD')
    if not tags:
        return None
    diag['maxwell_rollback_tags']=tags
    from components.nonlinear_time_history.runner_and_gui import _rebuild_transient_after_rejection

    def rebuild():
        _rebuild_transient_after_rejection(ops,diag,tolerance=diag['convergence_tolerance'],
                                           max_iterations=diag['convergence_max_iterations'],
                                           convergence_test=diag['convergence_test'])
        configure_transient_system(ops,system)
    return rebuild


def configure_transient_system(ops,system):
    """Select a supported transient matrix solver without silent fallbacks. [REF OpenSees documentation: system command (UmfPack, SparseGeneral)]"""
    if system not in TRANSIENT_SYSTEMS:
        raise ValueError('transient_system must be one of: '+', '.join(TRANSIENT_SYSTEMS))
    if system=='SparseGeneral':ops.system('SparseGeneral','-piv')
    elif system=='Pardiso':
        # [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]
        from components.nonlinear_time_history.pardiso_system import use
        use(ops)
    else:ops.system('UmfPack')

def profile_for_config(config):
    """Return the research profile selected by the exploratory configuration. [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md (software rule; no external source)]"""
    return 'LITERATURE_BUILDING_NL_V161' if bool(config.get('nonlinear_walls',False)) else PROFILE


def validate_output_separation(source, output):
    """Resolve source and output folders and reject identical paths. [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md (software rule; no external source)]"""
    source_path=Path(source).resolve()
    output_path=Path(output).resolve()
    if output_path==source_path:
        raise ValueError('Choose a separate output folder; it may be a subfolder of the model export folder.')
    return source_path,output_path


def diagnostic_record_inputs(records,orientation,excitation):
    """Return records assigned to global X/Y, zeroing only inactive probe axes. [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md (software rule; no external source)]"""
    if orientation not in ('XY','YX'):
        raise ValueError('orientation must be XY or YX')
    excitation=str(excitation).upper()
    if excitation not in ('XY','X','Y','ZERO'):
        raise ValueError('diagnostic_excitation must be XY, X, Y or ZERO')
    ordered=records if orientation=='XY' else records[::-1]
    result=[]
    for direction,(values,step,units) in enumerate(ordered,1):
        active=excitation=='XY' or excitation=='X' and direction==1 or excitation=='Y' and direction==2
        result.append((values if active else np.zeros_like(values),step,units))
    return result

def _set_run_stage(stage,**details):
    _RUN_CONTEXT['stage']=stage
    _RUN_CONTEXT.update(details)

def _write_failure_report(folder,config,exc,*,filename='INCOMPLETE.json',details=None):
    source=config.get('model_folder')
    output=config.get('output_dir')
    if source and output:
        try:
            validate_output_separation(source,output)
        except ValueError:
            _safe_print('[FAILURE REPORT NOT WRITTEN] Output directory must be separate from the source model folder.')
            return None
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    report=dict(
        status='INCOMPLETE',
        failed_at=datetime.datetime.now().astimezone().isoformat(),
        profile=profile_for_config(config),
        stage=_RUN_CONTEXT.get('stage','unknown'),
        error_type=type(exc).__name__,
        error=str(exc),
        traceback=traceback.format_exc(),
        config=config,
        context=dict(_RUN_CONTEXT),
    )
    if details:
        report.update(details)
    target=folder/filename
    target.write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
    _safe_print('[FAILURE REPORT]',str(target))
    return target

def run(config):
    """[REF R01; L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804); NBC105-2025 §9.3.2.4, printed p. 47; L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581); L301 Zareian & Medina 2010, doi:10.1016/j.compstruc.2009.08.001; L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108 (see the module tags for the use of each)]"""
    # [REF docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md]
    # Legacy assembly/material modules read these process-local variables.
    # Restore the caller's selections even on failure or nested sensitivity
    # runs. Native OpenSees is process-global: run cases serially per process.
    import os
    keys=('OPENSEES_RESEARCH_MATERIAL_BASIS','OPENSEES_STEELMPF_TRANSITION',
          'OPENSEES_COLUMN_CORE_CONFINEMENT','OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT',
          'OPENSEES_COLUMN_CORE_MODEL',
          'OPENSEES_RESEARCH_MATERIAL_OVERRIDES','OPENSEES_APPROVED_REINFORCEMENT_REGISTER',
          'OPENSEES_SUPPORT_CASE','OPENSEES_GRAVITY_PROFILE')
    prior={key:os.environ.get(key) for key in keys}
    _RUN_CONTEXT.clear()
    _RUN_CONTEXT.update(stage='configuration_validation',output_dir=str(config.get('output_dir','')))
    try:
        if config.get('sensitivity_parameter'):
            return _run_material_sensitivity(config)
        return _run(config)
    except Exception as exc:
        try:
            _write_failure_report(config.get('output_dir') or '.',config,exc)
        except OSError as report_error:
            _safe_print('[FAILURE REPORT ERROR]',repr(report_error))
        raise
    finally:
        for key,value in prior.items():
            if value is None:
                os.environ.pop(key,None)
            else:
                os.environ[key]=value


def _run_material_sensitivity(config):
    """Run a serial one-factor sweep, preserving a comparison row per completed case."""
    from components.nonlinear_time_history.research_building_materials import (
        validate_material_overrides,
    )
    from components.shared.response_recorders import write_rows

    parameter = str(config['sensitivity_parameter'])
    base_overrides = validate_material_overrides(config.get('material_overrides', {}))
    values = config.get('sensitivity_values')
    if not isinstance(values, list) or not 2 <= len(values) <= 12:
        raise ValueError('sensitivity_values must contain 2 through 12 numeric candidate values')
    candidates = []
    for raw in values:
        candidate = validate_material_overrides({parameter: raw})[parameter]
        if candidate in candidates:
            raise ValueError('sensitivity_values must not contain duplicates')
        candidates.append(candidate)

    source, output = validate_output_separation(
        config['model_folder'], config['output_dir'])
    output.mkdir(parents=True, exist_ok=True)
    if parameter.startswith(('frame.', 'beam.', 'column.', 'wall.')) and not config.get('nonlinear_walls'):
        raise ValueError('Frame and wall sensitivity requires the nonlinear E-SFI-MVLEM-3D material profile.')

    # [REF R01 PEER 2015/12 B.3; docs/source/components/nonlinear_time_history/material_source_sets.py.md]
    # Candidate sweeps NEVER acquire a paper citation simply because the
    # baseline material was literature-derived. Distinguish source values,
    # transferred values, model assumptions and deliberately varied inputs.
    from components.nonlinear_time_history.material_source_sets import (
        WALL_KEYS,baseline_values,source_table,
    )
    from components.nonlinear_time_history.research_building_materials import (
        FRAME_OVERRIDE_TARGETS,
    )
    material_basis=config.get('material_basis','PUBLISHED_REFERENCE')
    material_transition=config.get('steelmpf_transition','OPENSEES_DOCUMENTED')
    frame_parameter = ('frame.' + parameter.split('.', 1)[1]
                       if parameter.startswith(('beam.', 'column.')) else parameter)
    baseline=baseline_values(material_basis,material_transition).get(frame_parameter)
    if frame_parameter != parameter:
        baseline=base_overrides.get(parameter, base_overrides.get(frame_parameter, baseline))
    parsed=source_table(material_basis)
    if parameter.startswith('wall.'):
        shorthand=parameter.split('.',1)[1]
        canonical=WALL_KEYS.get(shorthand)
        paper_parameter=canonical[1] if canonical else None
        family='Wall concrete (ConcreteCM)' if canonical and canonical[0]=='c' else (
            'Reinforcing steel (SteelMPF)' if canonical and canonical[0]=='s'
            else 'FSAM panel')
    elif frame_parameter.startswith('frame.'):
        paper_parameter=FRAME_OVERRIDE_TARGETS.get(frame_parameter)
        family='Frame concrete (Concrete01)' if paper_parameter and (
            'fc' in paper_parameter or 'eps' in paper_parameter) else (
                'Frame rebar (Steel02)' if paper_parameter else 'Frame reinforcement layout')
    else:
        paper_parameter=parameter
        family='Ordinary SHS brace (Steel01)'
    matches=[row for row in parsed if row.get('parameter')==paper_parameter
             and (row.get('family')==family or row.get('family')=='All')]
    provenance=dict(parameter=parameter,material_basis=material_basis,
        source_card='PEER Report 2015/12 Appendix B.3'
                    if material_basis=='PEER_2015_12_SINGLE_SOURCE'
                    else material_basis,
        baseline=baseline,source_parameter=paper_parameter,
        source_rows=matches,
        source_value_status=('SOURCE_CARD_VALUE_OR_TRANSFER' if any(
            row.get('status')=='FROM_SOURCE' for row in matches)
            else 'MODEL_ASSUMPTION_OR_NOT_IN_PAPER'),
        proposed_candidates=candidates,
        candidate_status='ANALYST_SELECTED_PARAMETER_SWEEP_NOT_PAPER_UNCERTAINTY',
        inference_limit=('The inspected source card pertains to a published specimen. '
            'No candidate is an experimentally verified bound for the user high-rise. '
            'Only the chosen parameter changes within this sweep; case/model '
            'fingerprints, orientation, input dt and gravity must still be compared.'))
    (output/'Sensitivity_Parameter_Provenance.json').write_text(
        json.dumps(provenance,indent=2),encoding='utf-8')
    _safe_print('[SENSITIVITY SOURCE]',parameter,provenance['source_value_status'],
          '| source row(s)',len(matches),flush=True)

    rows = []
    completed = []
    for index, value in enumerate(candidates, 1):
        case_name = f"Case_{index:02d}_{parameter.replace('.', '_')}_{value:g}"
        case_config = dict(config)
        case_config.pop('sensitivity_parameter', None)
        case_config.pop('sensitivity_values', None)
        case_config['material_overrides'] = {**base_overrides, parameter: value}
        case_config['output_dir'] = str(output / case_name)
        _safe_print(f'[MATERIAL SENSITIVITY] {index}/{len(candidates)} {parameter}={value:g}', flush=True)
        try:
            result = run(case_config)
        except Exception as exc:
            report = dict(
                status='INCOMPLETE',
                parameter=parameter,
                candidate_value=value,
                completed_cases=completed,
                failed_case=case_name,
                error_type=type(exc).__name__,
                error=str(exc),
                output_dir=str(output),
            )
            (output / 'Material_Sensitivity_Summary.json').write_text(
                json.dumps(report, indent=2), encoding='utf-8')
            raise

        states = result.items() if config.get('limit_state') == 'Both' else [
            (config.get('limit_state', 'ULS'), result)
        ]
        for state, state_result in states:
            for case in state_result.get('cases', []):
                row = {
                    'parameter': parameter,
                    'candidate_value': value,
                    'limit_state': state,
                    'orientation': case['orientation'],
                    'status': case['status'],
                    'physical_time_s': case['physical_time_s'],
                    'full_record_duration_s': case['full_record_duration_s'],
                    'peak_roof_UX_m': case['peak_roof_UX_m'],
                    'peak_roof_UY_m': case['peak_roof_UY_m'],
                    'terminal_roof_UX_m': case['terminal_roof_UX_m'],
                    'terminal_roof_UY_m': case['terminal_roof_UY_m'],
                    'residual_roof_UX_m': case['residual_roof_UX_m'],
                    'residual_roof_UY_m': case['residual_roof_UY_m'],
                    'max_story_drift_X': case['max_story_drift_X'],
                    'max_story_drift_Y': case['max_story_drift_Y'],
                    'max_floor_edge_drift_X': case['max_floor_edge_drift_X'],
                    'max_floor_edge_drift_Y': case['max_floor_edge_drift_Y'],
                    'peak_base_shear_X_kN': case['peak_base_shear_X_kN'],
                    'peak_base_shear_Y_kN': case['peak_base_shear_Y_kN'],
                    'peak_floor_relative_accel_X_m_s2': case['peak_floor_relative_accel_X_m_s2'],
                    'peak_floor_relative_accel_Y_m_s2': case['peak_floor_relative_accel_Y_m_s2'],
                    'case_output': str(output / case_name / state / case['orientation'])
                    if config.get('limit_state') == 'Both'
                    else str(output / case_name / case['orientation']),
                }
                rows.append(row)
        completed.append(dict(value=value, output_dir=str(output / case_name)))
        write_rows(output / 'Material_Sensitivity_Comparison.csv', rows)
        (output / 'Material_Sensitivity_Summary.json').write_text(
            json.dumps({
                'status': 'IN_PROGRESS' if index < len(candidates) else 'COMPLETED',
                'parameter': parameter,
                'candidate_values': candidates,
                'completed_cases': completed,
                'comparison_csv': 'Material_Sensitivity_Comparison.csv',
                'provenance_file': 'Sensitivity_Parameter_Provenance.json',
                'baseline': baseline,
                'candidate_status': 'ANALYST_SELECTED_PARAMETER_SWEEP_NOT_PAPER_UNCERTAINTY',
                'interpretation': 'One-factor exploratory comparison only; no candidate is selected as an optimum or design-approved.',
            }, indent=2), encoding='utf-8')

    return {
        'status': 'COMPLETED',
        'parameter': parameter,
        'candidate_values': candidates,
        'completed_cases': completed,
        'comparison_csv': str(output / 'Material_Sensitivity_Comparison.csv'),
        'provenance_file': str(output / 'Sensitivity_Parameter_Provenance.json'),
    }

def _diagnostic_suspect_tags(config):
    """Validate optional focused tags using the shared exact element identity contract.

    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    An empty list disables focused snapshots; never coerce fractional or boolean tags.
    """
    from components.nonlinear_time_history.failure_evidence import _focus_tags
    suspect_tags=config.get('diagnostic_suspect_tags',[])
    if not isinstance(suspect_tags,list) or len(suspect_tags)>16:
        raise ValueError('diagnostic_suspect_tags must be a list of <=16 element tags')
    return _focus_tags(suspect_tags) if suspect_tags else []


def _publish_trial_case_recorders(case, result, recorder_files, ops, frame_count):
    """Publish a final local-force snapshot, recorder index, and case summary.

    The snapshot uses six native local components per end in kN and kN m.
    Elements without a twelve-component response remain listed as unavailable.
    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    """
    from components.inputs.output_contract import atomic_json, stage_new_report_bundle
    from components.shared.file_hashing import sha256_file
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE, write_recorder_index, write_rows

    final_time = ops.getTime()
    if not math.isclose(final_time, result['completion_gate']['achieved_time_s'],
                        rel_tol=0.0, abs_tol=1e-7):
        raise ValueError('The final frame-action clock differs from the last accepted history time')
    components = ('N_kN', 'Vy_kN', 'Vz_kN', 'T_kNm', 'My_kNm', 'Mz_kNm')
    action_rows, unavailable = [], []
    for tag in range(FRAME_SOLVER_TAG_BASE, FRAME_SOLVER_TAG_BASE + frame_count):
        force = ops.eleResponse(tag, 'localForce')
        if force is None or len(force) != 12:
            unavailable.append(tag)
            continue
        if not all(math.isfinite(value) for value in force):
            raise ValueError(f'Nonfinite final frame actions for element {tag}')
        for end, values in (('I', force[:6]), ('J', force[6:])):
            row = dict(element_tag=tag, end=end, time_s=final_time)
            row.update(zip(components, values))
            row['scope'] = result['scope']
            action_rows.append(row)

    snapshot = 'Concurrent_Final_Frame_Actions.csv'
    index_name, summary_name = 'Response_Recorder_Index.json', 'Case_Summary.json'
    names = (snapshot, index_name, summary_name) if action_rows else (index_name, summary_name)
    files = list(recorder_files)
    artifacts = dict(result.get('response_artifacts_sha256', {}))
    with stage_new_report_bundle(case, names) as (output, staged):
        for name, _ in files:
            if not (output / name).is_file():
                raise FileNotFoundError(f'Cannot index a missing trial recorder: {name}')
        if action_rows:
            path = write_rows(staged / snapshot, action_rows)
            artifacts[snapshot] = sha256_file(path)
            files.append((snapshot, ['final-time local frame end axial/shear/torsion/moments']))
        write_recorder_index(
            staged, 'nonlinear_time_history', files,
            notes=[
                'Support reactions and base shear are incremental relative to the gravity-frozen state.',
                'The base-shear/roof-displacement file preserves synchronized accepted states and can be plotted as a hysteresis history.',
                'Selected member channels are controlled by tracked_frame_tag and tracked_element_tags; confirm each selected device local axis aligns with its member axis.',
                'Final frame actions describe a single saved state. See Case_Summary.json for tags without the required native channels.',
            ],
        )
        published = dict(result, response_artifacts_sha256=artifacts, final_frame_actions=dict(
            time_s=final_time, recorded_frame_count=len(action_rows) // 2,
            unavailable_frame_tags=unavailable,
        ))
        atomic_json(staged / summary_name, published)
    return published


def _run(config):
    _set_run_stage('configuration_validation',output_dir=str(config.get('output_dir','')))
    wall_probe = config.get("diagnostic_wall_probe") is True
    if wall_probe:
        from components.nonlinear_time_history.soil_c_physics_preflight import validate_wall_probe_config

        validate_wall_probe_config(config)
    suspect_tags=_diagnostic_suspect_tags(config)
    focused=config.get('diagnostic_first_step_wall',False)
    if type(focused) is not bool:
        raise ValueError('diagnostic_first_step_wall must be a boolean')
    focus_tags=[]
    if focused:
        from components.nonlinear_time_history.first_step_transition import (
            diagnostic_focus_tags, capture_transition, compare_first_step_stages,
            require_accepted_focused_step)
        focus_tags=diagnostic_focus_tags(config)
    if config.get('limit_state')=='Both':
        base=Path(config['output_dir']);base.mkdir(parents=True,exist_ok=True);results={}
        for state in ('ULS','SLS'):
            _safe_print('[RESEARCH STATE START]',state,flush=True)
            results[state]=run(dict(config,limit_state=state,output_dir=str(base/state)))
            (base/'Research_Batch_Summary_V161.json').write_text(json.dumps(results,indent=2),encoding='utf8')
        return results
    transient_system=config.get('transient_system','UmfPack')
    if transient_system not in TRANSIENT_SYSTEMS:
        raise ValueError('transient_system must be one of: '+', '.join(TRANSIENT_SYSTEMS))
    gravity_system=config.get('gravity_system','UmfPack')
    if gravity_system not in TRANSIENT_SYSTEMS:
        raise ValueError('gravity_system must be one of: '+', '.join(TRANSIENT_SYSTEMS))
    excitation=str(config.get('diagnostic_excitation','XY')).upper()
    if excitation not in ('XY','X','Y','ZERO'):
        raise ValueError('diagnostic_excitation must be XY, X, Y or ZERO')
    if config.get('diagnostic_zero_damping') and config.get('diagnostic_mass_damping'):
        raise ValueError('Select only one diagnostic damping override')
    from components.nonlinear_time_history.runner_and_gui import RECOVERY_STRATEGIES
    recovery_strategy=config.get('recovery_strategy','EARLY_ALTERNATIVES')
    if recovery_strategy not in RECOVERY_STRATEGIES:
        raise ValueError('recovery_strategy must be one of ' + ', '.join(RECOVERY_STRATEGIES))
    convergence_tol,convergence_iters,final_relaxed_tol=validate_convergence_settings(config)
    convergence_test, active_tol = exploratory_convergence_test(config)
    if recovery_strategy == 'SMART_ANALYZE' and final_relaxed_tol is not None:
        raise ValueError('SMART_ANALYZE uses the selected convergence tolerance for every retry')
    # Freeze resolved defaults in the actual RunConfig for reproducibility.
    config=dict(config,convergence_tolerance=convergence_tol,
                transient_max_iterations=convergence_iters,
                final_relaxed_tolerance=final_relaxed_tol,
                active_convergence_test=convergence_test, active_convergence_tolerance=active_tol)
    _safe_print('[NLTHA CONVERGENCE]',f'{convergence_test}={active_tol:g}',
                f'max_iterations={convergence_iters}',f'final_fallback={final_relaxed_tol}',
                'research-only; not a force-equilibrium or design acceptance criterion')
    max_subdivision_depth=config.get('max_subdivision_depth',5)
    if isinstance(max_subdivision_depth,bool) or not isinstance(max_subdivision_depth,int) or not 0<=max_subdivision_depth<=8:
        raise ValueError('max_subdivision_depth must be an integer from 0 through 8')
    _set_run_stage('loading_analysis_dependencies')
    from OpenSees_Complete_Export_V118 import build_complete_model
    from OpenSees_Input_Records_V130 import _read_peer_text_record
    from OpenSees_Nonlinear_Time_History_NBC105_V116 import (
        KRYLOV_LIMITS, KRYLOV_METHODS, _advance_nonlinear_interval, _configure_nonlinear_transient)
    from components.model import direct_script
    from OpenSees_Step13_Analysis_Basis_V115 import rayleigh_coefficients
    from OpenSees_Response_Checks_V132 import export_history_checks
    from components.shared.response_recorders import (
    append_base_shear, frame_solver_tag_catalog, prepare_member_sampler,
    support_resultants, write_base_shear_roof_curve,
        write_rows,
    )
    full_wall=bool(config.get('nonlinear_walls',False))
    if config.get('wall_boundary_manifest'):
        from components.shared.file_hashing import sha256_file
        digest=sha256_file(config['wall_boundary_manifest'])
        if config.get('expected_boundary_sha256') not in (None,digest):
            raise ValueError('Wall boundary map changed before execution')
        config=dict(config,expected_boundary_sha256=digest)
    thesis_intent=config.get('analysis_intent')=='THESIS_NLTHA'
    w42=config.get('diagnostic_w42',False)
    if type(w42) is not bool or (w42 and (thesis_intent or wall_probe or not full_wall or
            type(config.get('duration_s')) not in (int,float) or not 0 < config['duration_s'] < float('inf') or
            convergence_test!='NormDispIncr' or final_relaxed_tol is not None or
            config.get('wall_boundary_manifest') or config.get('component_history','off')!='off')):
        raise ValueError('diagnostic_w42 requires a bounded exploratory full-wall trial without other wall changes or component mapping')
    refine_from=config.get('diagnostic_refine_from_s')
    line_search_from=config.get('diagnostic_line_search_from_s')
    if line_search_from is not None and (
            not w42 or type(line_search_from) not in (int,float)
            or not 0 <= line_search_from < config['duration_s']
            or recovery_strategy != 'LINE_SEARCH_ON_SUBDIVISION'):
        raise ValueError('Primary line search requires a W42 trial, a start within the run and LINE_SEARCH_ON_SUBDIVISION')
    divisions=config.get('diagnostic_refine_divisions',2)
    if refine_from is None and 'diagnostic_refine_divisions' in config:
        raise ValueError('Provide diagnostic_refine_from_s for window refinement')
    if refine_from is not None:
        if (not w42 or type(refine_from) not in (int,float) or not 0 <= refine_from < config['duration_s']):
            raise ValueError('Refinement requires a W42 trial and a start within the run')
        _validate_window_divisions(divisions)
    # Explicit thesis-level job intent must not silently use elastic core walls,
    # nominal reference rebars, zero damping or a short diagnostic excitation.
    # These are necessary input gates only, NOT an approval of the FSAM model.
    if thesis_intent:
        if not config.get('soil_c_primary_nltha',False):
            raise ValueError('THESIS_NLTHA requires soil_c_primary_nltha=true')
        if not full_wall:
            raise ValueError('THESIS_NLTHA requires calibrated nonlinear core-wall elements')
        # Fail closed before constructing a domain: the current research
        # builder still defines PEER-web/M30 sensitivity FSAM and nominal
        # frame materials. A truthful materials banner is NOT calibration.
        from components.nonlinear_time_history.research_building_materials import (
            check_project_material_qualification)
        check_project_material_qualification(config)
        if not config.get('approved_frame_reinforcement_csv'):
            raise ValueError('THESIS_NLTHA requires source-reviewed frame reinforcement CSV')
        # Project has RCC core openings. Requiring an independently reviewed
        # manifest prevents a wall mesh from appearing valid merely because
        # there were no hole declarations to check.
        if not config.get('wall_openings_manifest'):
            raise ValueError('THESIS_NLTHA requires independently reviewed wall_openings_manifest')
        if excitation!='XY' or sorted(config.get('orientations',['XY','YX']))!=['XY','YX']:
            raise ValueError('THESIS_NLTHA requires simultaneous XY and YX in separate domains')
        if config.get('diagnostic_zero_damping') or config.get('diagnostic_mass_damping'):
            raise ValueError('THESIS_NLTHA cannot use a diagnostic damping override')
        if not config.get('nbc105_2025_design_evidence'):
            raise ValueError('THESIS_NLTHA requires independently reviewed modal and SeismoMatch evidence')
        # Independent SeismoMatch logs must prove BOTH component factors and
        # the original common factor. The applied OpenSees scale remains 1.0.
        from components.nonlinear_time_history.soil_c_physics_preflight import (
            evaluate_original_seismomatch_logs)
        evaluate_original_seismomatch_logs(
            config.get('seismomatch_original_pair_scale_evidence'))
        if not config.get('damping_reference_modes'):
            raise ValueError('THESIS_NLTHA requires two explicit damping reference modes')
        if config.get('rayleigh_device_exclusion_reviewed') is not True:
            raise ValueError('THESIS_NLTHA requires element/device Rayleigh damping exclusion audit')
        if config.get('duration_s'):
            raise ValueError('THESIS_NLTHA must use full record duration, not a diagnostic truncation')
    profile=profile_for_config(config)
    _RUN_CONTEXT.update(profile=profile,diagnostic_excitation=excitation,
                        transient_system=transient_system,gravity_system=gravity_system,
                        nonlinear_walls=full_wall,
                        diagnostic_zero_damping=bool(config.get('diagnostic_zero_damping')),
                        diagnostic_mass_damping=bool(config.get('diagnostic_mass_damping')))
    import os
    os.environ['OPENSEES_RESEARCH_MATERIAL_BASIS']=config.get('material_basis','PUBLISHED_REFERENCE')
    os.environ['OPENSEES_STEELMPF_TRANSITION']=config.get('steelmpf_transition','OPENSEES_DOCUMENTED')
    # [REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804); NBC 105:2025 Cl. 9.3.1.1, Annex A Cl. 4.3, printed pp. 45, 67–70]
    os.environ['OPENSEES_COLUMN_CORE_CONFINEMENT']=str(config.get(
        'column_core_confinement',os.environ.get('OPENSEES_COLUMN_CORE_CONFINEMENT','UNCONFINED')))
    # [REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804); NBC 105:2025 Annex A Cl. 4.1.3, printed pp. 61–64] beam hoops, off unless requested
    os.environ['OPENSEES_BEAM_CORE_CONFINEMENT']=str(config.get('beam_core_confinement',''))
    # [REF NBC105-2025 Annex A] calculated reinforcement design, off unless requested
    design_file=config.get('reinforcement_design')
    if design_file:
        from components.shared.file_hashing import sha256_file as _design_sha256
        if config.get('expected_reinforcement_sha256')!=_design_sha256(design_file):
            raise ValueError('The reinforcement design changed before execution')
    os.environ['OPENSEES_REINFORCEMENT_DESIGN']=str(design_file or '')
    os.environ['OPENSEES_COLUMN_CORE_MODEL']=str(config.get(
        'column_core_model',os.environ.get('OPENSEES_COLUMN_CORE_MODEL','Concrete01')))
    os.environ['OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT']=str(config.get(
        'column_confinement_ecu_coefficient',os.environ.get('OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT','0.6')))
    from components.nonlinear_time_history.research_building_materials import (
        brace_steel_parameters, validate_material_overrides,
    )
    material_overrides=validate_material_overrides(config.get('material_overrides',{}))
    frame_overrides = any(key.startswith(('frame.', 'beam.', 'column.')) for key in material_overrides)
    if not full_wall and (frame_overrides or any(key.startswith('wall.') for key in material_overrides)):
        raise ValueError('Frame and wall material overrides require nonlinear_walls=true.')
    os.environ['OPENSEES_RESEARCH_MATERIAL_OVERRIDES']=json.dumps(material_overrides)
    source,out=validate_output_separation(config['model_folder'],config['output_dir'])
    out.mkdir(parents=True,exist_ok=True)
    model=out/'isolated_model';model.mkdir(exist_ok=True)
    _set_run_stage('reading_records_and_model_inputs')
    # All OpenSees source files used by PHYSICAL_32 must travel together.
    # Previously omitted Element_Connectivity caused native 32-support
    # selection to fail in the isolated model. Never overwrite the source.
    from components.nonlinear_time_history.source_model_handoff import (
        ELEMENT_MAP_FILE, stage_existing_model_sources, literature_section_inventory,
        solver_reaction_support_tags)
    expected=config.get('expected_model_sha256')
    if expected:
        actual=hashlib.sha256((source/'OpenSees_Complete_Model_Data_V118.json').read_bytes()).hexdigest()
        if actual!=expected:
            raise ValueError('Selected model changed since job configuration; reselect and review model.')
    stage_hashes=stage_existing_model_sources(
        source,model,expected_fingerprints=config.get('expected_source_fingerprints'))
    if expected and stage_hashes['OpenSees_Complete_Model_Data_V118.json']!=expected:
        raise ValueError('Model identity changed during staging.')
    # An explicitly selected source register must be copied into the isolated model
    # and its SHA and reviewer kept with each case. Never auto-approve bar schedules.
    register=config.get('approved_frame_reinforcement_csv')
    if register:
        source_register=Path(register).resolve()
        if not source_register.is_file():
            raise FileNotFoundError(source_register)
        target_register=model/'Approved_ETABS_Frame_Reinforcement.csv'
        shutil.copy2(source_register,target_register)
        os.environ['OPENSEES_APPROVED_REINFORCEMENT_REGISTER']=str(target_register)
    else:
        os.environ.pop('OPENSEES_APPROVED_REINFORCEMENT_REGISTER',None)
    data=json.loads((model/'OpenSees_Complete_Model_Data_V118.json').read_text(encoding='utf-8-sig'));start=time.perf_counter();unit_factor={'g':GRAVITY_M_S2,'m/s2':1.};records=[]
    staged_config=json.loads((model/'OpenSees_Complete_Model_Config_V118.json').read_text(encoding='utf-8-sig'))
    from components.nonlinear_time_history import taylor_case
    taylor = taylor_case.preflight(model, config)
    if taylor:
        (out/'Taylor_FVD_Preflight.json').write_text(json.dumps(taylor,indent=2,allow_nan=False),encoding='utf-8')
    section_ledger=literature_section_inventory(data,staged_config)
    (out/'NLTHA_Literature_Section_Basis.json').write_text(
        json.dumps(section_ledger,indent=2,allow_nan=False),encoding='utf-8')
    (out/'NLTHA_Isolated_Model_Source_Hashes.json').write_text(
        json.dumps(stage_hashes,indent=2,allow_nan=False),encoding='utf-8')
    # Use the real PHYSICAL_32 foundation unless explicitly running an
    # alternate support sensitivity model. Do not inherit stale process env.
    from components.model.support_case_contract import PROJECT_PRIMARY_32, normalize_support_case
    requested=config.get('support_case')
    source_primary={str(tag) for tag in PROJECT_PRIMARY_32}.issubset(data.get('supports',{}))
    selected_support_case=(normalize_support_case(requested) if requested is not None
                           else 'PHYSICAL_32' if source_primary else None)
    if thesis_intent and selected_support_case!='PHYSICAL_32':
        raise ValueError('THESIS_NLTHA requires actual 32 physical foundations')
    if selected_support_case is not None:
        os.environ['OPENSEES_SUPPORT_CASE']=selected_support_case
    else:
        os.environ.pop('OPENSEES_SUPPORT_CASE',None)
    # Stage 01: audit source wall geometry before expensive gravity and transient solves.
    from components.nonlinear_time_history.wall_diagnostics import write_wall_audit
    write_wall_audit(data, out/'NLTHA_Wall_Geometry_Preflight.json')
    # Stage 03: compare declared ETABS wall openings against actual quad occupancy.
    # No manifest is not approval; the absence is made explicit in the results.
    from components.nonlinear_time_history.wall_topology import write_opening_report
    opening_manifest=config.get('wall_openings_manifest')
    if thesis_intent:
        from components.nonlinear_time_history.wall_topology import (
            verify_project_opening_manifest_required)
        verify_project_opening_manifest_required(config)
    if opening_manifest:
        opening_report=write_opening_report(
            data,opening_manifest,out/'NLTHA_Wall_Opening_Preflight.json',
            expected_sha256=config.get('expected_wall_openings_sha256'))
        if thesis_intent and opening_report['status']!='GEOMETRY_SCREEN_PASSED':
            raise ValueError(
                'THESIS_NLTHA wall openings require nonempty verified opening declarations')
    else:
        (out/'NLTHA_Wall_Opening_Preflight.json').write_text(json.dumps(dict(
            status='UNVERIFIED_NO_MANIFEST',
            warning='No independently checked ETABS opening schedule supplied'),indent=2),
            encoding='utf-8')
    write_rows(out/'Frame_Solver_Tag_Catalog.csv',frame_solver_tag_catalog(data['frames']))
    # Soil-C research suite is hash-bound to the verified 16 matched exports.
    # Requires opt-in, so unrelated pre-existing exploratory workflows are
    # not silently forced onto the Soil-C thesis record catalogue.
    suite_mode=bool(config.get('soil_c_primary_nltha',False))
    if suite_mode:
        from components.nonlinear_time_history.soil_c_physics_preflight import (
            audit_soil_c_analysis_config)
        source_config_gate=audit_soil_c_analysis_config(config)
        (out/'Soil_C_Thesis_Input_Basis.json').write_text(
            json.dumps(source_config_gate,indent=2,allow_nan=False),encoding='utf-8')
    source_pair_audit=None
    endpoint_policy=dict(status='AS_ORIGINALLY_EXPORTED',added_samples=0)
    if suite_mode:
        from components.nonlinear_time_history.soil_c_nltha_suite import (
            verify_runner_pair, reconcile_loma_runtime_pair)
        if config.get('source_records_already_scaled') is not True:
            raise ValueError('Soil-C thesis matched inputs require source_records_already_scaled=true')
        if float(config.get('scale',1.))!=1.:
            raise ValueError('Already matched Soil-C records must have OpenSees scale=1.0')
        if str(config.get('soil_type','C')).upper()!='C':
            raise ValueError('Soil-C primary suite cannot be relabeled as Soil D')
        source_pair_audit=verify_runner_pair(
            config['x_path'],config['y_path'],
            registered_event=config.get('earthquake_event'),
            gorkha_processing_approved=config.get('gorkha_processing_reviewed') is True,
            reviewer=config.get('engineering_reviewer'),
            loma_end_policy=config.get('loma_end_policy','reject'))

    source_hashes = ([source_pair_audit['source_sha256_A'], source_pair_audit['source_sha256_B']]
                     if suite_mode else [None, None])
    for key, digest in zip(('x_path', 'y_path'), source_hashes):
        values, step, units = _read_peer_text_record(config[key], expected_sha256=digest)
        records.append((np.asarray(values), step, units))

    if suite_mode:
        if source_pair_audit['event']=='Loma Prieta':
            records,endpoint_policy=reconcile_loma_runtime_pair(
                records, policy=config.get('loma_end_policy','reject'),
                reviewer=config.get('engineering_reviewer'))
        # Keep numeric arrays for existing OpenSees time-series use.
        records=[(np.asarray(values),dt,unit) for values,dt,unit in records]
        (out/'Soil_C_Matched_Source_Gate.json').write_text(json.dumps(dict(
            input_source=source_pair_audit,runtime_endpoint=endpoint_policy,
            source_model_requires_independent_material_verification=True),
            indent=2,allow_nan=False),encoding='utf-8')
    if config.get('record_start_s') and config.get('duration_s'):
        records=same_length(records,float(config['record_start_s'])+float(config['duration_s']))
    from components.nonlinear_time_history.thesis_quality import audit_ground_motion_pair
    input_quality=audit_ground_motion_pair(records,[config['x_path'],config['y_path']])
    if suite_mode:
        if [row['sha256'] for row in input_quality['records']] != source_hashes:
            raise ValueError('Registered Soil C source waveform changed after parsing')
        input_quality['reviewed_runtime_extension']=endpoint_policy
        input_quality['original_input_source_sha256']=source_hashes
    # Read the selected scale BEFORE computing the paired source fingerprint.
    # Previous versions referenced 'scale' before assignment here.
    scale=float(config.get('scale',1.))
    if not math.isfinite(scale) or scale<=0:
        raise ValueError('Scale must be finite and positive')
    # SeismoMatch outputs are ALREADY spectrum-matched. Their encoded
    # accelerations must not be scaled again. The Path factor remains the
    # acceleration UNIT conversion (g -> m/s2), and the applied pair scale is 1.
    # File names/headers establish processing provenance, not proof that
    # NBC 105 §9.3.2.2(c,d) scaling factors were within range/shared.
    from components.nonlinear_time_history.seismomatch_audit import (
        assess_preprocessed_sources, ground_motion_pair_fingerprint)
    matching_preflight=assess_preprocessed_sources(
        config['x_path'],config['y_path'],open_sees_scale=scale,
        declared_already_matched=config.get('source_records_already_scaled'))
    (out/'SeismoMatch_Source_Provenance.json').write_text(json.dumps(
        matching_preflight,indent=2,allow_nan=False),encoding='utf-8')
    matched_source=matching_preflight['both_headers_identify_matched_outputs']


    # Pair fingerprint is constant across XY/YX and binds the input files,
    # sampling, units and selected scale. This is NOT spectrum-match proof.
    record_pair_sha256=ground_motion_pair_fingerprint(
        source_sha256_a=input_quality['records'][0]['sha256'],
        source_sha256_b=input_quality['records'][1]['sha256'],
        dt_s=input_quality['records'][0]['dt_s'],
        source_units=[r['source_units'] for r in input_quality['records']],
        scale=scale,source_processing=matching_preflight['status'])
    (out/'NLTHA_Input_Quality.json').write_text(json.dumps(input_quality,indent=2,allow_nan=False),encoding='utf-8')
    _safe_print('[NLTHA INPUT QUALITY] finite records, matching sampling and file hashes verified',flush=True)
    if abs(records[0][1]-records[1][1])>1e-10 or len(records[0][0])!=len(records[1][0]):raise ValueError('Pair duration/digitization mismatch; reconcile records explicitly')
    record_end = (len(records[0][0]) - 1) * records[0][1]
    # Time in the results counts from this second of the record. The gate below still compares with the whole record.
    record_start = float(config.get('record_start_s') or 0.)
    if record_start and not config.get('duration_s'):
        raise ValueError('A later start needs a duration; it is a trial and never a full record')
    records = window_records(records, record_start)
    left = (len(records[0][0]) - 1) * records[0][1]
    end = left if not config.get("duration_s") else min(float(config["duration_s"]), left)
    if record_start:
        _safe_print(f'[RECORD PIECE] {record_start:g} s to {record_start + end:g} s of {record_end:g} s. Time zero in the results is {record_start:g} s of the record.', flush=True)
    if wall_probe and end >= record_end:
        raise ValueError("A wall probe must end before the full input record.")
    if w42 and end >= record_end - 1e-8:
        raise ValueError('The W42 sensitivity trial must end before the full input record')
    if convergence_test == 'EnergyIncr' and end >= record_end - 1e-8:
        raise ValueError('EnergyIncr diagnostic must end before the full input record')
    if end<=0:raise ValueError('Duration must be positive')
    dt=float(config.get('dt_s',.005))
    if not math.isfinite(dt) or dt<=0 or dt>min(.01,records[0][1]):raise ValueError('dt must be positive and no larger than record dt or 0.01 s')
    # Optional strict NBC 105:2025 metadata gate. Exploratory trials without
    # actual spectral evidence remain research diagnostics, NOT NBC passes.
    from components.nonlinear_time_history.nbc105_2025_audit import write_preflight
    nbc_evidence=config.get('nbc105_2025_design_evidence')
    if nbc_evidence is not None:
        write_preflight(out/'NBC105_2025_NLTHA_Input_Screen.json',nbc_evidence,
            record_dt_s=records[0][1],integration_dt_s=dt,
            # For pre-matched waveforms, this verifies the claimed ORIGINAL
            # lower factor, not an additional OpenSees Path multiplier.
            selected_scale=(min(float(nbc_evidence['factor_x']),
                                float(nbc_evidence['factor_y']))
                            if matched_source else scale),
            orientations=config.get('orientations',['XY','YX']))
    else:
        (out/'NBC105_2025_NLTHA_Input_Screen.json').write_text(json.dumps(dict(
            status=('NOT_APPLICABLE_ISOLATED_WALL_PROBE' if wall_probe
                    else 'NOT_EVALUATED_DESIGN_EVIDENCE_NOT_SUPPLIED'),
            scope='Research exploratory run only; spectral scaling, Tn90 and source selection unverified'
        ),indent=2),encoding='utf-8')
    brace=brace_steel_parameters(material_overrides)
    brace_fy=brace['fy_mpa']
    brace_b=brace['hardening_ratio']
    brace_e='source-section modulus' if brace['E_mpa'] is None else f'{brace["E_mpa"]:g} MPa'
    assumptions=dict(profile=profile,scope='EXPLORATORY_ASSUMED_MATERIALS_NOT_DESIGN_ACCEPTANCE',source_model_sha256=stage_hashes['OpenSees_Complete_Model_Data_V118.json'],frame_materials='Existing illustrative M35 / Fe550 RC templates; not source M45 project calibration',wall_materials='ELASTIC WALLS: source E/thickness; flexural factor ULS0.5 / SLS0.7 through plate modifier. Frame-nonlinear exploratory model; full FSAM wall trial failed and is not substituted silently.',braces='Fibre braces with camber that yield and buckle; see Buckling_Braces.json' if config.get('brace_model')=='BUCKLING' else f'hinged SHS objects: corotTruss / Steel01, source area, E={brace_e}, Fy={brace_fy:g} MPa, b={brace_b:g}; ordinary axial brace idealization only, no flexural buckling/fatigue/fracture and not a BRB core qualification',material_overrides=material_overrides,floors='Source geometry, IS16700 ULS0.25/SLS0.35 elastic slab bending and gross membrane stiffness',gravity='Assembled source preload and nodal masses retained',limitation='Exploratory response and runtime only. No NBC design acceptance, reinforcement or collapse assessment.',records=[dict(path=str(config[k]),source_units=r[2],unit_conversion=unit_factor[r[2]],motion_scale=scale,total_Path_factor=unit_factor[r[2]]*scale) for k,r in zip(('x_path','y_path'),records)])
    if full_wall:
        assumptions.update(frame_materials=('PEER 2015/12 Appendix B.3 concrete (fpcc, epcc) and same-card steel in Steel02; Concrete01 post-peak terms assumed; bar-layout templates remain assumptions' if config.get('material_basis')=='PEER_2015_12_SINGLE_SOURCE' else 'Literature unconfined Concrete01 + nominal Fe500 Steel02; existing bar-layout templates remain assumptions'),wall_materials='Nonlinear E_SFI_MVLEM_3D + ConcreteCM / SteelMPF / FSAM; exact selected parameters exported per property',material_basis=config.get('material_basis','PUBLISHED_REFERENCE'),steelmpf_transition_profile=config.get('steelmpf_transition','OPENSEES_DOCUMENTED'),limitation='Research material transfer and reinforcement templates, not experimental building calibration or NBC design acceptance')
        if frame_overrides:
            assumptions['frame_materials'] = (
                'Concrete01 and Steel02 with explicit research overrides. '
                'See Research_Material_Assignment_V161.json for applied frame sections.')
    if full_wall:
        import openseespy.opensees as _concrete_ops
        from components.nonlinear_time_history import concretecm_correction
        assumptions['wall_concrete_library']=concretecm_correction.prepare(
            _concrete_ops,config.get('concretecm_correction','REQUIRED'))
        _safe_print('[WALL CONCRETE]',assumptions['wall_concrete_library']['status'],flush=True)
    from Define_Section_V109 import RC_SECTION_CONFIG
    from components.nonlinear_time_history.designed_reinforcement import section_notes
    assumptions.update(section_notes(design_file,RC_SECTION_CONFIG))
    (out/'ASSUMPTIONS_NOT_DESIGN.json').write_text(json.dumps(assumptions,indent=2),encoding='utf-8');(out/'RunConfig.json').write_text(json.dumps(config,indent=2),encoding='utf-8');summary=[]
    for orientation in config.get('orientations',['XY','YX']):
        if orientation not in ('XY','YX'):raise ValueError('Orientation must be XY or YX')
        case=out/orientation;case.mkdir(exist_ok=True);_safe_print('[EXPLORATORY START]',orientation,'no calibration or design approval implied',flush=True)
        if focus_tags:
            focus_dir=case/'09_SOFTWARE_DIAGNOSTICS'/'NLTHA_FIRST_STEP'
            focus_dir.mkdir(parents=True,exist_ok=False)
            focus_files=[]
            def write_focus(stage):
                path=focus_dir/(stage+'.json')
                evidence=capture_transition(
                    ops,path,stage=stage,focus_tags=focus_tags,
                    source_model_sha256=stage_hashes['OpenSees_Complete_Model_Data_V118.json'])
                focus_files.append(path)
                compare_first_step_stages(
                    focus_files,focus_dir/'FIRST_STEP_TRANSITION_REVIEW.json')
                return evidence
        from components.model.load_case_purpose import require_seismic_profile, require_seismic_build_report
        os.environ['OPENSEES_GRAVITY_PROFILE']=require_seismic_profile(config.get('gravity_profile'))
        _set_run_stage('model_build_and_gravity',orientation=orientation,case_output_dir=str(case))
        runtime_element_map = case / ELEMENT_MAP_FILE
        boundary_options={}
        if w42:
            boundary_options['diagnostic_w42']=True
        if config.get('wall_boundary_manifest'):
            if not full_wall or config.get('analysis_intent')=='THESIS_NLTHA':
                raise ValueError('Boundary specimen transfer is restricted to full-wall research runs')
            boundary_options=dict(wall_boundary_manifest=config['wall_boundary_manifest'],
                                  expected_boundary_sha256=config.get('expected_boundary_sha256'))
        supplemental=config.get('supplemental_fvd') or {}
        supplemental_devices=supplemental.get('devices',[])
        if supplemental_devices:
            if thesis_intent:
                raise ValueError('Linked outrigger FVD runs are research scope; THESIS_NLTHA uses approved device overrides')
            if config.get('expected_model_sha256') is None:
                raise ValueError('Supplemental FVDs need expected_model_sha256')
            from components.nonlinear_time_history.damped_outrigger import install_devices
            removed_hosts=[]
        buckling_braces=[]
        if config.get('brace_model','YIELD_ONLY') not in ('YIELD_ONLY','BUCKLING'):
            raise ValueError('Unknown steel-brace model')
        def before_preload(domain,payload):
            if config.get('brace_model') != 'BUCKLING' and any(
                    'chs_basis' in f.get('properties', {}) for f in payload.get('frames', ()) if f.get('category') == 'BRACE'):
                raise ValueError('The pinned CHS model requires buckling braces before gravity.')
            if supplemental_devices:
                removed_hosts.extend(install_devices(domain,payload,supplemental_devices,supplemental['host_policy']))
            if config.get('brace_model')=='BUCKLING':
                from components.nonlinear_time_history.buckling_braces import install_buckling_braces
                buckling_braces.extend(install_buckling_braces(domain,payload,fy=brace['fy_kN_m2']))
        boundary_options['before_preload']=before_preload
        # Every command from here to the first step is also written as a plain OpenSeesPy script.
        # [REF docs/source/components/model/direct_script.py.md]
        direct_script.begin()
        assembled_report=build_complete_model(
            model, mode='nonlinear', preload=True,
            limit_state=config.get('limit_state','ULS'),
            research_profile=profile, gravity_system=gravity_system,
            element_map_output=runtime_element_map, **boundary_options)
        require_seismic_build_report(assembled_report)
        from components.inputs.output_contract import atomic_json
        if supplemental_devices:
            atomic_json(case/'Supplemental_FVD_Installation.json',dict(
                devices=supplemental_devices,host_policy=supplemental['host_policy'],
                removed_host_element_tags=removed_hosts,installed_before_gravity=True,
                scope='RESEARCH_NLTHA_NOT_ENGINEERING_ACCEPTANCE'))
        if config.get('brace_model')=='BUCKLING':
            from components.nonlinear_time_history.buckling_braces import MODEL as BRACE_MODEL, source_value
            atomic_json(case/'Buckling_Braces.json',dict(model=BRACE_MODEL,braces=buckling_braces,units='kN, m',
                limitation='No local wall buckling or fracture. Pinned ends; the connections are not designed.'))
        atomic_json(case/'NBC105_Annex_A_Walls.json', {
            'walls':assembled_report.get('nbc_wall_review'), 'basis':assembled_report.get('lintel_basis'),
            'w42_diagnostic': 'AREA:831 replaced in solver only. Source wall inventory retained. Lee transfer unverified.' if w42 else None,
            'coupling_beams':assembled_report.get('lintel_nbc105_5_5'), 'code_accepted':False})
        pier_forces=None
        peak_recorders=None
        if config.get('full_recorders'):
            import openseespy.opensees as _peak_ops
            from components.nonlinear_time_history.full_recorders import PeakRecorders
            peak_recorders=PeakRecorders(_peak_ops,case)
        if config.get('wall_coupling_checks'):
            import openseespy.opensees as _wall_ops
            from components.nonlinear_time_history.wall_coupling_checks import PierForces, attach
            attach(_wall_ops,data,json.loads(runtime_element_map.read_bytes()),case,
                   assembled_report.get('lintel_hinge_tags'),peak_recorders)
            pier_forces=PierForces(_wall_ops,data,assumptions['source_model_sha256'],
                                   json.loads(runtime_element_map.read_bytes()),case)
        full_recorders=None
        hinges=[]
        labels={}
        if w42:
            labels=assembled_report['diagnostic_w42_elements']
            hinges=[tag for tag,entry in labels.items() if entry['category']=='LINTEL_SHEAR_HINGE']
            if len(hinges)!=2:
                raise ValueError('Missing paired W42 hinges')
            atomic_json(case/'W42_Elements.json',labels)
        import openseespy.opensees as ops
        if focus_tags:
            write_focus('GRAVITY_FROZEN')
        if selected_support_case is not None:
            support_nodes=solver_reaction_support_tags(
                assembled_report,selected_support_case)
        else:
            raw=assembled_report.get('gravity_base_support_tags',[])
            support_nodes=sorted(set(int(tag) for tag in raw))
            if not support_nodes:
                raise ValueError('Assembled OpenSees report omitted actual gravity base support tags')
        (case/'NLTHA_Active_Foundation_Supports.json').write_text(
            json.dumps(dict(
                selected_case=selected_support_case or 'UNSPECIFIED_NONTHESIS_SOURCE',
                active_tags=support_nodes,active_count=len(support_nodes),
                original_export_point_count=len(data.get('supports',{})),
                source_76_not_independent_foundations=True,
                native_edge_mpc_transfer_verified=False,
                status='SOURCE_MODEL_ASSEMBLED_NOT_ETABS_EQUIVALENT'),
                indent=2,allow_nan=False),encoding='utf-8')
        frame_label = _frame_model_label(model, config['expected_reinforcement_sha256'] if design_file else None,
                                         full_wall, frame_overrides)
        base_reaction_reference=support_resultants(ops,support_nodes)
        member_histories=None
        steel_report=None
        live_tables={}
        if config.get('full_recorders'):
            from components.nonlinear_time_history import member_states
            from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
            from components.nonlinear_time_history.designed_reinforcement import REPORT as STEEL_REPORT
            from components.nonlinear_time_history.full_recorders import FullRecorders, LiveTable
            from components.nonlinear_time_history.wall_coupling_checks import shell_tags
            if (model/STEEL_REPORT).is_file():
                steel_report=json.loads((model/STEEL_REPORT).read_bytes())
                shutil.copy2(model/STEEL_REPORT,case/STEEL_REPORT)
            full_recorders=FullRecorders(
                ops,data,case,wall_tags=shell_tags(data,json.loads(runtime_element_map.read_bytes())),
                supports=support_nodes,devices=supplemental_devices,hinges=assembled_report.get('lintel_hinge_tags'),
                braces=buckling_braces,peaks=peak_recorders,
                bar_material=steel_report['bar_material_tag'] if steel_report else None,
                yield_strain=steel_report['steel_fy_MPa']/steel_report['steel_E_MPa'] if steel_report else None,
                steel_report=steel_report)
            if steel_report:
                members=member_states.inventory(
                    ops,case,frames={k:v for k,v in full_recorders.frames.items() if k!='BRACE'},walls=full_recorders.walls,
                    hinges=full_recorders.hinges.values(),devices=full_recorders.devices,braces=full_recorders.braces,
                    report=steel_report,frame_tag_base=FRAME_SOLVER_TAG_BASE,
                    frame_cores=config.get("requested_frame_cores"),
                    required=config.get('all_members_nonlinear',False),beam_axial=config.get('beam_axial_stiffness_ratio'))
                _safe_print('[NONLINEAR MEMBERS]',members['status'],
                            json.dumps({r['category']:r['nonlinear'] for r in members['members']}),flush=True)
            if config.get('member_histories'):
                from components.nonlinear_time_history.member_histories import MemberHistories
                member_histories=MemberHistories(
                    ops,case,frames=full_recorders.frames,walls=full_recorders.walls,
                    source={**full_recorders.source,**{v:k for k,v in full_recorders.shells.items()}},piers=pier_forces,
                    hinges=full_recorders.hinges)
        if full_wall:
            material_file=case/'Research_Material_Assignment_V161.json'
            shutil.copy2(model/'Research_Material_Assignment_V161.json',material_file)
            material_report=json.loads(material_file.read_text(encoding='utf-8'))
            if buckling_braces:
                material_report['brace_steel']=dict(material_report.get('brace_steel') or {},model=BRACE_MODEL,
                    details='Buckling_Braces.json',hardening_ratio=source_value('uriz2008.steel02.b'))
                if 'chs_basis' in buckling_braces[0]:
                    material_report['brace_steel'].update({key: buckling_braces[0][key] for key in
                        ('chs_basis', 'E_MPa', 'G_MPa', 'K', 'product_status')})
                material_file.write_text(json.dumps(material_report,indent=2),encoding='utf-8')
            if material_report.get('basis')!=config.get('material_basis','PUBLISHED_REFERENCE'):
                raise ValueError('Assembled material basis differs from requested literature source')
            if material_report.get('serialized_model_sha256')!=stage_hashes['OpenSees_Complete_Model_Data_V118.json']:
                raise ValueError('Material assignment refers to a different serialized model')
            if config.get('wall_boundary_manifest'):
                mapping=material_report.get('wall_boundary_mapping') or {}
                if mapping.get('manifest_sha256')!=config['expected_boundary_sha256']:
                    raise ValueError('Actual wall boundary assignment does not match selected manifest')
            (case/'Material_Model_Binding.json').write_text(json.dumps(dict(
                source_model_sha256=stage_hashes['OpenSees_Complete_Model_Data_V118.json'],
                model_config_sha256=stage_hashes['OpenSees_Complete_Model_Config_V118.json'],
                assignment_sha256=hashlib.sha256(material_file.read_bytes()).hexdigest(),
                basis=material_report['basis'],scope='RESEARCH_ASSIGNMENT_NOT_CALIBRATION',
                approval=False),indent=2),encoding='utf-8')
        groups=sorted(data['diaphragms'],key=lambda r:r['master_xyz'][2]);baseline={g['master_tag']:list(ops.nodeDisp(g['master_tag'])) for g in groups}
        _safe_print('[EXPLORATORY MODAL] Computing initial nonlinear modes with bounded coverage expansion; transient has not started',flush=True)
        _set_run_stage('modal_analysis',orientation=orientation,case_output_dir=str(case))
        from components.shared.eigen_solver import solve_eigen_until_coverage
        def audit_initial(values):
            periods=[2*math.pi/math.sqrt(v) for v in values]
            try:
                return _initial_nonlinear_mode_audit(
                    periods,ops.modalProperties('-return'),
                    model_sha256=assumptions['source_model_sha256'])
            except Exception as exc:
                return dict(status='NOT_VERIFIED',
                    model_sha256=assumptions['source_model_sha256'],
                    mode_count=len(periods),periods_s=periods,
                    model_period_T1_s=periods[0],
                    Tn90_X_s=None,Tn90_Y_s=None,ninety_percent_both_axes=False,
                    error=str(exc),acceptance='NO MASS-PARTICIPATION VERIFICATION')
        eigenvalues,initial_modes,coverage_history=solve_eigen_until_coverage(
            ops,audit_initial,initial=config.get('initial_modes',40),
            maximum=config.get('maximum_initial_modes',80))
        if focus_tags:
            write_focus('AFTER_EIGEN')
        periods=initial_modes['periods_s']
        initial_modes['coverage_attempts']=coverage_history
        (case/'Nonlinear_Initial_Modal_Audit.json').write_text(
            json.dumps(initial_modes,indent=2,allow_nan=False),encoding='utf-8')
        _safe_print('[NONLINEAR INITIAL MODAL]',
              'T1='+str(initial_modes.get('model_period_T1_s')),
              'Tn90_X='+str(initial_modes.get('Tn90_X_s')),
              'Tn90_Y='+str(initial_modes.get('Tn90_Y_s')),
              '90%-both='+str(initial_modes['ninety_percent_both_axes']),
              flush=True)
        if thesis_intent and not initial_modes['ninety_percent_both_axes']:
            raise RuntimeError(
                'THESIS_NLTHA 90% mass criterion not established on the initial '
                'nonlinear domain. Increase modes with reviewed memory budget.')
        # The last of 20 eigenmodes is NOT Tn90; cumulative effective mass
        # is now independently saved from the initial nonlinear domain.
        from components.nonlinear_time_history.thesis_quality import resolve_research_transient_step
        if thesis_intent and config.get('refine_research_dt',False):
            raise ValueError('Automatic research step refinement is not a production design setting')
        step_audit=resolve_research_transient_step(
            float(config.get('dt_s',.005)),records[0][1],initial_modes,
            refine=config.get('refine_research_dt',False))
        dt=step_audit['applied_dt_s']
        if refine_from is not None:
            step_audit.update(refine_from_s=refine_from,refined_window_dt_s=dt/divisions,
                              displacement_tolerance_scaling='min(1, accepted_or_trial_dt / applied_dt_s)^2')
        bound=step_audit['modal_bound_s']
        (case/'NLTHA_Resolved_Integration_Step.json').write_text(
            json.dumps(step_audit,indent=2,allow_nan=False),encoding='utf-8')
        _safe_print('[NLTHA STEP]', 'requested='+str(step_audit['requested_dt_s']),
                    'applied='+str(dt), 'modal_bound='+str(bound),flush=True)
        damping_modes=config.get('damping_reference_modes')
        if damping_modes is not None:
            from components.nonlinear_time_history.soil_c_physics_preflight import (
                assess_modal_damping_and_time_step)
            selected_audit=assess_modal_damping_and_time_step(
                config,periods,records[0][1])
            (case/'Soil_C_Selected_Modal_Damping_and_Time_Step.json').write_text(
                json.dumps(selected_audit,indent=2,allow_nan=False),encoding='utf-8')
            # Same physical modes for both orientations; define two zeta targets
            # instead of arbitrarily damping the first and 20th modes.
            mode_a,mode_b=selected_audit['damping_reference_modes_1_based']
            damping_periods=(periods[mode_a-1],periods[mode_b-1])
        else:
            if thesis_intent:
                raise ValueError('Thesis requires audited damping reference modes')
            damping_periods=(periods[0],periods[min(19,len(periods)-1)])
            (case/'Soil_C_Selected_Modal_Damping_and_Time_Step.json').write_text(
                json.dumps(dict(status='EXPLORATORY_UNREVIEWED_FIRST_LAST_MODE_DAMPING',
                    damping_reference_periods_s=damping_periods,
                    note='Exploratory only: first/20th damping can distort nonlinear higher modes'),
                    indent=2,allow_nan=False),encoding='utf-8')
        # [REF L046 PEER TBI 2017; LATBSDC 2020] inherent ratio default 0.025.
        # [REF NBC105-2025 §8.1.1, printed p. 42 (repo citation)] 0.05 only with the explicit
        # inherent_damping_five_percent flag. Pre-2026-11-07 runs used a fixed
        # 0.05: set inherent_damping_five_percent=true to reproduce them.
        from components.nonlinear_time_history.damping_regions import (
            apply_structural_rayleigh, modal_damping_ratios,
            resolve_inherent_damping_ratio)
        zeta=resolve_inherent_damping_ratio(config)
        alpha,beta=rayleigh_coefficients(*damping_periods,zeta)
        # Diagnostic overrides are preserved; mass-only damping uses the same
        # configured zeta at the first mode (was a fixed 0.05).
        if config.get('diagnostic_mass_damping'):alpha,beta=2*zeta*min(math.sqrt(v) for v in eigenvalues),0.
        if config.get('diagnostic_zero_damping'):alpha,beta=0.,0.
        _safe_print('[TRANSIENT PROBE]', 'excitation='+excitation, 'zero_damping='+str(bool(config.get('diagnostic_zero_damping'))), 'system='+transient_system, 'inherent_zeta='+format(zeta,'g'), flush=True)
        # [REF L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581); L301 Zareian & Medina 2010, doi:10.1016/j.compstruc.2009.08.001] Rayleigh only on frame,
        # core-wall and slab elements; FVD/BRB/brace trusses excluded. The
        # GLOBAL_LEGACY scope reproduces the previous ops.rayleigh call and is
        # kept for regression comparison only.
        excluded_tags=[*config.get('rayleigh_excluded_element_tags',[]),*(d['tag'] for d in supplemental_devices),
                       *(t for b in buckling_braces for t in b['elements'])]
        rayleigh_scope=str(config.get('rayleigh_scope','STRUCTURAL_REGION')).upper()
        if rayleigh_scope not in ('STRUCTURAL_REGION','GLOBAL_LEGACY'):
            raise ValueError('rayleigh_scope must be STRUCTURAL_REGION or GLOBAL_LEGACY')
        if thesis_intent and rayleigh_scope!='STRUCTURAL_REGION':
            raise ValueError('THESIS_NLTHA requires rayleigh_scope=STRUCTURAL_REGION')
        if rayleigh_scope=='GLOBAL_LEGACY':
            ops.rayleigh(alpha,0.,0.,beta)
            damping_audit=dict(method='global_rayleigh_legacy',alphaM_per_s=alpha,betaKcomm_s=beta)
        elif alpha==0. and beta==0.:
            damping_audit=dict(method='none_diagnostic_zero_damping')
        else:
            damping_audit=apply_structural_rayleigh(
                ops,alpha,beta,extra_excluded_tags=excluded_tags,
                # The assembly gives every slab shell of the building an elastic section (components/model/assembly.py).
                elastic_shells=[tag for tag in ops.getEleTags() if ops.eleType(tag) in ELASTIC_SHELLS])
        (case/'Rayleigh_Damping_Assignment.json').write_text(json.dumps(damping_audit,indent=2,allow_nan=False),encoding='utf-8')
        (case/'Initial_Modal_Damping.json').write_text(json.dumps(dict(
            eigenvalues=eigenvalues,periods_s=periods,alphaM=alpha,betaKcomm=beta,dt_screen_s=bound,
            inherent_damping_ratio=zeta,rayleigh_scope=rayleigh_scope,
            initial_modal_damping_ratios=modal_damping_ratios(alpha,beta,eigenvalues)),indent=2))
        _set_run_stage('transient_setup',orientation=orientation,case_output_dir=str(case))
        from components.nonlinear_time_history.nbc105_horizontal_input import (
            write_manifest,unit_and_scale)
        if focus_tags:
            write_focus('BEFORE_EXCITATION')
        input_manifest=write_manifest(
            case/'OpenSees_Bidirectional_Input_Commands.json',
            orientation=orientation,record_a=config['x_path'],record_b=config['y_path'],
            dt_s=records[0][1],units_a=records[0][2],units_b=records[1][2],
            pair_scale=scale,already_scaled=matched_source)
        # Diagnostic X/Y/ZERO runs remain independent failure-isolation probes,
        # NOT complete paired-code analyses. For the real case, X and Y each
        # receive one original source component, and YX interchanges them.
        for mapping,r in zip(input_manifest['commands'],
                             diagnostic_record_inputs(records,orientation,excitation)):
            values,step,units=r
            direction=mapping['dof']
            tag=mapping['path_series_tag']
            factor=unit_and_scale(units,scale,already_scaled=matched_source)
            if not math.isclose(factor,mapping['path_factor_m_s2'],rel_tol=1e-12):
                raise ValueError('Source unit/rotation mapping mismatch')
            ops.timeSeries('Path',tag,'-dt',step,'-values',*values.tolist(),'-factor',factor)
            ops.pattern('UniformExcitation',tag,direction,'-accel',tag)
        _configure_nonlinear_transient(ops,tolerance=active_tol,max_iterations=convergence_iters,
                                       convergence_test=convergence_test)
        configure_transient_system(ops,transient_system)
        diag={
            'evidence_output_path':str(case/'First_Step_Failure_Evidence.json'),
            'first_rejection_output_path':str(case/'First_Rejected_Interval.json'),
            'element_map_path':str(runtime_element_map),
            'capture_equation_correction':True,
            'rejected_steps_path':str(case/'Rejected_Steps.csv'),
            'suspect_tags':focus_tags or suspect_tags or None,
            'preserve_first_step_failure_evidence':bool(focus_tags),
            'efficient_recovery':True,
            'early_algorithm_fallback':recovery_strategy != 'BISECTION_FIRST',
            'krylov_before_line_search':recovery_strategy=='KRYLOV_FIRST',
            'report_recovery':True,
            'recovery_strategy':recovery_strategy,
            'max_subdivision_depth':max_subdivision_depth,
            'convergence_test':convergence_test,
            'convergence_tolerance':active_tol,
            'convergence_max_iterations':convergence_iters,
            'final_relaxed_tolerance':final_relaxed_tol,
        };rows=[];last=time.perf_counter();case_start=last
        on_reject=_damper_recovery(ops,diag,supplemental_devices,transient_system)
        if refine_from is not None:
            diag['newmark_reference_dt_s']=dt
        stories=[dict(node=g['master_tag'],story_name='Storey_'+str(g['storey_number']),height=g['master_xyz'][2]-(groups[i-1]['master_xyz'][2] if i else data['base_z_m'])) for i,g in enumerate(groups)]
        wall_tags=[100001+len(data['frames'])+i for i,e in enumerate(data['shells']) if e['category']=='SHEAR WALL']
        tracked_wall=int(config.get('tracked_wall_tag',wall_tags[0])) if wall_tags else None
        if w42 and tracked_wall not in ops.getEleTags():
            raise ValueError('Selected wall panel was replaced by W42 hinges')
        tracked=int(config.get('tracked_frame_tag',100001))
        if not 100001<=tracked<100001+len(data['frames']):raise ValueError('Tracked frame solver tag is outside the assembled frame range')
        requested_tags=config.get('tracked_element_tags',[])
        if not isinstance(requested_tags,list) or len(requested_tags)>32:
            raise ValueError('tracked_element_tags must be a list of no more than 32 frame solver tags')
        tracked_tags=sorted({tracked,*[int(tag) for tag in requested_tags]})
        if any(not 100001<=tag<100001+len(data['frames']) for tag in tracked_tags):
            raise ValueError('A selected tracked element tag is outside the assembled frame range')
        tracked_nodes={
            tag: [int(node) for node in data['frames'][tag-100001]['nodes']]
            for tag in tracked_tags
        }
        tracked_baseline={
            node: list(ops.nodeDisp(node))
            for nodes in tracked_nodes.values() for node in nodes
        }
        tracked_samplers={
            tag:prepare_member_sampler(ops,tag,tracked_nodes[tag],data['nodes'],tracked_baseline)
            for tag in tracked_tags}
        from components.nonlinear_time_history.ground_acceleration import (
            applied_ground_acceleration,relative_to_absolute_floor_acceleration)
        (case/'Ground_Acceleration_Recording_Method.json').write_text(json.dumps(dict(
            source="https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html",
            input_source_units=[r[2] for r in records],
            conversion_factor_by_unit=unit_factor,
            additional_spectral_scale=scale,
            orientation=orientation,excitation=excitation,
            source_record_end_time_s=record_end,
            note="Relative node acceleration + interpolated support acceleration = horizontal absolute floor acceleration for uniform support excitation only.",
            vertical_ground_motion_recorded=False,
            absolute_acceleration_not_applicable_to_multi_support_excitations=True
        ),indent=2),encoding='utf-8')
        from components.nonlinear_time_history.device_recording import (
            active_device_catalog,prepare_device_sampler,summarize_device_demands)
        active_devices=active_device_catalog(model,data['frames'])+supplemental_devices
        taylor_baseline=taylor_case.live_baseline(taylor,ops,assembled_report)
        component_mode=config.get('component_history','off')
        component_context=nullcontext()
        if component_mode!='off':
            from components.nonlinear_time_history import component_response
            component_targets=component_response.select_native_components(
                ops,data,staged_config.get('display_member_roles') or {},
                json.loads(runtime_element_map.read_bytes()),mode=component_mode,
                device_tags={device['tag'] for device in active_devices})
            component_context=component_response.record_components(case,ops,data,component_targets)
        device_samplers=[prepare_device_sampler(ops,d,data['nodes']) for d in active_devices]
        device_rows=[]
        tracked_element_rows=[]
        # [REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108; L300 Christopoulos & Filiatrault 2006] optional
        # relative energy balance (input, kinetic, Rayleigh, strain/hysteretic,
        # device, constant-gravity work). Opt-in because it loops over every
        # element at every accepted substep in Python.
        energy_recorder=None
        from components.nonlinear_time_history import member_energy
        coupling_parts=member_energy.coupling_parts(ops,full_recorders.hinges) if full_recorders is not None else {}
        member_kinds=member_energy.kinds(full_recorders,coupling_parts) if full_recorders is not None else None
        if config.get('energy_balance',False):
            from components.nonlinear_time_history.damping_regions import classify_elements
            from components.nonlinear_time_history.energy_balance import BaseMotionAudit, EnergyBalanceRecorder, work_groups
            energy_groups=classify_elements(
                ops,extra_excluded_tags=excluded_tags)
            def _ground(index):
                return lambda t:applied_ground_acceleration(
                    records,time_s=t,orientation=orientation,excitation=excitation,
                    additional_spectral_scale=scale)[index]
            energy_recorder=EnergyBalanceRecorder(
                ops,**work_groups(energy_groups, active_devices),
                ground_accel={1:_ground(0),2:_ground(1)},
                alpha_m=alpha,beta_k=beta,append_only_history=True,kinds=member_kinds)
        from components.nonlinear_time_history.full_record_gate import (
            verify_numeric_accepted_row)
        from components.nonlinear_time_history.step_performance import StepLog
        base_audit = (BaseMotionAudit(ops, data['base_z_m'], support_nodes)
                      if energy_recorder is not None and full_recorders is not None and config.get('base_motion_audit') else None)
        timing=dict(solver_and_recovery_s=0.,capture_s=0.,csv_s=0.,intervals=0,accepted_rows=0)
        def capture():
            capture_started=time.perf_counter()
            # rows[0] is the pre-excitation baseline, not a transient increment.
            # The recovery callback is invoked only after a committed clock check.
            if focus_tags and len(rows)==1:
                require_accepted_focused_step(write_focus('FIRST_ACCEPTED_STEP'))
            row={'time_s':ops.getTime()};previous=[0.]*6
            if w42:
                for tag in hinges:
                    row[f'W42_{tag}_slip_m']=float(ops.eleResponse(tag,'deformation')[0])
                    row[f'W42_{tag}_shear_kN']=float(ops.eleResponse(tag,'force')[8])
                row['step_dt_s']=row['time_s']-rows[-1]['time_s'] if rows else 0.
                row['step_failed_attempts_total']=diag.get('failed_attempts',0)
                row['step_iterations']=ops.testIter() if rows else 0
                row['step_test_norm']=ops.testNorm()[row['step_iterations']-1] if rows else 0.
                row['step_tolerance']=diag.get('accepted_test_tolerance',active_tol)
                # Raw solver RHS mixes translational and rotational equations.
                # Do not interpret it as an independent force balance in kN.
                row['step_rhs_norm_mixed_units']=math.hypot(*ops.printB('-ret')) if rows else 0.
            ground_xy=applied_ground_acceleration(
                records,time_s=row['time_s'],orientation=orientation,
                excitation=excitation,additional_spectral_scale=scale)
            row['ground_AccelX_m_s2']=ground_xy[0]
            row['ground_AccelY_m_s2']=ground_xy[1]
            for story,g in zip(stories,groups):
                u=[a-b for a,b in zip(ops.nodeDisp(g['master_tag']),baseline[g['master_tag']])];name=story['story_name']
                acceleration=list(ops.nodeAccel(g['master_tag']))
                if w42:
                    velocity=ops.nodeVel(g['master_tag'])
                    row[name+'_UX_velocity_m_s'],row[name+'_UY_velocity_m_s']=velocity[:2]
                for j,axis in enumerate(('X','Y','Z')):row[name+'_U'+axis+'_m']=u[j]
                row[name+'_UX_relative_accel_m_s2']=acceleration[0]
                row[name+'_UY_relative_accel_m_s2']=acceleration[1]
                absolute_xy=relative_to_absolute_floor_acceleration(
                    acceleration,ground_xy)
                row[name+'_UX_absolute_accel_m_s2']=absolute_xy[0]
                row[name+'_UY_absolute_accel_m_s2']=absolute_xy[1]
                for j,axis in enumerate(('X','Y','Z'),3):row[name+'_R'+axis+'_rad']=u[j]
                row[name+'_RZ_rad']=u[5]
                for j,axis in enumerate(('X','Y')):row[name+'_drift_'+axis]=(u[j]-previous[j])/story['height']
                previous=u
            append_base_shear(
                row,ops,support_nodes,base_reaction_reference)
            force=list(ops.eleResponse(tracked,'localForce'))
            section=list(ops.eleResponse(tracked,'section',1,'deformation'))
            if len(force)==12:
                row['selected_frame_N_kN']=force[0];row['selected_frame_My_kNm']=force[4];row['selected_frame_Mz_kNm']=force[5]
            if len(section)>=3:
                row['section_axial_strain']=section[0];row['section_kappa_z_1_per_m']=section[1];row['section_kappa_y_1_per_m']=section[2]
            if full_wall and tracked_wall is not None:
                for response,label in [('panel_strain','wall_panel_strain'),('panel_stress','wall_panel_stress_kN_m2')]:
                    values=list(ops.eleResponse(tracked_wall,'RCPanel',1,response))
                    for j,value in enumerate(values):row[label+'_'+str(j+1)]=value
                for response,label in [('ShearDef','wall_shear_deformation'),('Curvature','wall_curvature')]:
                    values=list(ops.eleResponse(tracked_wall,response))
                    for j,value in enumerate(values):row[label+'_'+str(j+1)]=value
            for element_tag in tracked_tags:
                response=tracked_samplers[element_tag]()
                forces=response['local_end_forces_kN_kNm']
                tracked_element_rows.append(dict(
                    time_s=row['time_s'],
                    element_tag=element_tag,
                    source_object=data['frames'][element_tag-100001]['object'],
                    category=data['frames'][element_tag-100001]['category'],
                    axial_extension_m=response['axial_extension_m'],
                    axial_force_kN=forces[0],
                    local_force_vector_json=json.dumps(forces,separators=(',',':')),
                ))
            sampled=[sample_device() for sample_device in device_samplers]
            device_rows.extend(sampled)
            # Check every accepted step immediately, not only after an entire
            # record has consumed hours of CPU time. A zero solver return
            # code does NOT imply every recorder response is finite.
            verify_numeric_accepted_row(row, row_index=len(rows))
            if component_accepted is not None:
                component_accepted(row['time_s'])
            if suspect_tags and config.get('analysis_intent','RESEARCH_DIAGNOSTIC')!='THESIS_NLTHA':
                from components.nonlinear_time_history.failure_evidence import snapshot_selected_state
                snapshot_selected_state(ops,
                    case/'Last_Accepted_Wall_State.json',
                    suspect_tags=suspect_tags,
                    stage="LAST_ACCEPTED_COMMITTED")
            # Both cuts read the same signed global end forces. Scope reuse to
            # this capture, even when recovery retries the same physical time.
            shared = {} if pier_forces is not None and full_recorders is not None else None
            if pier_forces is not None:
                pier_forces.sample(row['time_s'], shared=shared)
            if full_recorders is not None:
                # append_base_shear has just calculated the static reactions of this state.
                full_recorders.sample(row['time_s'],reactions_ready=True,shared=shared)
                if member_histories is not None:
                    member_histories.sample(row['time_s'])
                if sampled:
                    if 'devices' not in live_tables:
                        live_tables['devices']=LiveTable(case/'Device_Accepted_Step_History.csv')
                    live_tables['devices'].add(sampled)
            if energy_recorder is not None:
                if base_audit is not None:
                    base_row = base_audit.before(row['time_s'], ground_xy)
                # Last, because it replaces the static reactions by the Rayleigh part.
                if energy_recorder.rows:energy_recorder.step(row['time_s'])
                else:energy_recorder.start(row['time_s'])
                if full_recorders is not None:
                    if 'energy' not in live_tables:
                        live_tables['energy']=LiveTable(case/'Energy_Balance.csv')
                        live_tables['energy_kinds']=LiveTable(case/member_energy.KINDS)
                    if base_audit is not None:
                        if 'base_audit' not in live_tables:
                            live_tables['base_audit'] = LiveTable(case / 'Base_Motion_Audit.csv')
                        live_tables['base_audit'].add([base_audit.after(base_row, bool(alpha or beta))])
                    live_tables['energy'].add(energy_recorder.rows[-1:])
                    live_tables['energy_kinds'].add(energy_recorder.kind_rows[-1:])
            rows.append(row)
            timing["capture_s"]+=time.perf_counter()-capture_started
            timing["accepted_rows"]+=1
        def close_recorders():
            # One file that cannot be written must not cost a long run its other results.
            actions=[table.close for table in live_tables.values()]
            actions+=[member_histories.close] if member_histories is not None else []
            actions+=[pier_forces.save] if pier_forces is not None else []
            actions+=[full_recorders.close] if full_recorders is not None else []
            if full_recorders is not None and energy_recorder is not None:
                actions.append(lambda:member_energy.write(case,energy_recorder.member_energy(),member_kinds,full_recorders,coupling_parts))
            if steel_report and full_recorders is not None:
                actions.append(lambda:_safe_print('[MEMBER STATES]',json.dumps(member_states.write(case,steel_report)),flush=True))
                if member_histories is not None:
                    from components.nonlinear_time_history import material_states
                    actions.append(lambda:_safe_print('[MATERIAL STATES]',json.dumps(material_states.write(case,steel_report)),flush=True))
            for action in actions:
                try:
                    action()
                except (OSError,ValueError,KeyError) as recorder_error:
                    _safe_print('[RECORDER CLOSE ERROR]',repr(recorder_error),flush=True)
        history=case/'Building_Nonlinear_history.csv'
        _set_run_stage('transient_analysis',orientation=orientation,case_output_dir=str(case),
                       requested_duration_s=end,record_duration_s=record_end,
                       integration_step_s=dt,started_at=datetime.datetime.now().astimezone().isoformat())
        direct_script.finish(
            case/direct_script.NAME, dt=dt, end=end if record_start else record_end, tolerance=active_tol,
            title=f"{config.get('pair_id') or 'Record pair'}, {orientation}, {config.get('limit_state','ULS')}, model {assumptions['source_model_sha256'][:12]}",
            methods=[(KRYLOV_METHODS[name][0], limit) for name, limit in KRYLOV_LIMITS.items()],
            last=[*KRYLOV_METHODS.values(), (('NewtonLineSearch',), convergence_iters), (('Newton',), convergence_iters)],
            floors={s['story_name']: s['node'] for s in stories})
        from components.nonlinear_time_history.pilot_control import PilotControl
        with PilotControl(config.get("live_control_folder"), event=config.get("pair_id"), orientation=orientation) as control, \
             history.open('w',newline='',encoding='utf-8-sig') as stream, component_context as component_accepted:
            # Iterations and time of every accepted step. [REF docs/source/components/nonlinear_time_history/step_performance.py.md]
            accept = _capture_history_writer(stream, capture, rows, timing)
            step_log = live_tables['step_performance'] = StepLog(ops, case)
            accept = step_log.wrap(accept)
            try:
                while ops.getTime()<end-1e-10:
                    # Pause only between accepted intervals, outside the solver timer.
                    control.boundary("STEP", time_s=float(ops.getTime()), streams=(stream,), target_s=end)
                    tick = time.perf_counter()
                    overhead_before = timing['capture_s'] + timing['csv_s']
                    try:
                        interval=_window_step(ops.getTime(),end,dt,refine_from,divisions)
                        if line_search_from is not None:
                            # Use the first nominal interval at or after the requested
                            # time, preserving every grid point of the paired control.
                            diag['w42_primary_line_search']=ops.getTime() >= line_search_from-1e-10
                            if diag['w42_primary_line_search']:
                                diag.setdefault('w42_line_search_started_s',ops.getTime())
                        _advance_nonlinear_interval(ops,interval,max_depth=max_subdivision_depth,on_accept=accept,diagnostics=diag,
                                                    on_reject=on_reject)
                    finally:
                        overhead = timing['capture_s'] + timing['csv_s'] - overhead_before
                        timing['solver_and_recovery_s']+=max(0.,time.perf_counter()-tick-overhead)
                        timing['intervals']+=1
                    if time.perf_counter()-last>5:
                        last=time.perf_counter()
                        minimum_dt=diag.get('minimum_accepted_dt_s')
                        current=ops.getTime()
                        eta=(last-case_start)*max(0.,end-current)/current if current>0 else None
                        (case/'Transient_Performance.json').write_text(json.dumps(dict(timing,physical_time_s=current,target_time_s=end,estimated_remaining_s=eta),indent=2),encoding='utf-8')
                        _safe_print(
                            f'[EXPLORATORY PROGRESS] {orientation}: t={ops.getTime():.3f}/{end:.3f}s '
                            f'| wall={last-case_start:.1f}s | failed_attempts={diag.get("failed_attempts",0)} '
                            f'| bisections={diag.get("bisections",0)} '
                            f'| tol={active_tol:g} | relaxed_steps={diag.get("relaxed_tolerance_steps",0)} '
                            f'| min_accepted_dt={minimum_dt if minimum_dt is not None else "n/a"} '
                            f'| eta_s={eta:.1f} | solver_s={timing["solver_and_recovery_s"]:.2f} | capture_s={timing["capture_s"]:.2f} '
                            f'| test={convergence_test}',
                            flush=True)
            except Exception as exc:
                try:
                    close_recorders()
                    (case/'Transient_Performance.json').write_text(json.dumps(dict(
                        timing,status='INCOMPLETE',physical_time_s=rows[-1]['time_s'],
                        target_time_s=end,estimated_remaining_s=None),indent=2),encoding='utf-8')
                    _write_failure_report(
                        case,config,exc,filename='FAILED.json',
                        details=dict(orientation=orientation,time_s=ops.getTime(),
                                     elapsed_s=time.perf_counter()-case_start,
                                     accepted_history_rows=len(rows),
                                     solver_diagnostics=diag,analysis_scope=assumptions['scope']))
                except OSError as report_error:
                    _safe_print('[FAILURE REPORT ERROR]',repr(report_error))
                raise
        (case/'Transient_Performance.json').write_text(json.dumps(dict(timing,physical_time_s=ops.getTime(),target_time_s=end,estimated_remaining_s=0.),indent=2),encoding='utf-8')
        _set_run_stage('response_postprocessing',orientation=orientation,case_output_dir=str(case),
                       accepted_history_rows=len(rows),completed_time_s=ops.getTime())
        close_recorders()
        (case/'NBC105_Exploratory_Time_History_RunConfig_V138.json').write_text(json.dumps(dict(model_script='../isolated_model/OpenSees_Complete_Model_Data_V118.json',scope=assumptions['scope'])),encoding='utf-8')
        edge_peaks=export_history_checks(rows,stories,case,'EXPLORATORY_'+orientation,config.get('limit_state','ULS'),model_script=str(model/'OpenSees_Complete_Model_Data_V118.json'))
        base_curve_path=write_base_shear_roof_curve(
            case/('BaseShear_RoofDisplacement_'+orientation+'.csv'),
            rows,stories[-1]['story_name'])
        tracked_frame_curve=[]
        for row in rows:
            if 'selected_frame_My_kNm' in row and 'section_kappa_z_1_per_m' in row:
                tracked_frame_curve.append(dict(
                    time_s=row['time_s'],
                    selected_frame_N_kN=row.get('selected_frame_N_kN'),
                    selected_frame_My_kNm=row['selected_frame_My_kNm'],
                    section_axial_strain=row.get('section_axial_strain'),
                    section_kappa_z_1_per_m=row['section_kappa_z_1_per_m'],
                    section_kappa_y_1_per_m=row.get('section_kappa_y_1_per_m')))
        tracked_frame_path=None
        if tracked_frame_curve:
            tracked_frame_path=write_rows(
                case/'Tracked_Frame_Moment_Curvature.csv',
                tracked_frame_curve)
        tracked_wall_curve=[]
        wall_indexes=sorted({
            int(key.rsplit('_',1)[1])
            for key in rows[0]
            if key.startswith('wall_panel_strain_')
        })
        for row in rows:
            for index in wall_indexes:
                strain_key='wall_panel_strain_'+str(index)
                stress_key='wall_panel_stress_kN_m2_'+str(index)
                if strain_key in row and stress_key in row:
                    tracked_wall_curve.append(dict(
                        time_s=row['time_s'],panel_component=index,
                        strain=row[strain_key],
                        stress_kN_m2=row[stress_key]))
        tracked_wall_path=None
        if tracked_wall_curve:
            tracked_wall_path=write_rows(
                case/'Tracked_Wall_Stress_Strain.csv',tracked_wall_curve)
        tracked_element_path=write_rows(
            case/'Tracked_Element_Force_Displacement.csv',
            tracked_element_rows)
        energy_summary=None
        if energy_recorder is not None:
            energy_summary=energy_recorder.write(
                case,tolerance=float(config.get('energy_balance_tolerance',0.05)))
            _safe_print('[ENERGY BALANCE]',orientation,energy_summary['status'],
                  'max_relative_error='+format(energy_summary.get('max_relative_error',float('nan')),'.4g'),flush=True)
        if device_rows:
            write_rows(case/'Device_Accepted_Step_History.csv',device_rows)
            if taylor:
                write_rows(case/'Taylor_FVD_Demands.csv', taylor_case.demand_rows(taylor, device_rows, taylor_baseline))
            demands=summarize_device_demands(device_rows,device_catalog=active_devices)
            write_rows(case/'Device_Demand_Summary.csv',demands)
            (case/'Device_Demand_Summary.json').write_text(json.dumps(demands,indent=2,allow_nan=False),encoding='utf-8')
        recorder_files=[
            (history.name,[
                'accepted adaptive substep time','all-story Ux/Uy/Uz/Rx/Ry/Rz',
                'all-story relative UX/UY acceleration',
                'all-story drift X/Y','incremental support reactions',
                'signed base shear X/Y','tracked frame forces/section strains',
                'tracked E-SFI panel response']),
            (base_curve_path.name,[
                'time_s','roof_UX_m','roof_UY_m',
                'base_shear_X_kN','base_shear_Y_kN']),
        ]
        if tracked_frame_path:
            recorder_files.append((tracked_frame_path.name,[
                'selected frame My versus section curvature',
                'selected frame axial force and section axial strain']))
        if tracked_wall_path:
            recorder_files.append((tracked_wall_path.name,[
                'selected E-SFI wall panel stress-strain histories']))
        recorder_files.append((tracked_element_path.name,[
            'selected frame/brace/device tag axial force and gravity-relative projected axial extension',
            'local force vector retained as JSON in native OpenSees local-end ordering']))
        if full_recorders is not None:
            from components.nonlinear_time_history import full_recorders as recorder_set
            recorder_files.extend((name,['see Full_Recorder_Index.json for channels, tags and signs'])
                                  for name in (recorder_set.INDEX,recorder_set.STOREY_PEAKS,*full_recorders.writers))
        response_artifacts={}
        if w42:
            from components.nonlinear_time_history.coupling_beam_probe import _check_newmark
            audit=_check_newmark(rows,[s['story_name']+'_U'+axis for s in stories for axis in 'XY'])
            recorder_files[0][1].extend(['all-story absolute UX/UY acceleration and relative velocity',
                                         'W42 spring slips (m) and shear (kN)',
                                         'step duration, cumulative failures, iterations, test norm, tolerance and solver RHS norm'])
            _safe_print('[W42 ACCELERATION REVIEW]', audit['review'],
                        'first accepted time after retry (s)',audit['first_accepted_after_retry_s'])
            (case/'W42_Kinematics.json').write_text(json.dumps(audit,indent=2,allow_nan=False),encoding='utf-8')
            recorder_files.extend([('W42_Elements.json',['AREA:831 beam, Pinching4 and offset tags']),
                                   ('W42_Kinematics.json',['Newmark and ground acceleration consistency'])])
            response_artifacts.update({name:hashlib.sha256((case/name).read_bytes()).hexdigest()
                                       for name in ('W42_Elements.json','W42_Kinematics.json')})
        if component_mode!='off':
            from components.shared.file_hashing import sha256_file
            storey_path=component_response.write_storey_envelopes(case,stories,rows)
            curve=component_response.plot_component_curves(case,orientation)
            gravity_reference=case/'Support_Gravity_Reference.json'
            gravity_reference.write_text(json.dumps(dict(
                support_node_tags=support_nodes,gravity_state_resultants=base_reaction_reference,
            ),indent=2,allow_nan=False),encoding='utf-8')
            response_names=[component_response.HISTORY_FILE,component_response.COVERAGE_FILE,
                            component_response.ENVELOPE_FILE,storey_path.name,gravity_reference.name,
                            base_curve_path.name,'Device_Accepted_Step_History.csv','Device_Demand_Summary.csv']
            if curve:
                response_names.append(curve.name)
                recorder_files.append((curve.name,['synchronized force–displacement curves']))
            response_artifacts={name:sha256_file(case/name) for name in response_names if (case/name).is_file()}
            recorder_files.extend([
                (gravity_reference.name,['physical support tags and six gravity-frozen reaction components']),
                (component_response.HISTORY_FILE,['accepted frame end actions and paired section response',
                    'brace axial force/extension','wall panel bottom-edge resultants and edge translations']),
                (component_response.COVERAGE_FILE,['selected source objects and available channels']),
                (storey_path.name,['signed storey displacement and interstorey displacement/drift extrema']),
            ])
            if (case/component_response.ENVELOPE_FILE).is_file():
                recorder_files.append((component_response.ENVELOPE_FILE,['component extrema with accepted times']))
        if energy_summary is not None:
            recorder_files.append(('Energy_Balance.csv',[
                'relative input, kinetic, Rayleigh, strain/hysteretic, device and gravity work (kJ)',
                'balance error and relative error per accepted step']))
            if full_recorders is not None:
                recorder_files.append((member_energy.KINDS,['energy of beams, columns, walls, slabs, coupling beams, braces and dampers (kJ)']))
                recorder_files.append((member_energy.MEMBERS,['energy of every member at the end of the run (kJ)']))
        if device_rows:
            recorder_files.append(('Device_Accepted_Step_History.csv',
                ['active FVD/BRB basicForce or axialForce, relative displacement/velocity']))
            recorder_files.append(('Device_Demand_Summary.csv',
                ['peak device demand and signed work; not qualified energy/fatigue']))
        # Every reported criterion retains the staged-model scope.
        for file in list(case.glob('Drift_Check_*.csv'))+list(case.glob('Floor_Edge_Drift_*.csv')):
            with file.open(encoding='utf-8-sig',newline='') as stream:checks=list(csv.DictReader(stream))
            if checks:
                for check in checks:check['model_scope']=profile
                with file.open('w',encoding='utf-8-sig',newline='') as stream:
                    writer=csv.DictWriter(stream,fieldnames=list(checks[0]));writer.writeheader();writer.writerows(checks)
        nodes,edges=_deformed_geometry(ops,data,labels)
        deformation={str(n):list(ops.nodeDisp(int(n))) for n in nodes}
        (case/('Deformation_EXPLORATORY_'+orientation+'_V132.json')).write_text(json.dumps(dict(nodes=nodes,elements=edges,displacements=deformation,dof_availability=[True]*6,note='EXPLORATORY assumed literature materials; total final response at t='+str(ops.getTime())+' s. Not design acceptance.')),encoding='utf-8')
        roof=stories[-1]['story_name']
        # Stage 05: accept only finite, chronological histories through the
        # requested physical time; no automatic promotion to design approval.
        from components.nonlinear_time_history.full_record_gate import write_accepted_history_gate
        completion_gate=write_accepted_history_gate(case,rows,record_end,end)
        result=dict(
            completion_gate=completion_gate,
            orientation=orientation,
            # Case-matrix evidence fields are explicit, not inferred from folder names.
            pair_id=str(config.get('pair_id','UNSPECIFIED')),
            variant_id=str(config.get('variant_id','UNASSIGNED')),
            limit_state=config.get('limit_state','ULS'),
            record_sha256=record_pair_sha256,
            model_sha256=assumptions['source_model_sha256'],
            wall_concrete_library=assumptions.get('wall_concrete_library',{}).get('status'),
            wall_model='E_SFI_MVLEM_3D_W42_831_PINCHING4' if w42 else 'E_SFI_MVLEM_3D' if full_wall else 'ELASTIC',
            frame_model=frame_label,
            gravity_system=gravity_system,transient_system=transient_system,
            convergence_test=convergence_test, convergence_tolerance=active_tol,
            recovery_strategy=recovery_strategy,
            diagnostic_excitation=excitation,
            diagnostic_zero_damping=bool(config.get('diagnostic_zero_damping')),
            diagnostic_mass_damping=bool(config.get('diagnostic_mass_damping')),
            rayleigh_alphaM=alpha,rayleigh_betaKcomm=beta,inherent_damping_ratio=zeta,rayleigh_scope=rayleigh_scope,
            energy_balance_status=energy_summary['status'] if energy_summary else 'NOT_RECORDED',
            component_history_mode=component_mode,
            response_artifacts_sha256=response_artifacts,
            material_overrides=material_overrides,
            status='COMPLETED_TRUNCATED_TRIAL' if end<record_end else 'COMPLETED_EXPLORATORY_RECORD',
            physical_time_s=end,full_record_duration_s=record_end,record_start_s=record_start,
            elapsed_s=time.perf_counter()-case_start,
            peak_roof_UX_m=max(abs(r[roof+'_UX_m']) for r in rows),
            peak_roof_UY_m=max(abs(r[roof+'_UY_m']) for r in rows),
            terminal_roof_UX_m=rows[-1][roof+'_UX_m'],
            terminal_roof_UY_m=rows[-1][roof+'_UY_m'],
            residual_roof_UX_m=rows[-1][roof+'_UX_m'] if end>=record_end-1e-8 else None,
            residual_roof_UY_m=rows[-1][roof+'_UY_m'] if end>=record_end-1e-8 else None,
            max_story_drift_X=max(abs(r[s['story_name']+'_drift_X']) for r in rows for s in stories),
            max_story_drift_Y=max(abs(r[s['story_name']+'_drift_Y']) for r in rows for s in stories),
            max_floor_edge_drift_X=edge_peaks.get('X'),
            max_floor_edge_drift_Y=edge_peaks.get('Y'),
            peak_base_shear_X_kN=max(abs(r['base_shear_X_kN']) for r in rows),
            peak_base_shear_Y_kN=max(abs(r['base_shear_Y_kN']) for r in rows),
            peak_floor_relative_accel_X_m_s2=max(
                abs(r[s['story_name']+'_UX_relative_accel_m_s2']) for r in rows for s in stories),
            peak_floor_relative_accel_Y_m_s2=max(
                abs(r[s['story_name']+'_UY_relative_accel_m_s2']) for r in rows for s in stories),
            peak_roof_torsion_rad=max(abs(r[roof+'_RZ_rad']) for r in rows),
            periods_inspected_s=periods,
            initial_damping_ratios=[alpha/(2*math.sqrt(v))+beta*math.sqrt(v)/2 for v in eigenvalues],
            diagnostics=diag,scope=assumptions['scope'])
        from OpenSees_Building_Response_V144 import plot_response
        plot_response(history,case,tracked)
        if w42:
            result['w42_acceleration_review']=audit
        result = _publish_trial_case_recorders(case, result, recorder_files, ops, len(data['frames']))
        summary.append(result)
        _safe_print('[EXPLORATORY COMPLETE]', json.dumps(result), flush=True)
        ops.wipe()
    from components.inputs.output_contract import atomic_json
    from components.nonlinear_time_history.thesis_quality import write_quality_report
    write_quality_report(out,summary)
    result = dict(cases=summary, elapsed_s=time.perf_counter()-start, scope=assumptions['scope'])
    atomic_json(out / 'Exploratory_Summary.json', result)
    _set_run_stage('completed', output_dir=str(out))
    return result

def _read_recovery_history(history, roof):
    """Read one finite, rectangular history with the model's roof channels."""
    from components.nonlinear_time_history.full_record_gate import verify_numeric_accepted_row

    rows = []
    with history.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if not all(header) or len(set(header)) != len(header):
            raise ValueError('Saved history has blank or duplicate columns')
        required = {'time_s', roof + '_UX_m', roof + '_UY_m'}
        if not required.issubset(header):
            raise ValueError('Saved history is missing time or model roof response columns')
        for index, values in enumerate(reader, start=1):
            if len(values) != len(header):
                raise ValueError(f'Saved history row {index} does not match its header')
            row = dict(zip(header, values))
            verify_numeric_accepted_row(row, row_index=index)
            rows.append({name: float(value) for name, value in row.items()})
    if not rows:
        raise ValueError('Saved history has no recorded rows')
    if rows[0]['time_s'] < 0 or any(b['time_s'] <= a['time_s'] for a, b in zip(rows, rows[1:])):
        raise ValueError('History times must be nonnegative and strictly increase')
    return rows


def _stage_recovered_case(history, case, figures, *, roof, scope, requested, tracked):
    """Stage the exact copied history, summaries in SI units, and derived figures."""
    from matplotlib.figure import Figure
    from OpenSees_Building_Response_V144 import plot_response
    from components.inputs.output_contract import atomic_json
    from components.shared.file_hashing import sha256_file

    orientation = case.name
    case.mkdir(parents=True)
    figures.mkdir(parents=True, exist_ok=True)
    snapshot = case / history.name
    shutil.copyfile(history, snapshot)
    history_sha = sha256_file(snapshot)
    if sha256_file(history) != history_sha:
        raise ValueError(f'{orientation} saved history changed while being copied')
    rows = _read_recovery_history(snapshot, roof)
    time_s = [row['time_s'] for row in rows]
    result = dict(
        orientation=orientation, status='RECOVERED_SAVED_HISTORY_REPORT',
        recorded_time_s=time_s[-1], requested_trial_duration_s=requested,
        requested_trial_reached=bool(requested and time_s[-1] >= requested - 1e-8),
        accepted_rows=len(rows), source_history_sha256=history_sha,
        peak_roof_UX_m=max(abs(row[roof + '_UX_m']) for row in rows),
        peak_roof_UY_m=max(abs(row[roof + '_UY_m']) for row in rows), scope=scope,
        note='Postprocessing of saved states only. Original process exit, solver diagnostics, '
             'full-record completion, calibration and design acceptance remain unverified by recovery.',
    )
    plot_response(snapshot, figures, tracked, roof=roof + '_UX_m')
    fig = Figure(figsize=(11, 6), layout='constrained')
    for axis, ax in zip(('X', 'Y'), fig.subplots(2, 1)):
        ax.plot(time_s, [row[f'{roof}_U{axis}_m'] * 1000 for row in rows])
        ax.set(xlabel='Time (s)', ylabel=f'Roof U{axis} (mm)',
               title=f'Recovered {orientation} saved trial')
        ax.grid(alpha=0.25)
    fig.savefig(figures / 'Recovered_Roof_History.png', dpi=150)
    atomic_json(case / 'Case_Summary.json', result)
    return result


def recover_saved_report(folder, output_dir=None, *, project=None):
    """Recover saved CSV evidence without executing the solver.

    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    Supply a selected project for a new source-only diagnostics case, or a
    fresh explicit directory for the historical flat layout.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, create_case_run, record_case_status
    from components.inputs.output_layout import existing_export_root, owned_run_destination
    from components.shared.file_hashing import sha256_file

    if (output_dir is None) == (project is None):
        raise ValueError('Choose a project or a fresh explicit recovery directory')
    source = require_unlinked_export_path(folder).resolve()
    case_id = 'SAVED_TRIAL_RECOVERY'
    if project is not None:
        project = existing_export_root(project)
        destination = owned_run_destination(project, 'SOFTWARE_DIAGNOSTICS', 'SOURCE_ONLY') / case_id
    else:
        destination = require_unlinked_export_path(output_dir).resolve()
    if destination == source or source in destination.parents:
        raise ValueError('Recovery output must be outside the original run folder')

    inputs = {}
    input_hashes = {}
    for name in ('RunConfig.json', 'ASSUMPTIONS_NOT_DESIGN.json',
                 'isolated_model/OpenSees_Complete_Model_Data_V118.json'):
        content = require_unlinked_export_path(source / name).read_bytes()
        input_hashes[name] = hashlib.sha256(content).hexdigest()
        inputs[name] = json.loads(content.decode('utf-8-sig'))
    config = inputs['RunConfig.json']
    assumptions = inputs['ASSUMPTIONS_NOT_DESIGN.json']
    model = inputs['isolated_model/OpenSees_Complete_Model_Data_V118.json']
    orientations = config.get('orientations', ['XY', 'YX'])
    if (not isinstance(orientations, list) or not orientations
            or any(value not in ('XY', 'YX') for value in orientations)
            or len(set(orientations)) != len(orientations)):
        raise ValueError('Recovery requires distinct XY or YX orientations in RunConfig.json')
    selected_duration = config.get('duration_s')
    requested = float(selected_duration or 0)
    if isinstance(selected_duration, bool) or not math.isfinite(requested) or requested < 0:
        raise ValueError('Saved requested trial duration must be finite and nonnegative')
    highest = max(model['diaphragms'], key=lambda group: group['master_xyz'][2])
    roof = f"Storey_{highest['storey_number']}"
    histories = [require_unlinked_export_path(source / orientation / 'Building_Nonlinear_history.csv')
                 for orientation in orientations]
    available = [history for history in histories if history.is_file()]
    if not available:
        raise ValueError('No configured orientation has a saved history')

    run_dir = None
    if project is not None:
        run_dir = create_case_run(project, 'SOFTWARE_DIAGNOSTICS', case_id, state='SOURCE_ONLY',
                                  source_script_sha256=sha256_file(recover_saved_report.__code__.co_filename))
        results = run_dir / '02_RESULTS'
        record_case_status(run_dir, 'RUNNING', message='Recovering reports from saved history.')
    else:
        results = destination
        results.mkdir(parents=True, exist_ok=False)

    try:
        with TemporaryDirectory(prefix='.recovery_', dir=results) as scratch:
            staged = Path(scratch)
            staged_figures = staged / 'figures' if run_dir else staged
            cases = [_stage_recovered_case(
                history, staged / history.parent.name, staged_figures / history.parent.name,
                roof=roof, scope=assumptions['scope'], requested=requested,
                tracked=int(config.get('tracked_frame_tag', 100001)),
            ) for history in available]
            missing = [history.parent.name for history in histories if history not in available]
            report = dict(
                cases=cases, missing_orientations=missing, source_run=source.name,
                source_files_sha256=input_hashes, scope=assumptions['scope'],
                status='PARTIAL_SAVED_HISTORY_RECOVERY' if missing else 'RECOVERED_SAVED_HISTORY_REPORT',
                recovered_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            )
            summary = 'Recovered_Summary.json'
            atomic_json(staged / summary, report)
            for case in cases:
                orientation = case['orientation']
                (staged / orientation).rename(results / orientation)
                if run_dir:
                    (staged_figures / orientation).rename(run_dir / '04_FIGURES' / orientation)
            (staged / summary).rename(results / summary)
    except Exception:
        if run_dir:
            record_case_status(run_dir, 'FAILED', message='Saved trial recovery or publication failed.')
        raise
    if run_dir:
        record_case_status(run_dir, 'PREFLIGHT_ONLY_NO_SOLVER_RUN',
                           message='Inspect Recovered_Summary.json for recovered and missing orientations.')
    return dict(report, result_directory=str(results))


def main(argv=None):
    """Run one saved configuration. The main GUI and the batch start it in a process of its own.

    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    """
    import argparse
    import os
    from components.nonlinear_time_history import batch_execution

    p = argparse.ArgumentParser()
    p.add_argument('--config', required=True)
    p.add_argument('--strict-tolerance', action='store_true', help='Use NormDispIncr 1e-7 for every attempt')
    args = p.parse_args(argv)
    batch_execution.use_fast_cores(os.getpid())
    config = json.loads(Path(args.config).read_text(encoding='utf-8-sig'))
    if args.strict_tolerance:
        config.update(convergence_tolerance=STRICT_CONVERGENCE_TOLERANCE, final_relaxed_tolerance=None)
    run(config)


if __name__ == '__main__':
    main()
