"""Reconstruct a failed coupling pilot from its accepted integration steps.

[REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
"""

from bisect import bisect_left, bisect_right
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re

from components.inputs.export_mirror import require_unlinked_export_path
from components.nonlinear_time_history.full_record_gate import verify_committed_transient_increment


RC_REPLAY_LINE_SEARCH_MAX_ITERATIONS = 48
ATTEMPT_RECEIPT = "Attempt_Status.json"
RECOVERABLE_STATUSES = ("FAILED", "INTERRUPTED")

_STATE_KEYS = ("model_sha256", "config_sha256", "source_edb_sha256", "workbook_sha256",
               "source_files", "motion", "variant", "orientation", "rc_coupling")
_RESPONSE_TOLERANCES = {
    "roof_X_m": 1e-6, "roof_Y_m": 1e-6, "max_drift_X": 1e-7, "max_drift_Y": 1e-7,
    "base_Fx_kN": .1, "base_Fy_kN": .1, "base_Fz_kN": .1,
}
_TIME_TOL = 1e-9
_ACCEPTED = re.compile(
    r"^\[NLTHA RECOVERY ACCEPTED\] algorithm=(Newton|KrylovNewton|NewtonLineSearch|ModifiedNewton)"
    r" t_s=(\S+) dt_s=(\S+) test=NormDispIncr tol=1e-08 ",
    re.MULTILINE,
)
_FINAL_FAILURE = re.compile(r"^Nonlinear step failed at t=\S+s, dt=(\S+)s after ")


def read_replay_prefix(prior_root, identity, *, expected_attempt=None):
    """Bind the archived accepted schedule to one failed case with matching inputs.

    [REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
    """
    slot = Path(prior_root) / f"FVD40_{identity['orientation']}"
    receipt_path = require_unlinked_export_path(slot / "Progress.json")
    receipt = json.loads(receipt_path.read_bytes())
    if (receipt.get("status") not in RECOVERABLE_STATUSES or receipt.get("retry_profile")
            or bool(receipt.get("rc_full_record")) != bool(identity.get("rc_full_record"))
            or (receipt.get("solver_backend") and receipt["solver_backend"] != identity.get("solver_backend"))
            or any(receipt.get(key) != identity[key] for key in _STATE_KEYS)):
        raise ValueError("The replay requires a matching failed coupling pilot.")
    folder = receipt.get("attempt", "")
    if not re.fullmatch(r"Attempt_[0-9]+", folder):
        raise ValueError("The prior worker receipt does not identify its attempt.")
    if expected_attempt is not None and folder != expected_attempt:
        raise ValueError("The selected attempt changed. Refresh the pilot table and select it again.")
    attempt = require_unlinked_export_path(slot / folder)
    failure = _FINAL_FAILURE.match(receipt.get("failure", ""))
    history_path = require_unlinked_export_path(attempt / "Building_History.csv")
    log_path = require_unlinked_export_path(attempt / "Worker.log")
    if receipt.get("attempt_log_error") or not log_path.is_file():
        log_path = require_unlinked_export_path(slot / "Worker.log")
    history = history_path.read_bytes()
    log = log_path.read_bytes()
    nominal_dt = identity["motion"]["runtime_dt_s"]
    target_steps = receipt.get("prescribed_steps")
    if target_steps is not None and (type(target_steps) is not int or target_steps <= 0
                                     or target_steps != identity.get("prescribed_steps", target_steps)):
        raise ValueError("The selected recovery changes the original target duration.")
    plan = {
        "history_path": str(history_path),
        "history_sha256": sha256(history).hexdigest(),
        "log_path": str(log_path),
        "log_sha256": sha256(log).hexdigest(),
        "target_end_s": target_steps * nominal_dt if target_steps else 5.,
        "parent_attempt": str(attempt),
        "parent_status": receipt["status"],
        "parent_failure": receipt.get("failure", ""),
    }
    if "reached_time_s" in receipt:
        plan["parent_accepted_time_s"] = receipt["reached_time_s"]
    if "native_mesh_sha256" in receipt:
        plan["native_mesh_sha256"] = receipt["native_mesh_sha256"]
    if failure:
        rejected_dt = float(failure[1])
    elif receipt["status"] == "INTERRUPTED":
        rejected_dt = nominal_dt
    else:
        rejected_dt = _recorded_rejected_increment(attempt, receipt, history, plan)
    if not 0 < rejected_dt <= nominal_dt + _TIME_TOL:
        raise ValueError("The prior worker did not report a valid final rejected increment.")
    plan["first_continuation_dt_s"] = rejected_dt / 2.
    if prior := receipt.get("accepted_replay"):
        plan["prior_replay"] = prior
        if receipt.get("rc_replay_line_search"):
            plan["line_search_start_s"] = receipt.get("replay_continuation_started_s")
    return plan


def _recorded_rejected_increment(attempt, receipt, history, plan):
    """Use only a rejected-trial report on the archived accepted clock.

    [REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
    """
    if not receipt.get("failure", "").startswith("Non-finite trial response after nonlinear solver failure;"):
        raise ValueError("The prior worker did not report the final rejected increment.")
    path = require_unlinked_export_path(attempt / "Last_Rejected_Step_Evidence.json")
    snapshot = path.read_bytes()
    evidence = json.loads(snapshot)
    last = None
    for last in csv.DictReader(io.StringIO(history.decode("utf-8-sig"))):
        pass
    if (last is None or evidence.get("status") != "FAILED_STEP_DIAGNOSTIC"
            or evidence.get("analysis_time_status") != "FINITE"
            or type(evidence.get("return_code")) is not int or evidence["return_code"] == 0
            or not (evidence.get("nonfinite_elements") or evidence.get("nonfinite_nodes"))
            or not math.isclose(float(last["time_s"]), float(evidence["analysis_time_s"]),
                                rel_tol=0., abs_tol=_TIME_TOL)):
        raise ValueError("The archived rejection does not match the last accepted clock.")
    plan.update(rejection_path=str(path), rejection_sha256=sha256(snapshot).hexdigest())
    return float(evidence["attempt_dt_s"])


