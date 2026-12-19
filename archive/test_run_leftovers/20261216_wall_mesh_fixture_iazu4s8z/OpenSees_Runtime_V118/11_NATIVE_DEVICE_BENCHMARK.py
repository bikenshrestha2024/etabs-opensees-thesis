"""Isolated native OpenSeesPy recorder/energy diagnostic for FVD and BRB.

Usage: python 11_NATIVE_DEVICE_BENCHMARK.py --output D:/Thesis/Device_Benchmark
Runs only with a working native OpenSeesPy binary; no simulated PASS fallback.
Units: kN, m, s. Parameter profiles are illustrative, NOT a published measured
device nor thesis building selection.

OpenSees refs:
https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html
https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/CorotationalTruss.html

Workflow ID: native_device_benchmark
[REF docs/programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md] Launcher usage and engineering scope.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import platform
import sys
import traceback
from pathlib import Path
from itertools import pairwise

from components.sections.devices import (
    define_fvd_material, add_fvd_link, define_brb_core_material,
    add_brb_corot_truss,
)

def _require_fresh_outputs(*destinations):
    """Reject reused evidence destinations before native execution.

    This is a preflight for sequential local runs, not a filesystem lock.
    [REF docs/programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md]
    """
    for destination in destinations:
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Existing benchmark evidence retained: "+str(destination))


def _vector(raw):
    if raw is None:return []
    if isinstance(raw,(float,int)):return [float(raw)]
    return [float(v) for v in raw]

def _query(ops,element,response):
    try:
        values=_vector(ops.eleResponse(element,*response.split()))
        return dict(response=response,values=values,
                    supported=bool(values) and all(math.isfinite(x) for x in values))
    except Exception as exc:
        return dict(response=response,values=[],supported=False,error=str(exc))

def _write_history(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _force_displacement_evidence(rows, force_key):
    """Compare opposite stroke directions at zero travel and integrate the recorded path."""
    work = sum(.5 * (a[force_key] + b[force_key]) * (b['displacement_m'] - a['displacement_m'])
               for a, b in pairwise(rows))
    crossings = []
    moving = (i for i, row in enumerate(rows) if row['displacement_m'] != 0.)
    for i, j in pairwise(moving):
        a, b = rows[i], rows[j]
        u, v = a['displacement_m'], b['displacement_m']
        if (u < 0.) == (v < 0.):
            continue
        if j > i + 1:
            zero = rows[i + 1]
            time, force = zero['time_s'], zero[force_key]
        else:
            fraction = -u / (v - u)
            time = a['time_s'] + fraction * (b['time_s'] - a['time_s'])
            force = (1. - fraction) * a[force_key] + fraction * b[force_key]
        crossings.append(dict(time_s=time, force_kN=force,
                              direction='INCREASING' if v > u else 'DECREASING'))
    increasing = [row['force_kN'] for row in crossings if row['direction'] == 'INCREASING']
    decreasing = [row['force_kN'] for row in crossings if row['direction'] == 'DECREASING']
    gap = (max(max(increasing) - min(decreasing), max(decreasing) - min(increasing))
           if increasing and decreasing else None)
    return dict(zero_stroke_crossings=crossings, max_opposite_direction_force_gap_kN=gap,
                signed_force_displacement_work_kNm=work)


def _brb_strain_evidence(rows, params):
    """Check native response order against the isolated truss before interpreting strain."""
    area, length = params['core_area_m2'], params['yielding_length_m']
    modulus = params['E0']
    threshold = params['Fy'] / modulus
    strains = []
    inelastic = []
    for row in rows:
        stress, strain = row['material_raw_response_1'], row['material_raw_response_2']
        if (stress is None or strain is None
                or not math.isclose(stress * area, row['axialForce_value'], rel_tol=1e-8, abs_tol=1e-7)
                or not math.isclose(strain * length, row['displacement_m'], rel_tol=1e-8, abs_tol=1e-10)):
            return dict(status='MATERIAL_RESPONSE_UNVERIFIED')
        strains.append(strain)
        inelastic.append(abs(strain - stress / modulus))
    crossing = next((row['time_s'] for row, strain in zip(rows, strains)
                     if abs(strain) >= threshold), None)
    return dict(status='MATERIAL_RESPONSE_CROSS_CHECKED', nominal_yield_strain=threshold,
                first_nominal_yield_strain_sample_s=crossing, max_abs_strain=max(map(abs, strains)),
                max_abs_strain_minus_stress_over_E=max(inelastic))


def _case(ops,kind,out,*,dt=0.002,duration=2.0):
    """Run harmonic forcing on a fresh isolated domain with a uniform time grid."""
    csv_path=out/(kind+"_Accepted_History.csv")
    partial_path = out / (kind + '_Partial_History.csv')
    _require_fresh_outputs(csv_path, partial_path)
    if not all(math.isfinite(value) and value > 0 for value in (dt, duration)):
        raise ValueError('Time step and duration must be finite and positive')
    intervals = duration / dt
    if not math.isfinite(intervals):
        raise ValueError('Duration must be a whole number of time steps')
    n = round(intervals)
    if not math.isclose(duration, n * dt, rel_tol=1e-12, abs_tol=0.):
        raise ValueError('Duration must be a whole number of time steps')
    if n < 10:
        raise ValueError('Too few integration points')
    gauge_length_m = 1.0
    ops.wipe()
    ops.model("basic","-ndm",3,"-ndf",6)
    ops.node(1,0,0,0)
    ops.node(2,gauge_length_m,0,0)
    ops.fix(1,1,1,1,1,1,1)
    ops.fix(2,0,1,1,1,1,1)
    ops.mass(2,1.0,1e-12,1e-12,1e-12,1e-12,1e-12)
    if kind=="FVD":
        # Illustrative only. Spring K [kN/m]; Cd [kN (s/m)^alpha].
        params=define_fvd_material(ops,material_tag=10,K=2000.0,Cd=20.0,alpha=0.3)
        add_fvd_link(ops,element_tag=20,i_node=1,j_node=2,material_tag=10,do_rayleigh=False)
        amplitude=10.0
        queries=("basicForce","basicDisplacement","localForce",
                 "material 1 stressStrain")
    else:
        params=define_brb_core_material(ops,material_tag=10,Fy=350000.,E0=200000000.,
                    b=.01,R0=20.,cR1=.925,cR2=.15,
                    a1=0.,a2=1.,a3=0.,a4=1.)
        params.update(core_area_m2=0.001, yielding_length_m=gauge_length_m)
        add_brb_corot_truss(ops,element_tag=20,i_node=1,j_node=2,
                            core_area=params['core_area_m2'],material_tag=10)
        amplitude=400.0
        queries=("axialForce","deformations","material stressStrain")
    force=[amplitude*math.sin(2*math.pi*1.0*i*dt) for i in range(n+1)]
    ops.timeSeries("Path",100,"-dt",dt,"-values",*force)
    ops.pattern("Plain",100,100)
    ops.load(2,1.,0.,0.,0.,0.,0.)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr",1e-8,50)
    ops.algorithm("Newton")
    ops.integrator("Newmark",.5,.25)
    ops.analysis("Transient")
    rows=[]
    last_accepted=0.0

    def failed_step(step, return_code, reason, *, native_traceback=None):
        report = {'status': 'FAILED_NATIVE_STEP', 'kind': kind, 'step': step,
                  'last_accepted_time_s': last_accepted, 'return_code': return_code,
                  'reason': reason, 'rows': len(rows), 'source_parameters': params}
        if native_traceback:
            report['traceback'] = native_traceback
        if rows:
            _write_history(partial_path, rows)
            report['partial_history_csv'] = str(partial_path)
        return report

    for step in range(n):
        rc = None
        try:
            rc = int(ops.analyze(1, dt))
            if rc == 0:
                reached = float(ops.getTime())
        except Exception as exc:
            return failed_step(step + 1, rc, str(exc), native_traceback=traceback.format_exc())
        if rc!=0:
            return failed_step(step + 1, rc, 'Native step did not converge')
        if reached <= last_accepted or not math.isclose(reached, (step + 1) * dt, rel_tol=0.0, abs_tol=1e-9):
            return failed_step(step + 1, rc, 'Native clock did not reach the prescribed step time')
        try:
            r = {"time_s": reached,
                 "displacement_m": float(ops.nodeDisp(2, 1)),
                 "velocity_m_s": float(ops.nodeVel(2, 1)),
                 "applied_force_kN": amplitude * math.sin(2 * math.pi * reached)}
        except Exception as exc:
            return failed_step(step + 1, rc, str(exc), native_traceback=traceback.format_exc())
        # A successful solve and clock do not establish finite nodal response.
        if not all(math.isfinite(value) for value in r.values()):
            return failed_step(step + 1, rc, 'Nonfinite required nodal response')
        last_accepted = reached
        for name in queries:
            q=_query(ops,20,name)
            values = q["values"] if q["supported"] else []
            scalar = values[0] if len(values) == 1 else None
            if name.startswith("material "):
                r["material_1_stressStrain_value"] = scalar
                r["material_raw_response_1"], r["material_raw_response_2"] = (
                    values if len(values) == 2 else (None, None))
            else:
                r[name+"_value"] = scalar
        rows.append(r)
    _write_history(csv_path, rows)
    required="basicForce_value" if kind=="FVD" else "axialForce_value"
    support=all(r[required] is not None for r in rows)
    if not support:
        return {"status":"RECORDER_UNSUPPORTED","kind":kind,
                "history_csv":str(csv_path),"source_parameters":params}
    # F/u mechanical integral: orientation and force sign have NOT been certified.
    signed_power=sum(.5*(rows[i-1][required]*rows[i-1]["velocity_m_s"]+
                          rows[i][required]*rows[i]["velocity_m_s"])*
                      (rows[i]["time_s"]-rows[i-1]["time_s"])
                      for i in range(1,len(rows)))
    curve = _force_displacement_evidence(rows, required)
    metrics = (signed_power, curve['signed_force_displacement_work_kNm'],
               curve['max_opposite_direction_force_gap_kN'])
    if any(value is not None and not math.isfinite(value) for value in metrics):
        return {"status":"RECORDER_UNSUPPORTED","kind":kind,
                "history_csv":str(csv_path),"source_parameters":params,
                "reason":"Nonfinite diagnostic force work or branch gap"}
    strain = (_brb_strain_evidence(rows, params) if kind == 'BRB'
              else dict(status='PLASTIC_YIELD_NOT_APPLICABLE_VISCOUS_DEVICE'))
    return {"status":"NATIVE_COMPLETED_RECORDER_OBSERVED",
            "kind":kind,"history_csv":str(csv_path),
            "source_parameters":params,"samples":len(rows),
            "max_abs_force_kN":max(abs(r[required]) for r in rows),
            "max_abs_stroke_m":max(abs(r["displacement_m"]) for r in rows),
            "signed_internal_force_velocity_work_kNm":signed_power,
            "force_displacement_evidence":curve,
            "material_strain_evidence":strain,
            "raw_force_orientation":"UNVERIFIED",
            "energy_sign_verified":False,
            "damper_model_calibrated_to_experiment":False,
            "brb_fatigue_qualified":False,
            "warning":"Recorder availability verified only for this native binary. Check basicDisplacement, resisting action and energy balance separately."}


def _replay_increments(u, L, h):
    """Plan ordered replay subdivisions within the existing one-million-step budget.

    L is yielding length (m), h is dimensionless maximum core strain increment.
    Reject unrepresentable products or excessive schedules before native mutation.
    [REF docs/programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md]
    """
    step_m = L*h
    if not math.isfinite(step_m) or step_m <= 0.:
        raise ValueError("Core displacement increment must be finite positive")
    increments = []
    remaining = 1000000
    for a,b in pairwise(u):
        ratio = abs(b-a)/step_m
        if remaining < 1 or not ratio <= remaining:
            raise ValueError("Replay exceeds one million increments; review measured units and step size")
        count = math.ceil(ratio) or 1
        increments.append(count)
        remaining -= count
    return increments


def replay_measured_brb(ops, displacement_m, selection, *, yielding_length_m,
                        max_core_strain_increment):
    """Replay measured yielding-core displacements with frozen BRB parameters.

    Quasi-static, initially virgin core; not full brace end-to-end stroke.
    Numerical interpolation preserves the order and every measured endpoint.
    No automatic sign reversal, parameter fitting, fatigue reset or fallback.
    The caller owns the isolated domain: this function wipes it on exit.
    """
    from components.sections.mapping_audit import add_device, validate_device
    u=tuple(map(float,displacement_m))
    L,h=yielding_length_m,max_core_strain_increment
    if (type(L) not in (int,float) or type(h) not in (int,float)
            or not all(map(math.isfinite,(L,h))) or L<=0 or h<=0):
        raise ValueError("Positive finite core length and strain increment required")
    if len(u)<2 or not all(map(math.isfinite,u)) or u[0]!=0.:
        raise ValueError("Virgin-core replay requires finite displacement starting exactly at zero")
    if selection.get("target")!="BRB_STEEL02":
        raise ValueError("Measured replay requires BRB_STEEL02")
    validate_device(selection)
    fatigue=selection["parameters"].get("fatigue") or {}
    if fatigue.get("enabled") is True and not math.isclose(L,fatigue["yielding_length_m"],rel_tol=1e-9,abs_tol=1e-9):
        raise ValueError("Replay core length differs from fatigue geometry")
    increments=_replay_increments(u,L,h)
    ops.wipe()
    try:
        ops.model("basic","-ndm",3,"-ndf",3)
        ops.node(1,0.,0.,0.)
        ops.node(2,L,0.,0.)
        ops.fix(1,1,1,1)
        ops.fix(2,0,1,1)
        add_device(ops,100001,dict(nodes=[1,2]),selection)
        ops.timeSeries("Linear",1)
        ops.pattern("Plain",1,1)
        ops.load(2,1.,0.,0.)
        ops.constraints("Plain")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.test("NormDispIncr",1e-10,50)
        ops.algorithm("Newton")
        forces=[0.]
        for index,(target,n) in enumerate(zip(u[1:],increments),1):
            current=float(ops.nodeDisp(2,1))
            delta=target-current
            if delta!=0.:
                ops.integrator("DisplacementControl",2,1,delta/n)
                ops.analysis("Static")
                for _ in range(n):
                    if ops.analyze(1)!=0:
                        raise RuntimeError("Native BRB replay failed before measured point "+str(index))
            achieved=float(ops.nodeDisp(2,1))
            if not math.isclose(achieved,target,rel_tol=0.,abs_tol=1e-9):
                raise RuntimeError("Native BRB replay did not reach measured displacement")
            response=_vector(ops.eleResponse(100001,"axialForce"))
            if len(response)!=1 or not math.isfinite(response[0]):
                raise RuntimeError("Native BRB axial force unavailable or nonfinite")
            forces.append(response[0])
        return forces
    finally:
        ops.wipe()


def measured_brb_main(csv_path, config_path, out):
    """Run a local, explicitly source-bound independent BRB core comparison."""
    import hashlib
    from components.inputs.output_contract import refuse_source_overwrite
    from components.sections.devices import compare_independent_history
    csv_path,config_path,out=map(Path,(csv_path,config_path,out))
    report_path=out/"BRB_Independent_Comparison.json"
    curve=out/"BRB_Independent_Comparison.csv"
    for destination in (report_path,curve):
        refuse_source_overwrite(destination,(csv_path,config_path))
    _require_fresh_outputs(report_path,curve)
    raw=csv_path.read_bytes()
    config_raw=config_path.read_bytes()
    config=json.loads(config_raw.decode("utf-8-sig"))
    source_hash=hashlib.sha256(raw).hexdigest()
    for key in ("test_id","calibration_test_id","citation","geometry_source"):
        if not isinstance(config.get(key),str) or not config[key].strip():
            raise ValueError("Required BRB evidence metadata: "+key)
    if config["test_id"].strip()==config["calibration_test_id"].strip():
        raise ValueError("Independent specimen/test identity required")
    calibration_hash=config.get("calibration_sha256")
    if (not isinstance(calibration_hash,str) or len(calibration_hash)!=64
            or any(x not in "0123456789abcdef" for x in calibration_hash)
            or calibration_hash==source_hash):
        raise ValueError("Distinct reviewed calibration SHA-256 required")
    if config.get("measured_sha256")!=source_hash:
        raise ValueError("Measured BRB source fingerprint mismatch")
    if config.get("yielding_core_displacement_verified") is not True or config.get("virgin_initial_state_verified") is not True:
        raise ValueError("Verified core displacement gauge and virgin state required")
    reader=csv.DictReader(raw.decode("utf-8-sig").splitlines())
    if not reader.fieldnames or not {"core_displacement_m","force_kN"}.issubset(reader.fieldnames):
        raise ValueError("Measured CSV needs core_displacement_m and force_kN")
    rows=list(reader)
    if len(rows)<40:
        raise ValueError("At least 40 chronological measured observations required")
    data=dict(displacement_m=[float(row["core_displacement_m"]) for row in rows],
              force_kN=[float(row["force_kN"]) for row in rows])
    if not all(map(math.isfinite,data["displacement_m"]+data["force_kN"])):
        raise ValueError("Nonfinite measured core response")
    out.mkdir(parents=True,exist_ok=True)
    report=dict(status="NOT_RUN",experiment_validated=False,valid_for_building=False,
                measured_sha256=source_hash,configuration_sha256=hashlib.sha256(config_raw).hexdigest(),
                test_id=config["test_id"],calibration_test_id=config["calibration_test_id"],
                calibration_sha256=calibration_hash,citation=config["citation"],
                geometry_source=config["geometry_source"],source_identity="CALLER DECLARED; HASH CHECKED")
    try:
        import openseespy.opensees as ops
        report["native_version"]=str(ops.version())
        predicted=replay_measured_brb(ops,data["displacement_m"],config["selection"],
            yielding_length_m=config["yielding_length_m"],
            max_core_strain_increment=config["max_core_strain_increment"])
        result=compare_independent_history(data,predicted,force_sign=config["force_sign"],
            initial_force=0.,**config["comparison_bounds"])
        report.update(result)
        report["status"]=("INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS" if result["comparison_within_declared_bounds"]
                          else "INDEPENDENT_COMPARISON_OUTSIDE_DECLARED_BOUNDS")
        with curve.open("x",newline="",encoding="utf-8") as file:
            w=csv.writer(file)
            w.writerow(["sample","core_displacement_m","measured_internal_force_kN","predicted_internal_force_kN"])
            for i,(u,f,p) in enumerate(zip(data["displacement_m"],data["force_kN"],predicted)):
                w.writerow([i,u,config["force_sign"]*f,p])
        report["comparison_csv"]=str(curve)
    except Exception as exc:
        report.update(status="FAILED_OR_NATIVE_UNAVAILABLE",error=str(exc),error_type=type(exc).__name__)
    report_text=json.dumps(report,indent=2,allow_nan=False)
    with report_path.open("x",encoding="utf-8") as file:
        file.write(report_text)
    print(json.dumps(dict(status=report["status"],report=str(report_path)),indent=2))
    return 0 if report["status"]=="INDEPENDENT_COMPARISON_WITHIN_DECLARED_BOUNDS" else 2

def main(argv=None):
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--output",type=Path,required=True)
    arg.add_argument("--brb-measured-csv",type=Path)
    arg.add_argument("--brb-measured-config",type=Path)
    opts=arg.parse_args(argv)
    if (opts.brb_measured_csv is None)!=(opts.brb_measured_config is None):
        arg.error("Measured BRB mode requires both CSV and configuration")
    if opts.brb_measured_csv is not None:
        return measured_brb_main(opts.brb_measured_csv,opts.brb_measured_config,opts.output)
    out=opts.output.resolve()
    report_path=out/"Native_Device_Benchmark_Report.json"
    _require_fresh_outputs(report_path,
                           out/"FVD"/"FVD_Accepted_History.csv",
                           out/"FVD"/"FVD_Partial_History.csv",
                           out/"BRB"/"BRB_Accepted_History.csv",
                           out/"BRB"/"BRB_Partial_History.csv")
    out.mkdir(parents=True,exist_ok=True)
    report={"status":"NATIVE_NOT_RUN","python":sys.version,"platform":platform.platform(),
            "units":"kN-m-s","cases":[],"device_parameters":"ILLUSTRATIVE_NOT_CALIBRATED"}
    try:
        import openseespy.opensees as ops
        report["native_version"]=str(ops.version())
        for kind in ("FVD","BRB"):
            try:
                report["cases"].append(_case(ops,kind,out/kind))
            finally:
                ops.wipe()
        if any(case["status"] == "FAILED_NATIVE_STEP" for case in report["cases"]):
            report["status"]="FAILED_NATIVE_STEP"
        elif any(case["status"] == "RECORDER_UNSUPPORTED" for case in report["cases"]):
            report["status"]="RECORDER_UNSUPPORTED"
        else:
            report["status"]="NATIVE_EXECUTED_REVIEW_REQUIRED"
    except Exception as exc:
        report["status"]="FAILED_OR_NATIVE_UNAVAILABLE"
        report["error_type"]=type(exc).__name__
        report["error"]=str(exc)
        report["traceback"]=traceback.format_exc()
    finally:
        report_text=json.dumps(report,indent=2,allow_nan=False)
        with report_path.open("x",encoding="utf-8") as file:
            file.write(report_text)
    print(json.dumps({"status":report["status"],
                      "report":str(out/"Native_Device_Benchmark_Report.json")},indent=2))
    return 0 if report["status"]=="NATIVE_EXECUTED_REVIEW_REQUIRED" else 2

if __name__=="__main__":
    raise SystemExit(main())
