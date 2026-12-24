"""Full-record physical-duration audit for NLTHA accepted states (not design approval).

PEER 2015/12 component benchmarks and NBC105:2025 nonlinear response history
requirements remain separate scientific/acceptance gates.
[REF none: numerical completeness checks of accepted states; NBC105-2025 §9.3, printed pp. 45–48 and PEER 2015/12 are separate acceptance gates not implemented here]
"""
from __future__ import annotations
import json
import math
from itertools import chain
from pathlib import Path

def verify_committed_transient_increment(start_time_s, end_time_s, requested_dt_s):
    """[REF docs/source/components/nonlinear_time_history/full_record_gate.py.md]
    Require actual requested solver clock progression BEFORE recording rc=0.

    This only validates OpenSees time bookkeeping. It neither changes the
    integrator nor proves wall constitutive convergence or NBC code acceptance.
    Values are in seconds. A 0 return without a correct committed increment
    cannot be recorded as an accepted step.
    """
    parsed = []
    for label, raw in (("start_time_s", start_time_s),
                       ("end_time_s", end_time_s),
                       ("requested_dt_s", requested_dt_s)):
        if isinstance(raw, bool):
            raise ValueError(label + " must be finite numerical seconds, not boolean")
        try:
            number = float(raw)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(label + " must be finite numerical seconds") from exc
        if not math.isfinite(number):
            raise ValueError(label + " must be finite numerical seconds")
        parsed.append(number)
    start, end, requested = parsed
    if requested <= 0:
        raise ValueError("requested_dt_s must be positive")
    if end <= start:
        raise RuntimeError(
            "OpenSees reported step success but did not advance analysis time: "
            f"start={start:.12g}s, end={end:.12g}s, requested_dt={requested:.12g}s")
    actual = end - start
    # Physical dt cannot be 'verified' by a fixed tolerance larger than the
    # requested substep; allow only tight floating-point clock roundoff.
    tolerance = min(0.01 * requested,
                    max(1e-12, requested * 1e-7,
                        abs(start) * 1e-13))
    if abs(actual - requested) > tolerance:
        raise RuntimeError(
            "OpenSees accepted clock increment differs from requested nonlinear "
            f"step: start={start:.12g}s end={end:.12g}s, "
            f"actual={actual:.12g}s, requested={requested:.12g}s")
    return dict(status="CLOCK_MATCHED_NOT_PHYSICS_VALIDATED",
                start_time_s=start, end_time_s=end,
                requested_dt_s=requested, accepted_dt_s=actual)


def verify_numeric_accepted_row(row, *, row_index=None):
    """Validate every numerical response channel of one accepted recorder row.

    Args:
        row: Accepted-state mapping with time_s (s) and response channels.
        row_index: Optional original sample index for error reporting.

    Returns:
        The original row, without coercing or modifying its stored values.

    Raises:
        ValueError: Missing channels, invalid numeric values or nonfinite data.

    References:
        [REF docs/source/components/nonlinear_time_history/full_record_gate.py.md]

    Limitations:
        This numerical screen cannot establish structural convergence,
        complete duration or code acceptance.
    """
    where=f" at row {row_index}" if row_index is not None else ""
    if not isinstance(row, dict) or "time_s" not in row or len(row)<2:
        raise ValueError("Accepted history requires time_s and response channels" + where)
    for name, value in row.items():
        # Built-in floats already have the exact representation being checked.
        if type(value) is float:
            number = value
        else:
            # CSV fields are plain strings. Preserve the general type check
            # for values from in-memory producers.
            if type(value) is not str and (isinstance(value, bool) or value is None):
                raise ValueError(f"Invalid accepted response {name}{where}")
            try:
                number=float(value)
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"Invalid accepted response {name}{where}") from exc
        if not math.isfinite(number):
            raise ValueError(f"Nonfinite accepted response {name}{where}")
    return row


