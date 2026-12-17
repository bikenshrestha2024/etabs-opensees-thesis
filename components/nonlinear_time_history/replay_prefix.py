"""Reconstruct a failed coupling pilot from its accepted integration steps.

[REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
"""

import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re

from components.inputs.export_mirror import require_unlinked_export_path
from components.nonlinear_time_history.full_record_gate import verify_committed_transient_increment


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


def read_replay_prefix(prior_root, identity):
    """Bind the archived accepted schedule to one failed case with matching inputs.

    [REF docs/source/components/nonlinear_time_history/replay_prefix.py.md]
    """
    slot = Path(prior_root) / f"FVD40_{identity['orientation']}"
    receipt_path = require_unlinked_export_path(slot / "Progress.json")
    receipt = json.loads(receipt_path.read_bytes())
    if (receipt.get("status") != "FAILED" or receipt.get("retry_profile") or receipt.get("accepted_replay")
            or receipt.get("rc_full_record")
            or any(receipt.get(key) != identity[key] for key in _STATE_KEYS)):
        raise ValueError("The replay requires the matching original failed coupling pilot.")
    folder = receipt.get("attempt", "")
    if not re.fullmatch(r"Attempt_[0-9]+", folder):
        raise ValueError("The prior worker receipt does not identify its attempt.")
    failure = _FINAL_FAILURE.match(receipt.get("failure", ""))
    history_path = require_unlinked_export_path(slot / folder / "Building_History.csv")
    log_path = require_unlinked_export_path(slot / "Worker.log")
    history = history_path.read_bytes()
    log = log_path.read_bytes()
    plan = {
        "history_path": str(history_path),
        "history_sha256": sha256(history).hexdigest(),
        "log_path": str(log_path),
        "log_sha256": sha256(log).hexdigest(),
    }
    if failure:
        rejected_dt = float(failure[1])
    else:
        rejected_dt = _recorded_rejected_increment(slot / folder, receipt, history, plan)
    if not 0 < rejected_dt <= identity["motion"]["runtime_dt_s"] + _TIME_TOL:
        raise ValueError("The prior worker did not report a valid final rejected increment.")
    plan["first_continuation_dt_s"] = rejected_dt / 2.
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
        algorithms = {round(float(time), 10): (name, float(delta))
                      for name, time, delta in _ACCEPTED.findall(log)}
        previous = 0.
        for raw in csv.DictReader(io.StringIO(history)):
            time_s = float(raw["time_s"])
            expected = {key: float(raw[key]) for key in _RESPONSE_TOLERANCES}
            if not all(math.isfinite(value) for value in (time_s, *expected.values())):
                raise ValueError("Nonfinite response in the historical schedule.")
            delta = time_s - previous
            if not self.rows and time_s == 0.:
                self.expected = expected
            elif not 0. < delta <= nominal_dt + _TIME_TOL:
                raise ValueError("The historical history skips or repeats an integration step.")
            algorithm, logged_dt = algorithms.get(round(time_s, 10), ("Newton", nominal_dt))
            if time_s and not math.isclose(delta, logged_dt, rel_tol=0., abs_tol=_TIME_TOL):
                raise ValueError(f"No accepted algorithm and step size agree at {time_s:.12g} s.")
            self.rows.append((time_s, expected, algorithm))
            previous = time_s
        if len(self.rows) < 2 or self.rows[0][0] != 0.:
            raise ValueError("The recorded schedule requires a baseline and accepted transient response.")
        if self.rows[-1][0] >= 5. - _TIME_TOL:
            raise ValueError("Expected an incomplete five-second replay prefix.")
        self.index = 1

    def advance(self, ops, end_s, record, *, tolerance, max_iterations):
        """Replay steps within the next nominal interval and return the last advanced time."""
        end = float(ops.getTime())
        while self.index < len(self.rows) and self.rows[self.index][0] <= end_s + _TIME_TOL:
            target, self.expected, algorithm = self.rows[self.index]
            ops.test("NormDispIncr", tolerance, max_iterations, 0)
            ops.algorithm(algorithm)
            if ops.analyze(1, target - end) != 0:
                raise RuntimeError(f"Recorded {algorithm} step failed on replay at {target:.12g} s.")
            end = verify_committed_transient_increment(end, ops.getTime(), target - end)["end_time_s"]
            record(end)
            self.index += 1
        return end

    def check(self, row):
        for key, tolerance in _RESPONSE_TOLERANCES.items():
            error = abs(self.expected[key] - row[key])
            if not math.isfinite(error) or error > tolerance:
                raise RuntimeError(f"Replay diverged at {row['time_s']:.12g} s for {key}: {error:.6g}.")
        self.last_verified_time_s = row["time_s"]
