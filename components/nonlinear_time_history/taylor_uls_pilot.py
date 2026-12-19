"""Run and publish the four native Export 5 ULS Kobe pilot cases.

[REF docs/source/components/nonlinear_time_history/taylor_uls_pilot.py.md]
"""

import argparse
import csv
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from shutil import copyfileobj
import subprocess
import sys
import time
import traceback

from components.gravity.solver_stack import run_gravity_stage
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.model.support_case_contract import solver_reaction_support_tags
from components.nonlinear_time_history import component_response, pilot_recording
from components.nonlinear_time_history.device_recording import prepare_device_sampler
from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder
from components.nonlinear_time_history.replay_prefix import (
    ATTEMPT_RECEIPT, AcceptedReplayPrefix, RC_REPLAY_LINE_SEARCH_MAX_ITERATIONS, read_replay_prefix,
)
from components.nonlinear_time_history.runner_and_gui import (
    _advance_nonlinear_interval, _configure_nonlinear_transient, _rebuild_transient_after_rejection,
)
from components.nonlinear_time_history.source_model_handoff import ELEMENT_MAP_FILE
from components.nonlinear_time_history.taylor_case import demand_rows
from components.nonlinear_time_history.taylor_native_research import _attach_devices, _build_trial_domain, _trial_inputs
from components.shared.file_hashing import sha256_file
from components.shared.runtime_utilities import native_solver_identity, uniform_acceleration
from components.validation.reaction_common_cut import _resultant, _sum
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import linked_gui_pairs


PILOT_STATE = "TAYLOR_PILOT_ULS"
FIVE_SECOND_STATE = "TAYLOR_FIVE_SECOND_DIAGNOSTIC"
PILOT_RESULT = "Taylor_Pilot_Result.json"
CASES = ("BRACED_XY", "BRACED_YX", "FVD40_XY", "FVD40_YX")
FIVE_SECOND_CASES = {
    "Newton_010": ("Newton", .01, 0.),
    "Modified_010": ("ModifiedNewton", .01, .5),
    "Modified_005": ("ModifiedNewton", .005, 0.),
    "Modified_0025": ("ModifiedNewton", .0025, 0.),
}
RUNNING = "RUNNING"
COMPLETE = "COMPLETE_FULL_RECORD"
FIVE_SECOND_COMPLETE = "COMPLETE_FIVE_SECOND_DIAGNOSTIC"
FIVE_SECOND_METRICS = "Five_Second_Metrics.csv"
RC_COUPLING_CASES = ("FVD40_XY", "FVD40_YX")
RC_COUPLING_STATE = "RESEARCH_RC_COUPLING_PILOT"
RC_COUPLING_RECEIPT = "Kobe_Coupling_Pilot.json"
RC_COUPLING_COMPLETE = "COMPLETE_RC_COUPLING_5S_DIAGNOSTIC"
RC_COUPLING_FULL_COMPLETE = "COMPLETE_RC_COUPLING_FULL_RECORD"
RC_TOP_EDGE_MAP = "Lintel_Top_Edge_Transfer.json"
RC_WALL_CORNER_MAP = "Wall_Corner_Transfer.json"
RC_FIRST_REJECTION = "First_Rejected_Step_Evidence.json"
RC_LAST_REJECTION = "Last_Rejected_Step_Evidence.json"
RC_MATERIALS = "Research_Material_Assignment_V161.json"
_PILOT_ARTIFACTS = (
    "Native_Link_Demands.csv", "Building_History.csv", "Physical_32_Reactions.csv",
    "Native_Device_History.csv", "Gravity.json",
    pilot_recording.GROUND_FILE, pilot_recording.STOREY_FILE, pilot_recording.BASE_CUT_FILE,
    pilot_recording.MAXWELL_FILE, pilot_recording.CONNECTION_FILE, pilot_recording.COVERAGE_FILE,
    pilot_recording.SYNC_FILE,
    component_response.HISTORY_FILE, component_response.ENVELOPE_FILE, component_response.COVERAGE_FILE,
    "Energy_Balance.csv", "Energy_Balance.json",
    pilot_recording.EDGE_FILE, FIVE_SECOND_METRICS, RC_TOP_EDGE_MAP, RC_WALL_CORNER_MAP,
    RC_FIRST_REJECTION, RC_LAST_REJECTION,
    RC_MATERIALS,
)


