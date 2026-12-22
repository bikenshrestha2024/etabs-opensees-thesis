# -*- coding: utf-8 -*-
"""NBC 105:2025 elastic (linear) time-history analysis GUI and runner.

The GUI writes a transparent run configuration and launches this file in the
selected OpenSeesPy interpreter. The selected model-builder must create a
complete, genuinely linear 3D model and complete gravity preload. This tool
does not convert nonlinear fiber materials to elastic materials, select or
spectrum-match records, or perform member design.
"""
from __future__ import annotations

__release__ = '134'
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio, drift_ratio_status
from components.shared.component_history import MODES as TRANSFER_MODES
from components.shared.timing import operation_timing, timed_operation
from OpenSees_Transient_Runtime_V133 import CaseProfiler,save_workload,history_metadata,HistoryStream,acceleration_conversion

import argparse
import csv
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from OpenSees_Runtime_Utilities_V117 import add_path_excitation, excel_cell
from OpenSees_Step13_Analysis_Basis_V115 import rayleigh_coefficients, NBC105_MAX_LINEAR_DAMPING_RATIO

# ---------------------------------------------------------------------------
# SECTION 18 — LINEAR TIME-HISTORY USER SETTINGS (execution is OFF by default)
# Set this flag to True in the GUI only after checking the model and records.
# The supplied matched near-field and far-field X/Y components are configured
# as eight orthogonal pairs. The default runs both XY and YX orientations.
# X-only screening remains available separately. Preserve records at scale 1.0.
# ---------------------------------------------------------------------------
RUN_LINEAR_TIME_HISTORY = False
DEFAULT_LINEAR_TRANSIENT_SOLVER = "SparseGeneral"
_WORKBOOK_NAME = "NBC105_Linear_Time_History_V115.xlsx"
_OVERVIEW_FIGURE = "NBC105_Linear_Time_History_V115.png"
_ROOF_HISTORY_FIGURE = "NBC105_Linear_Time_History_Roof_UX_Histories_V115.png"
from OpenSees_Input_Records_V130 import (
    LTH_DEFAULT_MODE,LTH_X_ONLY_MODE,LTH_MATCHING_METADATA,
    LTH_DEFAULT_X_RECORDS,LTH_DEFAULT_Y_RECORDS,LTH_DEFAULT_PEER_PAIRS,
    _read_peer_text_record,_read_csv,_numeric_record,_read_manifest_component,_read_inputs)





# SECTION 18.1 — CSV / motion input validation (PEER text and paired records)








# SECTION 18.2 — Build one fresh model, freeze gravity, and configure damping
def select_diagnostic_duration(full_duration_s, trial_duration_s=None):
    """Return (actual seconds, truncated) without mislabelling full records.

    Args:
        full_duration_s: Full record duration in seconds, finite and positive.
        trial_duration_s: Optional requested diagnostic duration in seconds (None
            or "" selects the full record).

    Returns: (actual_s, truncated). actual_s is the smaller of the two durations;
    truncated is True only when actual_s is shorter than the full record by more
    than 1e-9 s.

    Raises: ValueError when either duration is not finite and positive.

    References:
        [REF docs/source/components/linear_time_history/runner_and_gui.py.md]

    Limitations: a truncated result is a diagnostic trial, not a full-record
    result and not code acceptance; the runner labels it
    TRUNCATED_DIAGNOSTIC_NOT_CODE_ACCEPTANCE.
    """
    full=float(full_duration_s)
    if not math.isfinite(full) or full<=0:
        raise ValueError("Full record duration must be finite and positive")
    if trial_duration_s in (None,""):
        return full,False
    requested=float(trial_duration_s)
    if not math.isfinite(requested) or requested<=0:
        raise ValueError("trial_duration_s must be finite and positive")
    actual=min(full,requested)
    return actual,actual<full-1e-9


def parse_linear_gui_numeric_inputs(raw, *, source_state, selected_state, x_only):
    """Fail before making history results when state/period inputs are missing.

    Do not treat empirical design T1 as the modal damping period. This
    validates numbers and source state; it does not verify native ETABS
    stiffness, source modal participation, P-Delta, or ground-motion scaling.

    References:
        [REF NBC105-2025 §5.1, §8.1.1, §8.1.2]
    """
    state=str(selected_state).strip().upper()
    source=str(source_state or '').strip().upper()
    if state not in ('ULS','SLS'):
        raise ValueError('Select either ULS or SLS for time-history context.')
    if source not in ('ULS','SLS'):
        raise ValueError('Current source model ULS/SLS identity unavailable; select a verified EDB export before running.')
    if state!=source:
        raise ValueError('Selected '+state+' conflicts with source model '+source+
                         '. Select the matching '+state+' export or change the GUI to '+source+
                         '; cannot reuse the other limit state period/stiffness basis.')
    names={
        'damping':'Damping target (%)',
        'p1':'Rayleigh period 1 (s)', 'p2':'Rayleigh period 2 (s)',
        't1x':'T1 X (s)', 't1y':'T1 Y (s)',
        'tnx':'Tn X (s)', 'tny':'Tn Y (s)',
        'nmodes':'Modes to check', 'x_scale':'X record scale factor',
        'pair_scale':'Common X/Y pair scale factor',
        'trial_duration':'Optional short trial duration (s)',
    }
    required=('damping','p1','p2','t1x','tnx','nmodes','x_scale','pair_scale')
    if not x_only:
        required=required+('t1y','tny')
    missing=[names[k] for k in required if str(raw.get(k,'')).strip()=='']
    if missing:
        raise ValueError('Enter or refresh missing numerical inputs: '+', '.join(missing)+
                         '. Run the exact '+state+' Modal and Rayleigh source analyses before retrying.')
    parsed={}
    for key in required+tuple(k for k in ('t1y','tny','trial_duration') if k not in required):
        val=str(raw.get(key,'')).strip()
        if not val:
            parsed[key]=None
            continue
        try:
            number=float(val)
        except (TypeError,ValueError,OverflowError) as exc:
            raise ValueError(names[key]+' must be a finite positive number: '+repr(val)) from exc
        if not math.isfinite(number) or number<=0:
            raise ValueError(names[key]+' must be finite and positive.')
        if key=='nmodes' and (number!=int(number) or number>1000):
            raise ValueError(names[key]+' must be a positive integer (at most 1000).')
        parsed[key]=int(number) if key=='nmodes' else number
    if parsed['damping']>5.:
        raise ValueError('NBC 105:2025 §8.1.1: linear viscous damping must not exceed 5%.')
    if math.isclose(parsed['p1'],parsed['p2'],rel_tol=0,abs_tol=1e-10):
        raise ValueError('Rayleigh period 1 (s) and Rayleigh period 2 (s) must be distinct modal-calibration periods.')
    return {
        'damping_ratio_percent':parsed['damping'],
        'damping_period_1_s':parsed['p1'],
        'damping_period_2_s':parsed['p2'],
        'T1_x_s':parsed['t1x'],'T1_y_s':parsed['t1y'],
        'Tn_x_s':parsed['tnx'],'Tn_y_s':parsed['tny'],
        'modes_to_check':parsed['nmodes'],
        'x_scale_factor':parsed['x_scale'],
        'pair_scale_factor':parsed['pair_scale'],
        'trial_duration_s':parsed['trial_duration'],
    }


def _linear_report_scope(records, preliminary):
    """Describe observed LTHA duration scope without granting acceptance.

    [REF docs/source/components/linear_time_history/runner_and_gui.py.md]
    A mixed-duration batch is diagnostic as a whole; numerical values remain
    unchanged. The record summaries retain their individual completion gates.
    """
    if any(r['is_truncated_trial'] for r in records):
        return 'TRUNCATED DIAGNOSTIC — not a completed suite assessment'
    if preliminary:
        return 'PRELIMINARY SETUP CHECK — not a completed suite assessment'
    return 'Selected suite; review record-set adequacy independently'


def _linear_drift_extrema(lines, stories):
    """Return exact signed extrema and absolute peaks of finite accepted drifts.

    The caller must first verify complete finite history rows. Preserve the
    original row-major tie order (including signed zero); no rounding, summation,
    or new engineering acceptance criterion is introduced.

    [REF docs/source/components/linear_time_history/runner_and_gui.py.md]
    """
    keys = [(f"{s['story_name']}_drift_X", f"{s['story_name']}_drift_Y") for s in stories]
    if not lines or not keys:
        raise ValueError("max() arg is an empty sequence")
    x0, y0 = keys[0]
    xmin = xmax = lines[0][x0]
    ymin = ymax = lines[0][y0]
    for row in lines:
        for xkey, ykey in keys:
            x, y = row[xkey], row[ykey]
            if x < xmin:
                xmin = x
            if x > xmax:
                xmax = x
            if y < ymin:
                ymin = y
            if y > ymax:
                ymax = y
    return {
        "peak_story_drift_X": max(abs(xmin), abs(xmax)),
        "peak_story_drift_Y": max(abs(ymin), abs(ymax)),
        "minimum_story_drift_X": xmin,
        "maximum_story_drift_X": xmax,
        "minimum_story_drift_Y": ymin,
        "maximum_story_drift_Y": ymax,
    }


