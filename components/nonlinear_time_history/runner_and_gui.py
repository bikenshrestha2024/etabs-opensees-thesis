# THESIS STATUS NOTE: production and exploratory cases have DIFFERENT evidence tiers.
# A full record requires accepted integration steps, finite response, complete duration,
# model/record hashes and independent component calibration before performance ranking.
# Literature parameters and generic IO/LS/CP thresholds must not be treated as verified.
# See docs/00_THESIS_ACCEPTANCE_GATES.md and NBC 105:2025 (DUDBC).
# -*- coding: utf-8 -*-
"""NBC 105:2025 nonlinear paired-component time-history analysis GUI and runner.

The GUI writes a transparent run configuration and launches this file in the
selected OpenSeesPy interpreter. The selected model-builder must create a
complete, genuinely nonlinear 3D model and complete gravity preload. This
runner does not create/calibrate an incomplete ETABS model or perform design.
Execution is OFF by default and requires a reviewed readiness manifest.
[REF NBC105-2025 §8.1.1, printed p. 42 (repo citation); L046 PEER TBI 2017; LATBSDC 2020 (2.5% inherent damping default)]
[REF L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581); L301 Zareian & Medina 2010, doi:10.1016/j.compstruc.2009.08.001 (Rayleigh damping region scope)]
[REF L302 Newmark 1959, doi:10.1061/JMCEA3.0000098 (average-acceleration integrator, gamma 1/2 and beta 1/4)]
"""
from __future__ import annotations

__release__ = '134'
_WORKBOOK_NAME = "NBC105_Nonlinear_Time_History_V116.xlsx"
from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history.thesis_quality import (
    DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE, validate_convergence_settings,
)
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio, drift_ratio_status
from OpenSees_Timing_V130 import timed_outputs
from components.shared.timing import operation_timing
from OpenSees_Transient_Runtime_V133 import CaseProfiler,save_workload,history_metadata,HistoryStream,acceleration_conversion

import argparse
import csv
import json
import math
import os
import re
import subprocess

import sys
import threading
import time
import traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from OpenSees_Runtime_Utilities_V117 import add_path_excitation, excel_cell
from OpenSees_Step13_Analysis_Basis_V115 import rayleigh_coefficients, NBC105_MAX_LINEAR_DAMPING_RATIO

# ---------------------------------------------------------------------------
# SECTION 18 — NONLINEAR TIME-HISTORY USER SETTINGS (execution is OFF by default)
# Set this flag to True in the GUI only after checking the model and records.
# The supplied matched near-field and far-field X/Y components are configured
# as eight orthogonal pairs. The default runs both XY and YX orientations.
# X-only screening remains available separately. Preserve records at scale 1.0.
# ---------------------------------------------------------------------------
LINTEL_DEMAND_CHOICES=('Vu: ETABS spandrel envelope (default)','Vu: OpenSees elastic analysis of the converted model')
LINTEL_MODEL_CHOICES=('Coupling beam + shear hinge (TBI stiffness, default)','Coupling beam + shear hinge (Naish stiffness)','Shell panels (only to compare with ETABS)')
RUN_NONLINEAR_TIME_HISTORY = False
LINEAR_SYSTEMS = ("SparseGeneral", "UmfPack", "BandGeneral")
DEFAULT_NLTHA_SYSTEM = "SparseGeneral"
from OpenSees_Input_Records_V130 import (
    LTH_DEFAULT_MODE,LTH_X_ONLY_MODE,LTH_MATCHING_METADATA,
    LTH_DEFAULT_X_RECORDS,LTH_DEFAULT_Y_RECORDS,LTH_DEFAULT_PEER_PAIRS,
    _read_peer_text_record,_read_csv,_numeric_record,_read_manifest_component,_read_inputs)





# SECTION 18.1 — CSV / motion input validation (PEER text and paired records)








# SECTION 18.2 — Readiness gate + nonlinear transient solver
def _require_nonlinear_readiness(config):
    """Require an explicit, model-specific checklist before nonlinear NLTHA."""
    model = Path(config["model_script"]).expanduser().resolve()
    from components.model.readiness import readiness_manifest_for_run
    path = readiness_manifest_for_run(model,config.get("model_readiness_json"))
    if not path.is_file():
        raise FileNotFoundError(f"Missing NLTHA readiness manifest: {path}. Complete OpenSees_Model_Readiness_Template_V116.json beside the model script.")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    from components.model.readiness import diagnose_nonlinear_readiness, format_readiness_blockers
    diagnosis = diagnose_nonlinear_readiness(config)
    detail = ("\nBlockers (" + str(len(diagnosis["blockers"])) + "):\n" + format_readiness_blockers(diagnosis)) if diagnosis["blockers"] else ""
    recorded=str(data.get("model_script", "")).strip()
    if not recorded or 'absolute path to' in recorded.lower():
        raise RuntimeError("The selected file is an uncompleted readiness TEMPLATE. Open Prepare / inspect readiness checklist, complete evidenced items and save its model-bound draft. The V136 editor fixes the previously blank checklist. Your nonlinear configuration also needs a reviewed material file and wall FSAM mappings; changing the checklist alone does not create them."+detail)
    bound=Path(recorded).expanduser()
    if not bound.is_absolute():bound=path.parent/bound
    if bound.resolve() != model:
        raise RuntimeError("Readiness file is bound to "+str(bound.resolve())+" but selected model is "+str(model)+". Select the matching file or prepare a new unapproved draft; existing approval cannot be transferred silently."+detail)
    if data.get('model_script_sha256'):
        import hashlib
        if data['model_script_sha256']!=hashlib.sha256(model.read_bytes()).hexdigest():raise RuntimeError('Model script changed after readiness review. Review and save a new model-specific checklist.'+detail)
    if data.get("approved_for_nltha") is not True:
        missing=[k.replace('_',' ') for k,v in data.get('checks',{}).items() if v is not True]
        raise RuntimeError("Nonlinear readiness is not approved. Missing prerequisites: "+'; '.join(missing)+". Open the readiness checklist; this cannot be resolved by changing the model path alone."+detail)
    keys = (
        "etabs_topology_and_story_mapping_reviewed", "wall_opening_and_coupling_beam_mesh_reviewed",
        "wall_nonlinear_materials_and_reinforcement_cited_calibrated", "frame_concrete_and_rebar_materials_reviewed",
        "slab_and_diaphragm_idealization_compatible", "area_and_frame_gravity_loads_reconciled_to_etabs",
        "seismic_mass_reconciled_to_etabs_by_storey", "support_conditions_and_foundation_assumptions_reviewed",
        "is16700_initial_pdelta_plus_minus_cases_completed", "p_delta_and_gravity_preload_completed", "modal_periods_modes_and_mass_participation_reviewed",
        "brace_fvd_brb_case_matches_selected_scenario", "device_properties_cited_calibrated_or_devices_disabled",
        "rayleigh_damping_and_device_damping_not_double_counted", "single_element_and_wall_benchmark_checks_passed",
        "record_pair_units_scales_and_nbc_limits_reviewed",
    )
    checks = data.get("checks", {})
    missing = [key for key in keys if checks.get(key) is not True]
    if missing:
        raise RuntimeError("NLTHA readiness checks are incomplete: " + ", ".join(missing) + detail)
    from components.model.readiness import gate_binding_blockers
    binding = gate_binding_blockers(diagnosis, data)
    if binding:
        raise RuntimeError("NLTHA readiness binding check failed (approved manifest contradicts or no longer matches the model inputs): " +
                           "; ".join("[" + b["code"] + "] " + b["message"] + " Fix: " + b["fix"] for b in binding) + detail)
    return {"path": str(path), "model_script": str(model), "check_count": len(keys)}



def _nltha_output_scope(config):
    """0-second full record is Suite; a positive truncated diagnostic is Trial.

    Previously the GUI always wrote Trial because 0.0 is not None.
    A scope label is never structural model or solver acceptance.
    """
    interval = config.get("trial_duration_s")
    if isinstance(interval, bool):
        raise ValueError("trial_duration_s must be finite and nonnegative")
    if interval in (None, ""):
        interval = 0.
    try:
        interval = float(interval)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("trial_duration_s must be finite and nonnegative") from exc
    if not math.isfinite(interval) or interval < 0:
        raise ValueError("trial_duration_s must be finite and nonnegative")
    return "Trial" if config.get("preliminary_selection") or interval > 0 else "Suite"


def _analysis_duration_s(motion, orientation, requested_duration_s):
    """Return analyzed and full record durations for a bounded diagnostic trial."""
    try:
        if isinstance(requested_duration_s, bool):
            raise ValueError("Boolean duration")
        requested = float(requested_duration_s)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("trial_duration_s must be a finite number; use 0 for the full record.") from exc
    if not math.isfinite(requested) or requested < 0:
        raise ValueError("trial_duration_s must be finite and non-negative; use 0 for the full record.")
    x_duration = (len(motion["x"]) - 1) * float(motion["dt_x"])
    if orientation == "X_ONLY":
        full_duration = x_duration
    else:
        y_duration = (len(motion["y"]) - 1) * float(motion["dt_y"])
        full_duration = max(x_duration, y_duration)
    if full_duration <= 0:
        raise ValueError("Selected record has no positive duration.")
    duration = full_duration if requested == 0 else min(requested, full_duration)
    status = ("COMPLETED_TRUNCATED_TRIAL"
              if duration < full_duration - 1e-10 else "COMPLETED_FULL_RECORD")
    return duration, full_duration, status


def _configure_nonlinear_transient(ops, algorithm="Newton", tolerance=DEFAULT_CONVERGENCE_TOLERANCE, max_iterations=40,
                                   linear_solver=DEFAULT_NLTHA_SYSTEM, *, convergence_test="NormDispIncr",
                                   python_sparse_solver=None):
    """[REF L302 Newmark 1959, doi:10.1061/JMCEA3.0000098 (gamma 1/2, beta 1/4); OpenSees documentation: Transient analysis, Newmark integrator]"""
    python_sparse = linear_solver == "PythonSparse"
    if python_sparse != (python_sparse_solver is not None):
        raise ValueError("PythonSparse and its sparse solver callback must be selected together.")
    if not python_sparse and linear_solver not in LINEAR_SYSTEMS:
        raise ValueError("linear_solver must be one of: " + ", ".join(LINEAR_SYSTEMS))
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    if python_sparse:
        python_sparse_solver.invalidate()
        ops.system("PythonSparse", {"solver": python_sparse_solver, "scheme": "CSR", "writable": "none"})
    elif linear_solver == "SparseGeneral":
        ops.system("SparseGeneral", "-piv")
    else:
        ops.system(linear_solver)
    ops.test(convergence_test, float(tolerance), int(max_iterations), 0)
    ops.algorithm(str(algorithm))
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")


def _rebuild_transient_after_rejection(ops, diagnostics, **analysis_settings):
    """Recreate Transformation analysis objects without replacing the committed domain.

    [REF OpenSees #1723 and #1740, TransformationDOF_Group rollback]
    """
    _configure_nonlinear_transient(ops, **analysis_settings)
    diagnostics["retry_analysis_rebuilds"] = diagnostics.get("retry_analysis_rebuilds", 0) + 1


RECOVERY_STRATEGIES = ('EARLY_ALTERNATIVES', 'BISECTION_FIRST', 'KRYLOV_FIRST',
                       'LINE_SEARCH_ON_SUBDIVISION', 'SMART_ANALYZE', 'KRYLOV_ONLY')

# The E_SFI_MVLEM_3D tangent leaves out the coupling of axial force and shear, so plain Newton stalls in
# cracked walls at any step size. Krylov acceleration recovers the missing part from the residuals.
# [REF L303 Scott & Fenves 2010, doi:10.1061/(ASCE)ST.1943-541X.0000143]
# [REF docs/validation/20261223_WALL_TANGENT/README.md]
# Name -> algorithm arguments and iteration limit.
KRYLOV_METHODS = {
    'KrylovCurrentTangent': (('KrylovNewton', '-iterate', 'current', '-increment', 'current', '-maxDim', 20), 100),
    'KrylovInitialTangent': (('KrylovNewton', '-iterate', 'initial', '-increment', 'initial', '-maxDim', 20), 300),
}
# Iterations before the step is halved. Accepted building steps needed at most 32, and a step that fails here usually
# converges at once with half the step. The smallest allowed step keeps the long limits above.
# [REF docs/validation/20261223_NLTHA_SPEED/README.md]
KRYLOV_LIMITS = {'KrylovCurrentTangent': 45}


def _reported_test_norm(ops):
    """Read the last active test norm, excluding unused trailing slots."""
    # [REF OpenSees documentation: OpenSeesPy testNorm]
    # https://openseespydoc.readthedocs.io/en/latest/src/testNorm.html
    try:
        iterations = int(ops.testIter())
        if iterations > 0:
            norms = ops.testNorm()
            return f'{float(norms[min(iterations, len(norms)) - 1]):.6g}' if len(norms) else 'unavailable'
    except (AttributeError, IndexError, TypeError, ValueError, OverflowError, RuntimeError):
        pass
    return 'unavailable'


M6_REVERSAL_METHOD = "NewtonInitialThenCurrent"
M6_REVERSAL_ARGS = ("Newton", "-initialThenCurrent")


def _m6_opening_rotation(ops, report):
    """Classify a rejected solver correction only. Never use it as demand."""
    peaks = report.get("last_iterate_correction", {}).get("largest", [])
    owners = peaks[0].get("node_dofs", []) if peaks else []
    if len(owners) != 1 or owners[0].get("dof") != 5:
        return False
    # M6 shared-node mesh. Re-entrant slab corners next to the opening headers.
    x, y, z = ops.nodeCoord(owners[0]["node"])
    return ((round(x, 6), round(y, 6)) in {(9.5, 6.5), (9.5, 11.5), (15.5, 6.5), (15.5, 11.5)}
            and 1 <= round(z/3.8) <= 25 and abs(z - 3.8*round(z/3.8)) < 1e-7)


