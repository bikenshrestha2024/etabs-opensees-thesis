"""Calibrate Maxwell FVD parameters from *measured* force/displacement histories.

Requires a real experimental CSV with time_s, displacement_m, force_kN
and optional velocity_m_s. Uses SciPy from conda-forge and a serial Maxwell
spring+power-law dashpot ODE in kN-m-s units. No paper example data are
fabricated; output is never labeled experimental validation automatically.

Run:
 python 09_CALIBRATE_FVD_FROM_TEST.py measured.csv --output D:/Thesis/FVD_Fit

Workflow ID: calibrate_fvd_from_test
[REF docs/programs/30_FVD_EXPERIMENTAL_CALIBRATION.md] Launcher usage and engineering scope.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import sys
import traceback
from pathlib import Path

from components.inputs.output_contract import atomic_json, refuse_source_overwrite, write_table
from components.sections.devices import compare_independent_history

COLUMNS=("time_s","displacement_m","force_kN")
MIN_DISPLACEMENT_SPAN_M = 1e-8
MIN_FORCE_SPAN_KN = 1e-6

def _read_experiment_snapshot(path, *, raw=None):
    """Parse and fingerprint one exact measured CSV byte snapshot."""
    p = Path(path)
    raw = p.read_bytes() if raw is None else raw
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    headers = reader.fieldnames or []
    if (not all(key in headers for key in COLUMNS)
            or len(set(headers)) != len(headers) or any(not key.strip() for key in headers)):
        raise ValueError("Measured CSV needs unique time_s, displacement_m, force_kN headers")
    keys = COLUMNS + (("velocity_m_s",) if "velocity_m_s" in headers else ())
    data = {key: [] for key in keys}
    for row in reader:
        if None in row or any(row.get(key) is None for key in headers):
            raise ValueError(f"Malformed measured CSV row {reader.line_num}")
        for key in keys:
            try:
                value = float(row[key])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid measured {key} at row {reader.line_num}") from exc
            if not math.isfinite(value):
                raise ValueError(f"Nonfinite measured {key} at row {reader.line_num}")
            data[key].append(value)
    _validated_history(data, min_samples=40)
    return data, hashlib.sha256(raw).hexdigest()


def _validated_history(data, *, min_samples):
    """Validate all direct and CSV history inputs before the ODE or fit."""
    import numpy as np
    keys = COLUMNS + (("velocity_m_s",) if "velocity_m_s" in data else ())
    arrays = {key: np.asarray(data[key], dtype=float) for key in keys}
    t = arrays["time_s"]
    if t.ndim != 1 or len(t) < min_samples:
        raise ValueError(f"At least {min_samples} one-dimensional measured samples needed")
    if any(a.shape != t.shape or not np.all(np.isfinite(a)) for a in arrays.values()):
        raise ValueError("Measured history requires equal-length finite one-dimensional arrays")
    if abs(t[0]) > 1e-6 or np.any(t[1:] <= t[:-1]):
        raise ValueError("Time must begin at 0 and strictly increase")
    for key, minimum in (("displacement_m", MIN_DISPLACEMENT_SPAN_M),
                         ("force_kN", MIN_FORCE_SPAN_KN)):
        span = float(np.ptp(arrays[key]))
        if not math.isfinite(span) or span < minimum:
            raise ValueError("Measured " + key + " span is too small or nonfinite")
    return arrays


def read_experiment(path):
    """Read measured time (s), displacement (m), force (kN), optional velocity (m/s).

    [REF docs/programs/30_FVD_EXPERIMENTAL_CALIBRATION.md]
    Returns the historical dictionary of lists; the CLI retains the byte digest.
    """
    return _read_experiment_snapshot(path)[0]


def maxwell_force(time_s, velocity_m_s, initial_force, K, Cd, alpha):
    """Solve dF/dt = K(v - sign(F)*(abs(F)/Cd)^(1/alpha)).

    F is the internal axial force in the same adopted positive-elongation
    convention as displacement. The sign of the measured load-cell force
    may be opposite and is checked as a separate fit orientation.

    [REF L004 Chalarca, Filiatrault and Perrone (2022), Eq. 2]
    [REF OpenSees ViscousDamper material]
    """
    return _solve_prepared_maxwell(_prepare_maxwell_history(time_s, velocity_m_s),
                                   initial_force, K, Cd, alpha)


def _prepare_maxwell_history(time_s, velocity_m_s):
    """Prepare immutable loading blocks once; preserve existing step limits.
    [REF docs/programs/30_FVD_EXPERIMENTAL_CALIBRATION.md]
    """
    import numpy as np
    t=np.array(time_s,dtype=float,copy=True)
    vel=np.array(velocity_m_s,dtype=float,copy=True)
    if (t.ndim != 1 or len(t) < 2 or vel.shape != t.shape
            or not np.all(np.isfinite(t)) or not np.all(np.isfinite(vel))
            or np.any(t[1:] <= t[:-1])):
        raise ValueError("Maxwell ODE requires equal-length finite chronological vectors")
    sample_durations = np.diff(t)
    if not np.all(np.isfinite(sample_durations)):
        raise ValueError("Maxwell ODE requires finite sample durations")

    # t_eval only samples the solution. Cap the solver step at the shortest
    # measured interval so Radau cannot step over a complete velocity pulse.
    # Group intervals within a factor of four so one short interval does not
    # impose a small step on the rest of the history.
    blocks = []
    start = 0
    shortest = longest = sample_durations[0]
    for index, duration in enumerate(sample_durations[1:], start=1):
        lower, upper = min(shortest, duration), max(longest, duration)
        if upper / 4.0 > lower:
            blocks.append((start, index, shortest))
            start = index
            shortest = longest = duration
        else:
            shortest, longest = lower, upper
    blocks.append((start, len(t) - 1, shortest))

    prepared = []
    for start, stop, max_step in blocks:
        block_time = t[start:stop + 1] - t[start]
        block_velocity = vel[start:stop + 1]
        block_time.setflags(write=False)
        block_velocity.setflags(write=False)
        prepared.append((start, stop, max_step, block_time, block_velocity))
    return len(t), tuple(prepared)


def _solve_prepared_maxwell(prepared, initial_force, K, Cd, alpha):
    """Use fresh native ODE state for each trial; loading alone is reused."""
    import numpy as np
    from scipy.integrate import solve_ivp
    if (not math.isfinite(initial_force)
            or not all(math.isfinite(x) and x > 0 for x in (K,Cd,alpha)) or alpha > 1):
        raise ValueError("Invalid Maxwell parameters or initial force")
    n, blocks = prepared
    inv_alpha = 1.0 / alpha
    history = np.empty(n,dtype=float)
    history[0] = initial_force
    for start, stop, max_step, block_time, block_velocity in blocks:

        def rate(time, force):
            v = np.interp(time, block_time, block_velocity)
            f = float(force[0])
            v_dash = math.copysign((abs(f) / Cd)**inv_alpha, f) if f else 0.0
            return [K * (v - v_dash)]

        result = solve_ivp(rate, (0.0, float(block_time[-1])), [float(history[start])],
                           t_eval=block_time[1:], max_step=max_step,
                           method="Radau", rtol=1e-5, atol=1e-7)
        if (not result.success or result.y.shape != (1, stop - start)
                or not np.all(np.isfinite(result.y))):
            raise RuntimeError("Maxwell ODE did not solve: " + str(result.message))
        history[start + 1:stop + 1] = result.y[0]
    return history

def fit_measured_fvd(data,train_fraction=0.75):
    """Fit actual experimental data; preserve held-out comparison evidence."""
    import numpy as np
    from scipy.optimize import least_squares
    arrays = _validated_history(data, min_samples=40)
    t, u, fm = (arrays[key] for key in COLUMNS)
    if isinstance(train_fraction, bool) or not 0.5<=train_fraction<=0.85:
        raise ValueError("Training fraction must be 0.50 through 0.85")
    n=len(t)
    cutoff=max(20,int(n*train_fraction))
    displacement_span = float(np.ptp(u[:cutoff]))
    if (displacement_span < MIN_DISPLACEMENT_SPAN_M
            or np.ptp(fm[:cutoff]) < MIN_FORCE_SPAN_KN):
        raise ValueError("Training interval needs measurable displacement and force variation")
    if "velocity_m_s" in data:
        v = arrays["velocity_m_s"]
    else:
        v = np.gradient(u, t)
        # The last training derivative cannot read a holdout displacement.
        v[:cutoff] = np.gradient(u[:cutoff], t[:cutoff])
    if not np.isfinite(v).all():
        raise ValueError("Nonfinite derived velocity")
    # Reference scale protects parameters from unrealistic unbounded values;
    # values are numerical fit bounds, NOT experimentally established priors.
    displacement_scale=max(displacement_span,1e-6)
    force_scale=max(float(np.max(np.abs(fm[:cutoff]))),1e-5)
    velocity_scale=max(float(np.max(np.abs(v[:cutoff]))),1e-5)
    stiffness_scale=force_scale/displacement_scale
    coeff_scale=force_scale/max(velocity_scale**0.5,1e-5)
    def params(x):
        return float(np.exp(x[0])),float(np.exp(x[1])),float(x[2])
    best=None
    attempts=[]
    train_t, train_v = t[:cutoff], v[:cutoff]
    prepared_train = _prepare_maxwell_history(train_t, train_v)
    for sign in (1.,-1.):
        f=sign*fm
        train_f = f[:cutoff]
        def residual(x):
            try:
                K,Cd,alpha=params(x)
                pred=_solve_prepared_maxwell(prepared_train,train_f[0],K,Cd,alpha)
                error = (pred-train_f)/force_scale
                if not np.all(np.isfinite(error)):
                    raise ValueError("Nonfinite fitting residual")
                return error
            except (ValueError,RuntimeError,OverflowError):
                return np.full(cutoff,1e8)
        start=np.array([math.log(stiffness_scale),math.log(coeff_scale),.5])
        low=np.array([math.log(max(stiffness_scale*1e-5,1e-6)),
                      math.log(max(coeff_scale*1e-5,1e-8)),.05])
        high=np.array([math.log(max(stiffness_scale*1e5,1e-4)),
                       math.log(max(coeff_scale*1e5,1e-6)),1.])
        try:
            solution=least_squares(residual,start,bounds=(low,high),
                                   max_nfev=120,ftol=1e-5,xtol=1e-5)
            attempt=dict(load_cell_sign_to_internal=int(sign),
                         optimizer_success=bool(solution.success),nfev=int(solution.nfev),
                         optimizer_message=str(getattr(solution,"message","")))
            attempts.append(attempt)
            if not solution.success or not np.all(np.isfinite(solution.x)):
                attempt["eligible"]=False
                continue
            K,Cd,alpha=params(solution.x)
            fitted_train=_solve_prepared_maxwell(prepared_train,train_f[0],K,Cd,alpha)
            train_rmse=float(np.sqrt(np.mean((fitted_train-train_f)**2)))
            if not math.isfinite(train_rmse):
                attempt["eligible"]=False
                continue
            attempt.update(eligible=True,train_rmse_kN=train_rmse)
            candidate=dict(K_kN_m=K,Cd_kN_s_per_m_power_alpha=Cd,
                           alpha=alpha,load_cell_sign_to_internal=int(sign),
                           train_rmse_kN=train_rmse,nfev=int(solution.nfev),
                           optimizer_success=True)
            # Local sensitivity is a diagnostic, not an identifiability certificate.
            jac = getattr(solution, "jac", None)
            if jac is not None and np.all(np.isfinite(jac)):
                try:
                    singular = np.linalg.svd(jac, compute_uv=False)
                    candidate["local_jacobian_singular_values"] = singular.tolist()
                    # Reuse SVD with the existing NumPy default rank tolerance.
                    tolerance = singular.max()*max(jac.shape)*np.finfo(singular.dtype).eps
                    candidate["local_jacobian_rank"] = int(np.count_nonzero(singular > tolerance))
                except np.linalg.LinAlgError:
                    candidate["local_jacobian_diagnostic_unavailable"] = True
            candidate["parameter_near_fit_bound"] = bool(np.any(
                np.minimum(solution.x-low, high-solution.x) <= 1e-4*(high-low)))
            if best is None or candidate["train_rmse_kN"]<best["train_rmse_kN"]:
                best=candidate
        except (ValueError,RuntimeError,OverflowError) as exc:
            attempts.append(dict(load_cell_sign_to_internal=int(sign),eligible=False,
                                 error_type=type(exc).__name__,error=str(exc)))
            continue
    if best is None:raise RuntimeError("No converged candidate Maxwell fit: "+json.dumps(attempts))
    measured_internal = best["load_cell_sign_to_internal"] * fm
    modeled = maxwell_force(t, v, measured_internal[0], best["K_kN_m"],
                           best["Cd_kN_s_per_m_power_alpha"], best["alpha"])
    holdout_error = modeled[cutoff:] - measured_internal[cutoff:]
    best["holdout_rmse_kN"] = float(np.sqrt(np.mean(holdout_error**2)))
    if not math.isfinite(best["holdout_rmse_kN"]) or not np.all(np.isfinite(modeled)):
        raise ValueError("Nonfinite holdout prediction or error")
    best["fitted_series"] = modeled.tolist()
    best["full_replay_train_rmse_kN"] = float(np.sqrt(np.mean(
        (modeled[:cutoff]-measured_internal[:cutoff])**2)))
    if not math.isfinite(best["full_replay_train_rmse_kN"]):
        raise ValueError("Nonfinite full replay training error")
    best["optimizer_attempts"] = attempts
    return dict(status="MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED",
                n_samples=n,train_points=cutoff,holdout_points=n-cutoff,
                measured_velocity_column="velocity_m_s" in data,
                parameter_units=dict(K="kN/m",Cd="kN*(s/m)^alpha",alpha="dimensionless"),
                parameter_origin="MEASURED_HISTORY_FIT_CANDIDATE",
                parameter_identifiability_verified=False,
                experiment_validated=False,valid_for_building=False,
                **best,notes=[
                    "Train/holdout portions are from the same test; independent device validation requires a different cycle/specimen.",
                    "Check instrument force orientation and load-cell zero drift.",
                    "Maxwell spring K must represent both device and brace/connection axial stiffness as modeled.",
                    "Do not assign fitted parameters to the building before source/geometry/stroke qualification."])



def validate_independent_fvd(data, fitted, *, force_sign, initial_force_kN,
                             maximum_nrmse, maximum_peak_error, maximum_work_error):
    """Predict without fit, using separately declared initial state and sign.

    The measured test force is never used to initialize or fit the ODE.
    Caller must establish independent test identity and instrument sign.
    """
    import numpy as np
    if type(initial_force_kN) not in (int,float) or not math.isfinite(initial_force_kN):
        raise ValueError("Explicit finite independent initial force required")
    arrays = _validated_history(data, min_samples=2)
    t, u = arrays["time_s"], arrays["displacement_m"]
    v=arrays["velocity_m_s"] if "velocity_m_s" in data else np.gradient(u,t)
    if not np.isfinite(v).all():
        raise ValueError("Nonfinite independent velocity")
    pred=maxwell_force(t,v,initial_force_kN,fitted["K_kN_m"],
                       fitted["Cd_kN_s_per_m_power_alpha"],fitted["alpha"])
    return compare_independent_history(data,pred,force_sign=force_sign,
        initial_force=initial_force_kN,maximum_nrmse=maximum_nrmse,
        maximum_peak_error=maximum_peak_error,maximum_work_error=maximum_work_error),pred


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("measured_csv",type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--validation-csv",type=Path)
    ap.add_argument("--training-test-id")
    ap.add_argument("--validation-test-id")
    ap.add_argument("--validation-citation")
    ap.add_argument("--validation-sign",type=int,choices=(-1,1))
    ap.add_argument("--validation-initial-force-kn",type=float)
    ap.add_argument("--maximum-nrmse",type=float)
    ap.add_argument("--maximum-peak-error",type=float)
    ap.add_argument("--maximum-work-error",type=float)
    args=ap.parse_args(argv)
    independent_options=(args.training_test_id,args.validation_test_id,args.validation_citation,
        args.validation_sign,args.validation_initial_force_kn,args.maximum_nrmse,
        args.maximum_peak_error,args.maximum_work_error)
    if args.validation_csv is not None:
        if any(x is None for x in independent_options) or any(
                not x.strip() for x in independent_options[:3]):
            ap.error("Independent validation requires distinct test IDs, citation, explicit sign, initial force and three bounds")
        if args.training_test_id.strip()==args.validation_test_id.strip():
            ap.error("Independent validation requires distinct test IDs")
        if (not math.isfinite(args.validation_initial_force_kn)
                or any(not math.isfinite(x) or x < 0 for x in
                       (args.maximum_nrmse,args.maximum_peak_error,args.maximum_work_error))):
            ap.error("Independent validation requires finite initial force and finite nonnegative bounds")
    elif any(x is not None for x in independent_options):
        ap.error("Independent validation options require --validation-csv")
    out=args.output.expanduser().absolute()
    curve=out/"FVD_Measured_vs_Maxwell.csv"
    report_path=out/"FVD_Calibration_Report.json"
    independent_curve=out/"FVD_Independent_Measured_vs_Maxwell.csv"
    sources=(args.measured_csv,) if args.validation_csv is None else (args.measured_csv,args.validation_csv)
    destinations=(curve,report_path) if args.validation_csv is None else (curve,report_path,independent_curve)
    for destination in destinations:
        refuse_source_overwrite(destination,sources)
    train_raw = args.measured_csv.read_bytes()
    independent_raw = args.validation_csv.read_bytes() if args.validation_csv is not None else None
    if independent_raw is not None and train_raw == independent_raw:
        ap.error("Independent validation cannot reuse identical measured bytes")
    out.mkdir(parents=True,exist_ok=True)
    if (out.is_symlink() or getattr(out,"is_junction",lambda:False)()
            or any(out.iterdir())):
        raise FileExistsError("Calibration requires a fresh empty output directory: "+str(out))
    with (out/".calibration_started").open("x",encoding="utf-8") as stream:
        stream.write("Reserved; final calibration report identifies run status.\n")
    report=dict(status="NOT_RUN",source=str(args.measured_csv.resolve()),
                model="Maxwell_ViscousDamper",valid_for_building=False)
    try:
        data, train_hash = _read_experiment_snapshot(args.measured_csv,raw=train_raw)
        report["source_sha256"] = train_hash
        report["source_hash_basis"] = "EXACT_PARSED_CSV_BYTES"
        if args.validation_csv is not None:
            independent, independent_hash = _read_experiment_snapshot(args.validation_csv,raw=independent_raw)
            if train_hash == independent_hash or all(data[key]==independent[key] for key in COLUMNS):
                raise ValueError("Independent test cannot reuse identical parsed histories")
        report.update(fit_measured_fvd(data))
        fitted_series = report.pop("fitted_series")
        sign = report["load_cell_sign_to_internal"]
        columns = ("time_s","measured_force_kN","simulated_internal_force_kN",
                   "measured_displacement_m","measured_internal_force_kN")
        refuse_source_overwrite(curve,sources)
        write_table(curve, (dict(zip(columns, (time, raw, pred, disp, sign*raw)))
                    for time, raw, pred, disp in zip(data["time_s"], data["force_kN"],
                        fitted_series, data["displacement_m"])), columns=columns)
        report["comparison_csv"]=str(curve)
        if args.validation_csv is not None:
            comparison,pred=validate_independent_fvd(independent,report,
                force_sign=args.validation_sign,initial_force_kN=args.validation_initial_force_kn,
                maximum_nrmse=args.maximum_nrmse,maximum_peak_error=args.maximum_peak_error,
                maximum_work_error=args.maximum_work_error)
            comparison.update(training_test_id=args.training_test_id,
                validation_test_id=args.validation_test_id,citation=args.validation_citation,
                validation_sha256=independent_hash,source_identity="CALLER DECLARED; HASH CHECKED",
                comparison_csv=str(independent_curve))
            columns = ("time_s","displacement_m","measured_internal_force_kN","predicted_internal_force_kN")
            refuse_source_overwrite(independent_curve,sources)
            write_table(independent_curve, (dict(zip(columns, row)) for row in
                zip(independent["time_s"],independent["displacement_m"],
                    (args.validation_sign*x for x in independent["force_kN"]),pred)), columns=columns)
            report["independent_comparison"]=comparison
            report["status"]=("INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS" if comparison["comparison_within_declared_bounds"]
                              else "INDEPENDENT_COMPARISON_OUTSIDE_DECLARED_BOUNDS")
    except Exception as exc:
        report.update(status="FAILED",error=str(exc),
                      error_type=type(exc).__name__,
                      traceback=traceback.format_exc())
    report["valid_for_building"] = False
    report["experiment_validated"] = False
    refuse_source_overwrite(report_path,sources)
    atomic_json(report_path, report)
    print(json.dumps(dict(status=report["status"],report=str(report_path)),indent=2))
    return 0 if report["status"] in ("MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED","INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS") else 2

if __name__=="__main__":
    raise SystemExit(main())