def verify_accepted_history(rows, record_end_s, requested_end_s, *,
                            time_tolerance_s=1e-7):
    """Validate accepted, finite monotonic history and full or truncated duration.

    Args:
        rows: Iterable of accepted-state recorder outputs in sample order.
        record_end_s: Original earthquake duration (s).
        requested_end_s: Requested analysis duration (s).
        time_tolerance_s: Existing finite clock tolerance (s).

    Returns:
        Numerical completion status, sample count and accepted step bounds.

    Raises:
        ValueError: Invalid durations, missing/nonfinite responses or clock mismatch.

    References:
        [REF docs/source/components/nonlinear_time_history/full_record_gate.py.md]

    Limitations:
        Does not establish experimental validation or native model equivalence.
    """
    if not rows:
        raise ValueError("No accepted response samples")
    iterator = iter(rows)
    try:
        first_row = next(iterator)
    except StopIteration:
        raise ValueError("No accepted response samples") from None
    if isinstance(record_end_s, bool) or isinstance(requested_end_s, bool):
        raise ValueError("Invalid record duration: boolean")
    try:
        end=float(record_end_s);requested=float(requested_end_s)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid record duration: nonnumeric") from exc
    if any(not math.isfinite(v) or v<=0 for v in (end,requested)):
        raise ValueError("Nonpositive/nonfinite record duration")
    # A non-finite or overlarge tolerance can turn an incomplete or
    # out-of-record response into apparent full-duration completion.
    if isinstance(time_tolerance_s, bool):
        raise ValueError("Invalid time tolerance: boolean")
    try:
        tolerance = float(time_tolerance_s)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid time tolerance") from exc
    if not math.isfinite(tolerance) or tolerance < 0 or tolerance >= min(end, requested):
        raise ValueError("Invalid time tolerance: must be finite, nonnegative, and below both durations")
    time_tolerance_s = tolerance
    expected_columns = set(first_row)
    if "time_s" not in expected_columns or len(expected_columns) < 2:
        raise ValueError("Accepted history must have time_s and recorded response channels")
    first_time = last_time = None
    min_step = math.inf
    max_step = 0.0
    monotonic = True
    for i, row in enumerate(chain((first_row,), iterator)):
        if not isinstance(row, dict):
            raise ValueError(f"Accepted response channels missing or inconsistent at row {i}")
        # A plain dict's key view supports the same set comparison without
        # allocating a set for each row. Keep iteration semantics for subclasses.
        columns = row.keys() if type(row) is dict else set(row)
        if columns != expected_columns:
            raise ValueError(f"Accepted response channels missing or inconsistent at row {i}")
        try:
            t=float(row["time_s"])
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Nonfinite/invalid history time {i}") from exc
        if not math.isfinite(t):
            raise ValueError(f"Nonfinite history time {i}")
        verify_numeric_accepted_row(row, row_index=i)
        if last_time is None:
            first_time = t
        else:
            # Defer clock errors so a later invalid channel keeps precedence.
            if t <= last_time:
                monotonic = False
            step = t - last_time
            if step < min_step:
                min_step = step
            if step > max_step:
                max_step = step
        last_time = t
    if i == 0:
        raise ValueError("History lacks post-start accepted steps")
    if not monotonic:
        raise ValueError("Accepted history time must increase strictly")
    if abs(first_time)>time_tolerance_s:
        raise ValueError("Accepted state history does not start at time zero")
    if abs(last_time-requested)>time_tolerance_s:
        raise ValueError("Last accepted state does not reach the requested analysis duration")
    if requested>end+time_tolerance_s:
        raise ValueError("Requested duration exceeds the provided earthquake record")
    full=abs(last_time-end)<=time_tolerance_s
    return dict(
        status="FULL_DURATION_NUMERIC_SCREEN" if full else "TRUNCATED_DIAGNOSTIC",
        full_record_duration_s=end,requested_duration_s=requested,
        achieved_time_s=last_time,accepted_states=i+1,
        first_time_s=first_time,min_accepted_step_s=min_step,
        max_accepted_step_s=max_step,
        time_monotonic=True,accepted_channels_finite=True,
        full_record_completed=full,experimental_materials_validated=False,
        device_qualification_verified=False,model_verification_complete=False)


def write_accepted_history_gate(output_dir,rows,record_end_s,requested_end_s):
    """Write the existing numerical completion report after full history checks.

    Args:
        output_dir: Derived result directory.
        rows: Ordered accepted-state recorder rows.
        record_end_s: Original earthquake duration (s).
        requested_end_s: Requested analysis duration (s).

    Returns:
        Numerical completion report.

    References:
        [REF docs/source/components/nonlinear_time_history/full_record_gate.py.md]

    Limitations:
        This publication is not an engineering acceptance or device approval.
    """
    result=verify_accepted_history(rows,record_end_s,requested_end_s)
    out=Path(output_dir)/"Accepted_History_Completion_Gate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