def _advance_nonlinear_interval(ops, dt, depth=0, max_depth=5, on_accept=None, diagnostics=None, *,
                                on_reject=None, m6_initial_then_current=False, m6_reversal_fallback=False):
    """Advance with configured Newton fallbacks and bounded time-step bisection."""
    if isinstance(dt, bool):
        raise ValueError("Nonlinear interval dt must be positive finite seconds")
    try:
        dt = float(dt)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Nonlinear interval dt must be positive finite seconds") from exc
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError("Nonlinear interval dt must be positive finite seconds")
    failures = []
    diagnostics={} if diagnostics is None else diagnostics
    fallback_algorithms = ("Newton", "NewtonLineSearch", "KrylovNewton", "ModifiedNewton")
    if diagnostics.get("efficient_recovery") and depth < max_depth:
        # The research runner formerly waited until the smallest dt to try
        # another algorithm. Try two tangent strategies at the original
        # interval first, retaining Newton-only subdivision below it.
        algorithms = (fallback_algorithms[:3] if depth == 0 and
                      diagnostics.get("early_algorithm_fallback") else ("Newton",))
        if algorithms[1:] and diagnostics.get("krylov_before_line_search"):
            # KRYLOV_FIRST: isolated-panel coupon (docs/validation/20261212_ISOLATED_PANEL_COUPON.md)
            # completed most cases with KrylovNewton; try it before NewtonLineSearch.
            algorithms = ("Newton", "KrylovNewton", "NewtonLineSearch")
    else:
        algorithms = fallback_algorithms
    if depth and diagnostics.get('recovery_strategy') == 'LINE_SEARCH_ON_SUBDIVISION':
        # Kobe XY recovery accepted line search steps after Newton exhausted its iterations
        # at the same dt. Try it first at reduced dt, with the same convergence test.
        # [REF OpenSees documentation: NewtonLineSearch]
        # https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html
        algorithms = (('NewtonLineSearch', 'Newton', 'KrylovNewton', 'ModifiedNewton')
                      if depth >= max_depth else ('NewtonLineSearch',))
    if diagnostics.get('recovery_strategy') == 'SMART_ANALYZE':
        # [REF docs/source/components/nonlinear_time_history/runner_and_gui.py.md]
        # SmartAnalyze-style algorithm sweep before subdivision, with this runner's committed-time checks.
        algorithms = ('Newton', 'KrylovNewton', 'NewtonLineSearch', 'Broyden')
    first_choice = 'Newton'
    if diagnostics.get('recovery_strategy') == 'KRYLOV_ONLY':
        first_choice = 'KrylovCurrentTangent'
        # Before halving, the initial tangent rescued 9 of 31 rejected attempts and cost 60 iterations when it failed.
        # So it waits for the smallest step, together with the other methods.
        # [REF docs/validation/20261223_NLTHA_SPEED/README.md]
        algorithms = tuple(KRYLOV_METHODS) + ('NewtonLineSearch', 'Newton') if depth >= max_depth else (first_choice,)
    if depth == 0 and (diagnostics.get('w42_primary_line_search')
                       or diagnostics.get('primary_algorithm') == 'NewtonLineSearch'):
        # [REF OpenSees NewtonLineSearch] Start the increment with a line
        # search before trying Newton. No tolerances or time limits change.
        algorithms = ('NewtonLineSearch',) + tuple(a for a in algorithms if a != 'NewtonLineSearch')
    if depth == 0 and diagnostics.get("primary_algorithm") == "ModifiedNewton":
        # Retain the Newton retry at the exact time step and the existing cutback rules.
        algorithms = ("ModifiedNewton", "Newton") + tuple(
            name for name in algorithms if name not in ("ModifiedNewton", "Newton")
        )
    test_name = diagnostics.get('convergence_test', 'NormDispIncr')
    norm_label = 'disp_norm' if test_name == 'NormDispIncr' else 'energy_increment'
    base_tol=float(diagnostics.get("convergence_tolerance",DEFAULT_CONVERGENCE_TOLERANCE))
    # [REF OpenSees Newmark displacement form, beta=1/4]
    # https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html
    # dA = dU/(beta*h*h). Keep the same correction scale on every cutback.
    # This bounds the last correction, not truncation error or equilibrium.
    reference=diagnostics.get('newmark_reference_dt_s')
    if reference is not None:
        if (test_name!='NormDispIncr' or diagnostics.get('final_relaxed_tolerance') is not None
                or type(reference) not in (float,int) or not math.isfinite(reference) or reference<=0):
            raise ValueError('Newmark correction control requires a positive reference step and displacement test without relaxation')
        base_tol *= min(1.,dt/reference)**2
        diagnostics['minimum_test_tolerance']=min(base_tol,diagnostics.get('minimum_test_tolerance',base_tol))
    base_iters=int(diagnostics.get("convergence_max_iterations",40))
    relaxed_tol=diagnostics.get("final_relaxed_tolerance")
    cutback_order = fallback_algorithms[:3]
    m6_control = m6_initial_then_current or m6_reversal_fallback
    if m6_control:
        # [REF https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html]
        # Private M6 control. Only the first iteration uses the initial tangent.
        if (m6_control is not True or (m6_initial_then_current and m6_reversal_fallback)
                or on_reject is None or on_accept is None
                or diagnostics.get('recovery_strategy') != 'LINE_SEARCH_ON_SUBDIVISION'
                or (depth == 0 and algorithms != cutback_order)
                or test_name != 'NormDispIncr' or base_tol != 1e-8 or base_iters != 48
                or reference is not None or relaxed_tol is not None):
            raise ValueError("M6 reversal control requires the original strict shared-node retry profile")
        if m6_reversal_fallback:
            cutback_order = ("Newton", M6_REVERSAL_METHOD) + cutback_order[1:]
            if depth:
                # The rebuild mandates a reduced positive step. Select the
                # alternate tangent only at the measured opening hot spots.
                # Otherwise keep the original line-search cutback schedule.
                if diagnostics.pop("m6_opening_retry", False) and diagnostics.get("maxwell_rollback_pending"):
                    algorithms = (M6_REVERSAL_METHOD,) + algorithms
            else:
                algorithms = cutback_order
        else:
            cutback_order = (M6_REVERSAL_METHOD,) + cutback_order[1:]
            algorithms = cutback_order if depth == 0 else (M6_REVERSAL_METHOD,) + algorithms
    # Count accepted steps above the strict tolerance, including ordinary intervals.
    attempts=[(a,base_tol,test_name == 'NormDispIncr' and base_tol > STRICT_CONVERGENCE_TOLERANCE)
              for a in algorithms]
    if test_name == 'NormDispIncr' and relaxed_tol is not None and depth >= max_depth:
        attempts.append(("Newton",float(relaxed_tol),True))
    def recovery_log(message):
        try:
            print(message,flush=True)
        except (OSError,ValueError):
            # A broken GUI pipe is not a failed integration step.
            diagnostics['recovery_log_errors']=diagnostics.get('recovery_log_errors',0)+1

    exhausted = []
    for algorithm, tolerance, relaxed in attempts:
        # [REF components/nonlinear_time_history/full_record_gate.py]
        # The solver's return code is NOT an accepted physical time step.
        attempt_start=float(ops.getTime())
        if not math.isfinite(attempt_start):
            raise RuntimeError('Nonfinite analysis clock before nonlinear transient retry; fresh-domain review required.')
        diagnostics['attempts']=diagnostics.get('attempts',0)+1
        diagnostics['algorithm_'+algorithm]=diagnostics.get('algorithm_'+algorithm,0)+1
        if diagnostics.get("report_recovery") and (depth or algorithm != first_choice):
            recovery_log(f"[NLTHA RECOVERY] algorithm={algorithm} start_s={attempt_start:.12g} "
                         f"dt_s={float(dt):.12g} depth={depth}/{max_depth} "
                         f"test={test_name} tol={tolerance:.6g} relaxed={relaxed}")
        try:
            arguments, limit = KRYLOV_METHODS.get(algorithm, ((algorithm,), base_iters))
            if depth < max_depth:
                limit = min(limit, KRYLOV_LIMITS.get(algorithm, limit))
            ops.test(test_name, tolerance, limit, 0)
            if algorithm == M6_REVERSAL_METHOD:
                args = diagnostics.get("m6_verified_newton", M6_REVERSAL_ARGS)
                if args not in (M6_REVERSAL_ARGS, ("Newton", "-intialThenCurrent")):
                    raise ValueError("Invalid M6 Newton tangent option")
                ops.algorithm(*args)
            else:
                ops.algorithm(*arguments)
            rc = int(ops.analyze(1, float(dt)))
        except Exception as exc:
            rc = -999
            failures.append(f"{algorithm}{'@relaxed' if relaxed else ''}: {exc}")
        else:
            if rc == 0:
                from components.nonlinear_time_history.full_record_gate import (
                    verify_committed_transient_increment)
                accepted_clock=verify_committed_transient_increment(
                    attempt_start,ops.getTime(),dt)
                if diagnostics.get("maxwell_rollback_pending"):
                    from components.nonlinear_time_history.failure_evidence import snapshot_failed_step

                    # A successful solver return does not itself prove the rebuilt
                    # positive increment restored native responses.
                    tags = diagnostics["maxwell_rollback_tags"]
                    recovered = snapshot_failed_step(
                        ops, None, algorithm=algorithm, dt=dt, return_code=rc, scan_all=True,
                        element_map_path=diagnostics.get("element_map_path"))
                    forces = [ops.eleResponse(tag, "globalForce") for tag in tags]
                    if (recovered["nonfinite_nodes"] or recovered["nonfinite_elements"]
                            or recovered["query_errors"] or not all(forces)
                            or any(not math.isfinite(value) for force in forces for value in force)):
                        raise RuntimeError("Rebuilt Maxwell increment did not restore finite native responses.")
                    diagnostics.pop("maxwell_rollback_pending")
                    diagnostics["maxwell_rollback_recoveries"] = diagnostics.get("maxwell_rollback_recoveries", 0) + 1
                diagnostics['accepted_test_tolerance']=tolerance
                if m6_control:
                    diagnostics['accepted_algorithm'] = algorithm
                # A response recorder may discover NaN/Inf even when OpenSees
                # reports success. Never increment accepted-step counters,
                # clear failed evidence or log minimum accepted dt beforehand.
                if on_accept is not None:on_accept()
                evidence_path = diagnostics.get("evidence_output_path")
                if (evidence_path and Path(evidence_path).is_file()
                        and not diagnostics.get("preserve_first_step_failure_evidence")):
                    Path(evidence_path).unlink()
                diagnostics['minimum_accepted_dt_s']=min(
                    accepted_clock['accepted_dt_s'],
                    diagnostics.get('minimum_accepted_dt_s',accepted_clock['accepted_dt_s']))
                diagnostics['accepted_steps']=diagnostics.get('accepted_steps',0)+1
                diagnostics['last_accepted_time_s']=accepted_clock['end_time_s']
                if relaxed:
                    diagnostics['relaxed_tolerance_steps']=diagnostics.get('relaxed_tolerance_steps',0)+1
                    diagnostics['relaxed_tolerance_value']=float(tolerance)
                    diagnostics.setdefault('relaxed_tolerance_first_time_s',accepted_clock['end_time_s'])
                diagnostics.setdefault('first_accepted_step',{
                    **accepted_clock,'algorithm':algorithm,'subdivision_depth':depth,
                    'convergence_test':test_name,
                    'convergence_tolerance':tolerance,'relaxed_tolerance':relaxed,
                    'previous_failed_attempts':diagnostics.get('failed_attempts',0)})
                try:diagnostics['max_convergence_iterations']=max(
                    ops.testIter(),diagnostics.get('max_convergence_iterations',0))
                except (AttributeError,TypeError):pass
                if diagnostics.get("report_recovery") and (depth or algorithm != first_choice):
                    recovery_log(f"[NLTHA RECOVERY ACCEPTED] algorithm={algorithm} "
                                 f"t_s={accepted_clock['end_time_s']:.12g} dt_s={dt:.12g} "
                                 f"test={test_name} tol={tolerance:.6g} {norm_label}={_reported_test_norm(ops)}")
                return 1
            failures.append(f"{algorithm}{'@relaxed' if relaxed else ''}: return code {rc}")
        diagnostics['failed_attempts']=diagnostics.get('failed_attempts',0)+1
        diagnostics['last_failed_algorithm']=algorithm
        diagnostics['last_failed_time_s']=float(ops.getTime())
        diagnostics['last_failed_dt_s']=float(dt)
        diagnostics['last_failed_return_code']=rc
        diagnostics['last_failed_step_start_s']=attempt_start
        try:
            diagnostics['last_failed_iterations']=int(ops.testIter())
        except (AttributeError, TypeError, ValueError, OverflowError):
            diagnostics['last_failed_iterations']=None
        if diagnostics.get("report_recovery"):
            recovery_log(f"[NLTHA RECOVERY] rejected algorithm={algorithm} start_s={attempt_start:.12g} "
                         f"dt_s={float(dt):.12g} depth={depth}/{max_depth} rc={rc} "
                         f"test={test_name} tol={tolerance:.6g} relaxed={relaxed} "
                         f"{norm_label}={_reported_test_norm(ops)}")
        # [REF OpenSees Domain::revertToLastCommit and ViscousDamper::setTrialStrain]
        # Ordinarily stop at nonfinite response. The research pilot can identify
        # the specific zero-time Maxwell trial-force artifact before rebuilding.
        evidence_path = diagnostics.get("evidence_output_path")
        maxwell_rollback = False
        if evidence_path:
            from components.nonlinear_time_history.failure_evidence import snapshot_failed_step
            report = snapshot_failed_step(
                ops, evidence_path, algorithm=algorithm, dt=dt, return_code=rc,
                element_map_path=diagnostics.get("element_map_path"),
                suspect_tags=diagnostics.get("suspect_tags"),scan_all=True,
                include_equation_correction=diagnostics.get("capture_equation_correction", False))
            if diagnostics.get("rejected_steps_path"):
                # Extra evidence only. A problem here never changes the recovery.
                try:
                    from components.nonlinear_time_history import rejected_steps

                    rejected_steps.append(diagnostics["rejected_steps_path"], rejected_steps.row(
                        ops, report.get("last_iterate_correction") or {}, start=attempt_start, dt=float(dt),
                        halvings=depth, algorithm=algorithm, tolerance=tolerance))
                except Exception as exc:  # noqa: BLE001 - optional native queries raise build-specific errors
                    recovery_log(f"[REJECTED STEP TABLE] not written: {exc}")
            archive_path = diagnostics.get("first_rejection_output_path")
            if archive_path and "first_rejected_step" not in diagnostics:
                from components.inputs.output_contract import atomic_json

                archive = Path(archive_path)
                if archive.exists() or archive.is_symlink():
                    from uuid import uuid4

                    archive = archive.with_stem(f"{archive.stem}_{uuid4().hex}")
                first_rejection = {
                    "attempt_index": diagnostics["attempts"],
                    "attempt_start_s": attempt_start,
                    "attempt_dt_s": dt,
                    "algorithm": algorithm,
                    "return_code": rc,
                    "subdivision_depth": depth,
                    "convergence_test": test_name,
                    "convergence_tolerance": tolerance,
                    "evidence_file": str(archive),
                }
                atomic_json(archive, {**report, **first_rejection})
                diagnostics["first_rejected_step"] = first_rejection
            if report["nonfinite_nodes"] or report["nonfinite_elements"]:
                from components.nonlinear_time_history.failure_evidence import is_maxwell_rollback_response

                maxwell_rollback = (on_reject is not None
                                    and is_maxwell_rollback_response(
                                        report, diagnostics.get("maxwell_rollback_tags", ())))
                if not maxwell_rollback:
                    raise RuntimeError(
                        "Non-finite trial response after nonlinear solver failure; "
                        "evidence saved to " + str(evidence_path))
        else:
            for node in ops.getNodeTags():
                displacement = ops.nodeDisp(node)
                if any(not math.isfinite(float(value)) for value in displacement):
                    raise RuntimeError(
                        f"Non-finite nodal displacement after {algorithm} failure "
                        f"at node {node}, t={ops.getTime():.6g}s. "
                        "Stopping rather than retrying a contaminated model state.")
            get_element_tags = getattr(ops, "getEleTags", None)
            element_response = getattr(ops, "eleResponse", None)
            if callable(get_element_tags) and callable(element_response):
                for element in get_element_tags():
                    for response_name in ("localForce", "basicDeformation"):
                        response = element_response(element, response_name)
                        if response is None:
                            continue
                        try:
                            values = tuple(float(value) for value in response)
                        except TypeError:
                            values = (float(response),)
                        if any(not math.isfinite(value) for value in values):
                            raise RuntimeError(
                                f"Non-finite element {response_name} after {algorithm} "
                                f"failure at element {element}, t={ops.getTime():.6g}s. "
                                "Stopping rather than retrying a contaminated model state.")
        # If a rejected solve advanced time, a subsequent solver algorithm
        # would start from an unverified trial state. Preserve the existing
        # failure snapshot and abort rather than inventing a recovered step.
        failed_clock=float(ops.getTime())
        if not math.isfinite(failed_clock):
            raise RuntimeError(
                "Failed nonlinear step left a nonfinite analysis clock; "
                "native solver state is not safe to retry.")
        clock_tol=min(0.01*float(dt),
                      max(1e-12,float(dt)*1e-7,abs(attempt_start)*1e-13))
        if abs(failed_clock-attempt_start)>clock_tol:
            raise RuntimeError(
                f"Nonlinear failed step advanced analysis clock from "
                f"{attempt_start:.12g}s to {failed_clock:.12g}s; "
                "refusing retry on potentially contaminated trial state. "
                "Inspect saved first-step evidence and rerun a fresh domain.")
        if on_reject is not None:
            on_reject()
        # Optional Kobe trial. Only skip Krylov when all methods through
        # line search exhausted the displacement test on the same interval.
        # Never bypass the finite-state, rollback clock or rebuild checks.
        if (rc == -3 and (diagnostics['last_failed_iterations'] or 0) >= base_iters):
            exhausted.append(algorithm)
        if maxwell_rollback:
            diagnostics["maxwell_rollback_pending"] = True
            if m6_reversal_fallback and depth < max_depth:
                diagnostics["m6_opening_retry"] = (algorithm != M6_REVERSAL_METHOD and _m6_opening_rotation(ops, report))
            if diagnostics.get("report_recovery"):
                recovery_log("[NLTHA RECOVERY] Zero-time Maxwell trial-force artifact. "
                             "Rebuilt analysis at the committed clock. Verifying the next positive step.")
            if depth < max_depth:
                break
        if (diagnostics.get('bisect_after_line_search') is True
                and depth == 0 and depth < max_depth and on_reject is not None
                and diagnostics.get('recovery_strategy') == 'LINE_SEARCH_ON_SUBDIVISION'
                and test_name == 'NormDispIncr' and algorithms == cutback_order
                and exhausted == list(cutback_order[:-1])):
            diagnostics['early_cutbacks'] = diagnostics.get('early_cutbacks', 0) + 1
            break
    if depth >= max_depth:
        raise RuntimeError(f"Nonlinear step failed at t={ops.getTime():.6g}s, dt={dt:.6g}s after {depth} subdivision levels: " + "; ".join(failures))
    diagnostics['bisections']=diagnostics.get('bisections',0)+1
    half = float(dt) / 2.0
    diagnostics['last_bisection_time_s']=float(ops.getTime())
    diagnostics['last_bisection_dt_s']=float(dt)
    return (_advance_nonlinear_interval(ops, half, depth + 1, max_depth, on_accept, diagnostics,
                                        on_reject=on_reject, m6_initial_then_current=m6_initial_then_current,
                                        m6_reversal_fallback=m6_reversal_fallback) +
            _advance_nonlinear_interval(ops, half, depth + 1, max_depth, on_accept, diagnostics,
                                        on_reject=on_reject, m6_initial_then_current=m6_initial_then_current,
                                        m6_reversal_fallback=m6_reversal_fallback))


