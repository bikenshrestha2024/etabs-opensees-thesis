"""Recompute brace and FVD screens from closed Board 61 histories, one window at a time.

[REF docs/source/docs/validation/20270102_FORM46/device_audit61.py.md]
"""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PLATE_HASH = "45af64945b4d75ff2270131d6a959ceb1de72e3e9cba9d53ca2d1756f18b8aea"


def _check(ok, what):
    if not ok:
        raise ValueError(f"Device audit mismatch at {what}")


def _read(path):
    return json.loads(path.read_bytes())


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _clock(times, gate):
    _check(len(times) == gate["accepted_states"] and times[0] == 0 and np.all(np.diff(times) > 0)
           and math.isclose(times[-1], gate["achieved_time_s"]), "accepted states")


def _add(rows, name, family):
    def add(key, count, pub, calc, unit, basis, finding="", *, valid=True, tol=5.01e-6, status=None):
        a, b = (None if x is None else float(x) for x in (pub, calc))
        if not status:
            status = "Summary only" if a is None or b is None else (
                "Matches" if valid and math.isclose(a,b,abs_tol=tol,rel_tol=1e-9) else "Review")
        rows.append(dict(Run=name, Family=family, Check=key, Count=int(count), Published=a,
                         Recomputed=b, Unit=unit, Basis=basis, Status=status, Finding=finding))
    return add