def _prepare_story_channels(stories):
    """Prepare ordered LTHA channel keys for one fixed case.

    Args:
        stories: Ordered source story mappings with node, name and height (m).

    Returns:
        Immutable ordered tuples including previous-story displacement keys.

    References:
        [REF docs/source/components/linear_time_history/runner_and_gui.py.md]

    Limitations:
        Rebuild for each case; stories must not change during sampling.
        No response values or native solver state are cached.
    """
    prepared = []
    below_x = below_y = None
    for story in stories:
        name = story["story_name"]
        ux, uy = f"{name}_UX_m", f"{name}_UY_m"
        prepared.append((
            story["node"], story["height"], ux, uy, f"{name}_RZ_rad",
            f"{name}_UX_relative_accel_m_s2", f"{name}_UY_relative_accel_m_s2",
            f"{name}_drift_X", f"{name}_drift_Y", below_x, below_y,
        ))
        below_x, below_y = ux, uy
    return tuple(prepared)


def _sample_story_channels(ops, prepared, gravity_offsets, model_length_to_m,
                           committed):
    """Record ordered floor displacement, rotation, acceleration and drift.

    Args:
        ops: Current committed OpenSees domain.
        prepared: Case-local story channels from _prepare_story_channels.
        gravity_offsets: Gravity-reference node displacement vectors.
        model_length_to_m: Model length conversion to metres.
        committed: Verified committed time-increment report.

    Returns:
        Ordered history mapping (s, m, rad, m/s2, dimensionless drift).

    References:
        [REF docs/source/components/linear_time_history/runner_and_gui.py.md]

    Limitations:
        Preserve native query order, original arithmetic and relative
        acceleration convention. Caller retains all time and finite-value
        checks, base shear sampling and history output.
    """
    row = {"time_s": committed["end_time_s"]}
    for node, height, ux, uy, rz, ax, ay, dx, dy, bx, by in prepared:
        disp = ops.nodeDisp(node)
        acceleration = ops.nodeAccel(node)
        initial = gravity_offsets[node]
        row[ux] = (float(disp[0]) - initial[0]) * model_length_to_m
        row[uy] = (float(disp[1]) - initial[1]) * model_length_to_m
        row[rz] = float(disp[5]) - initial[5] if len(disp) > 5 else 0.
        row[ax] = float(acceleration[0]) * model_length_to_m
        row[ay] = float(acceleration[1]) * model_length_to_m
    for node, height, ux, uy, rz, ax, ay, dx, dy, bx, by in prepared:
        row[dx] = (row[ux] - (row[bx] if bx is not None else 0.0)) / height
        row[dy] = (row[uy] - (row[by] if by is not None else 0.0)) / height
    return row