# SECTION 18.3 — Build one fresh model, freeze gravity, and configure damping
def _check_required_fvd(config, *, taylor=None):
    from components.nonlinear_time_history import taylor_case
    if taylor is None and config.get("model_script"):
        taylor = taylor_case.preflight(Path(config["model_script"]).resolve().parent, dict(config, analysis_intent="THESIS_NLTHA"))
    if taylor:
        config["expected_taylor_review"] = taylor["review_sha256"]
        return {link["tag"] for link in taylor["links"]}
    required = config.get("require_storey13_fvd", False)
    if not isinstance(required, bool):
        raise ValueError("require_storey13_fvd must be a JSON boolean.")
    if not required:
        return set()
    from components.nonlinear_time_history.device_recording import active_device_catalog

    folder = Path(config["model_script"]).resolve().parent
    data = json.loads((folder / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    devices = active_device_catalog(folder, data["frames"], validate=True)
    fvd = [item for item in devices if item["kind"] == "FVD"]
    if len(fvd) != 20:
        raise ValueError("This run requires 20 active, reviewed Storey 13 FVDs. "
                         "Stage preliminary sizing separately and review each device before activation.")
    levels = {row["storey_number"]: row["master_xyz"][2] for row in data["diaphragms"]}
    expected = [levels[12], levels[13]]
    for item in fvd:
        elevations = sorted(data["nodes"][str(item[key])][2] for key in ("node_i", "node_j"))
        if not all(math.isclose(z, level, rel_tol=0., abs_tol=1e-7) for z, level in zip(elevations, expected)):
            raise ValueError(f"FVD {item['tag']} does not span the Storey 12-to-13 diagonal band.")
    return {item["tag"] for item in fvd}


def _selected_model_identity(config):
    folder = Path(config["model_script"]).resolve().parent
    expected = config.get("expected_outrigger_storeys")
    cap = config.get("expected_cap_truss_storeys")
    bound = config.get("expected_geometry_sha256")
    model = folder / "OpenSees_Complete_Model_Data_V118.json"
    if not model.is_file() and not (expected or cap or bound):
        return None
    from components.model.input_identity import geometry_sha256, verify_assembly_identity
    report = folder / "OpenSees_Complete_Export_Report_V118.json"
    data = json.loads(model.read_text(encoding="utf-8-sig"))
    digest = geometry_sha256(data)
    if bound and digest != bound:
        raise ValueError("NLTHA model geometry differs from the ETABS export selected in the main window.")
    evidence = json.loads(report.read_text(encoding="utf-8-sig")) if report.is_file() else {}
    identity = verify_assembly_identity(data, evidence, expected=expected, expected_cap=cap)
    return dict(identity, model_geometry_sha256=digest)


@timed_outputs('Nonlinear time history','config')
def _run_analysis(config):
    if not config.get("execute_nonlinear_time_history", False):
        raise RuntimeError("Execution is OFF by default. Enable nonlinear time history only after completing the model-readiness manifest.")
    if config.get("linear_solver", DEFAULT_NLTHA_SYSTEM) not in LINEAR_SYSTEMS:
        raise ValueError("linear_solver must be one of: " + ", ".join(LINEAR_SYSTEMS))
    convergence_tol, max_iterations, _ = validate_convergence_settings(
        dict(config, analysis_intent="THESIS_NLTHA"))
    identity = _selected_model_identity(config)
    readiness = _require_nonlinear_readiness(config)
    from components.nonlinear_time_history import taylor_case
    from components.inputs.output_contract import atomic_json
    taylor = taylor_case.preflight(Path(config["model_script"]).resolve().parent, dict(config, analysis_intent="THESIS_NLTHA"))
    required_fvd = _check_required_fvd(config, taylor=taylor)
    start = time.perf_counter()
    out = Path(config["output_dir"]); out.mkdir(parents=True, exist_ok=True)
    if taylor:
        atomic_json(out/"Taylor_FVD_Preflight.json", taylor)
    motions, stories = _read_inputs(config)
    save_workload(motions,config)
    model_length_unit = config.get("model_length_unit", "m")
    if model_length_unit not in ("m", "mm"):
        raise ValueError("model_length_unit must be 'm' or 'mm'.")
    model_length_to_m = 1.0 if model_length_unit == "m" else 0.001
    model_acceleration_unit = "m/s2" if model_length_unit == "m" else "mm/s2"
    g_in_model_units = GRAVITY_M_S2 / model_length_to_m
    audit_rows = []
    for motion in motions:
        for component in (("X", motion["x"], motion["dt_x"]),) if motion.get("mode") == "X_ONLY" else (("X", motion["x"], motion["dt_x"]), ("Y", motion["y"], motion["dt_y"])):
            axis, values, sample_dt = component
            audit_rows.append({"record_or_pair_id": motion["pair_id"], "component": axis,
                "source_path": motion.get(f"{axis.lower()}_path", ""), "samples": len(values), "digitization_dt_s": sample_dt,
                "duration_s": (len(values) - 1) * sample_dt, "minimum_acceleration_input": min(values),
                "maximum_acceleration_input": max(values), "peak_abs_acceleration_input": max(abs(v) for v in values),
                "source_units": motion["units"], "model_acceleration_units": model_acceleration_unit,
                "path_acceleration_factor_to_model_units": acceleration_conversion(motion["units"],model_length_unit,motion["scale"])["total_path_factor"],
                "scale_factor": motion["scale"], "field_type": motion.get("field_type", "Near-field" if motion.get("mode") == "X_ONLY" else "Custom")})
    with (out / "NBC105_Nonlinear_Time_History_Input_Record_Audit_V116.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(audit_rows[0])); writer.writeheader(); writer.writerows(audit_rows)
    print('[UNITS] Source accelerations are converted once to '+model_acceleration_unit+'; g=%g m/s2. Motion scale is separate. See Input_Record_Audit total Path factors.'%GRAVITY_M_S2,flush=True)
    print(f'[NLTHA CONVERGENCE] NormDispIncr={convergence_tol:g} max_iterations={max_iterations}', flush=True)
    print('[SCOPE] '+('PRELIMINARY setup check' if config.get('preliminary_selection') else 'Selected suite')+' | pairs: '+', '.join(m['pair_id'] for m in motions)+' | each pair runs XY and YX',flush=True)
    records = []
    for pair_index, motion in enumerate(motions, 1):
        orientations = ("X_ONLY",) if motion.get("mode") == "X_ONLY" else ("XY", "YX")
        for orientation in orientations:
            case = f"{motion['pair_id']}_{orientation}"
            print(f"[START] {case}: rebuilding nonlinear model and preparing transient analysis", flush=True)
            profiler=CaseProfiler(out,case,"nonlinear")
            phase_clock=time.perf_counter();stream=None
            # Each record/orientation starts with an independently rebuilt model.
            import runpy
            model = Path(config["model_script"]).resolve()
            if _selected_model_identity(config) != identity:
                raise ValueError("NLTHA model identity changed between orientations.")
            if not model.is_file(): raise FileNotFoundError(model)
            profiler.solver_diagnostics.update({
                "convergence_tolerance": convergence_tol,
                "convergence_max_iterations": max_iterations,
                "evidence_output_path": str(out / f"{case}_First_Step_Failure_Evidence.json"),
                "first_rejection_output_path": str(out / f"{case}_First_Rejected_Interval.json"),
                "element_map_path": str(
                    model.parent / "OpenSees_Complete_Element_Map_V118.json"
                ),
            })
            # A diagnostic-only companion to the existing bounded Newton
            # recovery, informed by the fork's gravity/eigen/TH analysis order.
            # This does NOT import its frame model, Steel02 constants or
            # Rayleigh formulation into the E-SFI-MVLEM-3D building.
            first_step_diagnostic=config.get("diagnostic_first_step_wall",False)
            if type(first_step_diagnostic) is not bool:
                raise ValueError("diagnostic_first_step_wall must be a boolean")
            first_step_files=[]
            if first_step_diagnostic:
                from components.nonlinear_time_history.first_step_transition import (
                    capture_transition, compare_first_step_stages,
                    diagnostic_focus_tags)
                focus_tags=diagnostic_focus_tags(config)
                focus_dir=(out/"09_SOFTWARE_DIAGNOSTICS"/
                           "NLTHA_FIRST_STEP"/case)
                focus_dir.mkdir(parents=True,exist_ok=True)
                import hashlib
                with model.open("rb") as source_script:
                    focus_source_sha=hashlib.file_digest(
                        source_script,"sha256").hexdigest()
                profiler.solver_diagnostics["suspect_tags"]=focus_tags
                profiler.solver_diagnostics[
                    "preserve_first_step_failure_evidence"]=True
                print(f"[FIRST STEP DIAGNOSTIC] {case}: "
                      f"focused solver tags={focus_tags}; no model changes",
                      flush=True)
                def write_focus(stage):
                    path=focus_dir/(stage+".json")
                    evidence=capture_transition(
                        ops,path,stage=stage,focus_tags=focus_tags,
                        source_model_sha256=focus_source_sha)
                    first_step_files.append(path)
                    print(f"[FIRST STEP DIAGNOSTIC] {stage}: "
                          f"{evidence['status']}",flush=True)
                    return evidence
                def summarize_focus():
                    if first_step_files:
                        comparison=compare_first_step_stages(
                            first_step_files,
                            focus_dir/"FIRST_STEP_TRANSITION_REVIEW.json")
                        print("[FIRST STEP DIAGNOSTIC] comparison: "+
                              comparison["status"]+
                              " (root cause NOT established)",flush=True)
            sys.path.insert(0, str(model.parent))
            if "openseespy.opensees" in sys.modules:
                del sys.modules["openseespy.opensees"]
            from components.model.support_case_contract import normalize_support_case
            os.environ['OPENSEES_SUPPORT_CASE']=normalize_support_case(config.get('support_case','PHYSICAL_32'))
            mass_policy=str(config.get('seismic_mass_policy','SOURCE_DISTRIBUTED')).strip().upper()
            if mass_policy not in ('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'):
                raise ValueError('Unknown seismic mass policy')
            os.environ['OPENSEES_SEISMIC_MASS_POLICY']=mass_policy
            from components.model.lintel_beam_hinge import env_value_for_choice
            os.environ['OPENSEES_LINTEL_BEAM_HINGE']=env_value_for_choice(config.get('lintel_model'))
            from components.model.lintel_beam_hinge import demand_json_for_choice
            basis = os.environ["OPENSEES_LINTEL_BEAM_HINGE"].replace("OFF", "")
            _lintel_demand = demand_json_for_choice(
                config.get("lintel_demand_source"), model.parent, basis=basis,
                support_case=os.environ["OPENSEES_SUPPORT_CASE"], mass_policy=mass_policy,
                limit_state=config["limit_state"], spectrum=config.get("lintel_spectrum")) if basis else ""
            if _lintel_demand: os.environ['OPENSEES_LINTEL_DEMAND_JSON']=_lintel_demand
            else: os.environ.pop('OPENSEES_LINTEL_DEMAND_JSON',None)
            from components.model.load_case_purpose import require_seismic_profile, require_seismic_build_report
            os.environ['OPENSEES_GRAVITY_PROFILE']=require_seismic_profile(config.get('gravity_profile'))
            os.environ['OPENSEES_LIMIT_STATE']=config['limit_state']
            try:
                _model_scope=runpy.run_path(str(model), run_name="opensees_ltha_model")
                require_seismic_build_report(_model_scope.get("MODEL_REPORT"))
                report = _model_scope.get("MODEL_REPORT") or {}
                atomic_json(out/f"NBC105_NLTHA_{case}_Annex_A_Walls.json", {
                    "walls":report.get("nbc_wall_review"), "basis":report.get("lintel_basis"),
                    "coupling_beams":report.get("lintel_nbc105_5_5"), "code_accepted":False})
                if basis and _model_scope["MODEL_REPORT"].get("lintel_basis") != basis:
                    raise RuntimeError("Model builder did not confirm the selected lintel conversion. Rebuild the export.")
                from components.model.support_case_contract import solver_reaction_support_tags
                support_nodes=solver_reaction_support_tags(
                    _model_scope.get('MODEL_REPORT'),os.environ['OPENSEES_SUPPORT_CASE'])
                print('[HISTORY SELECTED SUPPORT CASE VERIFIED]',
                      os.environ['OPENSEES_SUPPORT_CASE'],len(support_nodes),flush=True)
            except BaseException as exc:
                profiler.add('model_and_gravity',phase_clock);profiler.finish('failed',str(exc));raise
            profiler.add('model_and_gravity',phase_clock)
            import openseespy.opensees as ops
            try:
                if not ops.getNodeTags(): raise RuntimeError("The selected model script did not leave an OpenSees model in the domain.")
                node_tags = set(int(x) for x in ops.getNodeTags())
                missing = [s["node"] for s in stories if s["node"] not in node_tags]
                if missing: raise RuntimeError(f"Story master nodes missing from model: {missing}")
                # NBC 105:2025 §8.1.1.2–3 / §9.3.1.2–3:
                # Model builder MUST already have solved its §5.2 gravity
                # preload. This freezes existing patterns; it does NOT apply
                # gravity, certify convergence or transfer IS 16700 signed EL.
                # OpenSees loadConst() preserves equilibrium and resets t=0.
                # Keep the dependent linear/nonlinear case's static-EL
                # carryover separate: avoid +1.5 EL and full ground motion
                # being applied twice. See REVIEW_MAIN/00_MODEL/
                # 20261113_NBC_IS_INITIAL_PDELTA_CODE_HIERARCHY.md.
                ops.loadConst("-time", 0.0)
                from components.model.analysis_basis import history_initial_state_evidence
                initial_state = history_initial_state_evidence(
                    _model_scope, linear=False, case_folder=model.parent,
                    support_case=os.environ["OPENSEES_SUPPORT_CASE"], mass_policy=mass_policy)
                print("[HISTORY INITIAL STATE] " + json.dumps(initial_state), flush=True)
                if first_step_diagnostic:
                    write_focus("GRAVITY_FROZEN")
                periods = (float(config["damping_period_1_s"]), float(config["damping_period_2_s"]))
                if min(periods) <= 0: raise ValueError("Both Rayleigh calibration periods must be positive.")
                zeta = float(config["damping_ratio_percent"]) / 100.0
                if not 0 < zeta <= NBC105_MAX_LINEAR_DAMPING_RATIO: raise ValueError("NBC 105:2025 §8.1.1 limits linear viscous damping to 5%.")
                # [REF L046 PEER TBI 2017; LATBSDC 2020] inherent damping default 2.5%.
                # [REF NBC105-2025 §8.1.1, printed p. 42 (repo citation)] ratios above 2.5% (up
                # to the 5% cap) need the explicit inherent_damping_five_percent flag.
                from components.nonlinear_time_history.damping_regions import (
                    DEFAULT_INHERENT_DAMPING_RATIO, apply_structural_rayleigh)
                if zeta > DEFAULT_INHERENT_DAMPING_RATIO + 1e-12 and config.get("inherent_damping_five_percent") is not True:
                    raise ValueError("Damping above 2.5% requires inherent_damping_five_percent=true (explicit opt-in; NBC 105 §8.1.1 cap 5%).")
                alpha_m, beta_kc = rayleigh_coefficients(periods[0], periods[1], zeta)
                ncheck = int(config["modes_to_check"])
                # NBC linear viscous damping model; calibrate at the two
                # user-selected circular frequencies (both mass and stiffness terms).
                phase_clock=time.perf_counter()
                from components.shared.eigen_solver import solve_eigen
                eigenvalues = solve_eigen(ops,ncheck)
                profiler.add('damping_eigenanalysis',phase_clock)
                if first_step_diagnostic:
                    write_focus("AFTER_EIGEN")
                frequencies = [math.sqrt(float(v)) for v in eigenvalues if float(v) > 0]
                if not frequencies: raise RuntimeError("Eigen analysis returned no positive frequencies for Rayleigh damping check.")
                damping_model=config.get("damping_model","Rayleigh committed")
                if damping_model not in ("Rayleigh committed","Modal (initial eigenbasis)"):raise ValueError("Unknown nonlinear damping model")
                modal_damping = [{"mode": i + 1, "omega_rad_s": w, "period_s": 2 * math.pi / w,
                    "damping_ratio_percent": 100 * (zeta if damping_model=="Modal (initial eigenbasis)" else alpha_m / (2 * w) + beta_kc * w / 2)} for i, w in enumerate(frequencies)]
                exceeded = [r for r in modal_damping if r["damping_ratio_percent"] > 5.0 + 1e-8]
                if exceeded:
                    raise RuntimeError("Rayleigh damping exceeds NBC's 5% limit in the checked modes: " + ", ".join(f"mode {r['mode']}={r['damping_ratio_percent']:.3f}%" for r in exceeded) + ". Change calibration periods and review the full modal range.")
                rayleigh_scope=str(config.get("rayleigh_scope","STRUCTURAL_REGION")).upper()
                if rayleigh_scope not in ("STRUCTURAL_REGION","GLOBAL_LEGACY"):
                    raise ValueError("rayleigh_scope must be STRUCTURAL_REGION or GLOBAL_LEGACY")
                if damping_model=='Modal (initial eigenbasis)':
                    ops.rayleigh(0.,0.,0.,0.)
                    ops.modalDamping(*([zeta]*len(frequencies)))
                    alpha_m=beta_kc=0.
                    rayleigh_assignment=dict(method='modal_damping_initial_eigenbasis')
                elif rayleigh_scope=="GLOBAL_LEGACY":
                    ops.rayleigh(alpha_m, 0.0, 0.0, beta_kc)
                    rayleigh_assignment=dict(method='global_rayleigh_legacy')
                else:
                    # [REF L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581); L301 Zareian & Medina 2010, doi:10.1016/j.compstruc.2009.08.001] structural
                    # elements + orphan mass nodes only; FVD/BRB/truss/link
                    # elements (ops.eleType) excluded from Rayleigh damping.
                    rayleigh_assignment=apply_structural_rayleigh(
                        ops,alpha_m,beta_kc,
                        extra_excluded_tags=config.get("rayleigh_excluded_element_tags",[]))
                print('[DAMPING] '+damping_model+' | checked initial modes='+str(len(frequencies))+' | target='+str(100*zeta)+'%; Rayleigh committed ratios may evolve during yielding',flush=True)
                # The record scale factor is already verified to satisfy NBC's
                # 0.33–3 bound; g-valued records are converted to m/s².
                # Convert source acceleration into the model's length/time unit.
                # g is 9.81 m/s²: use 9.81 for m-s and 9810 for mm-s.
                accel_factor = acceleration_conversion(motion["units"],model_length_unit,motion["scale"])["total_path_factor"]
                record_dir = out / "record_inputs"; record_dir.mkdir(exist_ok=True)
                # SECTION 18.3 — Apply either the X-only screening record or
                # both components of a 3D pair. The paired branch also runs YX.
                if orientation == "X_ONLY":
                    x_acc, dx = motion["x"], motion["dt_x"]
                    y_acc, dy = [], dx
                    series = ((1, 1, 1, x_acc, dx, "X"),)
                else:
                    x_acc, y_acc = (motion["x"], motion["y"]) if orientation == "XY" else (motion["y"], motion["x"])
                    dx, dy = (motion["dt_x"], motion["dt_y"]) if orientation == "XY" else (motion["dt_y"], motion["dt_x"])
                    series = ((1, 1, 1, x_acc, dx, "X"), (2, 2, 2, y_acc, dy, "Y"))
                from components.shared.runtime_utilities import uniform_acceleration
                active_patterns = {1: None, 2: None}
                for _, _, direction, values, dt_rec, comp in series:
                    values_path = record_dir / f"{motion['pair_id']}_{orientation}_{comp}.dat"
                    values_path.write_text("\n".join(f"{v:.12g}" for v in values) + "\n", encoding="ascii")
                    _, pat = add_path_excitation(ops, direction=direction, dt=dt_rec, file_path=values_path, factor=accel_factor)
                    active_patterns[direction] = pat
                xy_patterns = (active_patterns[1], active_patterns[2])
                dt_record = dx if orientation == "X_ONLY" else min(dx, dy)
                if orientation == "X_ONLY":
                    t1, tn = float(config["T1_x_s"]), float(config["Tn_x_s"])
                else:
                    t1 = min(float(config["T1_x_s"]), float(config["T1_y_s"]))
                    tn = min(float(config["Tn_x_s"]), float(config["Tn_y_s"]))
                if min(t1, tn) <= 0: raise ValueError("Enter positive NBC directional T1 and Tn values.")
                # NBC §9.3.2.4 lists T1/100, Tn, and 0.01 s as independent
                # upper bounds; the Tn term is not divided by 100.
                dt = min(dt_record, t1 / 100.0, tn, 0.01)
                duration, full_record_duration, case_status = _analysis_duration_s(
                    motion, orientation, config.get("trial_duration_s", 0.0))
                nsteps = int(math.ceil(duration / dt))
                # SECTION 18.4 — Nonlinear Newmark. NBC §9.3.2.4 keeps Tn as
                # an independent step bound; it is not Tn/100.
                linear_solver = config.get("linear_solver", DEFAULT_NLTHA_SYSTEM)
                _configure_nonlinear_transient(ops, tolerance=convergence_tol,
                                               max_iterations=max_iterations, linear_solver=linear_solver)
                if first_step_diagnostic:
                    write_focus("BEFORE_EXCITATION")
                # Record every accepted adaptive substep, including intermediate peaks.
                gravity_offsets={s["node"]:list(ops.nodeDisp(s["node"])) for s in stories}
                # Read-only response recording: this does not change the
                # nonlinear integrator, section, wall, damping, or mass model.
                # Only the accepted internal steps are sampled. Support
                # reactions are gravity-baseline-subtracted (same basis as
                # the established linear THA recorder).
                from components.shared.response_recorders import (
                    append_base_shear, support_resultants,
                    write_base_shear_roof_curve, write_recorder_index, write_rows)
                from components.nonlinear_time_history.device_recording import (
                    active_device_catalog, prepare_device_sampler,
                    summarize_device_demands)
                source_model_data_path=model.parent/"OpenSees_Complete_Model_Data_V118.json"
                if not set(support_nodes).issubset(node_tags):
                    raise ValueError("Verified reaction support tags are missing from the assembled model.")
                devices=[]
                device_samplers=[]
                taylor_baseline = taylor_case.live_baseline(taylor, ops, report)
                device_history=[]
                missing_recorder_evidence=[]
                if source_model_data_path.is_file():
                    source_model_data=json.loads(source_model_data_path.read_text(encoding="utf-8-sig"))
                    devices=active_device_catalog(model.parent,source_model_data.get("frames",[]))
                    for device in devices:
                        if device["tag"] not in ops.getEleTags():
                            raise ValueError("Activated FVD/BRB tag missing from model: "+str(device["tag"]))
                        if required_fvd and device["kind"] == "FVD" and ops.eleType(device["tag"]).lower() != "twonodelink":
                            raise ValueError(f"FVD {device['tag']} was not assembled as a twoNodeLink.")
                        device_samplers.append(prepare_device_sampler(
                            ops,device,source_model_data["nodes"]))
                else:
                    missing_recorder_evidence.append("OpenSees_Complete_Model_Data_V118.json unavailable: device channels not recorded")
                if required_fvd and {d["tag"] for d in devices if d["kind"] == "FVD"} != required_fvd:
                    raise ValueError("The assembled FVD tags differ from the checked layout.")
                base_reaction_reference=(support_resultants(ops,support_nodes)
                                         if support_nodes else None)
                csv_path=out / f"NBC105_NLTHA_{case}_history.csv"
                stream=HistoryStream(csv_path)
                history_metadata(csv_path,config['model_script'],stories,config['limit_state'],status='running')
                next_progress_at=time.perf_counter()+10.
                lines = []
                def record_accepted():
                    sample_clock=time.perf_counter()
                    row = {"time_s": float(ops.getTime())}
                    ag_xy = uniform_acceleration(ops, xy_patterns, length_to_m=model_length_to_m)
                    row["ground_accel_X_m_s2"], row["ground_accel_Y_m_s2"] = ag_xy
                    for story in stories:
                        disp = ops.nodeDisp(story["node"])
                        accel = ops.nodeAccel(story["node"])
                        for i, axis in enumerate("XY"):
                            rel = float(accel[i]) * model_length_to_m
                            row[f"{story['story_name']}_U{axis}_relative_accel_m_s2"] = rel
                            row[f"{story['story_name']}_U{axis}_absolute_accel_m_s2"] = rel + ag_xy[i]
                        row[f"{story['story_name']}_UX_m"] = (float(disp[0])-gravity_offsets[story["node"]][0]) * model_length_to_m
                        row[f"{story['story_name']}_UY_m"] = (float(disp[1])-gravity_offsets[story["node"]][1]) * model_length_to_m
                        row[f"{story['story_name']}_RZ_rad"] = float(disp[5])-gravity_offsets[story["node"]][5] if len(disp)>5 else 0.
                    for i, story in enumerate(stories):
                        for axis, col in (("X", "UX"), ("Y", "UY")):
                            current = row[f"{story['story_name']}_{col}_m"]
                            below = row[f"{stories[i-1]['story_name']}_{col}_m"] if i else 0.0
                            row[f"{story['story_name']}_drift_{axis}"] = (current - below) / story["height"]
                    if support_nodes:
                        append_base_shear(row,ops,support_nodes,base_reaction_reference)
                    if devices:
                        # Recorder errors are explicit; never label incomplete
                        # force/stroke histories as completed device demands.
                        sampled=[sample() for sample in device_samplers]
                        device_history.extend(sampled)
                    row["accepted_internal_substeps"] = 1
                    # A successful Newton return code cannot by itself certify
                    # finite accepted-state response. Detect corrupt rows before
                    # writing a misleading completed NLTHA history.
                    from components.nonlinear_time_history.full_record_gate import (
                        verify_numeric_accepted_row)
                    # Snapshot the watched wall BEFORE appending a purported
                    # accepted history row; rc=0 can still conceal nonfinite
                    # E-SFI wall/connected-node channels. This preserves
                    # onset evidence even when the normal story recorder fails.
                    if first_step_diagnostic and not any(
                            path.name=="FIRST_ACCEPTED_STEP.json"
                            for path in first_step_files):
                        from components.nonlinear_time_history.first_step_transition import (
                            require_accepted_focused_step)
                        focused=write_focus("FIRST_ACCEPTED_STEP")
                        summarize_focus()
                        require_accepted_focused_step(focused)
                    verify_numeric_accepted_row(row, row_index=len(lines))
                    lines.append(row)
                    stream.append(row)
                    profiler.internal_steps+=1
                    profiler.sample_seconds+=time.perf_counter()-sample_clock
                from components.shared.transient_runtime import (
                    verify_post_start_history, history_completion_message)
                initial_time=float(ops.getTime())
                profiler.solve_clock=time.perf_counter()
                for step in range(nsteps):
                    dt_this = min(dt, max(0.0, duration - float(ops.getTime())))
                    if dt_this <= 1.0e-12: break
                    try:
                        substeps = _advance_nonlinear_interval(
                            ops, dt_this, on_accept=record_accepted,
                            diagnostics=profiler.solver_diagnostics)
                    except Exception:
                        if first_step_diagnostic:
                            summarize_focus()
                        raise
                    if (step + 1) % max(1, nsteps // 20) == 0 or time.perf_counter()>=next_progress_at:
                        print(f"[PROGRESS] {case}: {step + 1}/{nsteps} steps, t={ops.getTime():.3f}s", flush=True)
                        profiler.progress(step+1,nsteps);stream.flush();next_progress_at=time.perf_counter()+10.
                history_gate=verify_post_start_history(lines,initial_time,duration,
                    full_record_duration,dt,ops.getTime())
                if not history_gate['full_record_completed']:
                    case_status = 'COMPLETED_TRUNCATED_TRIAL'
                profiler.add('transient_with_recording',profiler.solve_clock)
                phase_clock=time.perf_counter()
                # SECTION 18.6 — Save case history and response/drift summary.
                csv_path = out / f"NBC105_NLTHA_{case}_history.csv"
                stream.close()
                history_metadata(csv_path,config['model_script'],stories,config['limit_state'])
                from components.shared.response_recorders import write_recorder_index
                recorded_files=[(csv_path.name,[
                    "accepted-step master displacement and relative/absolute acceleration",
                    "accepted-step master drift"])]
                if support_nodes and lines:
                    roofcurve=out/f"NBC105_NLTHA_{case}_Base_Shear_Roof.csv"
                    write_base_shear_roof_curve(roofcurve,lines,stories[-1]["story_name"])
                    recorded_files.append((roofcurve.name,[
                        "signed incremental base shear X/Y", "synchronous roof UX/UY"]))
                if devices and device_history:
                    device_path=out/f"NBC105_NLTHA_{case}_Device_Force_Stroke.csv"
                    demands_path=out/f"NBC105_NLTHA_{case}_Device_Demands.csv"
                    if taylor:
                        comparison = out/f"NBC105_NLTHA_{case}_Taylor_FVD_Demands.csv"
                        write_rows(comparison, taylor_case.demand_rows(taylor, device_history, taylor_baseline))
                        recorded_files.append((comparison.name,["Taylor force and incremental piston travel review"]))
                    write_rows(device_path,device_history)
                    write_rows(demands_path,summarize_device_demands(device_history,device_catalog=devices))
                    recorded_files.extend([
                        (device_path.name,["actual solver FVD/BRB force/velocity/stroke"]),
                        (demands_path.name,["unqualified peak device demands and signed work"])])
                write_recorder_index(out, "nonlinear_time_history_"+case,
                    recorded_files,
                    notes=["UniformExcitation yields native ground-relative accelerations.",
                           "Absolute acceleration adds the applied signed ground acceleration from the active native patterns.",
                           "Base reactions exclude initial gravity load.",
                           "FVD/BRB energy sign is unverified; not a dissipation qualification.",
                           *missing_recorder_evidence],
                    filename="NBC105_NLTHA_"+case+"_Recorder_Index.json")
                from OpenSees_Response_Checks_V132 import export_history_checks
                edge_peaks=export_history_checks(lines,stories,out,case,config['limit_state'],config['model_script'])
                drift_limit = drift_limit_ratio(config["limit_state"])
                peak = {"case": case, "pair_id": motion["pair_id"], "field_type": motion.get("field_type", "Custom"), "orientation": orientation,
                    "status": case_status, "full_record_duration_s": full_record_duration,
                    "scale_factor": motion["scale"], "acceleration_units": motion["units"], "record_dt_min_s": dt_record,
                    "analysis_dt_max_s": dt, "duration_s": duration, "requested_steps": nsteps,
                    "history_completion_gate": history_gate,
                    "initial_state_evidence": initial_state,
                    "peak_roof_UX_m": max(abs(r[f"{stories[-1]['story_name']}_UX_m"]) for r in lines),
                    "peak_roof_UY_m": max(abs(r[f"{stories[-1]['story_name']}_UY_m"]) for r in lines),
                    "minimum_roof_UX_m": min(r[f"{stories[-1]['story_name']}_UX_m"] for r in lines),
                    "maximum_roof_UX_m": max(r[f"{stories[-1]['story_name']}_UX_m"] for r in lines),
                    "minimum_roof_UY_m": min(r[f"{stories[-1]['story_name']}_UY_m"] for r in lines),
                    "maximum_roof_UY_m": max(r[f"{stories[-1]['story_name']}_UY_m"] for r in lines),
                    "peak_story_drift_X": max(abs(r[f"{s['story_name']}_drift_X"]) for r in lines for s in stories),
                    "peak_story_drift_Y": max(abs(r[f"{s['story_name']}_drift_Y"]) for r in lines for s in stories),
                    "minimum_story_drift_X": min(r[f"{s['story_name']}_drift_X"] for r in lines for s in stories),
                    "maximum_story_drift_X": max(r[f"{s['story_name']}_drift_X"] for r in lines for s in stories),
                    "minimum_story_drift_Y": min(r[f"{s['story_name']}_drift_Y"] for r in lines for s in stories),
                    "maximum_story_drift_Y": max(r[f"{s['story_name']}_drift_Y"] for r in lines for s in stories),
                    "drift_limit_ratio": drift_limit, "drift_basis": "OPENSEES_ACTUAL",
                    "drift_screen_X": "PASS" if max(abs(r[f"{s['story_name']}_drift_X"]) for r in lines for s in stories) <= drift_limit else "REVIEW",
                    "drift_screen_Y": "PASS" if max(abs(r[f"{s['story_name']}_drift_Y"]) for r in lines for s in stories) <= drift_limit else "REVIEW",
                    "damping_model":damping_model,"damping_check_scope":"Initial eigenmodes; committed-stiffness Rayleigh ratios can change during yielding",
                    "linear_solver": linear_solver,
                    "base_shear_recording": "SIGNED_GRAVITY_SUBTRACTED" if support_nodes else "NOT_RECORDED",
                    "floor_acceleration_recording": "RELATIVE_AND_ABSOLUTE_UX_UY_AT_ACCEPTED_STEPS",
                    "active_device_count": len(devices),
                    "device_demand_recording": "RECORDED_UNQUALIFIED" if devices else "NO_ACTIVE_MAPPED_DEVICE",
                    "recorder_missing_evidence": missing_recorder_evidence,
                    "rayleigh_alphaM_s-1": alpha_m, "rayleigh_betaKcommitted_s": beta_kc,
                    "rayleigh_calibration_periods_s": periods, "checked_modal_damping": modal_damping,
                    "rayleigh_scope": rayleigh_scope, "rayleigh_assignment": rayleigh_assignment,
                    "history_csv": str(csv_path), "model_readiness_manifest": readiness["path"]}
                for axis,value in edge_peaks.items():
                    peak['master_peak_story_drift_'+axis]=peak['peak_story_drift_'+axis]
                    peak['floor_edge_peak_story_drift_'+axis]=value
                    peak['peak_story_drift_'+axis]=max(peak['peak_story_drift_'+axis],value)
                    peak['drift_screen_'+axis]='PASS' if peak['peak_story_drift_'+axis]<=drift_limit else 'REVIEW'
                # Stable M0-M6 comparison interface. These values use the
                # same accepted-step history as the underlying NLTHA report;
                # there is no independent peak-time splicing for one channel.
                peak["max_story_drift_X"]=peak["peak_story_drift_X"]
                peak["max_story_drift_Y"]=peak["peak_story_drift_Y"]
                peak["peak_roof_torsion_rad"]=max(
                    abs(row[f"{stories[-1]['story_name']}_RZ_rad"]) for row in lines)
                if support_nodes:
                    peak["peak_base_shear_X_kN"]=max(abs(row["base_shear_X_kN"]) for row in lines)
                    peak["peak_base_shear_Y_kN"]=max(abs(row["base_shear_Y_kN"]) for row in lines)
                else:
                    # Never manufacture zero base shear from an unknown support.
                    peak["peak_base_shear_X_kN"]=None
                    peak["peak_base_shear_Y_kN"]=None
                profiler.add('case_exports_and_drift',phase_clock)
                peak['performance']=profiler.finish()
                records.append(peak)
                from components.inputs.output_contract import atomic_json
                atomic_json(out / f"NBC105_NLTH_{case}_Case_Summary.json", peak)
                print(history_completion_message(case,history_gate,
                    f"steps={history_gate['accepted_states']}, dt={dt:.6g}s, full record={full_record_duration:.6g}s, peak drifts X/Y={peak['peak_story_drift_X']:.6g}/{peak['peak_story_drift_Y']:.6g}",
                    declared_truncated=case_status=="COMPLETED_TRUNCATED_TRIAL"),flush=True)
            finally:
                if stream is not None:stream.close()
                if not profiler.complete:
                    if stream is not None:history_metadata(stream.path,config['model_script'],stories,config['limit_state'],status='incomplete / inspect failure log')
                    profiler.finish('failed',str(sys.exc_info()[1]))
                try: ops.wipe()
                except Exception: pass
    # NBC §8.1.3 statistic is applied to pair-level response demands. The two
    # required direction-swapped runs are enveloped within each orthogonal pair;
    # the response statistic is then selected by the number of record pairs.
    pair_peak_keys = ("peak_roof_UX_m", "peak_roof_UY_m", "peak_story_drift_X", "peak_story_drift_Y")
    pair_demands = []
    for pair_id in dict.fromkeys(r["pair_id"] for r in records):
        pair_cases = [r for r in records if r["pair_id"] == pair_id]
        demand = {"pair_id": pair_id, "field_type": pair_cases[0].get("field_type", "Custom"),
                  "orientations_included": [r["orientation"] for r in pair_cases]}
        for key in pair_peak_keys:
            demand[key] = max(r[key] for r in pair_cases)
        pair_demands.append(demand)

    def _aggregate_pair_set(selected, label):
        n_pairs = len(selected)
        if n_pairs == 7:
            method = "REVIEW_REQUIRED: NBC §8.1.3 wording does not specify exactly seven"
            aggregate = {key: None for key in pair_peak_keys}
        elif n_pairs < 7:
            method = "maximum of pair-level orientation envelopes (fewer than 7 pairs)"
            aggregate = {key: max(d[key] for d in selected) for key in pair_peak_keys} if selected else {}
        else:
            method = "arithmetic mean of pair-level orientation envelopes (more than 7 pairs)"
            aggregate = {key: sum(d[key] for d in selected) / n_pairs for key in pair_peak_keys} if selected else {}
        for axis in ("X", "Y"):
            key = f"peak_story_drift_{axis}"
            if aggregate.get(key) is not None:
                aggregate[f"drift_screen_{axis}"] = drift_ratio_status(aggregate[key], config["limit_state"])
        return {"set": label, "pair_count": n_pairs, "statistic": method, "response_demands": aggregate}

    aggregation = {"all_selected_pairs": _aggregate_pair_set(pair_demands, "all selected records")}
    for field_type in dict.fromkeys(d["field_type"] for d in pair_demands):
        subset = [d for d in pair_demands if d["field_type"] == field_type]
        aggregation[f"{field_type.lower().replace('-', '_')}_subset"] = _aggregate_pair_set(subset, field_type)

    x_envelope = None
    if config.get("motion_mode") == "X_ONLY_SCREENING":
        x_envelope = {"basis": "maximum across six individual X records per NBC §8.1.3 (<7 records)",
            "peak_roof_UX_m": max(r["peak_roof_UX_m"] for r in records),
            "peak_story_drift_X": max(r["peak_story_drift_X"] for r in records),
            "drift_screen_X": drift_ratio_status(max(r["peak_story_drift_X"] for r in records), config["limit_state"])}
    summary = {"standard": "NBC 105:2025", "analysis": "Nonlinear paired-component time history", "input_mode": config.get("motion_mode", "PAIRED_3D"),
        "directional_scope": "X-only screening; not a full NBC paired-component 3D verification" if config.get("motion_mode") == "X_ONLY_SCREENING" else f"{len(motions)} selected orthogonal 3D pairs; XY and YX orientations",
        "record_metadata": {"site_soil": "C", "period_range_s": [0.05, 6.0], "record_set": "User-selected X-only SeismoMatch/PEER screening records"} if config.get("motion_mode") == "X_ONLY_SCREENING" else LTH_MATCHING_METADATA,
        "model_length_unit": model_length_unit, "model_acceleration_unit": model_acceleration_unit,
        "clauses": ["3.2.3", "8.1.1", "8.1.2", "8.1.3", "9.3.2", "9.3.3"],
        "model_script": config["model_script"], "input_identity": identity, "model_readiness_manifest": readiness, "limit_state_context": config["limit_state"], "torsion_sensitive": config["torsion_sensitive"],
        "linear_solver": config.get("linear_solver", DEFAULT_NLTHA_SYSTEM),
        "convergence_tolerance": convergence_tol, "transient_max_iterations": max_iterations,
        "record_pairs": len(motions) if config.get("motion_mode") != "X_ONLY_SCREENING" else 0,
        "individual_record_count": len(motions), "motion_case_count": len(records),
        "pair_aggregation_guidance": "For each orthogonal pair, the two required swapped-orientation analyses are enveloped by taking the larger peak demand for each response quantity. NBC §8.1.3 then selects maximum for fewer than 7 pairs or arithmetic mean for more than 7 pairs. The supplied combined suite has 8 pairs; near-field (6) and far-field (2) subgroup statistics are reported separately for comparison. Exactly 7 is left flagged because the clause wording does not specify it.",
        "response_aggregation_by_record_set": aggregation, "pair_level_orientation_envelopes": pair_demands,
        "X_only_screening_envelope": x_envelope,
        "T1_x_s": config["T1_x_s"], "T1_y_s": config["T1_y_s"], "Tn_x_s": config["Tn_x_s"], "Tn_y_s": config["Tn_y_s"],
        "damping_target_percent": config["damping_ratio_percent"], "time_step_rule": "min(record digitization interval, T1/100, Tn, 0.01 s)",
        "member_action_rule": "Nonlinear inelastic deformation demands require material-standard limits under NBC 9.3.3.2. Do not divide nonlinear response actions by Rmu using the elastic-history rule. Component capacities and acceptance remain separately reviewed.",
        "records": records, "elapsed_seconds": time.perf_counter() - start,
        "workbook_publication": {"status": "PENDING"}}
    summary["analysis_completion"] = (
        "TRUNCATED_DIAGNOSTIC_TRIAL — not a completed record suite or design assessment"
        if any(record["status"] == "COMPLETED_TRUNCATED_TRIAL" for record in records)
        else "FULL_RECORDS_COMPLETED — model validation and design acceptance remain separate")
    summary["trial_duration_requested_s"] = float(config.get("trial_duration_s", 0.0))
    (out / "NBC105_Nonlinear_Time_History_Summary_V116.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    # Optional overview plot and workbook; raw histories remain in CSV regardless.
    warnings = []
    try:
        with operation_timing(out, "Nonlinear time-history overview plots"):
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            labels = [r["case"] for r in records]
            fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
            for i,axis in enumerate(('X','Y')):
                axes[i,0].bar(labels,[r['peak_roof_U'+axis+'_m']*1000 for r in records],color='#315b8a')
                axes[i,0].set(title='Peak relative roof displacement '+axis,ylabel='mm')
                axes[i,1].bar(labels,[r['peak_story_drift_'+axis] for r in records],color='#bb4a55')
                axes[i,1].set(title='Peak interstorey drift '+axis,ylabel='drift ratio')
                for ax in axes[i]:ax.tick_params(axis='x',rotation=25,labelsize=7);ax.grid(axis='y',alpha=.25)
            scope=('TRUNCATED DIAGNOSTIC TRIAL' if any(
                record["status"] == "COMPLETED_TRUNCATED_TRIAL" for record in records)
                else 'PRELIMINARY' if config.get('preliminary_selection') else 'Selected suite')
            fig.suptitle(f"{config['limit_state']} | Nonlinear time history | {scope} | XY / YX")
            fig.savefig(out / "NBC105_Nonlinear_Time_History_V116.png", dpi=170); plt.close(fig)
            if config.get("motion_mode") == "X_ONLY_SCREENING":
                fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
                for record in records:
                    hist = _read_csv(record["history_csv"])
                    roof_key = f"{stories[-1]['story_name']}_UX_m"
                    ax.plot([float(r["time_s"]) for r in hist], [1000 * float(r[roof_key]) for r in hist], linewidth=.7, label=record["pair_id"])
                ax.set(title="X-direction screening: relative roof displacement histories", xlabel="Time (s)", ylabel="Relative roof Ux (mm)")
                ax.grid(True, alpha=.25); ax.legend(fontsize=7, ncol=2)
                fig.savefig(out / "NBC105_Nonlinear_Time_History_Roof_UX_Histories_V116.png", dpi=160); plt.close(fig)
    except Exception as exc:
        warnings.append(f"Matplotlib overview unavailable: {exc}")
    try:
        with operation_timing(out, "Nonlinear time-history Excel export"):
            from components.inputs.output_contract import publish_history_workbook
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
            wb = Workbook(); ws = wb.active; ws.title = "Case Summary"
            headers = list(records[0]) if records else []
            ws.append(headers)
            for r in records: ws.append([excel_cell(r.get(h)) for h in headers])
            for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="244062")
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            agg_sheet = wb.create_sheet("NBC Aggregation")
            agg_sheet.append(["Record set", "Pair count", "NBC statistic", *pair_peak_keys, "Drift screen X", "Drift screen Y"])
            for group in aggregation.values():
                response = group["response_demands"]
                agg_sheet.append([group["set"], group["pair_count"], group["statistic"],
                    *[response.get(k) for k in pair_peak_keys], response.get("drift_screen_X"), response.get("drift_screen_Y")])
            agg_sheet.freeze_panes = "A2"
            for c in agg_sheet[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="244062")
            info = wb.create_sheet("Method and checks")
            for row in [("Standard", "NBC 105:2025"), ("Analysis", "Nonlinear inelastic time history"), ("References", "§§3.2.3, 8.1.1–8.1.3, 9.3.2–9.3.3"),
                        ("Rayleigh formulation", "C = alphaM*M + betaKcommitted*Kcommitted"),
                        ("Rayleigh coefficients", "alphaM=2*zeta*w1*w2/(w1+w2); betaKcommitted=2*zeta/(w1+w2)"),
                        ("Damping cap", "Rayleigh damping checked at selected modes; <=5% per NBC §8.1.1; FVD device damping is explicit and must not be double-counted"),
                        ("Time step", "min(record digitization interval, T1/100, Tn, 0.01 s)"),
                        ("Ground motion scaling", "User-supplied; target matching is not performed by this utility"),
                        ("Gravity state", "Model-builder must complete gravity first; runner then calls ops.loadConst('-time',0.0)"),
                        ("Relative response", "UniformExcitation node response is relative to ground motion"),
                        ("Aggregation", summary["pair_aggregation_guidance"]),
                        ("Drift screening", "ULS 0.025; SLS 0.006 per numerical values in NBC §5.5.3. §8.1.3.1 cross-references §5.6, which is accidental eccentricity in the 2025 edition; this discrepancy is flagged for engineer review."),
                        ("Design boundary", "Nonlinear component acceptance uses material-standard deformation limits (NBC 9.3.3.2); no elastic-history Rmu reduction is applied.")]: info.append(row)
            info.column_dimensions["A"].width = 28; info.column_dimensions["B"].width = 110
            for i, record in enumerate(records, 1):
                # Preserve every time-history result as a separate worksheet too.
                rows = _read_csv(record["history_csv"])
                sh = wb.create_sheet(f"Hist{i}_{record['orientation']}"[:31])
                if rows:
                    sh.append(list(rows[0]))
                    for r in rows: sh.append([r.get(h) for h in rows[0]])
                    for c in sh[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="244062")
                    sh.freeze_panes = "A2"; sh.auto_filter.ref = sh.dimensions
            digest = publish_history_workbook(wb, out, stage="NLTHA", filename=_WORKBOOK_NAME)
            summary["workbook_publication"] = {"status": "PUBLISHED", "sha256": digest}
    except Exception as exc:
        summary["workbook_publication"] = {"status": "FAILED"}
        warnings.append(f"Excel workbook unavailable: {exc}")
    summary['selected_pair_ids']=config.get('selected_pair_ids')
    summary['preliminary_selection']=bool(config.get('preliminary_selection',False))
    if any(record["status"] == "COMPLETED_TRUNCATED_TRIAL" for record in records):
        summary['assessment_scope']='TRUNCATED DIAGNOSTIC TRIAL — not a completed time-history assessment'
    else:
        summary['assessment_scope']='PRELIMINARY SETUP CHECK — not a completed suite assessment' if config.get('preliminary_selection') else 'Selected suite; review record-set adequacy independently'
    if warnings: summary["output_warnings"] = warnings
    (out / "NBC105_Nonlinear_Time_History_Summary_V116.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[COMPLETE] {len(records)} motion/orientation cases; elapsed={summary['elapsed_seconds']:.2f}s; output={out}", flush=True)
    for warning in warnings: print(f"[WARNING] {warning}", flush=True)


class NonlinearTimeHistoryGUI:
    """Provide the Tk window that configures and launches nonlinear time-history runs. [REF docs/source/components/nonlinear_time_history/runner_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    def __init__(self, parent=None, *, peer_pairs=None):
        global tk, ttk, filedialog, messagebox
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        self.win = tk.Toplevel(parent) if parent else tk.Tk()
        self.win.title("OpenSeesPy — Nonlinear Time History | NBC 105:2025")
        self.win.geometry("1120x880"); self.win.minsize(900, 700)
        self.model = tk.StringVar(); self.python = tk.StringVar(value=sys.executable)
        self.model_length_unit = tk.StringVar(value="m")
        self.support_case=tk.StringVar(value="PHYSICAL_32")
        self.seismic_mass_policy=tk.StringVar(value="SOURCE_DISTRIBUTED")
        self.lintel_model=tk.StringVar(value=LINTEL_MODEL_CHOICES[0])
        self.lintel_demand=tk.StringVar(value=LINTEL_DEMAND_CHOICES[0])
        self.lintel_spectrum=tk.StringVar(value="")
        self.lintel_modes = tk.StringVar(value="30")
        self._vu_process = None
        self.win.bind("<Destroy>", self._stop_lintel_on_close, add="+")
        self.manifest = tk.StringVar(); self.stories = tk.StringVar(); self.output = tk.StringVar(); self.readiness = tk.StringVar()
        self.damping_model=tk.StringVar(value="Rayleigh committed")
        self.linear_solver=tk.StringVar(value=DEFAULT_NLTHA_SYSTEM)
        self.require_storey13_fvd=tk.BooleanVar(value=False)
        self.taylor_workbook=tk.StringVar(value="")
        self.expected_outrigger = tk.StringVar(value="")
        self.expected_cap = tk.StringVar(value="")
        self.expected_geometry_sha256 = None
        self.strict_tolerance = tk.BooleanVar(value=False)
        # [REF L046 PEER TBI 2017; LATBSDC 2020] default 2.5%; 5% needs explicit opt-in.
        self.damping = tk.StringVar(value="2.5"); self.p1 = tk.StringVar(); self.p2 = tk.StringVar()
        self.damping_five_percent = tk.BooleanVar(value=False)
        self.t1x = tk.StringVar(); self.t1y = tk.StringVar(); self.tnx = tk.StringVar(); self.tny = tk.StringVar()
        self.nmodes = tk.StringVar(value="20"); self.ls = tk.StringVar(value="ULS")
        self.trial_duration = tk.StringVar(value="0")
        self._output_is_automatic=True
        self.torsion = tk.BooleanVar(value=True); self.running = False
        self.motion_mode = tk.StringVar(value=LTH_DEFAULT_MODE)
        self.x_scale = tk.StringVar(value="1.0")
        self.pair_scale = tk.StringVar(value="1.0")
        self.peer_pairs = LTH_DEFAULT_PEER_PAIRS if peer_pairs is None else peer_pairs
        self.x_record_paths = (list(LTH_DEFAULT_X_RECORDS) if peer_pairs is None
                               else [row["x_path"] for row in self.peer_pairs])
        self.y_record_paths = list(LTH_DEFAULT_Y_RECORDS)
        self.execute = tk.BooleanVar(value=RUN_NONLINEAR_TIME_HISTORY)
        self._build()
        ttk.Button(self.win,text='Refresh available project inputs',command=self._refresh_available).pack(anchor='w')
        self.win.after_idle(lambda:self._refresh_available() if not self.model.get() else None)
        # Initial selection comes from the export manifest. Coalesce model and
        # ULS/SLS changes into one deferred source-specific period refresh.
        # Modal elastic periods remain references, not NLTHA stiffness approval.
        self._period_refresh_queued = False
        self._readiness_selection_model = None
        self.model.trace_add('write',lambda *_:self._queue_period_refresh())
        self.ls.trace_add('write',lambda *_:self._queue_period_refresh())
        self.support_case.trace_add('write',lambda *_:self._queue_period_refresh())
        self.seismic_mass_policy.trace_add('write',lambda *_:self._queue_period_refresh())
        self.nmodes.trace_add('write',lambda *_:self._queue_period_refresh())

    def _refresh_available(self):
        if self.model.get():
            self._sync_readiness_for_selected_model()
            self._refresh_known()
        else:
            from OpenSees_Linear_Autofill_V124 import populate_available
            populate_available(self,role='nonlinear_model_script')

    def _model_options(self):
        from components.model.input_identity import parse_storeys
        outrigger = getattr(self, "expected_outrigger", None)
        cap = getattr(self, "expected_cap", None)
        return dict(expected_outrigger_storeys=parse_storeys(outrigger.get()) if outrigger is not None else None,
                    expected_cap_truss_storeys=parse_storeys(cap.get()) if cap is not None else None,
                    expected_geometry_sha256=getattr(self, "expected_geometry_sha256", None),
                    support_case=self.support_case.get(), seismic_mass_policy=self.seismic_mass_policy.get(),
                    lintel_model=self.lintel_model.get(), lintel_demand_source=self.lintel_demand.get(),
                    lintel_spectrum=self.lintel_spectrum.get().strip())

    def _preview_lintel_conversion(self):
        from components.model.lintel_beam_hinge import preview_text
        try:
            config = dict(self._model_options(), model_script=self.model.get().strip())
            _selected_model_identity(config)
            text = preview_text(self.lintel_model.get(), self.model.get().strip(), self.lintel_demand.get(),
                                limit_state=self.ls.get(), support_case=self.support_case.get(),
                                mass_policy=self.seismic_mass_policy.get(), spectrum=self.lintel_spectrum.get().strip())
        except Exception as exc:
            messagebox.showerror("Lintel preview", str(exc), parent=self.win)
            return
        messagebox.showinfo("Lintel coupling-beam conversion", text, parent=self.win)

    def _analyze_lintel_demand(self):
        """Launch the selected interpreter. Poll from Tk and allow native cancellation."""
        from tempfile import TemporaryFile
        from components.model.lintel_beam_hinge import DEMAND_FILENAME, env_value_for_choice
        from components.model.lintel_demand_opensees import spectrum_inputs
        from components.shared.eigen_solver import validated_mode_count
        from components.shared.repository_paths import runtime_repo_root
        if self._vu_process is not None:
            self._vu_process.kill()
            self._vu_cancelled = True
            return
        try:
            model = Path(self.model.get().strip()).resolve()
            spectrum = Path(self.lintel_spectrum.get().strip()).resolve()
            basis = env_value_for_choice(self.lintel_model.get()).replace("OFF", "")
            if not model.is_file() or not spectrum.is_file() or not basis:
                raise ValueError("Select the model script, a coupling beam stiffness and a spectrum JSON.")
            cfg = spectrum_inputs(json.loads(spectrum.read_text(encoding="utf-8-sig")))
            if cfg["limit_state"] != self.ls.get():
                raise ValueError("The spectrum limit state must match the selected ULS/SLS context.")
            modes = validated_mode_count(self.lintel_modes.get())
            _selected_model_identity(dict(self._model_options(), model_script=str(model)))
            out = model.parent / DEMAND_FILENAME
            cmd = [self.python.get().strip(), "-m", "components.model.lintel_demand_opensees",
                   "--folder", str(model.parent), "--spectrum", str(spectrum), "--basis", basis,
                   "--nmodes", str(modes), "--out", str(out)]
            env = dict(os.environ, OPENSEES_SUPPORT_CASE=self.support_case.get(),
                       OPENSEES_SEISMIC_MASS_POLICY=self.seismic_mass_policy.get(), PYTHONUTF8="1")
            root = runtime_repo_root(__file__, globals().get("_component_source"))
            log = TemporaryFile()
            try:
                proc = subprocess.Popen(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT, env=env)
            except Exception:
                log.close()
                raise
        except Exception as exc:
            messagebox.showerror("Lintel Vu analysis", str(exc), parent=self.win)
            return
        self._vu_process = proc
        self._vu_cancelled = False
        self.vu_button.configure(text="Cancel Vu analysis")

        def poll():
            code = proc.poll()
            if code is None:
                self.win.after(250, poll)
                return
            self._vu_process = None
            self.vu_button.configure(text="Analyze lintel Vu in OpenSees")
            log.seek(0)
            tail = log.read().decode("utf-8", errors="replace")[-1500:]
            log.close()
            if self._vu_cancelled:
                messagebox.showinfo("Lintel Vu analysis", "Cancelled.", parent=self.win)
            elif code:
                messagebox.showerror("Lintel Vu analysis", "Analysis failed or mass gate blocked use.\n" + tail, parent=self.win)
            else:
                messagebox.showinfo("Lintel Vu analysis", f"Written to {out}\n{tail}", parent=self.win)

        self.win.after(250, poll)

    def _stop_lintel_on_close(self, event):
        if event.widget is self.win and self._vu_process is not None:
            self._vu_process.kill()

    def _queue_period_refresh(self):
        if self._period_refresh_queued:
            return
        self._period_refresh_queued = True
        self.win.after_idle(self._apply_period_refresh)

    def _apply_period_refresh(self):
        self._period_refresh_queued = False
        self._sync_readiness_for_selected_model()
        self._refresh_known()

    def _sync_readiness_for_selected_model(self):
        """[REF docs/source/components/nonlinear_time_history/runner_and_gui.py.md]
        On builder changes, never retain an unrelated approved/template manifest.
        Do not overwrite any human-saved readiness evidence or signoff.
        """
        model=Path(self.model.get()).expanduser() if self.model.get() else None
        selected=str(model.resolve()) if model is not None and model.is_file() else ''
        if selected == self._readiness_selection_model:
            return
        self._readiness_selection_model=selected
        if not selected:
            self.readiness.set('')
            return
        from components.model.readiness import select_model_bound_readiness
        draft=model.with_name('OpenSees_Model_Readiness_Draft_'+model.stem+'_V134.json')
        reviewed=select_model_bound_readiness(model,(
            draft,model.with_name('OpenSees_Model_Readiness_V116.json')))
        self.readiness.set(str(reviewed) if reviewed else '')
        if hasattr(self,'log'):
            self.log.insert('end','[NLTHA READINESS SOURCE] '+(
                str(reviewed) if reviewed else 'No exact-model and SHA-bound readiness draft found; '
                'use Prepare / inspect readiness checklist.')+'\\n')

    def _refresh_known(self):
        """[REF components/inputs/analysis_autofill.py] Recompute source-bound periods."""
        path = Path(self.model.get()) if self.model.get() else None
        if path is None or not path.is_file():
            from components.inputs.analysis_autofill import clear_history_reference
            clear_history_reference(self,'Selected nonlinear model builder is missing.')
            if self._output_is_automatic:self.output.set('')
            return
        try:
            from OpenSees_Linear_Autofill_V124 import populate_linear
            if self._output_is_automatic:
                from components.inputs.output_layout import export_root_for
                self.output.set(str(export_root_for(path.resolve().parent)/"07_NONLINEAR_TIME_HISTORY"))
            result = populate_linear(self,path.resolve().parent)
            self.log.insert('end','[NLTHA PERIOD SOURCE] ' +
                            ' '.join(result.get('notes',[])) + '\n')
        except Exception as exc:
            self.log.insert('end','[NLTHA PERIOD SOURCE BLOCKED] '+str(exc)+'\n')

    def _browse(self, variable, kind, title):
        if kind == "file": value = filedialog.askopenfilename(title=title, parent=self.win, filetypes=[("CSV files", "*.csv"), ("Python files", "*.py"), ("All files", "*.*")])
        elif kind == "python": value = filedialog.askopenfilename(title=title, parent=self.win, filetypes=[("Python executable", "python.exe"), ("All files", "*.*")])
        else: value = filedialog.askdirectory(title=title, parent=self.win)
        if value:
            variable.set(value)
            if variable is self.output:self._output_is_automatic=False

    def _entry(self, parent, label, variable, browse=None):
        row = ttk.Frame(parent); row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=30).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True)
        if browse: ttk.Button(row, text="Browse…", command=browse).pack(side="left", padx=(5, 0))

    def _build(self):
        from OpenSees_Research_UI_V123 import scrollable_form
        from components.ui import nbc105_section9

        root = scrollable_form(self.win)
        ttk.Label(root, text="NBC 105:2025 NONLINEAR TIME HISTORY", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Button(root, text="Open §9 analysis review",
                   command=lambda: nbc105_section9.launch(self.win)).pack(anchor="w", pady=(3, 8))
        ttk.Label(root, text="Nonlinear Newmark 3D transient analysis • orthogonal record pairs • solver fallbacks and bounded step subdivision • drift histories + audit outputs", wraplength=1060).pack(anchor="w", pady=(3, 8))
        inputs = ttk.LabelFrame(root, text="1. Reviewed nonlinear OpenSees model and project inputs", padding=8); inputs.pack(fill="x")
        self._entry(inputs, "Nonlinear model-builder script", self.model, lambda: self._browse(self.model, "file", "Select complete nonlinear OpenSeesPy model script"))
        self._entry(inputs, "Python interpreter with OpenSeesPy", self.python, lambda: self._browse(self.python, "python", "Select OpenSeesPy Python interpreter"))
        case_row=ttk.Frame(inputs);case_row.pack(fill="x",pady=3)
        ttk.Label(case_row,text="Foundation node case",width=30).pack(side="left")
        ttk.Combobox(case_row,textvariable=self.support_case,
            values=("PHYSICAL_32","SOURCE_76","WALL_BASE_97"),
            state="readonly",width=20).pack(side="left")
        ttk.Label(case_row,text="Mass operator").pack(side="left",padx=(16,5))
        ttk.Combobox(case_row,textvariable=self.seismic_mass_policy,
            values=("SOURCE_DISTRIBUTED","STORY_LUMPED_NBC"),
            state="readonly",width=22).pack(side="left")
        lintel_row=ttk.Frame(inputs);lintel_row.pack(fill="x",pady=2)
        ttk.Label(lintel_row,text="Lintel model").pack(side="left")
        ttk.Combobox(lintel_row,textvariable=self.lintel_model,values=LINTEL_MODEL_CHOICES,state="readonly",width=46).pack(side="left",padx=5)
        ttk.Button(lintel_row,text="Convert lintel shells to coupling beams: preview",command=self._preview_lintel_conversion).pack(side="left")
        demand_row=ttk.Frame(inputs);demand_row.pack(fill="x",pady=2)
        ttk.Combobox(demand_row,textvariable=self.lintel_demand,values=LINTEL_DEMAND_CHOICES,state="readonly",width=52).pack(side="left")
        ttk.Entry(demand_row,textvariable=self.lintel_spectrum,width=34).pack(side="left",padx=5)
        ttk.Button(demand_row,text="Spectrum JSON...",command=lambda:self.lintel_spectrum.set(filedialog.askopenfilename(parent=self.win,title="Spectrum inputs JSON (soil, Z, I, rmu, omegau, omegas, limit_state)") or self.lintel_spectrum.get())).pack(side="left")
        ttk.Label(lintel_row, text="Vu modes").pack(side="left", padx=(12, 4))
        ttk.Entry(lintel_row, textvariable=self.lintel_modes, width=6).pack(side="left")
        self.vu_button = ttk.Button(demand_row, text="Analyze lintel Vu in OpenSees", command=self._analyze_lintel_demand)
        self.vu_button.pack(side="left", padx=5)
        ttk.Label(inputs,text="Shell panels are the default. Coupling beams use the selected Vu source. OpenSees demand requires at least 90% mass in both directions. Candidate only.",wraplength=980).pack(anchor="w")
        ttk.Label(inputs,text="32 physical foundations primary; 76/97 diagnostic restraints. Floor-lumped mass changes dynamics and requires independent ETABS validation.",
                  wraplength=980).pack(anchor="w")
        unit_row = ttk.Frame(inputs); unit_row.pack(fill="x", pady=3)
        ttk.Label(unit_row, text="Model length unit", width=30).pack(side="left")
        ttk.Combobox(unit_row, textvariable=self.model_length_unit, values=("m", "mm"), state="readonly", width=10).pack(side="left")
        ttk.Label(unit_row, text="Choose the length unit used by the model script (kN–m–s or kN–mm–s). g records are converted to m/s² or mm/s²; response displacements are exported in metres.", wraplength=780).pack(side="left", padx=8)
        mode_row = ttk.Frame(inputs); mode_row.pack(fill="x", pady=3)
        ttk.Label(mode_row, text="Ground-motion input mode", width=30).pack(side="left")
        mode_box = ttk.Combobox(mode_row, textvariable=self.motion_mode, state="readonly", values=(LTH_DEFAULT_MODE, LTH_X_ONLY_MODE))
        mode_box.pack(side="left", fill="x", expand=True)
        self._entry(inputs, "Optional custom pair manifest CSV", self.manifest, lambda: self._browse(self.manifest, "file", "Select custom ground motion pair manifest"))
        self._entry(inputs, "Common X/Y pair scale factor", self.pair_scale)
        from OpenSees_Pair_Selection_V128 import PairSelector
        self.pair_selector=PairSelector(inputs,self.manifest,self.peer_pairs)
        ttk.Label(inputs, text=f"Default: {len(LTH_DEFAULT_PEER_PAIRS)} preloaded X/Y pairs: 6 near-field + 2 far-field, matched in SeismoMatch for Soil C over 0.05–6 s. Both components use the same factor (1.0 preserves your verified records); XY and YX orientations run. A custom manifest replaces this default set.", wraplength=1040, foreground="#45556b").pack(anchor="w", pady=(2, 5))
        xrow = ttk.Frame(inputs); xrow.pack(fill="x", pady=3)
        ttk.Label(xrow, text="X-only screening records", width=30).pack(side="left")
        self.x_count = ttk.Label(xrow, text=f"{len(self.x_record_paths)} files selected (SeismoMatch PEER text)")
        self.x_count.pack(side="left", fill="x", expand=True)
        ttk.Button(xrow, text="Select X records…", command=self._select_x_records).pack(side="left", padx=(5, 0))
        ttk.Button(inputs, text="Inspect exact selected X/Y record durations (read-only)",
                   command=self._show_record_durations).pack(anchor="w", pady=(3, 5))
        self._entry(inputs, "Common X record scale factor", self.x_scale)
        ttk.Label(inputs, text="X-only screening remains available separately; those records are not substituted for missing Y components. Pair defaults preserve the user-supplied PEER/SeismoMatch time histories and parse each component's own time step and units.", wraplength=1040, foreground="#45556b").pack(anchor="w", pady=(2, 5))
        self._entry(inputs, "Story master-node CSV", self.stories, lambda: self._browse(self.stories, "file", "Select story master-node mapping"))
        self._entry(inputs, "NLTHA readiness manifest", self.readiness, lambda: self._browse(self.readiness, "file", "Select completed OpenSees_Model_Readiness_V116.json"))
        ttk.Button(inputs,text="Prepare / inspect model-bound readiness checklist",command=lambda:__import__("OpenSees_Readiness_GUI_V134").launch(self.win,self.model.get(),self.readiness)).pack(anchor="w")
        self._entry(inputs, "Taylor design workbook", self.taylor_workbook, self._open_taylor)
        for label, variable in (("Expected outrigger storeys", self.expected_outrigger),
                                ("Expected cap storeys", self.expected_cap)):
            row = ttk.Frame(inputs)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label).pack(side="left")
            ttk.Entry(row, textvariable=variable, width=14).pack(side="left", padx=8)
        ttk.Button(inputs, text="Taylor Excel • copy, review and stage Storey 13 + cap", command=self._open_taylor).pack(anchor="w")
        ttk.Button(inputs, text="Stage independent Storey 13 FVD sizing…",
                   command=self._open_storey13_fvd_sizing).pack(anchor="w")
        ttk.Checkbutton(inputs, text="Require an active 20-link Storey 13 FVD layout for this run",
                        variable=self.require_storey13_fvd).pack(anchor="w")
        ttk.Button(inputs,text="Run separate literature nonlinear demo (no building approval)",command=lambda:__import__("OpenSees_Literature_Demo_GUI_V137").launch(self.win)).pack(anchor="w")
        ttk.Button(inputs,text="Run damped-outrigger NLTHA with FVDs (research, runs now)",command=self._open_damped_nltha).pack(anchor="w")
        ttk.Button(inputs,text="Outrigger storey sweep and FVD review",command=lambda:self._open_damped_nltha("OUTRIGGER_STOREY_STUDY")).pack(anchor="w")
        ttk.Button(inputs,text="My own checks (runs, walls, solver, braces, tests)",command=lambda:self._open_damped_nltha("MY_OWN_CHECKS")).pack(anchor="w")
        ttk.Button(inputs,text="Reports folder, curves, code clauses and literature",command=lambda:self._open_damped_nltha("RESULTS_AND_SOURCES")).pack(anchor="w")
        ttk.Button(inputs,text="Current building: exploratory nonlinear frames / elastic walls",command=lambda:__import__("OpenSees_Building_Exploratory_GUI_V138").launch(self.win,Path(self.model.get()).parent,self.output.get())).pack(anchor="w")
        self._entry(inputs, "Auto stage output / custom override", self.output, lambda: self._browse(self.output, "dir", "Select output folder"))
        ttk.Button(inputs, text="Write CSV templates", command=self._templates).pack(anchor="e", pady=(5, 0))
        params = ttk.LabelFrame(root, text="2. NBC period, damping and time-step checks", padding=8); params.pack(fill="x", pady=8)
        trial_row=ttk.Frame(params);trial_row.pack(fill="x",pady=(0,4))
        ttk.Label(trial_row,text="Maximum history interval (s; 0 = full record)").pack(side="left")
        ttk.Entry(trial_row,textvariable=self.trial_duration,width=10).pack(side="left",padx=6)
        ttk.Label(trial_row,text="Example: 0.1 runs only the first 0.1 s for a numerical diagnostic; it is not a full-record result. The nonlinear model and readiness checks are still required.",foreground="#9a3412",wraplength=790).pack(side="left",padx=4)
        damping_row=ttk.Frame(params);damping_row.pack(fill='x')
        ttk.Label(damping_row,text='Nonlinear viscous damping model').pack(side='left')
        ttk.Combobox(damping_row,textvariable=self.damping_model,values=['Rayleigh committed','Modal (initial eigenbasis)'],state='readonly',width=30).pack(side='left')
        ttk.Checkbutton(params,text='Allow inherent damping above 2.5% (up to the NBC 105 §8.1.1 cap of 5%) — explicit opt-in',variable=self.damping_five_percent).pack(anchor='w')
        ttk.Label(params,text='Damping is a project assumption: default 2.5% (tall-building practice), 5% is a cap, not a measured value. Rayleigh damping is applied only to structural elements; FVD/BRB/truss/link elements are excluded. Modal damping uses converged Newton iterations; explicit FVD damping remains separate. See Chopra & McKenna (2016), doi:10.1002/eqe.2622.',wraplength=1060).pack(anchor='w')
        solver_row=ttk.Frame(params);solver_row.pack(fill="x",pady=3)
        ttk.Label(solver_row,text="Sparse linear equation solver").pack(side="left")
        ttk.Combobox(solver_row,textvariable=self.linear_solver,values=LINEAR_SYSTEMS,state="readonly",width=20).pack(side="left",padx=6)
        ttk.Label(solver_row,text="UmfPack is the default. Compare SparseGeneral or BandGeneral on this model; runtime depends on size and sparsity. Mumps is unavailable in the tested OpenSeesPy 3.8.0 environment.",wraplength=760).pack(side="left",padx=6)
        tolerance_row = ttk.Frame(params)
        tolerance_row.pack(fill="x", pady=3)
        ttk.Label(tolerance_row, text="Convergence tolerance defaults to 1e-6").pack(side="left")
        ttk.Checkbutton(tolerance_row, text="Strict tolerance (1e-7)",
                        variable=self.strict_tolerance).pack(side="left", padx=10)
        grid = ttk.Frame(params); grid.pack(fill="x")
        fields = [("ULS/SLS context", self.ls), ("Damping target (%) — max 5", self.damping), ("Rayleigh period 1 (s)", self.p1), ("Rayleigh period 2 (s)", self.p2),
                  ("T1 X (s)", self.t1x), ("T1 Y (s)", self.t1y), ("Tn X (s), ≥90% mass", self.tnx), ("Tn Y (s), ≥90% mass", self.tny), ("Modes to check for ζ≤5%", self.nmodes)]
        for i, (label, var) in enumerate(fields):
            ttk.Label(grid, text=label).grid(row=i // 3, column=(i % 3) * 2, sticky="w", padx=(0, 4), pady=3)
            if var is self.ls: ttk.Combobox(grid, textvariable=var, values=("ULS", "SLS"), state="readonly", width=11).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="ew", padx=(0, 12))
            else: ttk.Entry(grid, textvariable=var, width=12).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="ew", padx=(0, 12))
        for c in range(6): grid.columnconfigure(c, weight=1 if c % 2 else 0)
        ttk.Label(params,text="The ULS/SLS context is passed to the selected builder (which may apply implemented state-specific stiffness modifiers) and labels outputs; it does not load a second ETABS model or derive service-load combinations. With only a ULS export, an SLS-labelled run is not independently validated. Verify service loads, effective stiffness, periods and motion/scaling basis before treating it as an SLS result.",wraplength=1060,foreground="#9a3412").pack(anchor="w",fill="x",pady=(4,2))
        ttk.Checkbutton(params, text="Torsionally sensitive 3D structure (requires at least 3 orthogonal motion pairs)", variable=self.torsion).pack(anchor="w", pady=(5, 0))
        ttk.Label(params, text="T1 is from NBC §5.1 (lesser adopted period); Tn is the highest mode needed for 90% mass participation in each axis. Obtain/verify these in the Modal Analysis GUI. The chosen Rayleigh calibration periods and checked modal damping must keep all inspected modes ≤5%.", wraplength=1060, foreground="#8a3412").pack(anchor="w", pady=(5, 0))
        ttk.Label(root, text="Readiness is intentionally strict: the nonlinear model must already contain the reviewed ETABS geometry, wall opening mesh and coupling beams, calibrated wall/frame materials, compatible slab/diaphragm representation, reconciled area/frame loads and seismic mass, completed gravity/P-Delta, modal checks, and the selected SHS/FVD/BRB scenario. This tool freezes that completed gravity state with loadConst(time=0) and runs nonlinear Newmark. It cannot make a missing ETABS-to-OpenSees subsystem complete. The manifest is an explicit user checklist, not an automatic certification.", wraplength=1060, foreground="#8a3412").pack(anchor="w", pady=(0, 8))
        ttk.Button(root, text="NBC site spectrum + optional X/Y scale diagnostic (A–D)", command=self._open_spectrum_tool).pack(anchor="w", pady=(0, 6))
        ttk.Button(root,text='Refresh known project / modal parameters',command=self._refresh_known).pack(anchor='w',pady=(0,6))
        ttk.Checkbutton(root, text="RUN_NONLINEAR_TIME_HISTORY = True  —  enable execution (default False)", variable=self.execute).pack(anchor="w", pady=(0, 4))
        run_row = ttk.Frame(root); run_row.pack(anchor="w", pady=(0, 8))
        ttk.Button(run_row, text="Run NBC Nonlinear Time-History Cases", command=self._run).pack(side="left")
        ttk.Button(run_row, text="Independent research batch", command=self._open_research_batch).pack(side="left", padx=8)
        # [REF components/ui/output_folder.py] shared output-folder action.
        from components.ui.output_folder import add_open_output_button
        add_open_output_button(run_row, lambda:getattr(self,"_last_case_folder",None) or self.output.get(), window=self.win, padx=8)
        from components.shared.case_status import panel
        self.case_board=panel(root)
        ttk.Button(root,text='Performance objectives / component acceptance',command=lambda:__import__('components.validation.nonlinear_performance',fromlist=['launch']).launch(self.win,getattr(self,"_last_run_output",None) or self.output.get())).pack(anchor='w',pady=4)
        ttk.Button(root,text='Completed run graphs / Excel / unit audit',command=lambda:__import__('OpenSees_History_Results_V134').launch(self.win,getattr(self,"_last_run_output",None) or self.output.get())).pack(anchor='w',pady=4)
        from components.ui.history_review_tools import export_review_zip_dialog
        review_actions = ttk.Frame(root); review_actions.pack(fill="x", pady=(0, 6))
        ttk.Button(review_actions, text="Copy complete run log",
                   command=lambda: (self.win.clipboard_clear(),
                                    self.win.clipboard_append(self.log.get("1.0", "end-1c")))).pack(side="left", padx=(0, 8))
        ttk.Button(review_actions, text="Export nonlinear results ZIP (local)",
                   command=lambda: export_review_zip_dialog(self.win, getattr(self,"_last_run_output",None) or self.output.get(), "nonlinear")).pack(side="left")
        tabs = ttk.Notebook(root); tabs.pack(fill="both", expand=True)
        from components.ui.history_review_tools import attach_text_scrollbar
        log_panel = ttk.Frame(tabs)
        self.log = tk.Text(log_panel, bg="#0b1220", fg="#dbeafe", insertbackground="white", font=("Cascadia Mono", 9), wrap="none")
        attach_text_scrollbar(log_panel, self.log)
        tabs.add(log_panel, text="Run log")
        notes_panel = ttk.Frame(tabs)
        notes = tk.Text(notes_panel, wrap="word", font=("Segoe UI", 10)); notes.insert("1.0", "NBC 105:2025 nonlinear time-history guide\n\n• §9.3: nonlinear response-history analysis needs a 3D nonlinear model, gravity/P-Delta state, damping, compatible wall/brace material laws, and documented ground-motion scaling.\n• §9.3.2.2: use the ULS target C(T)/Ωu over Tn through √Rμ × T1; each scale factor is 0.33–3.0; a 3D pair uses the lower of X/Y factors for both components. Pre-matched SeismoMatch records are passed unchanged at factor 1.0 unless the verified project workflow says otherwise.\n• §9.3.2.4: Δt ≤ record digitization interval, T1/100, Tn and 0.01 s. Tn is its own upper bound (not Tn/100).\n• §9.3.2.3 / 9.3.3: run both horizontal component orientations within each record pair and apply the code response statistic to pair-level envelopes.\n• Soil spectra: §4.1.2, Eq. 4.1(2), Table 4-1. Select site class from geotechnical evidence under §4.1.3.3; Kirtipur Ward 10 is listed as D in Table 4-3, subject to site investigation.\n• Damping: two-term Rayleigh coefficients are calculated at user-entered periods; the five-percent limit is checked on selected modes. Explicit FVD dissipation must not be counted again as Rayleigh damping. Nonlinear model material damping is separate from record scaling.\n• Drift screen: NBC §5.5.3 states 0.025 ULS and 0.006 SLS; review the NBC §9.3.3.1 cross-reference discrepancy before treating the screen as design acceptance. This runner reports drift and histories only; no member design is performed.\n• Solver recovery: Newton, NewtonLineSearch, KrylovNewton and ModifiedNewton are attempted; only then is the requested step recursively divided, within a bounded subdivision depth. A failed case remains a failure; convergence recovery does not establish model validity.\n\nReadiness gate: the JSON sign-off manifest must be complete for wall openings/coupling beams, frame and wall material calibration, area loads, total floor seismic mass, slab/diaphragm representation, gravity/P-Delta, modal checks, brace/device scenario, and independent benchmark checks. This is a user review record, not automated verification.\n\nReferences\n• NBC 105:2025 §§4.1.1–4.1.3, 5.1, 5.2, 5.5.3, 8.1.1–8.1.3, 9.3.2–9.3.3. DUDBC: https://www.dudbc.gov.np/pages/building-code/\n• OpenSeesPy Path TimeSeries: https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html\n• OpenSeesPy UniformExcitation: https://openseespydoc.readthedocs.io/en/latest/src/uniformExcitation.html\n• OpenSeesPy Newmark: https://openseespydoc.readthedocs.io/en/latest/src/newmark.html\n• E-SFI-MVLEM-3D: Kolozvari, Lopez & Massone (2023), Eng. Struct. 294, 116700, doi:10.1016/j.engstruct.2023.116700; https://github.com/kkolozvari/E-SFI-MVLEM-3D\n\nMatched SeismoMatch/PEER input values, sampling intervals and units are read from the records and preserved. g-to-model-unit conversion is separate from spectrum scaling.")
        notes.configure(state="disabled"); attach_text_scrollbar(notes_panel, notes); tabs.add(notes_panel, text="NBC clauses + citations")
        from components.nonlinear_time_history.headless_run_tab import build_tab as _headless_tab
        tabs.add(_headless_tab(tabs), text="Exploratory full run (headless)")

    def _open_research_batch(self):
        from components.ui import nltha_batch_gui

        model = Path(self.model.get()).expanduser()
        if not model.is_file() or model.suffix.casefold() != ".py":
            messagebox.showwarning("Batch case", "Select the model script for the case that will own the batch output.",
                                   parent=self.win)
            return None
        return nltha_batch_gui.launch(self.win, model.resolve().parent)

    def _templates(self):
        folder = filedialog.askdirectory(title="Choose where to write CSV templates", parent=self.win)
        if not folder: return
        p = Path(folder)
        (p / "NBC105_LTH_Motion_Pairs_Template.csv").write_text("pair_id,component_x_path,component_y_path,dt_x_s,dt_y_s,units,scale_factor\nPair01,record_X.dat,record_Y.dat,0.005,0.005,g,1.0\n", encoding="utf-8-sig")
        (p / "NBC105_LTH_Story_Master_Nodes_Template.csv").write_text("story_number,story_name,master_node_tag,elevation_m\n1,Storey 1,101,3.0\n2,Storey 2,201,6.0\n", encoding="utf-8-sig")
        messagebox.showinfo("Templates written", f"Edit the verified templates in:\n{p}", parent=self.win)

    def _open_spectrum_tool(self):
        try:
            from NBC105_Spectrum_Scaling_V115 import launch_spectrum_gui
            app=launch_spectrum_gui(self.win)
            from OpenSees_Linear_Autofill_V124 import populate_spectrum
            populate_spectrum(app,self)
        except Exception as exc:
            messagebox.showerror("NBC spectrum tool", f"Could not open the V115 site-spectrum module:\n{exc}", parent=self.win)

    def _show_record_durations(self):
        """Preview actual record durations without starting or approving NLTHA.

        Uses the same PEER/SeismoMatch parser as the solver; duration is
        (sample_count - 1) * sample_interval, not NPTS * DT. The two
        component durations remain distinct; an XY/YX case covers the
        longer component interval and must not silently trim or pad inputs.
        """
        from tkinter.scrolledtext import ScrolledText
        try:
            x_only = self.motion_mode.get() == LTH_X_ONLY_MODE
            config = {
                "motion_mode": "X_ONLY_SCREENING" if x_only else "PAIRED_3D",
                "peer_x_paths": self.x_record_paths,
                "x_scale_factor": float(self.x_scale.get()),
                "pair_scale_factor": float(self.pair_scale.get()),
                "use_preloaded_peer_pairs": not x_only and not self.manifest.get().strip(),
                "peer_pairs": self.peer_pairs,
                "motion_manifest": self.manifest.get().strip(),
                **self._model_options(),
                "story_nodes_csv": self.stories.get().strip(),
                "model_script": self.model.get().strip(),
                "torsion_sensitive": True,
                "preliminary_selection": True,
            }
            if not x_only:
                config.update(self.pair_selector.config())
            if not config["story_nodes_csv"]:
                raise ValueError("Select the story master-node CSV first; the shared input preflight needs it.")
            motions, _ = _read_inputs(config)
            lines = ["READ-ONLY GROUND MOTION DURATION AUDIT",
                     "Duration = (NPTS - 1) × DT. No record editing, trimming or scaling.",
                     "These are input durations, not completed analysis durations.", ""]
            total_full_case_seconds = 0.0
            total_selected_analysis_seconds = 0.0
            total_orientation_runs = 0
            for motion in motions:
                nx = len(motion["x"])
                dx = float(motion["dt_x"])
                tx = (nx - 1) * dx
                lines.append(f"{motion['pair_id']} | X: NPTS={nx}, DT={dx:.8g} s, duration={tx:.6f} s")
                if motion.get("mode") != "X_ONLY":
                    ny = len(motion["y"])
                    dy = float(motion["dt_y"])
                    ty = (ny - 1) * dy
                    lines.append(f"    Y: NPTS={ny}, DT={dy:.8g} s, duration={ty:.6f} s | "
                                 f"XY/YX case interval={max(tx, ty):.6f} s")
                    if abs(tx - ty) > max(dx, dy):
                        lines.append("    REVIEW: X/Y durations differ; verify pair provenance and end behavior.")
                requested = float(self.trial_duration.get())
                analyzed, full, status = _analysis_duration_s(
                    motion, "X_ONLY" if motion.get("mode") == "X_ONLY" else "XY", requested)
                lines.append(f"    Planned analysis={analyzed:.6f} s / full={full:.6f} s | {status}")
                orientation_count = 1 if motion.get("mode") == "X_ONLY" else 2
                total_orientation_runs += orientation_count
                total_full_case_seconds += full * orientation_count
                total_selected_analysis_seconds += analyzed * orientation_count
                lines.append("")
            lines.extend([
                "TOTALS (SUM OF INDEPENDENT CASE SIMULATION INTERVALS)",
                f"Selected records/pairs: {len(motions)}",
                f"Selected orientations: {total_orientation_runs}",
                f"Full-case cumulative integration duration: {total_full_case_seconds:.3f} s",
                f"Requested cumulative integration duration: {total_selected_analysis_seconds:.3f} s",
                "This is NOT elapsed CPU/wall-clock time or a code acceptance result.",
            ])
            dialog = tk.Toplevel(self.win)
            dialog.title("NLTHA — verified component and pair record durations")
            dialog.geometry("900x580")
            view = ScrolledText(dialog, wrap="none", font=("Consolas", 10))
            view.pack(fill="both", expand=True, padx=8, pady=8)
            view.insert("1.0", "\n".join(lines))
            view.configure(state="disabled")
            ttk.Button(dialog, text="Copy duration audit",
                       command=lambda: (dialog.clipboard_clear(),
                                        dialog.clipboard_append("\n".join(lines)))).pack(pady=4)
            ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=4)
        except Exception as exc:
            messagebox.showerror("Ground-motion duration preflight", str(exc), parent=self.win)

    def _select_x_records(self):
        paths = filedialog.askopenfilenames(title="Select matched X-direction SeismoMatch / PEER text records", parent=self.win, filetypes=[("Earthquake text records", "*.txt *.AT2 *.at2"), ("All files", "*.*")])
        if paths:
            self.x_record_paths = list(paths)
            self.x_count.configure(text=f"{len(paths)} files selected")


    def _open_readiness_blockers_dialog(self, config, diagnosis):
        """Scrollable readiness refusal; never sets human approval true."""
        from components.model.readiness import format_readiness_review
        from tkinter import filedialog
        from tkinter.scrolledtext import ScrolledText

        content = format_readiness_review(diagnosis)
        dialog = tk.Toplevel(self.win)
        dialog.title("NLTHA blocked — source/model readiness")
        dialog.geometry("1050x710")
        dialog.minsize(700, 480)
        ttk.Label(
            dialog,
            text=(f"Analysis did not start — {len(diagnosis.get('blockers', []))} "
                  "unresolved engineering/model prerequisites"),
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=12, pady=(10, 5))
        ttk.Label(
            dialog,
            text=("Production NLTHA cannot be approved by code. Review source "
                  "materials, 32 physical foundations, gravity/P-Delta, FSAM "
                  "calibration and record inputs. Separate Stage 38 is research-only."),
            wraplength=995,
        ).pack(anchor="w", padx=12, pady=(0, 7))
        viewer = ScrolledText(dialog, wrap="word", font=("Consolas", 10))
        viewer.pack(fill="both", expand=True, padx=12, pady=5)
        viewer.insert("1.0", content)
        viewer.configure(state="disabled")
        buttons = ttk.Frame(dialog)
        buttons.pack(fill="x", padx=12, pady=(6, 12))

        def copy_report():
            dialog.clipboard_clear()
            dialog.clipboard_append(content)

        def save_report():
            selected = filedialog.asksaveasfilename(
                parent=dialog,
                title="Save local unapproved NLTHA readiness evidence list",
                defaultextension=".txt",
                filetypes=[("Text report", "*.txt"), ("Markdown report", "*.md")],
                initialfile="NLTHA_Readiness_Blockers_UNAPPROVED.txt",
            )
            if not selected:
                return
            try:
                Path(selected).write_text(content, encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Cannot save readiness report", str(exc),
                                     parent=dialog)
                return
            messagebox.showinfo(
                "Local diagnostic saved",
                "Report saved locally; no model or approval changed.\n" +
                str(selected),
                parent=dialog,
            )

        def open_checklist():
            model = Path(config.get("model_script", "")).expanduser()
            if not model.is_file():
                messagebox.showerror("Model source missing",
                                     "Select a real nonlinear model script first.",
                                     parent=dialog)
                return
            try:
                __import__("OpenSees_Readiness_GUI_V134").launch(
                    self.win, str(model), self.readiness)
            except Exception as exc:
                messagebox.showerror("Cannot open model-bound checklist",
                                     str(exc), parent=dialog)

        def choose_reviewed_builder():
            selected = filedialog.askopenfilename(parent=dialog,
                title="Select the builder with calibrated project materials",
                filetypes=[("OpenSeesPy builder", "*.py")])
            if selected:
                self.model.set(selected)
                selected_stories = Path(selected).with_name("OpenSees_Complete_Story_Masters_V118.csv")
                if selected_stories.is_file():
                    self.stories.set(str(selected_stories))
                self._sync_readiness_for_selected_model()
                self._refresh_known()
                dialog.destroy()

        ttk.Button(buttons, text="Open model-bound readiness checklist",
                   command=open_checklist).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Select calibrated model…",
                   command=choose_reviewed_builder).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Open exploratory setup…",
                   command=lambda: __import__("OpenSees_Building_Exploratory_GUI_V138").launch(
                       self.win, Path(self.model.get()).parent, self.output.get())).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Run damped NLTHA (research)…",
                   command=self._open_damped_nltha).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Copy all blockers",
                   command=copy_report).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Save report locally",
                   command=save_report).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Close",
                   command=dialog.destroy).pack(side="right")
        return dialog

    def _open_taylor(self):
        from components.ui.taylor_design import launch
        model = Path(self.model.get()).expanduser()
        def select(folder, workbook):
            self.taylor_workbook.set(str(workbook))
            self.require_storey13_fvd.set(False)
            if folder:
                self.readiness.set("")
                masters = folder/"OpenSees_Complete_Story_Masters_V118.csv"
                self.stories.set(str(masters) if masters.is_file() else "")
                self.model_length_unit.set("m")
                self.model.set(str(folder/"OpenSees_Complete_Nonlinear_Model.py"))
        launch(self.win, model.parent if model.is_file() else None, select, self.taylor_workbook.get())

    def _open_damped_nltha(self, action=None):
        """Open the shared research run form. The production gate stays unchanged.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        from components.ui.opensees_studio_case import load_case
        from components.ui.studio_device_workflow import ACTIONS, RUN_ACTION, open_workflow
        try:
            case = load_case(Path(self.model.get()).expanduser().parent)
            if not case.can_launch_analyses:
                raise ValueError("This export is not assembled yet.")
            return open_workflow(self.win, case, tab=ACTIONS[action or RUN_ACTION])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Damped NLTHA", str(exc), parent=self.win)

    def _open_storey13_fvd_sizing(self):
        from components.sections.fvd_nonlinear_resize import launch
        model = Path(self.model.get()).expanduser()
        if not model.is_file():
            messagebox.showerror("Select a model builder first", "Choose the current assembled case.", parent=self.win)
            return
        launch(self.win, model.parent)

    def _run(self):
        if self.running: return
        if getattr(self, "_vu_process", None) is not None:
            messagebox.showwarning("Lintel Vu", "Finish or cancel the Vu analysis first.", parent=self.win)
            return
        try:
            if not self.execute.get():
                self.log.delete("1.0", "end")
                self.log.insert("end", "[OFF] RUN_NONLINEAR_TIME_HISTORY is False. Review the nonlinear model, readiness manifest, matched records, scale, periods and damping first.\n")
                return
            x_only = self.motion_mode.get() == LTH_X_ONLY_MODE
            use_preloaded_pairs = (not x_only) and (not self.manifest.get().strip())
            required=[('Rayleigh period 1 (s)',self.p1),('Rayleigh period 2 (s)',self.p2),('NBC T1 X (s)',self.t1x),('Tn X at 90% mass (s)',self.tnx)]
            if not x_only:required += [('NBC T1 Y (s)',self.t1y),('Tn Y at 90% mass (s)',self.tny)]
            missing=[label for label,var in required if not var.get().strip()]
            if missing:raise ValueError('Missing inputs: '+', '.join(missing)+'. Refresh project inputs or rerun Modal audit for the selected export and stiffness state.')
            values = {**self._model_options(), "modal_input_reference_status": getattr(self,"modal_reference_status",{}), "model_script": self.model.get().strip(), "python": self.python.get().strip(), "model_length_unit": self.model_length_unit.get(), "motion_manifest": self.manifest.get().strip(),
                "story_nodes_csv": self.stories.get().strip(), "model_readiness_json": self.readiness.get().strip(), "output_dir": self.output.get().strip(), "limit_state": self.ls.get(),
                "trial_duration_s": float(self.trial_duration.get()),
                "damping_ratio_percent": float(self.damping.get()), "damping_period_1_s": float(self.p1.get()), "damping_period_2_s": float(self.p2.get()),
                "linear_solver": self.linear_solver.get(),
                "T1_x_s": float(self.t1x.get()), "T1_y_s": float(self.t1y.get()) if self.t1y.get().strip() else None,
                "Tn_x_s": float(self.tnx.get()), "Tn_y_s": float(self.tny.get()) if self.tny.get().strip() else None,
                "modes_to_check": int(self.nmodes.get()), "torsion_sensitive": bool(self.torsion.get()),
                "motion_mode": "X_ONLY_SCREENING" if x_only else "PAIRED_3D", "peer_x_paths": self.x_record_paths,
                "x_scale_factor": float(self.x_scale.get()), "pair_scale_factor": float(self.pair_scale.get()),
                "use_preloaded_peer_pairs": use_preloaded_pairs, "peer_pairs": self.peer_pairs,
                "execute_nonlinear_time_history": True, "record_matching_metadata": LTH_MATCHING_METADATA}
            if not x_only:values.update(self.pair_selector.config())
            values["require_storey13_fvd"] = bool(self.require_storey13_fvd.get())
            if getattr(self, "taylor_workbook", None) is not None:
                values["taylor_workbook"] = self.taylor_workbook.get().strip()
            values["damping_model"]=self.damping_model.get()
            values["convergence_tolerance"] = (STRICT_CONVERGENCE_TOLERANCE if self.strict_tolerance.get()
                                               else DEFAULT_CONVERGENCE_TOLERANCE)
            values["inherent_damping_five_percent"]=bool(self.damping_five_percent.get())
            if values["model_script"]:
                _selected_model_identity(values)
            if values["model_script"] and not values["model_readiness_json"]:
                # No file chosen: make the UNAPPROVED model-bound draft so the run reaches the
                # real blocker list; this never approves anything.
                from components.model.readiness import ensure_readiness_draft
                prepared = ensure_readiness_draft(values["model_script"], "")
                if prepared:
                    values["model_readiness_json"] = str(prepared)
                    self.readiness.set(str(prepared))
                    self.log.insert("end", "[NLTHA READINESS DRAFT] Created or reused an UNAPPROVED draft: " + str(prepared) + "\n")
            required = ["model_script", "python", "story_nodes_csv", "output_dir", "model_readiness_json"]
            if not x_only and not use_preloaded_pairs: required.append("motion_manifest")
            for k in required:
                if not values[k]: raise ValueError(f"Select or enter {k.replace('_', ' ')}.")
            if not x_only and (values["T1_y_s"] is None or values["Tn_y_s"] is None):
                raise ValueError("The full paired 3D procedure needs T1 and Tn for both X and Y directions.")
            if values["damping_ratio_percent"] > 5.0: raise ValueError("NBC 105:2025 §8.1.1: viscous damping cannot exceed 5%; avoid double-counting explicit FVD damping.")
            if values["damping_ratio_percent"] > 2.5 and not values["inherent_damping_five_percent"]: raise ValueError("Damping above 2.5% requires the explicit opt-in checkbox (NBC 105 §8.1.1 cap 5%).")
            if values["modes_to_check"] < 1: raise ValueError("Check at least one eigenmode.")
            # Validate CSV and motion metadata before starting a long analysis.
            motions,_stories = _read_inputs(values)
            for motion in motions:
                for trial_orientation in (("X_ONLY",) if motion.get("mode") == "X_ONLY" else ("XY", "YX")):
                    _analysis_duration_s(
                        motion, trial_orientation, values["trial_duration_s"])
            try:
                _require_nonlinear_readiness(values)
            except (FileNotFoundError, RuntimeError) as readiness_error:
                # A source/model readiness refusal is not a native solver crash.
                from components.model.readiness import diagnose_nonlinear_readiness
                diagnosis = diagnose_nonlinear_readiness(values)
                self._open_readiness_blockers_dialog(values, diagnosis)
                self.log.insert("end", "[NLTHA PRECHECK BLOCKED] " +
                                str(len(diagnosis["blockers"])) +
                                " source/engineering prerequisites; no solver launched. " +
                                str(type(readiness_error).__name__) + "\n")
                return
            _check_required_fvd(values)
            from components.inputs.output_contract import prepare_history_run, record_case_status
            scope = _nltha_output_scope(values)
            self._run_contract_root=None
            if self._output_is_automatic:
                self._run_contract_root=prepare_history_run(
                    values["model_script"],"NLTHA",values["limit_state"],
                    scope,model_length_unit=values["model_length_unit"])
                out=self._run_contract_root/"02_RESULTS"
                record_case_status(self._run_contract_root,"RUNNING")
            else:
                from datetime import datetime
                from components.inputs.output_layout import owned_run_destination
                base=owned_run_destination(
                    Path(values["model_script"]).parent, "NLTHA",
                    "NLTH_"+values["limit_state"]+"_"+scope,
                    selected=values["output_dir"])
                base.mkdir(parents=True,exist_ok=True)
                out=base/f"NLTH_{values['limit_state']}_{scope}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
                out.mkdir(parents=True,exist_ok=True)
            values['output_dir']=str(out)
            self._last_run_output=str(out)
            self._last_case_folder=str(self._run_contract_root or out)
            from components.shared.case_status import CaseLedger
            orientations=('X_ONLY',) if x_only else ('XY','YX')
            self.case_board['ledger']=CaseLedger(
                out/'Time_History_Case_Status_V151.json',
                [f"{motion['pair_id']}_{orientation}"
                 for motion in motions for orientation in orientations])
            cfg = (self._run_contract_root/"00_INPUT_SOURCE" if self._run_contract_root else out) / "NBC105_Nonlinear_Time_History_RunConfig_V116.json"
            from OpenSees_Timing_V130 import StageTimer
            timer=StageTimer(cfg.parent,"Time-history configuration export")
            cfg.write_text(json.dumps(values, indent=2), encoding="utf-8");timer.finish("completed")
            self.log.delete("1.0", "end"); self.log.insert("end", f"[INFO] Configuration saved: {cfg}\n[INFO] Input mode: {values['motion_mode']}\n[INFO] Starting OpenSeesPy process…\n")
            self.case_board.update(process=None, cancelled=False)
            self.running = True
            threading.Thread(target=self._worker, args=(values["python"], cfg), daemon=True).start()
        except Exception as exc: messagebox.showerror("Input needs review", str(exc), parent=self.win)

    def _worker(self, python, cfg):
        from tkinter import TclError
        from components.inputs.output_contract import log_history_presentation_warning
        from components.shared.case_status import attach_history_process, update_history_case
        current_case=None
        ledger=self.case_board.get('ledger')
        contract_root = getattr(self, '_run_contract_root', None)
        try:
            with operation_timing(contract_root or cfg.parent, "Nonlinear time-history process") as operation:
                proc = subprocess.Popen([python, str(Path(__file__).resolve()), "--run", str(cfg)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, env={**dict(__import__('os').environ),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
                attach_history_process(self.case_board, proc)
                result_folder=Path(json.loads(cfg.read_text(encoding="utf-8"))["output_dir"])
                log_path = (contract_root/"01_LOGS" if contract_root else result_folder) / "NBC105_Nonlinear_Time_History_Run_V116.log"
                with log_path.open("w", encoding="utf-8") as logfile:
                    for line in proc.stdout:
                        logfile.write(line); logfile.flush()
                        current_case=update_history_case(ledger,line,current_case)
                        self.win.after(0, self._append_log, line)
                    code = proc.wait()
                    if ledger:ledger.finish_pending(
                        'Runner exited with code '+str(code)+' without a confirmed [OK] record-completion line.')
                    from components.shared.case_status import history_batch_exit_gate
                    gate=history_batch_exit_gate(
                        ledger,code,cancelled=bool(self.case_board.get("cancelled",False)))
                    end_line=(f"\n[{'SUCCESS' if gate['complete'] else gate['status']}] "
                              f"Process exit code {code}; {gate['reason']}. "
                              f"Persistent log: {log_path}\n")
                    logfile.write(end_line); logfile.flush()
                if not gate["complete"]:
                    status = "cancelled" if gate["status"] == "INTERRUPTED" else gate["status"].lower()
                    operation.finish(status, error=gate["reason"])
            self.win.after(0, self._append_log, end_line)
            if contract_root:
                from components.inputs.output_contract import record_case_status
                record_case_status(contract_root,gate["status"],
                                   message=gate["reason"])
                from components.inputs.output_contract import copy_history_presentation
                with operation_timing(contract_root, "Nonlinear time-history presentation copy") as operation:
                    for error in copy_history_presentation(
                        contract_root, result_folder, log_path, gate["complete"],
                        exclude_names=(_WORKBOOK_NAME,),
                    ):
                        operation.finish("partial", error=error)
                        warning = log_history_presentation_warning(log_path, error)
                        try:
                            self.win.after(0, self._append_log, warning)
                        except (RuntimeError, TclError):
                            pass  # Warning is already in the persistent log.
            if gate["complete"]:
                try:
                    self.win.after(0, lambda: __import__("OpenSees_History_Results_V134").launch(self.win, result_folder))
                except (RuntimeError, TclError) as exc:
                    log_history_presentation_warning(log_path, f"Could not open history results: {exc}")
        except Exception as exc:
            root=getattr(self,"_run_contract_root",None)
            if root:
                from components.inputs.output_contract import record_case_status
                try:record_case_status(root,"FAILED",message=str(exc))
                except (OSError,ValueError):pass
            if ledger:ledger.finish_pending('Runner/logging failure: '+str(exc))
            self.win.after(0, self._append_log, f"[FAILED] {exc}\n")
        finally: self.running = False

    def _append_log(self, line):
        try: self.log.insert("end", line); self.log.see("end")
        except tk.TclError: pass

    def run(self):
        from OpenSees_Window_Manager_V129 import analysis_window
        analysis_window(self.win)


def launch_nonlinear_time_history_gui(parent=None):
    """Open the NBC 105:2025 readiness-gated nonlinear time-history GUI. [REF docs/source/components/nonlinear_time_history/runner_and_gui.py.md (software rule; no external source)]"""
    gui = NonlinearTimeHistoryGUI(parent)
    gui.run()
    if parent is None:
        gui.win.mainloop()
    return gui


def main():
    """Run a config JSON via --run or open the nonlinear time-history GUI. [REF docs/source/components/nonlinear_time_history/runner_and_gui.py.md (software rule; no external source)]"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", help="Run an analysis config JSON")
    parser.add_argument("--strict-tolerance", action="store_true", help="Use NormDispIncr 1e-7 with --run")
    args = parser.parse_args()
    if args.strict_tolerance and not args.run:
        parser.error("--strict-tolerance requires --run")
    if args.run:
        run_started = time.perf_counter()
        try:
            config = json.loads(Path(args.run).read_text(encoding="utf-8"))
            if args.strict_tolerance:
                config.update(convergence_tolerance=STRICT_CONVERGENCE_TOLERANCE, final_relaxed_tolerance=None)
            _run_analysis(config)
        except Exception as exc:
            elapsed = time.perf_counter() - run_started
            print(f"[FAILED after {elapsed:.2f}s] {exc}\n{traceback.format_exc()}", flush=True)
            try: Path(args.run).with_name("NBC105_Nonlinear_Time_History_Error_V116.txt").write_text(f"Elapsed seconds: {elapsed:.3f}\n{exc}\n{traceback.format_exc()}", encoding="utf-8")
            except Exception: pass
            sys.exit(1)
    else:
        launch_nonlinear_time_history_gui()


if __name__ == "__main__": main()