def compare_time_step_results(coarse,fine,*,max_relative_difference=None):
    """Compare same-case demands from two complete numerical record screens.

    Args:
        coarse: Coarse-run report with case identity and accepted-step evidence.
        fine: Fine-run report for the identical source model and record.
        max_relative_difference: Optional nonnegative user-selected ratio.

    Returns:
        Per-metric relative differences and optional tolerance comparison.

    Raises:
        ValueError: Incomplete, mismatched or invalid comparison evidence.

    References:
        [REF docs/source/components/nonlinear_time_history/full_record_gate.py.md]

    Limitations:
        Does not prescribe an engineering tolerance or certify physical validity.
    """
    for r in (coarse,fine):
        if r.get("status")!="FULL_DURATION_NUMERIC_SCREEN":
            raise ValueError("Time-step comparison requires two full-duration screens")
        for key in ("full_record_completed", "time_monotonic", "accepted_channels_finite"):
            if key in r and r[key] is not True:
                raise ValueError("Time-step comparison contradicts completion evidence: " + key)
        if r.get("model_sha256")!=coarse.get("model_sha256") or r.get("record_sha256")!=coarse.get("record_sha256"):
            raise ValueError("Time-step comparison model or motion inputs differ")
    # Missing source hashes used to compare equal (None == None); such
    # comparisons had no provenance and must not support timestep selection.
    for key in ("model_sha256", "record_sha256"):
        digest=coarse.get(key)
        if not isinstance(digest,str) or len(digest)!=64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
            raise ValueError("Time-step comparison requires verified 64-digit " + key)
    # The same paired record hash can describe both XY and YX.  Stiffness
    # state and excitation also affect the response and must be identical.
    for key in ("limit_state", "orientation", "diagnostic_excitation"):
        if not isinstance(coarse.get(key), str) or not coarse[key].strip() or coarse[key] != fine.get(key):
            raise ValueError("Time-step comparison case identity missing or differs: " + key)
    # Legacy summaries omit these optional identifiers. If either report
    # explicitly states the identity, both must agree; comparing cases
    # from different variants/events is not a time-step convergence study.
    for key in ("variant_id", "pair_id"):
        a,b=coarse.get(key),fine.get(key)
        if a is not None or b is not None:
            if (not isinstance(a,str) or not a.strip()
                    or not isinstance(b,str) or not b.strip() or a!=b):
                raise ValueError("Time-step comparison case identity missing or differs: " + key)
    # A status label alone cannot establish that both analyses covered
    # the same complete physical record; use the existing history tolerance.
    durations=[]
    for name,report in (("coarse",coarse),("fine",fine)):
        values_s=[]
        for key in ("full_record_duration_s","requested_duration_s","achieved_time_s"):
            raw=report.get(key)
            if isinstance(raw,bool):
                raise ValueError(f"{name} invalid duration evidence: {key}")
            try:
                value=float(raw)
            except (TypeError,ValueError,OverflowError) as exc:
                raise ValueError(f"{name} missing/invalid duration evidence: {key}") from exc
            if not math.isfinite(value) or value<=0:
                raise ValueError(f"{name} invalid duration evidence: {key}")
            values_s.append(value)
        if max(values_s)-min(values_s)>1e-7:
            raise ValueError(f"{name} incomplete full-record duration")
        durations.append(values_s[0])
    if abs(durations[0]-durations[1])>1e-7:
        raise ValueError("Time-step comparison source record duration differs")
    if max_relative_difference is not None:
        if isinstance(max_relative_difference, bool):
            raise ValueError("Invalid time-step comparison tolerance")
        try:
            tol=float(max_relative_difference)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Invalid time-step comparison tolerance") from exc
        if not math.isfinite(tol) or tol < 0:
            raise ValueError("Time-step comparison tolerance must be finite and nonnegative")
        max_relative_difference=tol
    for name,report in (("coarse",coarse),("fine",fine)):
        for key in ("min_accepted_step_s","max_accepted_step_s"):
            if isinstance(report.get(key), bool):
                raise ValueError(f"{name} time-step evidence missing/invalid {key}")
            try:
                value=float(report[key])
            except (KeyError,TypeError,ValueError,OverflowError) as exc:
                raise ValueError(f"{name} time-step evidence missing/invalid {key}") from exc
            if not math.isfinite(value) or value<=0:
                raise ValueError(f"{name} time-step evidence {key} must be finite and positive")
    for name,report in (("coarse",coarse),("fine",fine)):
        if float(report["min_accepted_step_s"]) > float(report["max_accepted_step_s"]):
            raise ValueError(f"{name} time-step bounds inverted: min exceeds max")
    if not float(fine["max_accepted_step_s"]) < float(coarse["max_accepted_step_s"]):
        raise ValueError("Fine analysis must have a smaller maximum accepted step than coarse analysis")
    fields=("peak_roof_UX_m","peak_roof_UY_m","max_story_drift_X","max_story_drift_Y")
    values={}
    for key in fields:
        raw_a,raw_b=coarse.get(key),fine.get(key)
        if isinstance(raw_a,bool) or isinstance(raw_b,bool):
            raise ValueError(f"Invalid time-step metric {key}: boolean")
        try:
            a,b=float(raw_a),float(raw_b)
        except (TypeError,ValueError,OverflowError) as exc:
            raise ValueError(f"Invalid time-step metric {key}: missing/non-numeric") from exc
        if not all(math.isfinite(x) for x in (a,b)):
            raise ValueError(f"Nonfinite time-step metric {key}")
        if a<0 or b<0:
            raise ValueError(f"Invalid time-step metric {key}: negative peak demand")
        relative_difference=abs(b-a)/max(abs(b),1e-12)
        if not math.isfinite(relative_difference):
            raise ValueError(f"Nonfinite relative difference for time-step metric {key}")
        values[key]=dict(coarse=a,fine=b,relative_difference=relative_difference)
    passed=None if max_relative_difference is None else all(
        item["relative_difference"]<=max_relative_difference for item in values.values())
    return dict(status="COMPARISON_COMPLETE_NOT_PHYSICAL_VALIDATION",
                prescribed_tolerance=max_relative_difference,
                within_user_supplied_tolerance=passed,
                metrics=values)