def _brace(d, gate, checks, refs, add):
    data = _read(d/"Buckling_Braces.json")["braces"]
    count = len(data)
    if not data:
        _check(not any(k.startswith("brace_") for k in checks), d)
        return
    # Workpoint geometry, nominal IS 800 curve and separate expected-strength axial offsets.
    idx = _read(d/"Full_Recorder_Index.json")
    loc, = [r for r in idx["native"] if r["file"] == "Brace_Peak_Local_Force.out"]
    ids = loc["source"]
    members = {r["source"]:r for r in data}
    _check(len(set(ids)) == len(ids) == len(members) == count and set(ids)==set(members), d)
    x = np.loadtxt(d/"Brace_History.csv", delimiter=",", skiprows=1)
    with (d/"Brace_History.csv").open(encoding="utf-8-sig") as src:
        header = next(csv.reader(src))
    _clock(x[:,0],gate)
    _check(np.isfinite(x).all() and header == ["time_s"] + [
        "B"+i+"_"+field for i in ids for field in ("N_kN","extension_m")], d)
    N, u = x[:,1::2], 1000*x[:,2::2]
    peaks = np.loadtxt(d/loc["file"])[:2,0::12]
    hi, lo = N.max(axis=0), N.min(axis=0)
    err = np.max(np.abs(peaks + np.array([hi,lo])))
    add("brace_sign", count, 0, err, "kN", "Max |N + local I-end force| over both extrema",
        "Tension positive. Local recorder rounded to seven significant digits.",tol=.001)
    long, short = np.maximum(0,u.max(axis=0)), np.maximum(0,-u.min(axis=0))
    L = 1000*math.hypot(3,3.8)
    D, t, E, fy, ry = 406.4,20,200000,345,1.25
    area = math.pi*t*(D-t)
    slender = 4*L/math.sqrt(D**2+(D-2*t)**2)
    lam = slender*math.sqrt(fy/E)/math.pi
    phi = .5*(1+.34*(lam-.2)+lam**2)
    tension = area*fy/1000
    compression = tension/(phi+math.sqrt(phi**2-lam**2))
    fye = fy*ry
    dc = L/E*fye*.658**(fye*slender**2/(math.pi**2*E))
    dt = L/E*fye
    factor = .7*((D/t)/(.053*E/fye))**(-1.7)*(slender*math.sqrt(fy/E))**.45
    lc, lt, fracture = 4.7*factor*dc, 2.8*factor*dt, L*.0871*math.exp(-.05*D/t)
    params = dict(width_m=D/1000,wall_m=t/1000,fy_MPa=fy,E_MPa=E,expected_factor=ry,
                  effective_length_m=L/1000,slenderness=slender,buckling_kN=compression,yield_kN=tension)
    _check(all(r["round"] and all(math.isclose(r[k],v) for k,v in params.items()) for r in data), d)
    env = {r["member"]:r for r in _rows(d/"Brace_Envelopes.csv")}
    _check(set(env) == set(ids), d)
    for field, values, scale in (("N_min_kN",lo,1),("N_max_kN",hi,1),
                                 ("extension_min_m",u.min(axis=0),1000),("extension_max_m",u.max(axis=0),1000)):
        _check(np.allclose([scale*float(env[i][field]) for i in ids],values,rtol=1e-6,atol=1e-8), field)
    def report(key, values, limit, basis, detail):
        i = int(np.argmax(values))
        tag = ids[i]
        obs = checks.get(key, refs.get(key, {}))
        pos = obs.get("place",obs.get("Element"))
        actual = obs.get("use")
        exact = not pos or (pos in ids and np.isclose(values[ids.index(pos)],values[i],rtol=1e-7))
        add(key,count,actual,values[i]/limit,"D/C",basis,
            f"Brace {tag}. {values[i]:.5f} / {limit:.5f}. "+detail,valid=exact)
    report("brace_compression",np.maximum(-lo,0),compression,"Compression / nominal buckling force, kN",
           "First buckling reference. Check post-buckling deformation separately.")
    report("brace_tension",np.maximum(hi,0),tension,"Tension / nominal yield force, kN","First yield reference.")
    report("brace_shortening",np.maximum(0,short-dc),lc,"Shortening above expected buckling offset / LS, mm",
           f"Total peak {max(short):.5f} mm minus {dc:.5f} mm. Axial proxy only.")
    report("brace_extension",np.maximum(0,long-dt),lt,"Extension above expected yield offset / LS, mm",
           f"Total peak {max(long):.5f} mm minus {dt:.5f} mm. Axial proxy only.")
    report("brace_fracture",long+short,fracture,"Same-leg range including zero / extrapolated CHS range, mm",
           "KL/r 35.39 falls below the fitted range. Cumulative damage is open.")
    add("brace_travel",count,None,np.max(np.abs(np.diff(u,axis=0)).sum(axis=0)),"mm",
        "Largest sum of absolute changes of end distance on one leg",
        "Total travel includes elastic response. No calibrated cyclic fracture test.",status="Review")
    add("brace_connection",count,None,np.max(np.abs(N)),"kN","Largest absolute leg force",
        f"Expected tensile yield {ry*tension:.2f} kN. Check actual connection strength, rotation and fatigue.",status="Review")