@contextmanager
def _case_lock(folder):
    with (folder / "worker.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _pause(folder, case_folder, status, streams=()):
    if not ((folder / "PAUSE").exists() or (case_folder / "PAUSE").exists()):
        return
    for stream in streams:
        stream.flush()
    state = case_folder / "Progress.json"
    atomic_json(state, dict(status, status="PAUSED_LIVE"))
    while (folder / "PAUSE").exists() or (case_folder / "PAUSE").exists():
        time.sleep(0.4)
    atomic_json(state, status)


def _writer(stack, directory, filename, fields):
    stream = stack.enter_context((directory / filename).open("w", encoding="utf-8", newline=""))
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    return stream, writer


def _coupling_retry(ops, recovery, analysis_settings):
    # Rebuild only after a rejected step whose committed clock has already been checked.
    recovery["recovery_strategy"] = "LINE_SEARCH_ON_SUBDIVISION"

    def rebuild():
        _rebuild_transient_after_rejection(ops, recovery, **analysis_settings)

    return rebuild


def _native_mesh_sha256(ops, element_tags):
    """Fingerprint node geometry and the element connectivity in the assembled domain."""
    mesh = {
        "nodes": [(tag, ops.nodeCoord(tag)) for tag in sorted(ops.getNodeTags())],
        "elements": [(tag, ops.eleNodes(tag)) for tag in sorted(element_tags)],
    }
    return sha256(json.dumps(mesh, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _solve(ops, root, slot, attempt, case, plan, pair, values, steps, status):
    variant = status["variant"]
    rc_coupling = status.get("rc_coupling")
    report, _ = _build_trial_domain(case, plan, attempt / "model", rc_coupling=rc_coupling)
    supports = sorted(solver_reaction_support_tags(report, "PHYSICAL_32"))
    excluded_restraints = report["support_case_evidence"]["excluded_mesh_point_tags"]
    fixed = set(ops.getFixedNodes())
    if not set(supports) <= fixed or set(excluded_restraints) & fixed:
        raise ValueError("Native ground restraints differ from the physical foundation selection.")
    element_tags = set(ops.getEleTags())
    devices = _attach_devices(ops, plan) if variant == "FVD40" else []
    if set(ops.getEleTags()) != element_tags:
        raise ValueError("The pilot changed the element tag inventory.")
    dt = pair["runtime_dt_s"]
    replay_plan = status.get("accepted_replay")
    replay = AcceptedReplayPrefix(replay_plan, dt) if replay_plan else None
    if rc_coupling:
        mesh_sha = _native_mesh_sha256(ops, element_tags)
        if replay_plan and replay_plan.get("native_mesh_sha256", mesh_sha) != mesh_sha:
            raise ValueError("The rebuilt OpenSees connectivity differs from the accepted replay source.")
        status["native_mesh_sha256"] = mesh_sha
    status.update(phase="GRAVITY", physical_supports=supports, wall_mesh_points=excluded_restraints,
                  stiffness_basis=report["stiffness_basis"], native_opensees=ops.version())
    if rc_coupling:
        status["coupling_hinge_count"] = len(report["lintel_hinge_tags"])
        if rc_coupling.get("frame_detailing_trial"):
            atomic_json(attempt / RC_MATERIALS, json.loads((attempt / "model" / RC_MATERIALS).read_bytes()))
        if transfer := rc_coupling.get("top_edge_transfer"):
            edges = report["lintel_top_edge_tags"]
            if len(edges) != status["coupling_hinge_count"] * len(transfer["fractions"]):
                raise RuntimeError("Distributed coupling-beam top-edge transfer has incomplete coverage.")
            status["top_edge_transfer_count"] = len(edges)
            atomic_json(attempt / RC_TOP_EDGE_MAP, edges)
        if corner_transfer := report.get("wall_corner_transfer"):
            status["wall_corner_transfer_count"] = len(corner_transfer["elements"])
            status["wall_corner_transfer_skipped"] = len(corner_transfer["skipped"])
            atomic_json(attempt / RC_WALL_CORNER_MAP, corner_transfer)
    atomic_json(slot / "Progress.json", status)
    gravity = run_gravity_stage(ops, report["gravity_base_support_tags"], report["applied_vertical_load_kN"],
                                model_nodes=ops.getNodeTags(), nsteps=5, system="UmfPack",
                                diagnostic_path=attempt / "Gravity_Failure.json",
                                adaptive=rc_coupling is not None)
    atomic_json(attempt / "Gravity.json", gravity)

    pattern_tags = (31001, 31002)
    for axis, (tag, record) in enumerate(zip(pattern_tags, values, strict=True), 1):
        ops.timeSeries("Path", tag, "-dt", dt, "-values", *record,
                       "-factor", pair["opensees_path_unit_factor"], "-useLast")
        ops.pattern("UniformExcitation", tag, axis, "-accel", tag)
    analysis_settings = dict(tolerance=1e-8, max_iterations=16, linear_solver="UmfPack")
    _configure_nonlinear_transient(ops, **analysis_settings)
    recovery = dict(efficient_recovery=True, early_algorithm_fallback=True, krylov_before_line_search=True,
                    convergence_tolerance=analysis_settings["tolerance"],
                    convergence_max_iterations=analysis_settings["max_iterations"], report_recovery=True)
    after_rejection = None
    if rc_coupling:
        recovery.update(evidence_output_path=str(attempt / RC_LAST_REJECTION),
                        first_rejection_output_path=str(attempt / RC_FIRST_REJECTION),
                        maxwell_rollback_tags=frozenset(device["tag"] for device in devices),
                        capture_equation_correction=True)
        after_rejection = _coupling_retry(ops, recovery, analysis_settings)
    benchmark = status.get("five_second_diagnostic")
    if benchmark:
        recovery["primary_algorithm"] = benchmark["algorithm"]
    samplers = [prepare_device_sampler(ops, d, case.payload["nodes"]) for d in devices]
    initial = [sample() for sample in samplers]
    baseline = {d["element_tag"]: d["signed_force_kN"] for d in initial}
    masters = [(int(row["master_tag"]), float(row["master_xyz"][2]))
               for row in sorted(case.payload["diaphragms"], key=lambda item: item["master_xyz"][2])]
    peak_drifts = [0.0, 0.0]
    peak_base = [0.0, 0.0, 0.0]
    peak_roof = [0.0, 0.0]
    status.update(phase="DYNAMIC", accepted_steps=0, reached_time_s=0.0, pid=os.getpid())
    components = pilot_recording.REACTION_FIELDS
    model = case.payload
    edge_sampler = pilot_recording.prepare_edge_sampler(ops, model) if benchmark or rc_coupling else None
    diagnostic_peaks = dict(peak_force_kN=0., peak_piston_mm=0., fvd_energy_kJ=0., peak_storey_twist_rad=0.,
                            peak_edge_drift_X=0., peak_edge_drift_Y=0., peak_roof_displacement_m=0.)
    cfg = json.loads(case.config_path.read_text(encoding="utf-8-sig"))
    device_tags = {device["tag"] for device in devices}
    native_map = attempt / "model" / ELEMENT_MAP_FILE
    targets = pilot_recording.pilot_component_targets(
        ops, model, plan, cfg.get("display_member_roles") or {}, device_tags, json.loads(native_map.read_bytes()))
    storeys = pilot_recording.prepare_storey_sampler(ops, model["diaphragms"], base_z_m=model["base_z_m"])
    xyz = {node: model["nodes"][str(node)] for node in supports}
    origin = (0., 0., float(model["base_z_m"]))
    energy = None
    if status.get("energy_balance_recording"):
        energy = EnergyBalanceRecorder(
            ops, structural_tags=sorted(element_tags - device_tags), device_tags=sorted(device_tags),
            ground_accel={dof: lambda _t, tag=tag: ops.getLoadFactor(tag)
                          for dof, tag in enumerate(pattern_tags, 1)},
            append_only_history=True)
        energy.start()
    # These timers do not count live pause time as CPU work.
    sample_seconds = interval_seconds = comparison_seconds = 0.
    sample_count = 0
    next_progress = time.monotonic() + 5.
    with ExitStack() as stack:
        streams = []

        def open_research_file(name, fields):
            stream, writer = _writer(stack, attempt, name, fields)
            streams.append(stream)
            return writer

        ground_writer = open_research_file(pilot_recording.GROUND_FILE, pilot_recording.GROUND_FIELDS)
        storey_writer = open_research_file(pilot_recording.STOREY_FILE, pilot_recording.STOREY_FIELDS)
        if edge_sampler:
            edge_writer = open_research_file(pilot_recording.EDGE_FILE, pilot_recording.EDGE_FIELDS)
        base_writer = open_research_file(pilot_recording.BASE_CUT_FILE, pilot_recording.BASE_CUT_FIELDS)
        record_components = stack.enter_context(component_response.record_components(attempt, ops, model, targets))
        stream, building = _writer(stack, attempt, "Building_History.csv", pilot_recording.BUILDING_FIELDS)
        streams.append(stream)
        stream, reactions = _writer(stack, attempt, "Physical_32_Reactions.csv",
                                    ("time_s", "support_tag", *components))
        streams.append(stream)
        if devices:
            stream, device_history = _writer(stack, attempt, "Native_Device_History.csv", initial[0])
            streams.append(stream)
            maxwell = open_research_file(pilot_recording.MAXWELL_FILE, pilot_recording.MAXWELL_FIELDS)
            connections = open_research_file(pilot_recording.CONNECTION_FILE, pilot_recording.CONNECTION_FIELDS)
            device_work = [pilot_recording.prepare_maxwell_sampler(device["parameters"], row)
                           for device, row in zip(devices, initial, strict=True)]

        def publish_progress():
            nonlocal next_progress
            if rc_coupling:
                status["retry_analysis_rebuilds"] = recovery.get("retry_analysis_rebuilds", 0)
                status["maxwell_rollback_recoveries"] = recovery.get("maxwell_rollback_recoveries", 0)
            for stream in streams:
                stream.flush()
            atomic_json(slot / "Progress.json", status)
            next_progress = time.monotonic() + 5.

        def write_accepted(sample_time):
            nonlocal sample_seconds, sample_count
            started = time.perf_counter()
            ops.reactions("-dynamic")
            total = [0., 0., 0.]
            support_vectors = []
            for node in supports:
                force = ops.nodeReaction(node)
                if len(force) != 6 or not all(map(math.isfinite, force)):
                    raise RuntimeError(f"Invalid physical-support reaction at {node} and {sample_time:g} s.")
                reactions.writerow(dict(time_s=sample_time, support_tag=node, **dict(zip(components, force))))
                support_vectors.append({"xyz": xyz[node], "reaction": force})
                for i in range(3):
                    total[i] += force[i]
            for i in range(3):
                peak_base[i] = max(peak_base[i], abs(total[i]))
            lower = (0., 0.)
            elevation = 0.
            max_drift = [0., 0.]
            for node, height in masters:
                upper = ops.nodeDisp(node)[:2]
                if not all(map(math.isfinite, upper)) or height <= elevation:
                    raise RuntimeError("Invalid floor displacement or diaphragm height.")
                for i in range(2):
                    max_drift[i] = max(max_drift[i], abs(upper[i]-lower[i])/(height-elevation))
                lower, elevation = upper, height
            for i in range(2):
                peak_roof[i] = max(peak_roof[i], abs(lower[i]))
                peak_drifts[i] = max(peak_drifts[i], max_drift[i])
            building_row = dict(zip(pilot_recording.BUILDING_FIELDS,
                                    (sample_time, *lower, *max_drift, *total), strict=True))
            if replay is not None and replay.expected is not None:
                replay.check(building_row)
            building.writerow(building_row)
            applied = uniform_acceleration(ops, pattern_tags)
            ground_writer.writerow(dict(zip(pilot_recording.GROUND_FIELDS, (sample_time, *applied), strict=True)))
            floors = list(storeys(sample_time, applied))
            storey_writer.writerows(floors)
            if edge_sampler:
                edges = list(edge_sampler(sample_time))
                edge_writer.writerows(edges)
                if sample_time <= 5. + 1e-8:
                    for metric, value in (
                        ("peak_storey_twist_rad", max(abs(row["interstorey_RZ_rad"]) for row in floors)),
                        ("peak_roof_displacement_m", math.hypot(floors[-1]["UX_m"], floors[-1]["UY_m"])),
                        ("peak_edge_drift_X", max(abs(row["drift_X"]) for row in edges)),
                        ("peak_edge_drift_Y", max(abs(row["drift_Y"]) for row in edges)),
                    ):
                        diagnostic_peaks[metric] = max(diagnostic_peaks[metric], value)
            base = _sum(_resultant(row, origin) for row in support_vectors)
            base_writer.writerow(dict(zip(pilot_recording.BASE_CUT_FIELDS, (sample_time, *origin, *base), strict=True)))
            if devices:
                samples = [sample() for sample in samplers] if sample_time else initial
                device_history.writerows(samples)
                work = [sample_work(row) for sample_work, row in zip(device_work, samples, strict=True)]
                maxwell.writerows(work)
                if benchmark and sample_time <= 5. + 1e-8:
                    diagnostic_peaks["peak_force_kN"] = max(
                        diagnostic_peaks["peak_force_kN"], *(abs(row["native_force_kN"]) for row in work))
                    diagnostic_peaks["peak_piston_mm"] = max(
                        diagnostic_peaks["peak_piston_mm"], *(1000 * abs(row["piston_displacement_m"]) for row in work))
                    diagnostic_peaks["fvd_energy_kJ"] = sum(row["dashpot_energy_kJ"] for row in work)
                for device in devices:
                    connections.writerows(pilot_recording.connection_end_actions(ops, device, sample_time))
            record_components(sample_time)
            if energy is not None and sample_time:
                energy.step(sample_time)
            sample_count += 1
            status["reached_time_s"] = sample_time
            status["accepted_samples"] = sample_count
            elapsed = time.perf_counter() - started
            if sample_time:
                sample_seconds += elapsed
                if time.monotonic() >= next_progress:
                    publish_progress()
            return elapsed

        atomic_json(slot / "Progress.json", status)
        baseline_seconds = write_accepted(0.0)
        continuation_due = False
        for n in range(1, steps + 1):
            _pause(root, slot, status, streams)
            start = float(ops.getTime())
            interval_started = time.perf_counter()
            target = n * dt
            segments = 1
            if replay is not None and replay.expected is not None:
                start = replay.advance(ops, target, write_accepted,
                                       tolerance=analysis_settings["tolerance"],
                                       max_iterations=analysis_settings["max_iterations"])
                status["last_verified_replay_s"] = replay.last_verified_time_s
                if replay.index == len(replay.rows):
                    replay.expected = None
                    status["replay_continuation_started_s"] = start
                    if status.get("rc_replay_line_search"):
                        # Get a converged trial before any rejected Maxwell increment.
                        # [REF OpenSees NewtonLineSearch documentation]
                        analysis_settings["max_iterations"] = RC_REPLAY_LINE_SEARCH_MAX_ITERATIONS
                        recovery.update(primary_algorithm="NewtonLineSearch",
                                        convergence_max_iterations=analysis_settings["max_iterations"])
                    for stream in streams:
                        stream.flush()
                    atomic_json(slot / "Progress.json", status)
                    print(f"{variant} {status['orientation']} accepted replay verified to {start:.12g} s", flush=True)
                    continuation_due = True
            if target - start > 1e-9:
                if continuation_due:
                    segments = max(1, math.ceil((target - start) / replay.continuation_dt - 1e-8))
                    continuation_due = False
                for segment in range(1, segments + 1):
                    next_time = start + (target - start) * segment / segments
                    if not _advance_nonlinear_interval(
                        ops, next_time - float(ops.getTime()), max_depth=5 if rc_coupling else 4,
                        diagnostics=recovery, on_reject=after_rejection,
                        on_accept=lambda: write_accepted(float(ops.getTime())),
                    ):
                        raise RuntimeError(f"All recovery attempts failed in interval {n} starting at {start:.9f} s.")
            elapsed = time.perf_counter() - interval_started
            interval_seconds += elapsed
            if benchmark and n * dt <= 5. + 1e-8:
                comparison_seconds += elapsed
            actual = float(ops.getTime())
            if not math.isclose(actual, n * dt, rel_tol=0., abs_tol=1e-8):
                raise RuntimeError(f"Committed solver clock {actual:.12g} differs from target {n * dt:.12g}.")
            status.update(accepted_steps=n, reached_time_s=actual)
            if n == 1 or n % 25 == 0 or n == steps:
                publish_progress()
                print(f"{variant} {status['orientation']} {n}/{steps} accepted, t={actual:.2f} s", flush=True)
    if rc_coupling and devices:
        verified_samples = pilot_recording.verify_kobe_histories(
            attempt, supports=supports, devices=device_tags, dt_s=dt,
            prescribed_steps=steps, accepted_samples=sample_count)
        atomic_json(attempt / pilot_recording.SYNC_FILE, {
            "status": "SYNCHRONIZED_ACCEPTED_HISTORIES",
            "orientation": status["orientation"], "accepted_time_s": status["reached_time_s"],
            "prescribed_steps": steps, "accepted_samples": verified_samples,
            "physical_support_tags": supports, "active_fvd_tags": sorted(device_tags),
        })
    if devices:
        with (attempt / "Native_Device_History.csv").open(encoding="utf-8", newline="") as stream:
            demands = demand_rows(plan, (dict(element_tag=int(row["element_tag"]),
                                              signed_force_kN=float(row["signed_force_kN"]),
                                              relative_displacement_m=float(row["relative_displacement_m"]))
                                         for row in csv.DictReader(stream)), baseline)
        if len(demands) != 40 or any(row["peak_group_force_kN"] <= 0 for row in demands):
            raise RuntimeError("Expected active force in all 40 FVDs.")
        write_table(attempt / "Native_Link_Demands.csv", demands, columns=tuple(demands[0]))
        status["device_peaks"] = dict(force_kN=max(r["peak_group_force_kN"] for r in demands),
                                      piston_speed_m_s=max(r["implied_piston_speed_m_s"] for r in demands),
                                      travel_mm=max(r["piston_change_mm"] for r in demands))
    energy_summary = energy.write(attempt) if energy is not None else None
    if benchmark:
        metrics = dict(algorithm=benchmark["algorithm"], dt_s=dt, comparison_end_s=5.,
                       endpoint_s=status["reached_time_s"], **diagnostic_peaks,
                       comparison_wall_s=comparison_seconds, transient_wall_s=interval_seconds,
                       recorder_wall_s=sample_seconds,
                       recovery_attempts=recovery.get("failed_attempts", 0))
        write_table(attempt / FIVE_SECOND_METRICS, [metrics], columns=tuple(metrics))
    recording = dict(
        accepted_samples=sample_count, support_count=len(supports), storey_count=len(masters),
        fvd_count=len(devices), component_targets=len(targets), common_origin_m=origin,
        acceleration_basis="UNIFORM_EXCITATION_NATIVE_PATTERN_RELATIVE_PLUS_GROUND",
        floor_response_basis="GRAVITY_RELATIVE_DIAPHRAGM_MASTER",
        member_selection="SOURCE_ROLE_AND_NATIVE_TAGS_ADJACENT_TO_ATTACHMENTS_OR_CORE_BASE",
        device_dissipation_basis="GAP_FREE_MAXWELL_RECONSTRUCTION_VERIFY_CONJUGATE_SIGN",
        full_energy_balance=energy_summary,
        limits=[
            "Elastic host model. Core yielding and hinge damage require a calibrated nonlinear host.",
            "The final storey sample is the record endpoint. Verify settling before reporting residual drifts.",
            "Absolute floor acceleration and drift apply to diaphragm masters. Review perimeter and local slab responses separately.",
            "Native link end actions are demands. Connection checks and hydraulic, temperature and cyclic qualification require separate evidence.",
        ])
    atomic_json(attempt / pilot_recording.COVERAGE_FILE, recording)
    end_status = (_rc_complete_status(status) if rc_coupling
                  else FIVE_SECOND_COMPLETE if benchmark else COMPLETE)
    status.update(status=end_status, phase="RESULTS",
                  peak_roof_m=peak_roof, peak_drift=peak_drifts,
                  peak_base_kN=peak_base, recovery=recovery, devices=len(devices),
                  recorder_timing=dict(accepted_samples=sample_count, callback_seconds=sample_seconds,
                                       gravity_baseline_callback_seconds=baseline_seconds,
                                       transient_interval_seconds=interval_seconds))


def _worker(root, slot, case, plan, pair, values, steps, identity):
    import openseespy.opensees as ops

    slot.mkdir(exist_ok=True)
    with _case_lock(slot):
        if _completed(slot, identity) is not None:
            return
        attempt = slot / f"Attempt_{time.time_ns()}"
        attempt.mkdir()
        worker_log = require_unlinked_export_path(slot / "Worker.log")
        log_start = worker_log.stat().st_size if worker_log.is_file() else None
        status = dict(identity, status=RUNNING, phase="ASSEMBLY", attempt=attempt.name,
                      accepted_steps=0, reached_time_s=0.0, pid=os.getpid())
        atomic_json(slot / "Progress.json", status)
        try:
            _pause(root, slot, status)
            _solve(ops, root, slot, attempt, case, plan, pair, values, steps, status)
            recovery = status.get("recovery")
            if recovery is not None and "maxwell_rollback_tags" in recovery:
                # Keep the runtime set for rollback checks and persist stable JSON tags.
                recovery["maxwell_rollback_tags"] = sorted(recovery["maxwell_rollback_tags"])
            status["outputs"] = {path.name: sha256_file(path) for path in attempt.iterdir() if path.is_file()}
            atomic_json(attempt / PILOT_RESULT, status)
        except BaseException as error:
            status.update(status="INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "FAILED",
                          failure=str(error))
            (attempt / "Error.log").write_text(traceback.format_exc(), encoding="utf-8")
            raise
        finally:
            try:
                try:
                    # Preserve the current attempt's own log segment for subsequent replay.
                    if log_start is not None:
                        sys.stdout.flush()
                        sys.stderr.flush()
                        with worker_log.open("rb") as source, (attempt / "Worker.log").open("xb") as target:
                            source.seek(log_start)
                            copyfileobj(source, target)
                except OSError as error:
                    status["attempt_log_error"] = str(error)
                atomic_json(attempt / ATTEMPT_RECEIPT, status)
            finally:
                atomic_json(slot / "Progress.json", status)
                ops.wipe()


def _completed(slot, identity):
    for attempt in sorted(slot.glob("Attempt_*"), reverse=True):
        path = attempt / PILOT_RESULT
        if not path.is_file():
            continue
        try:
            result = json.loads(path.read_bytes())
            if not isinstance(result, dict):
                continue
            expected = COMPLETE
            if identity.get("rc_coupling"):
                expected = _rc_complete_status(identity)
            elif identity.get("five_second_diagnostic"):
                expected = FIVE_SECOND_COMPLETE
            if (result.get("status") != expected or result.get("accepted_steps") != identity["prescribed_steps"]
                    or any(result.get(key) != value for key, value in identity.items())):
                continue
            manifest = result.get("outputs")
            if not isinstance(manifest, dict) or not manifest:
                continue
            if all(Path(name).name == name and sha256_file(attempt / name) == digest
                   for name, digest in manifest.items()):
                return path, result
        except (OSError, ValueError):
            # Keep the old attempt for diagnosis and search for a sound receipt.
            continue
    return None


def _comparison(out, results):
    rows = []
    for axis in ("XY", "YX"):
        braced, damped = (results[f"{v}_{axis}"][1] for v in ("BRACED", "FVD40"))
        for tag, labels in (("peak_roof_m", ("X", "Y")), ("peak_drift", ("X", "Y")),
                            ("peak_base_kN", ("X", "Y", "Z"))):
            for j, direction in enumerate(labels):
                before, active = braced[tag][j], damped[tag][j]
                rows.append(dict(orientation=axis, response=tag, direction=direction,
                                 original_braced=before, active_40_fvd=active,
                                 change_percent=100 * (active / before - 1) if before else None))
    path = out / "Braced_vs_40_FVD_Comparison.csv"
    write_table(path, rows, columns=tuple(rows[0]))
    return path


def _rc_complete_status(record):
    return RC_COUPLING_FULL_COMPLETE if record.get("rc_full_record") else RC_COUPLING_COMPLETE


def _publish(case, out, results, comparison=None, *, five_second=False, rc_coupling=False):
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    state = RC_COUPLING_STATE if rc_coupling else FIVE_SECOND_STATE if five_second else PILOT_STATE
    previous = {r.get("case_label", r["case_id"]): r
                for r in matching_saved_runs(case) if r["state"] == state}
    for name, (receipt, result) in results.items():
        target = f"EXP5_KOBE_5S_{name}" if five_second else f"EXP5_KOBE_{name}"
        if rc_coupling:
            duration = "FULL" if result.get("rc_full_record") else "5S"
            suffix = "_DISTRIBUTED_EDGE" if result["rc_coupling"].get("top_edge_transfer") else ""
            if result.get("accepted_replay"):
                suffix += "_ACCEPTED_REPLAY"
            if result.get("rc_replay_line_search"):
                suffix += "_LINE_SEARCH"
            if trial := result["rc_coupling"].get("frame_detailing_trial"):
                suffix += "_CONFINED_BEAMS_COLUMNS" if trial.get("beam_core") else "_CONFINED_COLUMNS"
                if trial.get("column_core", {}).get("engage_perimeter_bars"):
                    suffix += "_PERIMETER_CROSSTIES"
            if corner := result["rc_coupling"].get("wall_corner_transfer"):
                suffix += f"_WALL_CORNERS_K{corner['stiffness_factor']:g}"
            target = f"KOBE_RC_COUPLING_{result['orientation']}_{duration}{suffix}"
            receipt = receipt.with_name(RC_COUPLING_RECEIPT)
            atomic_json(receipt, result)
        paths = [receipt.parent / filename for filename in _PILOT_ARTIFACTS if filename in result["outputs"]]
        if comparison:
            paths.append(comparison)
        paths.append(receipt)
        row = previous.get(target)
        if row and {p.name: sha256_file(p) for p in paths}.items() <= {
                p.name: sha256_file(p) for p in native_run_artifacts(case, row)}.items():
            continue
        saved = record_gui_analysis_outputs(case.root, "NLTHA", target, state,
                                            model_sha256=case.model_sha256,
                                            status="COMPLETED_SOLVER_ONLY",
                                            files=paths, snapshot=True)
        print(f"Saved {target} in {saved}", flush=True)


def _diagnostic_motion(pair, values, settings):
    """Interpolate original samples at the integration grid and add an explicit zero-input tail."""
    algorithm, dt, tail = settings
    source_dt = pair["runtime_dt_s"]
    intervals = round(5. / source_dt)
    if not math.isclose(intervals * source_dt, 5.) or any(len(series) != intervals + 1 for series in values):
        raise ValueError("The five-second Kobe prefix must end at an original record sample.")
    steps = round((5. + tail) / dt)
    records = []
    for component in values:
        interpolated = []
        for n in range(steps + 1):
            t = n * dt
            position = t / source_dt
            index = int(position)
            if t >= 5.:
                factor = 1. if n <= round(5. / dt) else max(0., 1. - (t - 5.) / source_dt)
                if t >= 5. + source_dt - 1e-10:
                    factor = 0.
                interpolated.append(component[-1] * factor)
            else:
                fraction = position - index
                interpolated.append(component[index] + fraction * (component[index + 1] - component[index]))
        records.append(interpolated)
    diagnostic = dict(algorithm=algorithm, interval_s=dt, forcing_prefix_s=5., tail_s=tail,
                      full_record=False, ramp_to_zero_s=source_dt if tail else 0.)
    return dict(pair, runtime_dt_s=dt), records, steps, diagnostic


def _rc_coupling_inputs(case, path):
    """Bind an exploratory coupling input to a complete source identity."""
    from components.model.lintel_beam_hinge import lintel_objects
    from components.nonlinear_time_history.research_building_materials import validate_material_overrides

    source = require_unlinked_export_path(path.absolute())
    snapshot = source.read_bytes()
    manifest = json.loads(snapshot)
    if not isinstance(manifest, dict):
        raise ValueError("Expected a source-bound coupling-beam demand object.")
    expected = (case.model_sha256, case.config_sha256, case.source_edb_sha256)
    actual = (manifest.get("model_data_sha256"), manifest.get("model_config_sha256"),
              manifest.get("source_edb_sha256"))
    if actual != expected:
        raise ValueError("Coupling-beam research input belongs to a different source revision.")
    if manifest.get("engineering_acceptance") != "RESEARCH_ONLY":
        raise ValueError("Choose a source-bound research demand file for the coupling-beam pilot.")
    overrides = manifest.get("wall_research_overrides", {})
    if not isinstance(overrides, dict) or any(not key.startswith("wall.") for key in overrides):
        raise ValueError("Coupling-beam pilot overrides must describe trial wall inputs.")
    inputs = dict(input_file=str(source), sha256=sha256(snapshot).hexdigest(),
                  material_overrides=validate_material_overrides(overrides), hinges=len(lintel_objects()))
    if "frame_detailing_trial" in manifest:
        from components.nonlinear_time_history.research_building_materials import validate_frame_detailing_trial

        inputs["frame_detailing_trial"] = validate_frame_detailing_trial(manifest["frame_detailing_trial"])
    if "top_edge_transfer" in manifest:
        transfer = manifest["top_edge_transfer"]
        if (not isinstance(transfer, dict) or set(transfer) != {"source", "fractions"}
                or not isinstance(transfer["source"], str) or not transfer["source"].strip()):
            raise ValueError("Distributed top-edge transfer requires a source and station fractions.")
        inputs["top_edge_transfer"] = transfer
    if "wall_corner_transfer" in manifest:
        trial = manifest["wall_corner_transfer"]
        if (not isinstance(trial, dict) or set(trial) != {"source", "stiffness_factor"}
                or not isinstance(trial["source"], str) or not trial["source"].strip()
                or type(trial["stiffness_factor"]) not in (int, float)
                or trial["stiffness_factor"] not in (1., 2.)):
            raise ValueError("Wall corner trial requires a source and host modulus factor of 1 or 2.")
        inputs["wall_corner_transfer"] = trial
    return inputs


def main(argv=None):
    """Run, pause or reuse source-matched full-record ULS pilot cases.

    [REF docs/source/components/nonlinear_time_history/taylor_uls_pilot.py.md]
    """
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("export", type=Path)
    p.add_argument("workbook", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    p.add_argument("--publish", action="store_true")
    trial = p.add_mutually_exclusive_group()
    trial.add_argument("--five-second", action="store_true", help="Run the five-second Kobe XY solver comparison.")
    trial.add_argument("--rc-coupling-demand", type=Path, help="Run the five-second Kobe XY/YX coupling-beam research pilot.")
    p.add_argument("--rc-full-record", action="store_true",
                   help="Use the full Kobe records with the coupling-beam research input.")
    p.add_argument("--rc-replay-prefix", type=Path,
                   help="Reconstruct the accepted steps of a matching failed coupling pilot before continuing.")
    p.add_argument("--rc-replay-line-search", action="store_true",
                   help="Start continuation with Newton line search and 48 iterations at the original tolerance.")
    p.add_argument("--recover-case", choices=RC_COUPLING_CASES,
                   help="Recover just the selected failed or interrupted coupling direction.")
    p.add_argument("--replay-attempt", help="Require the exact attempt selected for recovery.")
    p.add_argument("--energy-balance", action="store_true",
                   help="Also sample full-domain work and kinetic energy at every accepted state.")
    p.add_argument("--worker", choices=(*CASES, *FIVE_SECOND_CASES), help=argparse.SUPPRESS)
    opts = p.parse_args(argv)
    if opts.rc_full_record and opts.rc_coupling_demand is None:
        p.error("--rc-full-record requires --rc-coupling-demand")
    if opts.rc_replay_prefix and opts.rc_coupling_demand is None:
        p.error("--rc-replay-prefix requires --rc-coupling-demand")
    if opts.rc_replay_line_search and opts.rc_replay_prefix is None:
        p.error("--rc-replay-line-search requires --rc-replay-prefix")
    if opts.recover_case and (not opts.rc_replay_prefix or not opts.replay_attempt or opts.worker):
        p.error("--recover-case requires --rc-replay-prefix and --replay-attempt from the controller")
    if opts.replay_attempt and not (opts.recover_case or opts.worker and opts.rc_replay_prefix):
        p.error("--replay-attempt requires a selected recovery case")
    case = load_case(opts.export)
    pair = next(row for row in linked_gui_pairs(case) if row["pair_id"] == "Kobe")
    out = require_unlinked_export_path(opts.output.absolute()).resolve()
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a working folder outside the source export.")
    rc_coupling = _rc_coupling_inputs(case, opts.rc_coupling_demand) if opts.rc_coupling_demand else None
    cases = RC_COUPLING_CASES if rc_coupling else FIVE_SECOND_CASES if opts.five_second else CASES
    if opts.recover_case:
        cases = (opts.recover_case,)
    if opts.worker and opts.worker not in cases:
        p.error("Worker does not belong to the selected analysis.")
    if opts.five_second:
        variant, orientation = "FVD40", "XY"
    elif opts.worker:
        variant, orientation = opts.worker.split("_")
    else:
        variant, orientation = cases[0].split("_")
    prefix = opts.five_second or (rc_coupling and not opts.rc_full_record)
    case, plan, pair, values, steps = _trial_inputs(case.root, opts.workbook, Path(pair["x_path"]),
                                                   Path(pair["y_path"]), 5. if prefix else None, orientation)
    identity = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                    source_edb_sha256=case.source_edb_sha256, workbook_sha256=plan["workbook_sha256"],
                    source_files=plan["source_sha256"], solver_code_sha256=sha256_file(Path(__file__)),
                    motion=pair, prescribed_steps=steps, variant=variant, orientation=orientation,
                    stiffness_scope="Elastic 3D plus native Maxwell devices for the FVD variant",
                    engineering_acceptance="NOT_VERIFIED", limit_state="ULS",
                    signed_initial_earthquake_pdelta="NOT_RUN", inherent_damping="NONE_RESEARCH_CONTROL",
                    energy_balance_recording=opts.energy_balance,
                    recorder_code_sha256={
                        Path(module.__file__).name: sha256_file(Path(module.__file__))
                        for module in (pilot_recording, component_response)
                    })
    if rc_coupling:
        import openseespy.opensees as ops

        identity.update(rc_coupling=rc_coupling,
                        recovery_workbook=str(opts.workbook.absolute()),
                        solver_backend=native_solver_identity(ops),
                        stiffness_scope="Nonlinear research walls, RC frames and braces, explicit shear hinges and Maxwell dampers")
        if opts.rc_full_record:
            identity["rc_full_record"] = True
    out.mkdir(parents=True, exist_ok=True)
    if opts.five_second:
        def worker_input(key):
            local_pair, records, count, diagnostic = _diagnostic_motion(pair, values, cases[key])
            return local_pair, records, count, dict(identity, prescribed_steps=count, five_second_diagnostic=diagnostic)

        if opts.worker:
            return _worker(out, out / opts.worker, case, plan, *worker_input(opts.worker))
        identities = {key: worker_input(key)[3] for key in cases}
    else:
        identities = {key: dict(identity, variant=key.split("_")[0], orientation=key.split("_")[1]) for key in cases}
    if opts.rc_replay_prefix:
        prior = require_unlinked_export_path(opts.rc_replay_prefix.absolute()).resolve()
        if prior == out or prior in out.parents or out in prior.parents:
            raise ValueError("Choose a fresh replay output location outside the prior run folder.")
        for key in (opts.worker,) if opts.worker else cases:
            identities[key]["accepted_replay"] = read_replay_prefix(
                prior, identities[key], expected_attempt=opts.replay_attempt)
            if not opts.worker:
                AcceptedReplayPrefix(identities[key]["accepted_replay"], pair["runtime_dt_s"])
            if opts.rc_replay_line_search:
                identities[key]["rc_replay_line_search"] = True
    if opts.worker:
        return _worker(out, out / opts.worker, case, plan, pair, values, steps, identities[opts.worker])
    with _case_lock(out):
        results = {key: _completed(out / key, identities[key]) for key in cases}
        queue = [key for key, result in results.items() if result is None]
        for key in queue:
            slot = out / key
            slot.mkdir(exist_ok=True)
            progress = slot / "Progress.json"
            if not progress.exists():
                atomic_json(progress, dict(identities[key], status="QUEUED", phase="WAITING",
                                           accepted_steps=0, reached_time_s=0.0))
        if (opts.five_second or rc_coupling) and opts.publish:
            _publish(case, out, {k: v for k, v in results.items() if v is not None},
                     five_second=opts.five_second, rc_coupling=bool(rc_coupling))
        workers = {}
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
        while queue or workers:
            while queue and len(workers) < opts.workers and not (out / "PAUSE").exists():
                key = queue.pop(0)
                folder = out / key
                folder.mkdir(exist_ok=True)
                command = [sys.executable, "-m", __spec__.name, str(case.root), str(opts.workbook.absolute()),
                           str(out), "--worker", key]
                if opts.energy_balance:
                    command.append("--energy-balance")
                if opts.five_second:
                    command.append("--five-second")
                if rc_coupling:
                    command.extend(("--rc-coupling-demand", rc_coupling["input_file"]))
                if opts.rc_full_record:
                    command.append("--rc-full-record")
                if opts.rc_replay_prefix:
                    command.extend(("--rc-replay-prefix", str(prior)))
                if opts.rc_replay_line_search:
                    command.append("--rc-replay-line-search")
                if opts.replay_attempt:
                    command.extend(("--replay-attempt", opts.replay_attempt))
                with (folder / "Worker.log").open("ab") as log:
                    workers[key] = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
            for key, process in list(workers.items()):
                if process.poll() is not None:
                    print(f"{key} stopped with exit {process.returncode}", flush=True)
                    del workers[key]
                    if opts.five_second or rc_coupling:
                        results[key] = _completed(out / key, identities[key])
                        if opts.publish and results[key] is not None:
                            _publish(case, out, {key: results[key]}, five_second=opts.five_second,
                                     rc_coupling=bool(rc_coupling))
            if queue or workers:
                time.sleep(1)
        if not opts.five_second:
            results = {key: _completed(out / key, identities[key]) for key in cases}
        if any(result is None for result in results.values()):
            print("Incomplete pilot. Review Progress.json and Worker.log in the affected case.", flush=True)
            return 1
        if rc_coupling:
            return 0
        if opts.five_second:
            rows = []
            for key, (receipt, _) in results.items():
                with (receipt.parent / FIVE_SECOND_METRICS).open(encoding="utf-8-sig", newline="") as file:
                    rows.append(dict(case=key, **next(csv.DictReader(file))))
            write_table(out / "Five_Second_Comparison.csv", rows, columns=tuple(rows[0]))
        else:
            comparison = _comparison(out, results)
            if opts.publish:
                _publish(case, out, results, comparison)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