@timed_operation('Linear time history', 'config')
def _run_analysis(config):
    from components.model.load_case_purpose import require_seismic_profile, require_seismic_build_report
    config['gravity_profile']=require_seismic_profile(config.get('gravity_profile'))
    if not config.get("execute_linear_time_history", False):
        raise RuntimeError("Execution is OFF by default. Set RUN_LINEAR_TIME_HISTORY=True/enable the run checkbox after reviewing the model, inputs and code basis.")
    start = time.perf_counter()
    out = Path(config["output_dir"]); out.mkdir(parents=True, exist_ok=True)
    motions, stories = _read_inputs(config)
    save_workload(motions,config)
    model_length_unit = config.get("model_length_unit", "m")
    if model_length_unit not in ("m", "mm"):
        raise ValueError("model_length_unit must be 'm' or 'mm'.")
    model_length_to_m = 1.0 if model_length_unit == "m" else 0.001
    transfer_mode = str(config.get("component_transfer", "off")).strip().lower()
    if transfer_mode not in TRANSFER_MODES:
        raise ValueError("component_transfer must be one of: " + ", ".join(TRANSFER_MODES))
    if transfer_mode != "off" and model_length_unit != "m":
        raise ValueError("The component recorder needs a model in kN and m.")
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
    with (out / "NBC105_Linear_Time_History_Input_Record_Audit_V115.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(audit_rows[0])); writer.writeheader(); writer.writerows(audit_rows)
    print('[UNITS] Source accelerations are converted once to '+model_acceleration_unit+'; g=%g m/s2. Motion scale is separate. See Input_Record_Audit total Path factors.'%GRAVITY_M_S2,flush=True)
    print('[SCOPE] '+('PRELIMINARY setup check' if config.get('preliminary_selection') else 'Selected suite')+' | pairs: '+', '.join(m['pair_id'] for m in motions)+' | each pair runs XY and YX',flush=True)
    records = []
    for pair_index, motion in enumerate(motions, 1):
        orientations = ("X_ONLY",) if motion.get("mode") == "X_ONLY" else ("XY", "YX")
        for orientation in orientations:
            case = f"{motion['pair_id']}_{orientation}"
            print(f"[START] {case}: rebuilding model and preparing linear transient analysis", flush=True)
            profiler=CaseProfiler(out,case,"linear")
            phase_clock=time.perf_counter();stream=None
            # Each record/orientation starts with an independently rebuilt model.
            import runpy
            model = Path(config["model_script"]).resolve()
            if not model.is_file(): raise FileNotFoundError(model)
            sys.path.insert(0, str(model.parent))
            if "openseespy.opensees" in sys.modules:
                del sys.modules["openseespy.opensees"]
            os.environ['OPENSEES_GRAVITY_PROFILE']=config['gravity_profile']
            from components.model.support_case_contract import normalize_support_case
            os.environ['OPENSEES_SUPPORT_CASE']=normalize_support_case(config.get('support_case','PHYSICAL_32'))
            mass_policy=str(config.get('seismic_mass_policy','SOURCE_DISTRIBUTED')).strip().upper()
            if mass_policy not in ('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'):
                raise ValueError('Unknown seismic mass policy')
            os.environ['OPENSEES_SEISMIC_MASS_POLICY']=mass_policy
            os.environ['OPENSEES_LIMIT_STATE']=config['limit_state']
            try:
                _model_scope=runpy.run_path(str(model), run_name="opensees_ltha_model")
                require_seismic_build_report(_model_scope.get("MODEL_REPORT"))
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
                if not set(support_nodes).issubset(node_tags):
                    raise ValueError("Verified reaction support tags are missing from the assembled model.")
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
                    _model_scope, linear=True, case_folder=model.parent,
                    support_case=os.environ["OPENSEES_SUPPORT_CASE"], mass_policy=mass_policy)
                print("[HISTORY INITIAL STATE] " + json.dumps(initial_state), flush=True)
                from components.shared.response_recorders import (
                    append_base_shear, support_resultants,
                    write_base_shear_roof_curve, write_recorder_index,
                )
                vectorized_reactions = config.get("linear_vectorized_reactions_experimental", False)
                if not isinstance(vectorized_reactions, bool):
                    raise ValueError("linear_vectorized_reactions_experimental must be a JSON boolean.")
                base_reaction_reference = support_resultants(
                    ops, support_nodes, vectorized=vectorized_reactions)
                print(
                    f"[RECORDER MODE] {case}: "
                    + ("EXPERIMENTAL vector nodeReaction queries"
                       if vectorized_reactions else "baseline scalar DOF queries"),
                    flush=True,
                )
                periods = (float(config["damping_period_1_s"]), float(config["damping_period_2_s"]))
                if min(periods) <= 0: raise ValueError("Both Rayleigh calibration periods must be positive.")
                zeta = float(config["damping_ratio_percent"]) / 100.0
                if not 0 < zeta <= NBC105_MAX_LINEAR_DAMPING_RATIO: raise ValueError("NBC 105:2025 §8.1.1 limits linear viscous damping to 5%.")
                alpha_m, beta_kc = rayleigh_coefficients(periods[0], periods[1], zeta)
                ncheck = int(config["modes_to_check"])
                # NBC linear viscous damping model; calibrate at the two
                # user-selected circular frequencies (both mass and stiffness terms).
                phase_clock=time.perf_counter()
                from components.shared.eigen_solver import solve_eigen
                eigenvalues = solve_eigen(ops,ncheck)
                profiler.add('damping_eigenanalysis',phase_clock)
                frequencies = [math.sqrt(float(v)) for v in eigenvalues if float(v) > 0]
                if not frequencies: raise RuntimeError("Eigen analysis returned no positive frequencies for Rayleigh damping check.")
                modal_damping = [{"mode": i + 1, "omega_rad_s": w, "period_s": 2 * math.pi / w,
                    "damping_ratio_percent": 100 * (alpha_m / (2 * w) + beta_kc * w / 2)} for i, w in enumerate(frequencies)]
                exceeded = [r for r in modal_damping if r["damping_ratio_percent"] > 5.0 + 1e-8]
                if exceeded:
                    raise RuntimeError("Rayleigh damping exceeds NBC's 5% limit in the checked modes: " + ", ".join(f"mode {r['mode']}={r['damping_ratio_percent']:.3f}%" for r in exceeded) + ". Change calibration periods and review the full modal range.")
                ops.rayleigh(alpha_m, 0.0, 0.0, beta_kc)
                # The record scale factor is already verified to satisfy NBC's
                # 0.33–3 bound; g-valued records are converted to m/s².
                # Convert source acceleration into the model's length/time unit.
                # g is 9.81 m/s²: use 9.81 for m-s and 9810 for mm-s.
                accel_factor = acceleration_conversion(motion["units"],model_length_unit,motion["scale"])["total_path_factor"]
                # Component, member, support and storey demands at every step. [REF components/shared/component_history.py]
                step_recorder = None
                if transfer_mode != "off":
                    from components.shared.component_history import recorder_for_model
                    step_recorder = recorder_for_model(
                        ops, model.parent, out, f"NBC105_LTH_{case}", support_nodes=support_nodes,
                        history_step_s=float(config.get("component_transfer_history_step_s", 0.0)), case=case,
                        state=config["limit_state"], method="LTHA_DIRECT", basis="ELASTIC_CHANGE_FROM_GRAVITY")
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
                for ts, pat, direction, values, dt_rec, comp in series:
                    values_path = record_dir / f"{motion['pair_id']}_{orientation}_{comp}.dat"
                    values_path.write_text("\n".join(f"{v:.12g}" for v in values) + "\n", encoding="ascii")
                    ts, pat = add_path_excitation(ops, direction=direction, dt=dt_rec, file_path=values_path, factor=accel_factor)
                def ground_acceleration(time_s):
                    """Ground acceleration of X and Y (m/s2) that the path series apply at ``time_s``."""
                    value = [np.interp(time_s, np.arange(len(values)) * dt_rec, values, right=0.0) * accel_factor
                             for _, _, _, values, dt_rec, _ in series]
                    return (*value, 0.0)[:2]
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
                duration = (len(motion["x"]) - 1) * motion["dt_x"] if orientation == "X_ONLY" else max((len(motion["x"]) - 1) * motion["dt_x"], (len(motion["y"]) - 1) * motion["dt_y"])
                full_record_duration=duration
                duration,is_truncated=select_diagnostic_duration(
                    full_record_duration,config.get("trial_duration_s"))
                if is_truncated:
                    print(f"[LINEAR TRIAL] {case}: analyzed={duration:g}s; "
                          f"full_record={full_record_duration:g}s; "
                          "TRUNCATED_DIAGNOSTIC_NOT_CODE_ACCEPTANCE",flush=True)
                nsteps = int(math.ceil(duration / dt))
                # SECTION 18.4 — NBC-limited integration step and linear Newmark stack.
                solver = config.get("linear_transient_solver", DEFAULT_LINEAR_TRANSIENT_SOLVER)
                if solver not in ("UmfPack", "SparseGeneral"):
                    raise ValueError("linear_transient_solver must be UmfPack or SparseGeneral.")
                # Opt-in constant-effective-matrix acceleration. Factor reuse is
                # valid only when the assembled effective matrix remains unchanged;
                # elastic constitutive behavior and fixed Newmark dt are necessary,
                # but must also be confirmed on the project model. The default is
                # deliberately the original, unfactored run for comparison.
                factor_once_requested = config.get("linear_factor_once_experimental", False)
                if not isinstance(factor_once_requested, bool):
                    raise ValueError("linear_factor_once_experimental must be a JSON boolean.")
                constant_steps = math.isclose(
                    nsteps * dt, duration, rel_tol=1e-10, abs_tol=1e-8
                )
                if factor_once_requested and not constant_steps:
                    raise ValueError(
                        "Factor-once requires a constant dt for all steps; "
                        "this record has a shortened final step. Use the baseline solver."
                    )
                if factor_once_requested and not config.get("elastic_constant_tangent_verified", False):
                    raise ValueError(
                        "Factor-once requires explicit elastic_constant_tangent_verified=true; "
                        "no nonlinear elements, changing stiffness, or iteration-dependent "
                        "damping terms may remain."
                    )
                ops.wipeAnalysis(); ops.constraints("Transformation"); ops.numberer("RCM")
                # OpenSees SparseGeneral uses SuperLU; enable pivoting for the
                # assembled system. Gravity and eigen backend choices are independent.
                if solver == "SparseGeneral":
                    ops.system("SparseGeneral", "-piv")
                else:
                    ops.system("UmfPack")
                if factor_once_requested:
                    ops.algorithm("Linear", "-factorOnce")
                    print(f"[SOLVER EXPERIMENTAL] {case}: {solver} Linear -factorOnce; "
                          "requires independent response equivalence verification", flush=True)
                else:
                    ops.algorithm("Linear")
                    print(f"[SOLVER] {case}: {solver} Linear (no factor reuse)", flush=True)
                ops.integrator("Newmark", 0.5, 0.25); ops.analysis("Transient")
                # SECTION 18.5 — Record floor response at every accepted step.
                gravity_offsets={s["node"]:list(ops.nodeDisp(s["node"])) for s in stories}
                story_channels = _prepare_story_channels(stories)
                csv_path=out / f"NBC105_LTH_{case}_history.csv"
                stream=HistoryStream(csv_path)
                history_metadata(csv_path,config['model_script'],stories,config['limit_state'],status='running')
                next_progress_at=time.perf_counter()+10.
                lines = []
                from components.nonlinear_time_history.full_record_gate import (
                    verify_committed_transient_increment, verify_numeric_accepted_row)
                from components.shared.transient_runtime import (
                    verify_post_start_history, history_completion_message)
                initial_time=float(ops.getTime())
                profiler.solve_clock=time.perf_counter()
                for step in range(nsteps):
                    start_time=float(ops.getTime())
                    dt_this=min(dt,max(0.,duration-start_time))
                    if dt_this<=1e-12:break
                    solve_step_started = time.perf_counter()
                    rc = ops.analyze(1, dt_this)
                    profiler.stages["native_transient_solve"] = (profiler.stages.get("native_transient_solve", 0.0) + time.perf_counter() - solve_step_started)
                    sample_clock=time.perf_counter()
                    if rc != 0: raise RuntimeError(f"Transient step {step + 1}/{nsteps} failed with OpenSees code {rc} at t={ops.getTime():.6f}s.")
                    committed=verify_committed_transient_increment(start_time,ops.getTime(),dt_this)
                    row = _sample_story_channels(ops, story_channels, gravity_offsets,
                                                 model_length_to_m, committed)
                    append_base_shear(
                        row, ops, support_nodes, base_reaction_reference,
                        vectorized=vectorized_reactions)
                    verify_numeric_accepted_row(row,row_index=len(lines))
                    lines.append(row)
                    stream.append(row)
                    if step_recorder is not None:
                        step_recorder.step(ground_acceleration(committed["end_time_s"]))
                    profiler.internal_steps+=1
                    profiler.sample_seconds+=time.perf_counter()-sample_clock
                    if (step + 1) % max(1, nsteps // 20) == 0 or time.perf_counter()>=next_progress_at:
                        print(f"[PROGRESS] {case}: {step + 1}/{nsteps} steps, t={ops.getTime():.3f}s", flush=True)
                        profiler.progress(step+1,nsteps);stream.flush();next_progress_at=time.perf_counter()+10.
                history_gate=verify_post_start_history(lines,initial_time,duration,
                    full_record_duration,dt,ops.getTime())
                is_truncated = is_truncated or not history_gate['full_record_completed']
                profiler.add('transient_with_recording',profiler.solve_clock)
                profiler.solver_diagnostics['linear_factor_once_experimental'] = factor_once_requested
                profiler.solver_diagnostics['linear_transient_solver'] = solver
                profiler.solver_diagnostics['linear_transient_solver_options'] = (
                    ["-piv"] if solver == "SparseGeneral" else [])
                profiler.solver_diagnostics['constant_dt'] = constant_steps
                profiler.solver_diagnostics['native_solve_seconds'] = profiler.stages.get('native_transient_solve', 0.0)
                profiler.solver_diagnostics['recorder_seconds'] = profiler.sample_seconds
                profiler.solver_diagnostics['vectorized_reactions_experimental'] = vectorized_reactions
                phase_clock=time.perf_counter()
                # SECTION 18.6 — Save case history and response/drift summary.
                csv_path = out / f"NBC105_LTH_{case}_history.csv"
                stream.close()
                transfer_files = [] if step_recorder is None else step_recorder.finish()
                history_metadata(csv_path,config['model_script'],stories,config['limit_state'])
                from OpenSees_Response_Checks_V132 import export_history_checks
                edge_peaks=export_history_checks(lines,stories,out,case,config['limit_state'],config['model_script'])
                base_curve_path = write_base_shear_roof_curve(
                    out / f"NBC105_LTH_{case}_BaseShear_RoofDisplacement.csv",
                    lines, stories[-1]["story_name"])
                write_recorder_index(
                    out, "linear_time_history",
                    [
                        (csv_path.name, [
                            "accepted-step time", "all-story Ux/Uy/Rz",
                            "all-story relative UX/UY acceleration",
                            "all-story drift X/Y", "signed support reactions",
                            "base shear X/Y"]),
                        (base_curve_path.name, [
                            "time_s", "roof_UX_m", "roof_UY_m",
                            "base_shear_X_kN", "base_shear_Y_kN"]),
                    ] + [(path.name, ["component demands and load transfer"]) for path in transfer_files],
                    notes=[
                        "Base shear is the negative change in summed support reaction relative to the gravity-frozen initial state.",
                        "BaseShear_RoofDisplacement is a synchronized hysteresis/history curve, not a component-wise envelope.",
                    ],
                    filename=f"Response_Recorder_Index_{case}.json",
                )
                drift_limit = drift_limit_ratio(config["limit_state"])
                drift_extrema = _linear_drift_extrema(lines, stories)
                peak = {"case": case, "pair_id": motion["pair_id"], "field_type": motion.get("field_type", "Custom"), "orientation": orientation,
                    "scale_factor": motion["scale"], "acceleration_units": motion["units"], "record_dt_min_s": dt_record,
                    "analysis_dt_s": dt, "duration_s": duration,
                    "full_record_duration_s": full_record_duration,
                    "is_truncated_trial": is_truncated,
                    "acceptance_label": ("COMPLETED_TRUNCATED_TRIAL" if is_truncated
                                         else "FULL_RECORD_COMPLETION_REQUIRES_REVIEW"),
                    "steps": history_gate["accepted_states"],
                    "requested_steps": nsteps, "history_completion_gate": history_gate,
                    "initial_state_evidence": initial_state,
                    "peak_roof_UX_m": max(abs(r[f"{stories[-1]['story_name']}_UX_m"]) for r in lines),
                    "peak_roof_UY_m": max(abs(r[f"{stories[-1]['story_name']}_UY_m"]) for r in lines),
                    "minimum_roof_UX_m": min(r[f"{stories[-1]['story_name']}_UX_m"] for r in lines),
                    "maximum_roof_UX_m": max(r[f"{stories[-1]['story_name']}_UX_m"] for r in lines),
                    "minimum_roof_UY_m": min(r[f"{stories[-1]['story_name']}_UY_m"] for r in lines),
                    "maximum_roof_UY_m": max(r[f"{stories[-1]['story_name']}_UY_m"] for r in lines),
                    **drift_extrema,
                    "drift_limit_ratio": drift_limit, "drift_basis": "OPENSEES_ACTUAL",
                    "drift_screen_X": "PASS" if drift_extrema["peak_story_drift_X"] <= drift_limit else "REVIEW",
                    "drift_screen_Y": "PASS" if drift_extrema["peak_story_drift_Y"] <= drift_limit else "REVIEW",
                    "rayleigh_alphaM_s-1": alpha_m, "rayleigh_betaKcommitted_s": beta_kc,
                    "rayleigh_calibration_periods_s": periods, "checked_modal_damping": modal_damping,
                    "history_csv": str(csv_path)}
                for axis,value in edge_peaks.items():
                    peak['master_peak_story_drift_'+axis]=peak['peak_story_drift_'+axis]
                    peak['floor_edge_peak_story_drift_'+axis]=value
                    peak['peak_story_drift_'+axis]=max(peak['peak_story_drift_'+axis],value)
                    peak['drift_screen_'+axis]='PASS' if peak['peak_story_drift_'+axis]<=drift_limit else 'REVIEW'
                profiler.add('case_exports_and_drift',phase_clock)
                peak['performance']=profiler.finish()
                # Persist independently completed case evidence immediately.
                # A later YX interruption must not hide the completed XY summary.
                # Per-case results do NOT imply pair-level or suite acceptance.
                case_summary_path = out / f"NBC105_LTH_{case}_Case_Summary.json"
                case_summary_path.write_text(
                    json.dumps(peak, indent=2), encoding="utf-8")
                records.append(peak)
                progress_path = out / "NBC105_LTH_Completed_Cases_Progress.json"
                progress_tmp = progress_path.with_suffix(".json.tmp")
                progress_tmp.write_text(json.dumps({
                    "scope": "INCREMENTAL_CASE_EVIDENCE_ONLY_NOT_PAIRED_ACCEPTANCE",
                    "requested_case_count": len(motions) * (
                        1 if config.get("motion_mode") == "X_ONLY_SCREENING" else 2),
                    "completed_case_count": len(records),
                    "completed_cases": [
                        {"case": r["case"], "orientation": r["orientation"],
                         "is_truncated_trial": r["is_truncated_trial"],
                         "summary": f"NBC105_LTH_{r['case']}_Case_Summary.json"}
                        for r in records
                    ],
                    "note": "Only an additional complete XY/YX pair and all code gates qualify a paired-record result."
                }, indent=2), encoding="utf-8")
                progress_tmp.replace(progress_path)
                print(f"[CASE SUMMARY] {case}: {case_summary_path}", flush=True)
                print(history_completion_message(case,history_gate,
                    f"steps={history_gate['accepted_states']}, dt={dt:.6g}s, peak drifts X/Y={peak['peak_story_drift_X']:.6g}/{peak['peak_story_drift_Y']:.6g}",
                    declared_truncated=is_truncated),flush=True)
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
    assessment_scope = _linear_report_scope(records, config.get('preliminary_selection', False))
    truncated_batch = any(r["is_truncated_trial"] for r in records)
    pair_peak_keys = ("peak_roof_UX_m", "peak_roof_UY_m", "peak_story_drift_X", "peak_story_drift_Y")
    pair_demands = []
    for pair_id in dict.fromkeys(r["pair_id"] for r in records):
        pair_cases = [r for r in records if r["pair_id"] == pair_id]
        demand = {"pair_id": pair_id, "field_type": pair_cases[0].get("field_type", "Custom"),
                  "orientations_included": [r["orientation"] for r in pair_cases],
                  "assessment_scope": assessment_scope}
        for key in pair_peak_keys:
            demand[key] = max(r[key] for r in pair_cases)
        pair_demands.append(demand)

    def _aggregate_pair_set(selected, label):
        from components.nbc105.clause_08_elastic_time_history import (
            record_response_rule, record_response_aggregate)
        n_pairs = len(selected)
        rule = record_response_rule(n_pairs) if n_pairs else "EMPTY"
        if rule.startswith("REVIEW_REQUIRED"):
            method = "REVIEW_REQUIRED: NBC §8.1.3 wording does not specify exactly seven"
            aggregate = {key: None for key in pair_peak_keys}
        elif rule == "MAXIMUM":
            method = "maximum of pair-level orientation envelopes (fewer than 7 pairs)"
            aggregate = {key: record_response_aggregate([d[key] for d in selected])
                         for key in pair_peak_keys}
        elif rule == "AVERAGE":
            method = "arithmetic mean of pair-level orientation envelopes (more than 7 pairs)"
            aggregate = {key: record_response_aggregate([d[key] for d in selected])
                         for key in pair_peak_keys}
        else:
            method = "NO_RECORDS"
            aggregate = {}
        for axis in ("X", "Y"):
            key = f"peak_story_drift_{axis}"
            if aggregate.get(key) is not None:
                aggregate[f"drift_screen_{axis}"] = drift_ratio_status(aggregate[key], config["limit_state"])
        if truncated_batch:
            label = "TRUNCATED DIAGNOSTIC | " + label
            method = "DIAGNOSTIC ONLY | " + method
        return {"set": label, "pair_count": n_pairs, "statistic": method,
                "assessment_scope": assessment_scope, "response_demands": aggregate}

    aggregation = {"all_selected_pairs": _aggregate_pair_set(pair_demands, "all selected records")}
    for field_type in dict.fromkeys(d["field_type"] for d in pair_demands):
        subset = [d for d in pair_demands if d["field_type"] == field_type]
        aggregation[f"{field_type.lower().replace('-', '_')}_subset"] = _aggregate_pair_set(subset, field_type)

    x_envelope = None
    if config.get("motion_mode") == "X_ONLY_SCREENING":
        x_envelope = {"basis": f"descriptive maximum across {len(records)} individual X records (directional screening)",
            "assessment_scope": assessment_scope,
            "peak_roof_UX_m": max(r["peak_roof_UX_m"] for r in records),
            "peak_story_drift_X": max(r["peak_story_drift_X"] for r in records),
            "drift_screen_X": drift_ratio_status(max(r["peak_story_drift_X"] for r in records), config["limit_state"])}
    summary = {"standard": "NBC 105:2025", "analysis": "Elastic linear time history", "input_mode": config.get("motion_mode", "PAIRED_3D"),
        "directional_scope": "X-only screening; not a full NBC paired-component 3D verification" if config.get("motion_mode") == "X_ONLY_SCREENING" else f"{len(motions)} selected orthogonal 3D pairs; XY and YX orientations",
        "record_metadata": {"site_soil": "C", "period_range_s": [0.05, 6.0], "record_set": "User-selected X-only SeismoMatch/PEER screening records"} if config.get("motion_mode") == "X_ONLY_SCREENING" else LTH_MATCHING_METADATA,
        "model_length_unit": model_length_unit, "model_acceleration_unit": model_acceleration_unit,
        "clauses": ["3.2.3", "8.1.1", "8.1.2", "8.1.3", "9.3.2", "9.3.3"],
        "model_script": config["model_script"], "limit_state_context": config["limit_state"], "torsion_sensitive": config["torsion_sensitive"],
        "trial_duration_s": config.get("trial_duration_s"),
        "acceptance_classification": ("DIAGNOSTIC_NOT_CODE_ACCEPTANCE" if
                truncated_batch else
                "FULL_RECORD_REQUIRES_SEPARATE_ACCEPTANCE"),
        "assessment_scope": assessment_scope,
        "record_pairs": len(motions) if config.get("motion_mode") != "X_ONLY_SCREENING" else 0,
        "individual_record_count": len(motions), "motion_case_count": len(records),
        "pair_aggregation_guidance": "For each orthogonal pair, the two required swapped-orientation analyses are enveloped by taking the larger peak demand for each response quantity. NBC §8.1.3 then selects maximum for fewer than 7 pairs or arithmetic mean for more than 7 pairs. The supplied combined suite has 8 pairs; near-field (6) and far-field (2) subgroup statistics are reported separately for comparison. Exactly 7 is left flagged because the clause wording does not specify it.",
        "response_aggregation_by_record_set": aggregation, "pair_level_orientation_envelopes": pair_demands,
        "X_only_screening_envelope": x_envelope,
        "T1_x_s": config["T1_x_s"], "T1_y_s": config["T1_y_s"], "Tn_x_s": config["Tn_x_s"], "Tn_y_s": config["Tn_y_s"],
        "damping_target_percent": config["damping_ratio_percent"], "time_step_rule": "min(record digitization interval, T1/100, Tn, 0.01 s)",
        "member_action_rule": "For ULS member strength evaluation, elastic member actions are divided by Rμ per NBC §8.1.3.2. This tool reports displacement/drift histories and does not calculate/design member actions.",
        "records": records, "elapsed_seconds": time.perf_counter() - start,
        "workbook_publication": {"status": "PENDING"}}
    (out / "NBC105_Linear_Time_History_Summary_V115.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    # Optional overview plot and workbook; raw histories remain in CSV regardless.
    warnings = []
    x_only = config.get("motion_mode") == "X_ONLY_SCREENING"
    figure_names = (_OVERVIEW_FIGURE, _ROOF_HISTORY_FIGURE) if x_only else (_OVERVIEW_FIGURE,)
    try:
        from components.inputs.output_contract import stage_history_figures
        with (operation_timing(out, "Linear time-history overview plots"),
              stage_history_figures(out, stage="LTHA", filenames=figure_names) as figures):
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
            scope = ("TRUNCATED DIAGNOSTIC" if truncated_batch else
                     "PRELIMINARY" if config.get('preliminary_selection') else "Selected suite")
            directions = "X-only screening" if x_only else "XY / YX"
            fig.suptitle(f"{config['limit_state']} | Linear time history | {scope} | {directions}")
            try:
                fig.savefig(figures / _OVERVIEW_FIGURE, dpi=170)
            finally:
                plt.close(fig)
            if x_only:
                fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
                for record in records:
                    hist = _read_csv(record["history_csv"])
                    roof_key = f"{stories[-1]['story_name']}_UX_m"
                    ax.plot([float(r["time_s"]) for r in hist], [1000 * float(r[roof_key]) for r in hist], linewidth=.7, label=record["pair_id"])
                ax.set(title=scope+" | X-direction screening: relative roof displacement histories", xlabel="Time (s)", ylabel="Relative roof Ux (mm)")
                ax.grid(True, alpha=.25); ax.legend(fontsize=7, ncol=2)
                try:
                    fig.savefig(figures / _ROOF_HISTORY_FIGURE, dpi=160)
                finally:
                    plt.close(fig)
    except Exception as exc:
        warnings.append(f"Matplotlib overview unavailable: {exc}")
    try:
        with operation_timing(out, "Linear time-history Excel export"):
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
            agg_sheet.append(["Record set", "Pair count", "NBC statistic", *pair_peak_keys, "Drift screen X", "Drift screen Y", "Assessment scope"])
            for group in aggregation.values():
                response = group["response_demands"]
                agg_sheet.append([group["set"], group["pair_count"], group["statistic"],
                    *[response.get(k) for k in pair_peak_keys], response.get("drift_screen_X"), response.get("drift_screen_Y"), group["assessment_scope"]])
            agg_sheet.freeze_panes = "A2"
            for c in agg_sheet[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="244062")
            info = wb.create_sheet("Method and checks")
            for row in [("Standard", "NBC 105:2025"), ("Analysis", "Elastic linear time history"), ("References", "§§3.2.3, 8.1.1–8.1.3, 9.3.2–9.3.3"),
                        ("Rayleigh formulation", "C = alphaM*M + betaKcommitted*Kcommitted"),
                        ("Rayleigh coefficients", "alphaM=2*zeta*w1*w2/(w1+w2); betaKcommitted=2*zeta/(w1+w2)"),
                        ("Damping cap", "Linear viscous damping <= 5%; checked computed modes must remain <= 5%"),
                        ("Time step", "min(record digitization interval, T1/100, Tn, 0.01 s)"),
                        ("Ground motion scaling", "User-supplied; target matching is not performed by this utility"),
                        ("Gravity state", "Model-builder must complete gravity first; runner then calls ops.loadConst('-time',0.0)"),
                        ("Relative response", "UniformExcitation node response is relative to ground motion"),
                        ("Assessment scope", assessment_scope),
                        ("Aggregation", summary["pair_aggregation_guidance"]),
                        ("Drift screening", "ULS 0.025; SLS 0.006 per numerical values in NBC §5.5.3. §8.1.3.1 cross-references §5.6, which is accidental eccentricity in the 2025 edition; this discrepancy is flagged for engineer review."),
                        ("Design boundary", "No member force design. ULS elastic member actions require division by Rμ per §8.1.3.2.")]: info.append(row)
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
            digest = publish_history_workbook(wb, out, stage="LTHA", filename=_WORKBOOK_NAME)
            summary["workbook_publication"] = {"status": "PUBLISHED", "sha256": digest}
    except Exception as exc:
        summary["workbook_publication"] = {"status": "FAILED"}
        warnings.append(f"Excel workbook unavailable: {exc}")
    summary['selected_pair_ids']=config.get('selected_pair_ids')
    summary['preliminary_selection']=bool(config.get('preliminary_selection',False))
    summary['assessment_scope']=assessment_scope
    if warnings: summary["output_warnings"] = warnings
    (out / "NBC105_Linear_Time_History_Summary_V115.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[REPORT SCOPE] {assessment_scope}", flush=True)
    print(f"[COMPLETE] {len(records)} motion/orientation cases; elapsed={summary['elapsed_seconds']:.2f}s; output={out}", flush=True)
    for warning in warnings: print(f"[WARNING] {warning}", flush=True)


class LinearTimeHistoryGUI:
    """Tk window that configures and launches the NBC 105:2025 linear time-history runner.

    Purpose: collect the model script, length unit, support case (default
    PHYSICAL_32), seismic-mass policy, record manifest or paths, motion mode,
    scale factors (default 1.0), damping and Rayleigh periods, modal period
    inputs, mode count and ULS/SLS state. It validates the numeric inputs
    (parse_linear_gui_numeric_inputs) before creating a run directory, starts this
    module with --run in the selected OpenSeesPy interpreter and shows per-record
    status on the shared case board.

    Assumptions: the selected model builder must create a genuinely linear 3D
    model with complete gravity preload; the tool does not convert nonlinear
    materials to elastic ones or select and match records.

    References:
        [REF docs/source/components/linear_time_history/runner_and_gui.py.md]

    Limitations: a COMPLETED_SOLVER_ONLY batch status means only that a structured
    [OK] line was seen for every requested record and orientation. It does not
    establish full physical duration, ETABS equivalence or NBC compliance.
    """
    def __init__(self, parent=None, *, peer_pairs=None):
        global tk, ttk, filedialog, messagebox
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        self.win = tk.Toplevel(parent) if parent else tk.Tk()
        self.win.title("OpenSeesPy — Linear Time History | NBC 105:2025")
        self.win.geometry("1120x880"); self.win.minsize(900, 700)
        self.model = tk.StringVar(); self.python = tk.StringVar(value=sys.executable)
        self.model_length_unit = tk.StringVar(value="m")
        self.support_case=tk.StringVar(value="PHYSICAL_32")
        self.seismic_mass_policy=tk.StringVar(value="SOURCE_DISTRIBUTED")
        self.manifest = tk.StringVar(); self.stories = tk.StringVar(); self.output = tk.StringVar()
        self.damping = tk.StringVar(value="5.0"); self.p1 = tk.StringVar(); self.p2 = tk.StringVar()
        self.t1x = tk.StringVar(); self.t1y = tk.StringVar(); self.tnx = tk.StringVar(); self.tny = tk.StringVar()
        self.nmodes = tk.StringVar(value="20"); self.ls = tk.StringVar(value="ULS")
        self.trial_duration=tk.StringVar(value="")
        self.linear_factor_once=tk.BooleanVar(value=False)
        self.linear_transient_solver=tk.StringVar(value=DEFAULT_LINEAR_TRANSIENT_SOLVER)
        self.vectorized_reactions=tk.BooleanVar(value=False)
        self.component_transfer=tk.BooleanVar(value=True)
        self.elastic_constant_tangent_verified=tk.BooleanVar(value=False)
        self._output_is_automatic=True
        self._log_queue = queue.SimpleQueue()
        self.torsion = tk.BooleanVar(value=True); self.running = False
        self.motion_mode = tk.StringVar(value=LTH_DEFAULT_MODE)
        self.x_scale = tk.StringVar(value="1.0")
        self.pair_scale = tk.StringVar(value="1.0")
        self.peer_pairs = LTH_DEFAULT_PEER_PAIRS if peer_pairs is None else peer_pairs
        self.x_record_paths = (list(LTH_DEFAULT_X_RECORDS) if peer_pairs is None
                               else [row["x_path"] for row in self.peer_pairs])
        self.y_record_paths = list(LTH_DEFAULT_Y_RECORDS)
        self.execute = tk.BooleanVar(value=RUN_LINEAR_TIME_HISTORY)
        self._build()
        self.win.after(100, self._drain_log_queue)
        ttk.Button(self.win,text='Refresh available project inputs',command=self._refresh_available).pack(anchor='w')
        self.win.after_idle(lambda:self._refresh_available() if not self.model.get() else None)
        # The auto-selector already fills the initial model. Model/state changes
        # queue ONE refresh after Tk has finished updating the selection.
        # Avoid duplicate callbacks and state-change re-selection of the model.
        self._period_refresh_queued = False
        self.model.trace_add('write',lambda *_:self._queue_period_refresh())
        self.ls.trace_add('write',lambda *_:self._queue_period_refresh())
        # A modal reference is defined by model+state+actual support+mass.
        # Changing either policy invalidates previously auto-filled damping.
        self.support_case.trace_add('write',lambda *_:self._queue_period_refresh())
        self.seismic_mass_policy.trace_add('write',lambda *_:self._queue_period_refresh())
        self.nmodes.trace_add('write',lambda *_:self._queue_period_refresh())

    def _refresh_available(self):
        if self.model.get():
            self._refresh_known()
        else:
            from OpenSees_Linear_Autofill_V124 import populate_available
            populate_available(self,role='linear_model_script')

    def _queue_period_refresh(self):
        if self._period_refresh_queued:
            return
        self._period_refresh_queued = True
        self.win.after_idle(self._apply_period_refresh)

    def _apply_period_refresh(self):
        self._period_refresh_queued = False
        self._refresh_known()

    def _refresh_known(self):
        if not Path(self.model.get()).is_file():
            from components.inputs.analysis_autofill import clear_history_reference
            clear_history_reference(self,'Selected linear model builder is missing.')
            if self._output_is_automatic:self.output.set('')
            return
        try:
            from OpenSees_Linear_Autofill_V124 import populate_linear
            if self._output_is_automatic:
                from components.inputs.output_layout import export_root_for
                self.output.set(str(export_root_for(Path(self.model.get()).parent)/"06_LINEAR_TIME_HISTORY"))
            data=populate_linear(self,Path(self.model.get()).parent)
            self.log.insert('end','Project inputs refreshed: '+' '.join(data['notes'])+'\n')
        except Exception as exc:self.log.insert('end','Project autofill needs review: '+str(exc)+'\n')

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
        from components.ui import nbc105_section8

        root = scrollable_form(self.win)
        ttk.Label(root, text="NBC 105:2025 LINEAR TIME HISTORY", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Label(root, text="Elastic 3D transient analysis • verified orthogonal records • Rayleigh damping ≤ 5% • drift histories + Excel/Matplotlib outputs", wraplength=1060).pack(anchor="w", pady=(3, 8))
        ttk.Button(root, text="Open §8 analysis review",
                   command=lambda: nbc105_section8.launch(self.win)).pack(anchor="w", pady=(0, 8))
        inputs = ttk.LabelFrame(root, text="1. Complete linear OpenSees model and project inputs", padding=8); inputs.pack(fill="x")
        self._entry(inputs, "Linear model-builder script", self.model, lambda: self._browse(self.model, "file", "Select complete linear OpenSeesPy model script"))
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
        self._entry(inputs, "Common X record scale factor", self.x_scale)
        ttk.Label(inputs, text="X-only screening remains available separately; those records are not substituted for missing Y components. Pair defaults preserve the user-supplied PEER/SeismoMatch time histories and parse each component's own time step and units.", wraplength=1040, foreground="#45556b").pack(anchor="w", pady=(2, 5))
        self._entry(inputs, "Story master-node CSV", self.stories, lambda: self._browse(self.stories, "file", "Select story master-node mapping"))
        self._entry(inputs, "Auto stage output / custom override", self.output, lambda: self._browse(self.output, "dir", "Select output folder"))
        ttk.Button(inputs, text="Write CSV templates", command=self._templates).pack(anchor="e", pady=(5, 0))
        params = ttk.LabelFrame(root, text="2. NBC period, damping and time-step checks", padding=8); params.pack(fill="x", pady=8)
        grid = ttk.Frame(params); grid.pack(fill="x")
        fields = [("ULS/SLS context", self.ls), ("Damping target (%) — max 5", self.damping), ("Rayleigh period 1 (s)", self.p1), ("Rayleigh period 2 (s)", self.p2),
                  ("T1 X (s)", self.t1x), ("T1 Y (s)", self.t1y), ("Tn X (s), ≥90% mass", self.tnx), ("Tn Y (s), ≥90% mass", self.tny), ("Modes to check for ζ≤5%", self.nmodes)]
        for i, (label, var) in enumerate(fields):
            ttk.Label(grid, text=label).grid(row=i // 3, column=(i % 3) * 2, sticky="w", padx=(0, 4), pady=3)
            if var is self.ls: ttk.Combobox(grid, textvariable=var, values=("ULS", "SLS"), state="readonly", width=11).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="ew", padx=(0, 12))
            else: ttk.Entry(grid, textvariable=var, width=12).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="ew", padx=(0, 12))
        for c in range(6): grid.columnconfigure(c, weight=1 if c % 2 else 0)
        self._entry(params,"Optional short trial duration (s)",self.trial_duration)
        ttk.Label(params,text="Blank runs the full record. A shorter positive duration is only a numerical diagnostic and is NEVER NBC record acceptance.",wraplength=1050,foreground="#9a3412").pack(anchor="w",pady=3)
        ttk.Checkbutton(params,text="Experimental speed: reuse constant linear matrix factorization (opt-in)",variable=self.linear_factor_once).pack(anchor="w",pady=3)
        ttk.Checkbutton(params,text="I independently verified the assembled tangent remains constant, including damping and all elements",variable=self.elastic_constant_tangent_verified).pack(anchor="w",pady=3)
        ttk.Checkbutton(params,text="Experimental recording speed: vector queries for six support reaction DOFs",variable=self.vectorized_reactions).pack(anchor="w",pady=3)
        ttk.Label(params,text="Speed experiment is OFF by default. Run identical XY/YX short trials with option OFF/ON, then compare histories, base reactions, drift and accelerations. Factor reuse is not appropriate for nonlinear material or time-varying matrices.",wraplength=1050,foreground="#9a3412").pack(anchor="w",pady=3)
        ttk.Label(params,text="The ULS/SLS context is passed to the selected builder (which may apply implemented state-specific stiffness modifiers) and labels outputs; it does not load a second ETABS model or derive service-load combinations. With only a ULS export, an SLS-labelled run is not independently validated. Verify service loads, effective stiffness, periods and motion/scaling basis before treating it as an SLS result.",wraplength=1060,foreground="#9a3412").pack(anchor="w",fill="x",pady=(4,2))
        ttk.Checkbutton(params, text="Record component demands and load transfer (beams, columns, piers, coupling beams, braces, diaphragms) at every step",
                        variable=self.component_transfer).pack(anchor="w", pady=3)
        ttk.Checkbutton(params, text="Torsionally sensitive 3D structure (requires at least 3 orthogonal motion pairs)", variable=self.torsion).pack(anchor="w", pady=(5, 0))
        ttk.Label(params, text="T1 is from NBC §5.1 (lesser adopted period); Tn is the highest mode needed for 90% mass participation in each axis. Obtain/verify these in the Modal Analysis GUI. The chosen Rayleigh calibration periods and checked modal damping must keep all inspected modes ≤5%.", wraplength=1060, foreground="#8a3412").pack(anchor="w", pady=(5, 0))
        ttk.Label(root, text="Model requirement: use a 3D linear model with NBC §3.4 effective stiffness. `algorithm('Linear')` does not convert Concrete02/Steel02/forceBeamColumn fiber elements into linear elastic elements. Build walls (including openings), frame, diaphragms, supports, seismic mass, P-Delta effects, inherent mass eccentricity and completed NBC §5.2 gravity preload in the selected script. This runner freezes gravity with `ops.loadConst('-time', 0.0)`. It does not spectrum-match motions; scale factors must be checked against NBC §9.3.2.2 (0.33–3.0, same factor on both pair components). Your paired records are already matched; use 1.0 to retain them unchanged unless your verified matching workflow specifies otherwise. X-only mode is directional screening, not a substitute for paired 3D analysis.", wraplength=1060, foreground="#8a3412").pack(anchor="w", pady=(0, 8))
        ttk.Button(root, text="NBC site spectrum + optional X/Y scale diagnostic (A–D)", command=self._open_spectrum_tool).pack(anchor="w", pady=(0, 6))
        ttk.Button(root,text='Refresh known project / modal parameters',command=self._refresh_known).pack(anchor='w',pady=(0,6))
        from components.ui import modal_history_gui
        ttk.Button(root,text='All records in minutes: modal time history from the response spectrum run (45)…',
                   command=lambda:modal_history_gui.launch(self.win,Path(self.model.get()).parent if self.model.get().strip() else None)).pack(anchor='w',pady=(0,6))
        ttk.Checkbutton(root, text="RUN_LINEAR_TIME_HISTORY = True  —  enable execution (default False)", variable=self.execute).pack(anchor="w", pady=(0, 4))
        run_row = ttk.Frame(root); run_row.pack(anchor="w", pady=(0, 8))
        ttk.Button(run_row, text="Run NBC Linear Time-History Cases", command=self._run).pack(side="left")
        ttk.Label(run_row, text="Transient solver").pack(side="left", padx=(12, 4))
        ttk.Combobox(run_row, textvariable=self.linear_transient_solver, width=15,
                     values=("SparseGeneral", "UmfPack"), state="readonly").pack(side="left", padx=(0, 6))
        # [REF components/ui/output_folder.py] shared output-folder action.
        from components.ui.output_folder import add_open_output_button
        add_open_output_button(run_row, lambda:getattr(self,"_last_case_folder",None) or self.output.get(), window=self.win, padx=8)
        from components.shared.case_status import panel
        self.case_board=panel(root)
        from OpenSees_Results_UI_V127 import history_viewer
        ttk.Button(root,text='Completed run graphs / Excel / unit audit',command=lambda:__import__('OpenSees_History_Results_V134').launch(self.win,getattr(self,"_last_run_output",None) or self.output.get())).pack(anchor='w',pady=4)
        ttk.Button(root,text='Inspect all saved input records, responses and run logs',command=lambda:history_viewer(self.win,getattr(self,"_last_run_output",None) or self.output.get())).pack(anchor='w',pady=4)
        from components.ui.history_review_tools import export_review_zip_dialog
        review_actions = ttk.Frame(root); review_actions.pack(fill="x", pady=(0, 6))
        ttk.Button(review_actions, text="Copy complete run log",
                   command=lambda: (self.win.clipboard_clear(),
                                    self.win.clipboard_append(self.log.get("1.0", "end-1c")))).pack(side="left", padx=(0, 8))
        ttk.Button(review_actions, text="Export linear results ZIP (local)",
                   command=lambda: export_review_zip_dialog(self.win, getattr(self,"_last_run_output",None) or self.output.get(), "linear")).pack(side="left")
        tabs = ttk.Notebook(root); tabs.pack(fill="both", expand=True)
        from components.ui.history_review_tools import attach_text_scrollbar
        log_panel = ttk.Frame(tabs)
        self.log = tk.Text(log_panel, bg="#0b1220", fg="#dbeafe", insertbackground="white", font=("Cascadia Mono", 9), wrap="none")
        attach_text_scrollbar(log_panel, self.log)
        tabs.add(log_panel, text="Run log")
        notes_panel = ttk.Frame(tabs)
        notes = tk.Text(notes_panel, wrap="word", font=("Segoe UI", 10)); notes.insert("1.0", "NBC method guide\n\n• §3.2.3 permits elastic time history for all structure types; torsionally sensitive structures require 3D analysis.\n• §8.1.1 requires a 3D linear mathematical model, NBC gravity, P-Delta, inherent torsion, viscous damping no greater than 5%, and foundation-level support/input where below-grade structure exists.\n• §8.1.2 refers to ground-motion requirements. §9.3.2.2 is the explicit ULS scaling clause for nonlinear time-history analysis: target C(T)/Ωu over Tn through √Rμ × T1; 0.33–3 factor. The spectrum tool computes a transparent candidate mean-Sa factor; it does not replace SeismoMatch or change files. Use the lower X/Y factor for both components only after confirming the project's approved procedure.\n• Soil spectra: §4.1.2, Eq. 4.1(2), Table 4-1. Dynamic MRSM/NLTHA uses the Table 4-1 Ta branch; ESM sets Ta=0 per the table note. §4.1.1 C(T)=Ch(T)ZI. Select site class from geotechnical data under §4.1.3.3. NBC Table 4-3 lists Kirtipur Municipality Ward 10 as D by default, unless tests establish a different class.\n• §9.3.2.4: Δt ≤ record digitization step, T1/100, Tn and 0.01 s (Tn itself, not Tn/100). The implementation intentionally follows these as four separate upper bounds.\n• §8.1.3: the two direction-swapped analyses are enveloped within each orthogonal pair. Then use the maximum when fewer than seven pairs are included, or arithmetic mean when more than seven are included. The supplied set has eight pairs; near-field (six) and far-field (two) subsets each report their maximum. Exactly seven is flagged because the clause does not specify it. For ULS member strength, §8.1.3.2 divides elastic member actions by Rμ; no member design is performed here.\n• Drift screen: NBC §5.5.3 states 0.025 ULS and 0.006 SLS. §8.1.3.1 cross-references §5.6, but §5.6 in the 2025 text is accidental eccentricity; use the direct drift clause and review this editorial cross-reference discrepancy. Effective stiffness per §3.4 is required.\n\nUnits: source records marked Acc(g) are multiplied by 9.81 for m-s models or 9810 for mm-s models; SI acceleration records are multiplied by 1 or 1000 respectively. This physical unit conversion is separate from spectrum scaling. Story elevations are in metres; displacements export in metres.\n\nRayleigh: C = αM M + βKcommitted Kcommitted; ζ(ω)=αM/(2ω)+βKcommitted·ω/2. αM=2ζω1ω2/(ω1+ω2), βKcommitted=2ζ/(ω1+ω2). Both terms are used. Damping ratios are computed on the requested eigenmodes and the run stops if any inspected mode exceeds 5%. UniformExcitation responses are relative displacements.\n\nReferences\n• NBC 105:2025 §§3.2.3, 3.4, 4.1.1–4.1.3, 5.1, 5.2, 5.5.3, 8.1.1–8.1.3, 9.3.2–9.3.3. [DUDBC official code index](https://www.dudbc.gov.np/pages/24231978/) · [NBC 105:2025 PDF](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf)\n• OpenSeesPy Path TimeSeries: https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html\n• OpenSeesPy UniformExcitation: https://openseespydoc.readthedocs.io/en/latest/src/uniformExcitation.html\n• OpenSeesPy Newmark integrator: https://openseespydoc.readthedocs.io/en/latest/src/newmark.html\n• OpenSees ViscousDamper material: https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material\n• OpenSees twoNodeLink: https://opensees.berkeley.edu/wiki/index.php/Two_Node_Link_Element\n\nDefault SeismoMatch/PEER records are read with their own time-step metadata and no numeric modification. Custom numeric histories require explicit units and dt. This runner is linear-only: it cannot analyze FVD or BRB nonlinear material response. Use the V115 device functions only inside a separately reviewed nonlinear model and transient analysis.")
        notes.configure(state="disabled"); attach_text_scrollbar(notes_panel, notes); tabs.add(notes_panel, text="NBC clauses + citations")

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

    def _select_x_records(self):
        paths = filedialog.askopenfilenames(title="Select matched X-direction SeismoMatch / PEER text records", parent=self.win, filetypes=[("Earthquake text records", "*.txt *.AT2 *.at2"), ("All files", "*.*")])
        if paths:
            self.x_record_paths = list(paths)
            self.x_count.configure(text=f"{len(paths)} files selected")

    def _run(self):
        if self.running: return
        try:
            if not self.execute.get():
                self.log.delete("1.0", "end")
                self.log.insert("end", "[OFF] RUN_LINEAR_TIME_HISTORY is False. Review the model, matched records, scale, periods and damping, then enable the checkbox to run.\n")
                return
            x_only = self.motion_mode.get() == LTH_X_ONLY_MODE
            use_preloaded_pairs = (not x_only) and (not self.manifest.get().strip())
            from components.inputs.project_workbooks import source_limit_state, require_source_state
            script_path=Path(self.model.get().strip())
            if not script_path.is_file():
                raise ValueError('Select an existing, current linear model-builder script before running.')
            source_state,source_note=source_limit_state(script_path.parent)
            # Enforce source ULS/SLS before numerical parsing: a selected SLS
            # GUI cannot use a ULS EDB's periods, stiffness or gravity preload.
            raw_numeric=dict(
                damping=self.damping.get(),p1=self.p1.get(),p2=self.p2.get(),
                t1x=self.t1x.get(),t1y=self.t1y.get(),
                tnx=self.tnx.get(),tny=self.tny.get(),nmodes=self.nmodes.get(),
                x_scale=self.x_scale.get(),pair_scale=self.pair_scale.get(),
                trial_duration=self.trial_duration.get())
            numeric=parse_linear_gui_numeric_inputs(
                raw_numeric,source_state=source_state,
                selected_state=self.ls.get(),x_only=x_only)
            require_source_state(script_path.parent,self.ls.get())
            values = {"model_script": self.model.get().strip(), "python": self.python.get().strip(), "model_length_unit": self.model_length_unit.get(), "motion_manifest": self.manifest.get().strip(),
                "support_case": self.support_case.get(), "seismic_mass_policy": self.seismic_mass_policy.get(),
                "story_nodes_csv": self.stories.get().strip(), "output_dir": self.output.get().strip(), "limit_state": self.ls.get(),
                "damping_ratio_percent": numeric["damping_ratio_percent"], "damping_period_1_s": numeric["damping_period_1_s"], "damping_period_2_s": numeric["damping_period_2_s"],
                "T1_x_s": numeric["T1_x_s"], "T1_y_s": numeric["T1_y_s"],
                "Tn_x_s": numeric["Tn_x_s"], "Tn_y_s": numeric["Tn_y_s"],
                "modes_to_check": numeric["modes_to_check"], "torsion_sensitive": bool(self.torsion.get()),
                "motion_mode": "X_ONLY_SCREENING" if x_only else "PAIRED_3D", "peer_x_paths": self.x_record_paths,
                "x_scale_factor": numeric["x_scale_factor"], "pair_scale_factor": numeric["pair_scale_factor"],
                "use_preloaded_peer_pairs": use_preloaded_pairs, "peer_pairs": self.peer_pairs,
                "execute_linear_time_history": True, "record_matching_metadata": LTH_MATCHING_METADATA,
                "trial_duration_s": numeric["trial_duration_s"],
                "linear_factor_once_experimental": bool(self.linear_factor_once.get()),
                "linear_transient_solver": self.linear_transient_solver.get(),
                "elastic_constant_tangent_verified": bool(self.elastic_constant_tangent_verified.get()),
                "linear_vectorized_reactions_experimental": bool(self.vectorized_reactions.get()),
                "component_transfer": "every_step" if self.component_transfer.get() and self.model_length_unit.get() == "m" else "off"}
            if not x_only:values.update(self.pair_selector.config())
            required = ["model_script", "python", "story_nodes_csv", "output_dir"]
            if not x_only and not use_preloaded_pairs: required.append("motion_manifest")
            for k in required:
                if not values[k]: raise ValueError(f"Select or enter {k.replace('_', ' ')}.")
            if not x_only and (values["T1_y_s"] is None or values["Tn_y_s"] is None):
                raise ValueError("The full paired 3D procedure needs T1 and Tn for both X and Y directions.")
            if values["damping_ratio_percent"] > 5.0: raise ValueError("NBC 105:2025 §8.1.1: linear viscous damping cannot exceed 5%.")
            if values["modes_to_check"] < 1: raise ValueError("Check at least one eigenmode.")
            # Validate CSV and motion metadata before starting a long analysis.
            motions,_stories = _read_inputs(values)
            from components.inputs.output_contract import prepare_history_run, record_case_status
            scope='Trial' if (values.get('preliminary_selection')
                              or values.get('trial_duration_s') is not None) else 'Suite'
            self._run_contract_root=None
            if self._output_is_automatic:
                self._run_contract_root=prepare_history_run(
                    values["model_script"],"LTHA",values["limit_state"],
                    scope,model_length_unit=values["model_length_unit"])
                out=self._run_contract_root/"02_RESULTS"
                record_case_status(self._run_contract_root,"RUNNING")
            else:
                from datetime import datetime
                from components.inputs.output_layout import owned_run_destination
                base=owned_run_destination(
                    Path(values["model_script"]).parent, "LTHA",
                    "LTH_"+values["limit_state"]+"_"+scope,
                    selected=values["output_dir"])
                base.mkdir(parents=True,exist_ok=True)
                out=base/f"LTH_{values['limit_state']}_{scope}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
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
            cfg = (self._run_contract_root/"00_INPUT_SOURCE" if self._run_contract_root else out) / "NBC105_Linear_Time_History_RunConfig_V115.json"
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
            with operation_timing(contract_root or cfg.parent, "Linear time-history process") as operation:
                proc = subprocess.Popen([python, str(Path(__file__).resolve()), "--run", str(cfg)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, env={**dict(__import__('os').environ),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
                attach_history_process(self.case_board, proc)
                result_folder=Path(json.loads(cfg.read_text(encoding="utf-8"))["output_dir"])
                log_path = (contract_root/"01_LOGS" if contract_root else result_folder) / "NBC105_Linear_Time_History_Run_V115.log"
                with log_path.open("w", encoding="utf-8") as logfile:
                    for line in proc.stdout:
                        logfile.write(line); logfile.flush()
                        current_case=update_history_case(ledger,line,current_case)
                        self._log_queue.put(line)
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
            self._log_queue.put(end_line)
            if contract_root:
                from components.inputs.output_contract import record_case_status
                record_case_status(contract_root,gate["status"],
                                   message=gate["reason"])
                from components.inputs.output_contract import copy_history_presentation
                with operation_timing(contract_root, "Linear time-history presentation copy") as operation:
                    for error in copy_history_presentation(
                        contract_root, result_folder, log_path, gate["complete"],
                        exclude_names=(_WORKBOOK_NAME, _OVERVIEW_FIGURE, _ROOF_HISTORY_FIGURE),
                    ):
                        operation.finish("partial", error=error)
                        warning = log_history_presentation_warning(log_path, error)
                        self._log_queue.put(warning)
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
            self._log_queue.put(f"[FAILED] {exc}\n")
        finally: self.running = False

    def _drain_log_queue(self):
        """Batch worker output on Tk's GUI thread; full output remains on disk."""
        try:
            lines = []
            for _ in range(250):
                try: lines.append(self._log_queue.get_nowait())
                except queue.Empty: break
            if lines:
                self.log.insert("end", "".join(lines))
                # Bounded widget history prevents large, long-running experiments
                # from turning Tk's text widget into a memory/performance bottleneck.
                if int(self.log.index("end-1c").split(".")[0]) > 12000:
                    self.log.delete("1.0", "2001.0")
                self.log.see("end")
            self.win.after(100, self._drain_log_queue)
        except tk.TclError:
            pass

    def _append_log(self, line):
        """Compatibility path for callers already on Tk's main thread."""
        try: self.log.insert("end", line); self.log.see("end")
        except tk.TclError: pass

    def run(self):
        from OpenSees_Window_Manager_V129 import analysis_window
        analysis_window(self.win)

    def _close_standalone(self):
        if self.running:
            from components.shared.case_status import cancel_history_batch

            if not self.case_board.get("cancelled"):
                cancel_history_batch(self.case_board)
            self.win.after(100, self._close_standalone)
        else:
            self.win.destroy()


def main():
    """Standalone entry point: open the linear time-history GUI or run a saved configuration.

    Purpose: on the command line, without arguments the GUI opens in its own main loop. With
    --run CONFIG_JSON the existing batch runner (_run_analysis) executes that
    configuration.

    Raises: SystemExit with status 1 when the batch run raises; the elapsed time
    and traceback are printed and written to
    NBC105_Linear_Time_History_Error_V115.txt beside the configuration file.

    References:
        [REF docs/source/components/linear_time_history/runner_and_gui.py.md]
    """
    parser = argparse.ArgumentParser(); parser.add_argument("--run", help="Run an analysis config JSON"); args = parser.parse_args()
    if not args.run:
        gui = LinearTimeHistoryGUI()
        gui.win.protocol("WM_DELETE_WINDOW", gui._close_standalone)
        gui.win.mainloop()
        return
    run_started = time.perf_counter()
    try: _run_analysis(json.loads(Path(args.run).read_text(encoding="utf-8")))
    except Exception as exc:
        elapsed = time.perf_counter() - run_started
        print(f"[FAILED after {elapsed:.2f}s] {exc}\n{traceback.format_exc()}", flush=True)
        try: Path(args.run).with_name("NBC105_Linear_Time_History_Error_V115.txt").write_text(f"Elapsed seconds: {elapsed:.3f}\n{exc}\n{traceback.format_exc()}", encoding="utf-8")
        except Exception: pass
        sys.exit(1)


if __name__ == "__main__": main()