def _damper(d, gate, inputs, checks, groups, add):
    legs = inputs["devices"]
    n = len(legs)
    if not n:
        _check(not groups and "damper_force" not in checks, d)
        return
    C, exponent, K = 5200,.4,362478.46104403114
    _check(all(r["kind"]=="FVD" and all(math.isclose(r["parameters"][k],v) for k,v in
               dict(Cd=C,alpha=exponent,K=K).items()) for r in legs), d)
    devices = {r["tag"]:r for r in legs}
    raw = np.loadtxt(d/"Device_Accepted_Step_History.csv",delimiter=",",skiprows=1,
                     usecols=(0,1,2,4,5,6)).reshape((-1,n,6))
    times = raw[:,0,0]
    _clock(times,gate)
    tags = list(map(int,raw[0,:,1]))
    _check(np.isfinite(raw).all() and np.all(raw[:,:,0]==times[:,None]) and len(set(tags))==n
           and set(tags)==set(devices) and np.all(raw[:,:,1]==tags)
           and np.all(raw[:,:,2]==[int(devices[tag]["source_frame"]) for tag in tags]),d)
    legs = [devices[tag] for tag in tags]
    table = {int(r["element_tag"]):r for r in _rows(d/"Device_Demand_Summary.csv")}
    _check(set(table)==set(tags) and all(int(r["samples"])==len(times) and r["device_kind"]=="FVD"
            and str(devices[tag]["source_frame"])==r["source_frame"] for tag,r in table.items()), d)
    U, V, F = (raw[:,:,k] for k in (3,4,5))
    def integral(power):
        return np.sum(.5*(power[1:]+power[:-1])*np.diff(times)[:,None],axis=0)
    def peak(channel):
        return np.max(np.abs(channel),axis=0)
    force, travel, speed = peak(F), peak(U)*1000, peak(V)
    work = np.sum(.5*(F[1:]+F[:-1])*np.diff(U,axis=0),axis=0)
    power = integral(F*V)
    dash = np.sign(F)*(np.abs(F)/C)**(1/exponent)
    heat = integral(F*dash)
    spring = (F[-1]**2-F[0]**2)/(2*K)
    residual = power-heat-spring
    final = _read(d/"Energy_Balance.json")["final"]
    _check(math.isclose(final["time_s"],times[-1]),d)
    def compare(key, field, values, unit, basis, text, fn=max):
        published = np.array([float(table[tag][field]) for tag in tags])
        add(key,n,fn(published),fn(values),unit,basis,text,valid=np.allclose(published,values,atol=1e-7,rtol=1e-9))
    compare("damper_peak_force","peak_force_kN",force,"kN","Peak absolute terminal force","Per-device envelopes checked.")
    compare("damper_peak_travel","peak_displacement_m",travel/1000,"m","Peak absolute terminal travel","Includes series elasticity.")
    compare("damper_speed","peak_velocity_m_s",speed,"m/s","Peak absolute terminal velocity","Dashpot speed differs.")
    compare("damper_work","signed_force_displacement_work_kNm",work,"kJ","Sum of signed trapezoidal force-displacement work","1 kN m = 1 kJ. Includes elastic energy.",sum)
    compare("damper_power","signed_force_velocity_work_kNm",power,"kJ","Integral of terminal force times velocity","Time quadrature on accepted steps.",sum)
    compare("damper_heat","maxwell_dashpot_energy_estimate_kNm",heat,"kJ","Integral of |F| (|F|/C)^(1/alpha)","Model estimate. Sign and axis unqualified.",sum)
    compare("damper_spring","maxwell_spring_energy_change_kNm",spring,"kJ","Sum of changes in F²/(2K)","Recoverable energy in the spring.",sum)
    compare("damper_residual","maxwell_energy_residual_kNm",residual,"kJ","Power integral less heat and spring change","Includes time quadrature error.",sum)
    design_force, design_stroke = force*1.15*1.3**exponent, travel*1.3+10
    for key, demand, rating, rule in (("damper_force",design_force,3000,"1.15 × 1.3^0.4 × peak force / 3000 kN"),
                                     ("damper_stroke",design_stroke,125,"(1.3 × terminal travel + 10 mm) / 125 mm")):
        r = checks[key]
        i = int(np.argmax(demand))
        add(key,n,r["use"],demand[i]/rating,"D/C",rule,f"Frame {legs[i]['source_frame']}. Project rating only.",
            valid=(r["place"]==legs[i]["axis"] and int(r["storey"])==int(legs[i]["storey"])))
    expected = {(int(r["storey"]), r["axis"]) for r in legs}
    _check(len(groups)==len(expected) and {(int(r["storey"]),r["along"]) for r in groups}==expected,d)
    bad = []
    for group in groups:
        select = [j for j,r in enumerate(legs) if int(r["storey"])==int(group["storey"]) and r["axis"]==group["along"]]
        i,j = (max(select,key=lambda z: vals[z]) for vals in (force,travel))
        energy = sum(work[select])
        fields = dict(dampers=len(select),force_kN=round(force[i],1),design_force_kN=round(design_force[i],1),
                      rated_force_kN=3000,force_use=round(design_force[i]/3000,5),force_damper=legs[i]["source_frame"],
                      stroke_mm=round(travel[j],2),design_stroke_mm=round(design_stroke[j],2),rated_stroke_mm=125,
                      stroke_use=round(design_stroke[j]/125,5),stroke_damper=legs[j]["source_frame"],
                      speed_m_s=round(max(speed[select]),4),energy_kJ=round(energy,1),
                      energy_share_percent=round(100*energy/final["input_kJ"],2))
        bad.extend(k for k,v in fields.items() if float(group[k]) != float(v))
    add("damper_groups",len(groups),0,len(bad),"fields","Storey/axis fields differing from the FVD table",
        ", ".join(sorted(set(bad))) or "Force, travel, speed, work, input share, ratings and source IDs matched.")
    add("damper_dashpot_speed",n,None,np.max(np.abs(dash)),"m/s","Implied dashpot speed from force",
        "Gap-free Maxwell model. Manufacturer speed envelope pending.",status="Review")
    add("damper_dashpot_travel",n,None,np.max(np.abs(U-(F-F[0])/K))*1000,"mm","Implied dashpot travel after spring subtraction",
        "Relative to initial state. Verify stroke, sign, seating, heat, duty and rating with Taylor.",status="Review")


