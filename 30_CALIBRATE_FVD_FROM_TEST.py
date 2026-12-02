"""Calibrate Maxwell FVD parameters from *measured* force/displacement histories.

Requires a real experimental CSV with time_s, displacement_m, force_kN
and optional velocity_m_s. Uses SciPy from conda-forge and a serial Maxwell
spring+power-law dashpot ODE in kN-m-s units. No paper example data are
fabricated; output is never labeled experimental validation automatically.

Run:
 python 30_CALIBRATE_FVD_FROM_TEST.py measured.csv --output D:/Thesis/FVD_Fit
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import sys
import traceback
from pathlib import Path

from components.inputs.output_contract import refuse_source_overwrite

COLUMNS=("time_s","displacement_m","force_kN")
MIN_DISPLACEMENT_SPAN_M = 1e-8
MIN_FORCE_SPAN_KN = 1e-6

def read_experiment(path):
    p=Path(path)
    if not p.is_file():raise FileNotFoundError(p)
    with p.open(encoding="utf-8-sig",newline="") as file:
        reader=csv.DictReader(file)
        if not reader.fieldnames or any(c not in reader.fieldnames for c in COLUMNS):
            raise ValueError("Measured CSV needs time_s, displacement_m, force_kN")
        rows=list(reader)
    if len(rows)<40:
        raise ValueError("At least 40 measured samples needed for a documented fit")
    keys=COLUMNS+ (("velocity_m_s",) if "velocity_m_s" in reader.fieldnames else ())
    data={k:[] for k in keys}
    for i,row in enumerate(rows):
        for key in keys:
            v=float(row[key])
            if not math.isfinite(v):
                raise ValueError(f"Nonfinite measured {key} at row {i}")
            data[key].append(v)
    t=data["time_s"]
    if abs(t[0])>1e-6 or any(b<=a for a,b in zip(t,t[1:])):
        raise ValueError("Time must begin at 0 and strictly increase")
    if max(data["displacement_m"])-min(data["displacement_m"])<MIN_DISPLACEMENT_SPAN_M:
        raise ValueError("Displacement excitation too small to calibrate")
    if max(data["force_kN"])-min(data["force_kN"])<MIN_FORCE_SPAN_KN:
        raise ValueError("Measured cyclic force range too small")
    return data

def maxwell_force(time_s, velocity_m_s, initial_force, K, Cd, alpha):
    """Solve dF/dt = K(v - sign(F)*(abs(F)/Cd)^(1/alpha)).

    F is the internal axial force in the same adopted positive-elongation
    convention as displacement. The sign of the measured load-cell force
    may be opposite and is checked as a separate fit orientation.
    """
    import numpy as np
    from scipy.integrate import solve_ivp
    t=np.asarray(time_s,dtype=float)
    vel=np.asarray(velocity_m_s,dtype=float)
    if not all(math.isfinite(x) and x>0 for x in (K,Cd,alpha)) or alpha>1:
        raise ValueError("Invalid Maxwell parameters")
    def rate(time,force):
        v=np.interp(time,t,vel)
        f=float(force[0])
        v_dash=math.copysign((abs(f)/Cd)**(1.0/alpha),f) if f else 0.0
        return [K*(v-v_dash)]
    result=solve_ivp(rate,(float(t[0]),float(t[-1])),[float(initial_force)],
                     t_eval=t,method="Radau",rtol=1e-5,atol=1e-7)
    if not result.success or result.y.shape[1]!=len(t):
        raise RuntimeError("Maxwell ODE did not solve: "+str(result.message))
    return result.y[0]

def fit_measured_fvd(data,train_fraction=0.75):
    """Fit actual experimental data; preserve held-out comparison evidence."""
    import numpy as np
    from scipy.optimize import least_squares
    t=np.asarray(data["time_s"],dtype=float)
    u=np.asarray(data["displacement_m"],dtype=float)
    fm=np.asarray(data["force_kN"],dtype=float)
    if not 0.5<=train_fraction<=0.85:
        raise ValueError("Training fraction must be 0.50 through 0.85")
    n=len(t)
    cutoff=max(20,int(n*train_fraction))
    displacement_span = float(np.ptp(u[:cutoff]))
    if (displacement_span < MIN_DISPLACEMENT_SPAN_M
            or np.ptp(fm[:cutoff]) < MIN_FORCE_SPAN_KN):
        raise ValueError("Training interval needs measurable displacement and force variation")
    if "velocity_m_s" in data:
        v = np.asarray(data["velocity_m_s"], dtype=float)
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
    for sign in (1.,-1.):
        f=sign*fm
        def residual(x):
            try:
                K,Cd,alpha=params(x)
                pred=maxwell_force(t[:cutoff],v[:cutoff],f[0],K,Cd,alpha)
                return (pred-f[:cutoff])/force_scale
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
            if not solution.success:
                continue
            K,Cd,alpha=params(solution.x)
            fitted_train=maxwell_force(t[:cutoff],v[:cutoff],f[0],K,Cd,alpha)
            train_rmse=float(np.sqrt(np.mean((fitted_train-f[:cutoff])**2)))
            candidate=dict(K_kN_m=K,Cd_kN_s_per_m_power_alpha=Cd,
                           alpha=alpha,load_cell_sign_to_internal=int(sign),
                           train_rmse_kN=train_rmse,nfev=int(solution.nfev),
                           optimizer_success=True)
            if best is None or candidate["train_rmse_kN"]<best["train_rmse_kN"]:
                best=candidate
        except (ValueError,RuntimeError,OverflowError):
            continue
    if best is None:raise RuntimeError("No converged candidate Maxwell fit")
    measured_internal = best["load_cell_sign_to_internal"] * fm
    modeled = maxwell_force(t, v, measured_internal[0], best["K_kN_m"],
                           best["Cd_kN_s_per_m_power_alpha"], best["alpha"])
    holdout_error = modeled[cutoff:] - measured_internal[cutoff:]
    best["holdout_rmse_kN"] = float(np.sqrt(np.mean(holdout_error**2)))
    best["fitted_series"] = modeled.tolist()
    return dict(status="MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED",
                n_samples=n,train_points=cutoff,holdout_points=n-cutoff,
                measured_velocity_column="velocity_m_s" in data,
                **best,notes=[
                    "Train/holdout portions are from the same test; independent device validation requires a different cycle/specimen.",
                    "Check instrument force orientation and load-cell zero drift.",
                    "Maxwell spring K must represent both device and brace/connection axial stiffness as modeled.",
                    "Do not assign fitted parameters to the building before source/geometry/stroke qualification."])


def compare_independent_history(data, predicted, *, force_sign, initial_force,
                                maximum_nrmse, maximum_peak_error, maximum_work_error):
    """Compare fixed predictions on a separate prescribed history, in kN-m-s.

    Acceptance bounds are caller-supplied fractions, not code limits.
    Force normalization uses measured maximum absolute force; signed work
    is integral F du, not necessarily dissipated heat. Work error uses
    measured absolute incremental work to avoid cancellation near zero.
    The declared sign is never inferred from validation.
    """
    if type(force_sign) is not int or force_sign not in (-1,1):
        raise ValueError("Explicit load-cell sign +1 or -1 required")
    limits=(maximum_nrmse,maximum_peak_error,maximum_work_error)
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in limits):
        raise ValueError("Explicit finite nonnegative comparison bounds required")
    u=tuple(map(float,data["displacement_m"]))
    raw=tuple(map(float,data["force_kN"]))
    p=tuple(map(float,predicted))
    if len(u)<2 or len(u)!=len(raw) or len(u)!=len(p) or not all(map(math.isfinite,u+raw+p)):
        raise ValueError("Comparison requires equal finite histories")
    f=tuple(force_sign*x for x in raw)
    scale=max(map(abs,f))
    if scale<=0 or max(u)-min(u)<MIN_DISPLACEMENT_SPAN_M:
        raise ValueError("Independent test lacks usable excitation")
    def work(force):
        return [0.5*(a+b)*(v-w) for a,b,w,v in zip(force,force[1:],u,u[1:])]
    measured=work(f); modeled=work(p)
    work_scale=math.fsum(map(abs,measured))
    if work_scale<=0:
        raise ValueError("Independent test has no measurable axial work")
    signed_measured=math.fsum(measured);signed_modeled=math.fsum(modeled)
    values=(math.sqrt(math.fsum(((a-b)/scale)**2 for a,b in zip(p,f))/len(f)),
            abs(max(map(abs,p))-scale)/scale,
            abs(signed_modeled-signed_measured)/work_scale)
    if not all(map(math.isfinite,values+(signed_measured,signed_modeled,work_scale))):
        raise ValueError("Nonfinite comparison metric")
    return dict(n_samples=len(f),force_sign=force_sign,initial_force_kN=initial_force,
                normalized_force_rmse=values[0],relative_peak_force_error=values[1],
                normalized_signed_work_error=values[2],measured_signed_work_kNm=signed_measured,
                predicted_signed_work_kNm=signed_modeled,
                measured_absolute_incremental_work_kNm=work_scale,
                comparison_bounds=dict(maximum_nrmse=limits[0],
                    maximum_peak_error=limits[1],maximum_work_error=limits[2]),
                comparison_within_declared_bounds=all(a<=b for a,b in zip(values,limits)),
                status="INDEPENDENT_TEST_COMPARISON_ONLY",
                experiment_validated=False,valid_for_building=False)


def validate_independent_fvd(data, fitted, *, force_sign, initial_force_kN,
                             maximum_nrmse, maximum_peak_error, maximum_work_error):
    """Predict without fit, using separately declared initial state and sign.

    The measured test force is never used to initialize or fit the ODE.
    Caller must establish independent test identity and instrument sign.
    """
    import numpy as np
    if type(initial_force_kN) not in (int,float) or not math.isfinite(initial_force_kN):
        raise ValueError("Explicit finite independent initial force required")
    t=np.asarray(data["time_s"],dtype=float)
    u=np.asarray(data["displacement_m"],dtype=float)
    v=np.asarray(data["velocity_m_s"],dtype=float) if "velocity_m_s" in data else np.gradient(u,t)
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
        train_hash=hashlib.sha256(args.measured_csv.read_bytes()).hexdigest()
        independent_hash=hashlib.sha256(args.validation_csv.read_bytes()).hexdigest()
        if train_hash==independent_hash:
            ap.error("Independent validation cannot reuse identical measured bytes")
    elif any(x is not None for x in independent_options):
        ap.error("Independent validation options require --validation-csv")
    out=args.output.resolve()
    curve=out/"FVD_Measured_vs_Maxwell.csv"
    report_path=out/"FVD_Calibration_Report.json"
    independent_curve=out/"FVD_Independent_Measured_vs_Maxwell.csv"
    sources=(args.measured_csv,) if args.validation_csv is None else (args.measured_csv,args.validation_csv)
    destinations=(curve,report_path) if args.validation_csv is None else (curve,report_path,independent_curve)
    for destination in destinations:
        refuse_source_overwrite(destination,sources)
    out.mkdir(parents=True,exist_ok=True)
    report=dict(status="NOT_RUN",source=str(args.measured_csv.resolve()),
                model="Maxwell_ViscousDamper",valid_for_building=False)
    try:
        data=read_experiment(args.measured_csv)
        report.update(fit_measured_fvd(data))
        report["source_sha256"]=hashlib.sha256(args.measured_csv.read_bytes()).hexdigest()
        with curve.open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f)
            w.writerow(["time_s","measured_force_kN","simulated_internal_force_kN",
                        "measured_displacement_m"])
            for i,time in enumerate(data["time_s"]):
                w.writerow([time,data["force_kN"][i],
                            report["fitted_series"][i],data["displacement_m"][i]])
        report["comparison_csv"]=str(curve)
        del report["fitted_series"]
        if args.validation_csv is not None:
            if report["source_sha256"]!=train_hash or hashlib.sha256(args.validation_csv.read_bytes()).hexdigest()!=independent_hash:
                raise ValueError("Measured source bytes changed during fitting")
            independent=read_experiment(args.validation_csv)
            if hashlib.sha256(args.validation_csv.read_bytes()).hexdigest()!=independent_hash:
                raise ValueError("Independent source bytes changed during reading")
            if all(data[key]==independent[key] for key in COLUMNS):
                raise ValueError("Independent test cannot reuse identical parsed histories")
            comparison,pred=validate_independent_fvd(independent,report,
                force_sign=args.validation_sign,initial_force_kN=args.validation_initial_force_kn,
                maximum_nrmse=args.maximum_nrmse,maximum_peak_error=args.maximum_peak_error,
                maximum_work_error=args.maximum_work_error)
            comparison.update(training_test_id=args.training_test_id,
                validation_test_id=args.validation_test_id,citation=args.validation_citation,
                validation_sha256=independent_hash,source_identity="CALLER DECLARED; HASH CHECKED",
                comparison_csv=str(independent_curve))
            with independent_curve.open("w",newline="",encoding="utf-8") as file:
                w=csv.writer(file)
                w.writerow(["time_s","displacement_m","measured_internal_force_kN","predicted_internal_force_kN"])
                w.writerows(zip(independent["time_s"],independent["displacement_m"],
                    (args.validation_sign*x for x in independent["force_kN"]),pred))
            report["independent_comparison"]=comparison
            report["status"]=("INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS" if comparison["comparison_within_declared_bounds"]
                              else "INDEPENDENT_COMPARISON_OUTSIDE_DECLARED_BOUNDS")
    except Exception as exc:
        report.update(status="FAILED",error=str(exc),
                      error_type=type(exc).__name__,
                      traceback=traceback.format_exc())
    report_path.write_text(
        json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(dict(status=report["status"],report=str(report_path)),indent=2))
    return 0 if report["status"] in ("MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED","INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS") else 2

if __name__=="__main__":
    raise SystemExit(main())