def _read_snapshot(plan, key):
    path = require_unlinked_export_path(Path(plan[f"{key}_path"]))
    data = path.read_bytes()
    if sha256(data).hexdigest() != plan[f"{key}_sha256"]:
        raise ValueError(f"The {key} changed after replay preflight.")
    return data


class AcceptedReplayPrefix:
    """Replay only the old accepted increments, then check their recorded responses.

    [REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
    """

    def __init__(self, plan, nominal_dt):
        if "rejection_path" in plan:
            _read_snapshot(plan, "rejection")
        history = _read_snapshot(plan, "history").decode("utf-8-sig")
        log = _read_snapshot(plan, "log").decode("utf-8-sig", errors="replace").rsplit("[GRAVITY] PASS", 1)[-1]
        self.rows = []
        self.index = 0
        self.expected = None
        self.last_verified_time_s = None
        self.continuation_dt = plan["first_continuation_dt_s"]
        algorithms = {float(time): (name, float(delta))
                      for name, time, delta in _ACCEPTED.findall(log)}
        logged_times = sorted(algorithms)
        prior = AcceptedReplayPrefix(plan["prior_replay"], nominal_dt) if "prior_replay" in plan else None
        line_search_start = plan.get("line_search_start_s")
        if "line_search_start_s" in plan and (
            prior is None or type(line_search_start) not in (int, float)
            or not math.isclose(line_search_start, prior.rows[-1][0], rel_tol=0., abs_tol=_TIME_TOL)
        ):
            raise ValueError("The recorded line search did not start at the end of the prior replay.")
        previous = 0.
        for index, raw in enumerate(csv.DictReader(io.StringIO(history))):
            time_s = float(raw["time_s"])
            expected = {key: float(raw[key]) for key in _RESPONSE_TOLERANCES}
            if not all(math.isfinite(value) for value in (time_s, *expected.values())):
                raise ValueError("Nonfinite response in the historical schedule.")
            delta = time_s - previous
            if not self.rows and time_s == 0.:
                self.expected = expected
            elif not 0. < delta <= nominal_dt + _TIME_TOL:
                raise ValueError("The historical history skips or repeats an integration step.")
            if prior is not None and index < len(prior.rows):
                prior_time, prior_response, algorithm, iterations = prior.rows[index]
                if not math.isclose(time_s, prior_time, rel_tol=0., abs_tol=_TIME_TOL):
                    raise ValueError(f"The replayed clock differs from the prior schedule at {time_s:.12g} s.")
                _check_response(prior_response, expected, time_s)
            else:
                start = bisect_left(logged_times, time_s - _TIME_TOL)
                end = bisect_right(logged_times, time_s + _TIME_TOL)
                if end - start > 1:
                    raise ValueError(f"Multiple logged increments match {time_s:.12g} s.")
                algorithm, logged_dt = (algorithms[logged_times[start]] if start < end else ("Newton", nominal_dt))
                if time_s and not math.isclose(delta, logged_dt, rel_tol=0., abs_tol=_TIME_TOL):
                    raise ValueError(f"No accepted algorithm and step size agree at {time_s:.12g} s.")
                iterations = (
                    RC_REPLAY_LINE_SEARCH_MAX_ITERATIONS
                    if line_search_start is not None and time_s > line_search_start else None
                )
            self.rows.append((time_s, expected, algorithm, iterations))
            previous = time_s
        if prior is not None and len(self.rows) < len(prior.rows):
            raise ValueError("The new history ended before the prior replay was verified.")
        if len(self.rows) < 2 or self.rows[0][0] != 0.:
            raise ValueError("The recorded schedule requires a baseline and accepted transient response.")
        if self.rows[-1][0] >= plan.get("target_end_s", 5.) - _TIME_TOL:
            raise ValueError("Expected a replay prefix shorter than the diagnostic target.")
        if "parent_accepted_time_s" in plan and not math.isclose(
                self.rows[-1][0], plan["parent_accepted_time_s"], rel_tol=0., abs_tol=_TIME_TOL):
            raise ValueError("The building history and last accepted worker time disagree.")
        self.index = 1

    def advance(self, ops, end_s, record, *, tolerance, max_iterations):
        """Replay steps within the next nominal interval and return the last advanced time."""
        end = float(ops.getTime())
        while self.index < len(self.rows) and self.rows[self.index][0] <= end_s + _TIME_TOL:
            target, self.expected, algorithm, iterations = self.rows[self.index]
            ops.test("NormDispIncr", tolerance, max_iterations if iterations is None else iterations, 0)
            ops.algorithm(algorithm)
            if ops.analyze(1, target - end) != 0:
                raise RuntimeError(f"Recorded {algorithm} step failed on replay at {target:.12g} s.")
            end = verify_committed_transient_increment(end, ops.getTime(), target - end)["end_time_s"]
            record(end)
            self.index += 1
        return end

    def check(self, row):
        _check_response(self.expected, row, row["time_s"])
        self.last_verified_time_s = row["time_s"]


def _check_response(expected, actual, time_s):
    for key, tolerance in _RESPONSE_TOLERANCES.items():
        error = abs(expected[key] - actual[key])
        if not math.isfinite(error) or error > tolerance:
            raise RuntimeError(f"Replay diverged at {time_s:.12g} s for {key}: {error:.6g}.")