def audit(outputs):
    """Return review rows for the closed identity set only. [REF docs/source/docs/validation/20270102_FORM46/device_audit61.py.md]"""
    from components.ui import run_checks, size_results
    raw = (HERE/"Plate61.json.gz").read_bytes()
    _check(hashlib.sha256(raw).hexdigest()==PLATE_HASH,"closed identities")
    windows = json.loads(gzip.decompress(raw))
    data = size_results.read(size_results.FOLDER)
    references = run_checks._references(data, size_results.FOLDER.parent/"Runs")
    base = Path(outputs)/"OutriggerBeams/T3"
    results = []
    for name, row in windows.items():
        job, = [r/"Runs"/name for r in (base/"Critical",base/"Nonlinear_M0_M6")
                if (r/"Runs"/name/"Finished.json").is_file()]
        finished = _read(job/"Finished.json")
        identity = (job/"Identity.json").read_bytes()
        saved = json.loads(identity)["job"]
        tag = name.removeprefix("OutriggerBeamsT3_")
        _check(hashlib.sha256(identity).hexdigest()==finished["identity_sha256"]==row["identity"]
               and saved["id"]==name and finished["run"]==tag, name)
        plan = saved["plan"]
        f = job/tag
        d = f/"NONLINEAR_RC"/plan["orientation"]
        inputs = _read(f/"Inputs.json")
        case = _read(d/"Case_Summary.json")
        gate = case["completion_gate"]
        resp, = [r for r in data["Response"] if r["run"]==name]
        _check(gate==finished["gate"] and gate["time_monotonic"] and gate["accepted_channels_finite"]
               and gate["status"]=="TRUNCATED_DIAGNOSTIC"
               and saved["model_sha256"]==case["model_sha256"]==inputs["model_sha256"]
               and saved["layout"]==resp["layout"]==inputs["layout"]
               and plan["orientation"]==resp["direction"]==case["orientation"]
               and plan["event"]==resp["event"]==case["pair_id"]
               and int(plan["peak_part"] or 1)==int(resp["part"])
               and math.isclose(float(resp["length_s"]),gate["achieved_time_s"])
               and math.isclose(float(resp["start_s"]),case["record_start_s"]),name)
        checks = {r["check"]:r for r in data["Checks"] if r["run"]==name}
        refs = {r["key"]:r for r in references if r["run"]==name}
        groups = [r for r in data["Dampers"] if r["run"]==name]
        _brace(d,gate,checks,refs,_add(results,name,"Steel brace"))
        _damper(d,gate,inputs,checks,groups,_add(results,name,"FVD"))
    _check(len(results)==len({(r['Run'],r['Check']) for r in results}),"duplicates")
    return results
