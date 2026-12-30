"""Assemble the four level envelopes and matching evidence without writing to any case.

[REF Review 45 Windows, Review 46 Devices, TRIAL1_M0_M6 and docs/source/components/sections/damper_sizing.py.md]
"""
import collections
import json
import math
from pathlib import Path
import sys

import ifc_check
from replay import ROOT, REPORTS, K, CD, ALPHA, _check, _csv, _read, _save
import trial_devices

OUT = ROOT.parent/"outputs"
COMMON = OUT/"OutriggerBeams/T1/Nonlinear_M0_M6"
T1 = REPORTS/"TRIAL1_M0_M6"
LAYOUTS = ("M2","M4","M6")
LEVELS = (("M2",13), ("M4",13), ("M6",13), ("M6",25))
CAP = 3000
TRAVEL = 125


def _json(p):
    return json.loads(p.read_bytes())


def _screen(force, travel):
    _check(all(math.isfinite(x) and x >= 0 for x in (force, travel)), "Missing or invalid demand")
    return 1.15*1.30**ALPHA*force, 1.30*travel+10


def _envelopes(data, samples):
    for m,level in LEVELS:
        rows = [r for r in data if r["layout"]==m and int(r["level"])==level]
        windows = len({r["run"] for r in rows})
        _check(windows==(6 if m=="M6" else 7) and len(set((r["run"],r["device"]) for r in rows))
               ==len(rows)==20*windows, "Missing or duplicate leg")
        def high(key):
            return max(rows,key=lambda r:float(r[key]))
        f,t,w = high("force_kN"),high("travel_mm"),high("work_kJ")
        force,travel = _screen(float(f["force_kN"]),float(t["travel_mm"]))
        active = [r for r in samples if r["layout"]==m and r["level"]==level]
        status = "No T1 result"
        if active:
            status = f"{active[0]['stage'].title()} {active[0]['time']:.2f} s"
        yield dict(layout=m,level=level,devices=20,braces=0 if m=="M2" else 36,
                   cd=5200,alpha=ALPHA,K_kN_m=K,windows=windows,force_event=f["event"],
                   force_kN=f["force_kN"],force_check_kN=force,travel_event=t["event"],
                   travel_mm=t["travel_mm"],travel_check_mm=travel,speed_m_s=high("speed_m_s")["speed_m_s"],
                   work_kJ=w["work_kJ"],trial_status=status,work_event=w["event"],
                   force_leg=f["device"],travel_leg=t["device"],work_leg=w["device"],
                   dashpot_mm=high("dashpot_mm")["dashpot_mm"],dashpot_speed_m_s=f["dashpot_speed_m_s"],
                   power_kW=f["power_kW"],force_ratio=force/CAP,travel_ratio=travel/TRAVEL)


def _members():
    windows = {r["run"]:r["model_sha256"] for r in _csv(REPORTS/"REVIEW_45/Windows.csv")
               if r["layout"] in LAYOUTS}
    source = [r for r in _csv(REPORTS/"REVIEW_45/ReviewChecks.csv")
              if r["layout"] in LAYOUTS and r["method"] == "NLTHA"]
    _check(len(windows) == 20 and len(source) == 732 and
           {r["run"] for r in source} == set(windows) and
           all(windows[r["run"]] == r["model_sha256"] for r in source), "Invalid P36 scope")
    base = _csv(T1/"Members.csv")
    upper = {r["layout"]:r for r in _csv(T1/"Upper_Case.csv")}
    for m in LAYOUTS:
        for family,table,assignment in (
            ("Beam","Beams","650 × 1050 typical, 56 at 950 × 1150"),
            ("Column","Columns","1300 × 1300 mm"),
            ("Joint","Beam-column joints","900 joint checks"),
            ("Shear wall","Shear walls","600 mm gross, 225 piers"),
            ("Steel plate","","55 mm S1–5, 36 mm S6–25"),
            ("Coupling beam","Coupling beams","600 × 1500 mm, 2 m clear"),
            ("Brace","Steel braces",{"M2":"None after replacement","M4":"36 CHS 406.4 × 20","M6":"72 CHS 406.4 × 20"}[m]),
            ("FVD","",("40" if m=="M6" else "20")+" legs, Cd 5200, α 0.4")):
            elastic = {"Steel plate":"Separate D/C unavailable","FVD":"Transient action only"}.get(family,"Absent")
            gov = {"Steel plate":"Included in composite wall","FVD":"See force and travel above"}.get(family,"Absent")
            if table and not (m=="M2" and family=="Brace"):
                a, = [r for r in base if r["layout"]==m and r["member"]==table]
                elastic = f"{float(a['largest_use']):.5f} on {a['checked']} checks"
                gov = f"{a['where']} {a['zone']}".strip()
                if family in ("Beam","Column"):
                    c=family.lower()+"s"
                    gov += f", upper case {float(upper[m][c+'_use']):.4f} ({upper[m][c+'_over']} over)"
            subset=[r for r in source if r["member"]==family and r["layout"]==m]
            counts=collections.Counter(r["status"] for r in subset)
            _check(set(counts) <= {"WITHIN","REVIEW","NO DATA","N/A"}, "New result category")
            text=", ".join(f"{counts[a]} {b}" for a,b in (("WITHIN","within"),("REVIEW","review"),
                                ("NO DATA","gaps"),("N/A","absent")) if counts[a])
            yield dict(layout=m,family=family,assignment=assignment,elastic=elastic,
                       nonlinear="P36 "+(text or "unavailable"),governing=gov)


def _tests():
    setup = _json(COMMON/"Setup.json")
    jobs = _json(COMMON/"Queue.json")["runs"]
    _check(len(jobs)==133,"Unrecognized queue")
    selected=[]
    for i,q in enumerate(jobs,1):
        m,event,axis,part = (q[k] for k in ("layout","event","orientation","part"))
        if m not in LAYOUTS:
            continue
        id_ = f"OutriggerBeamsT1_{m}_{event.replace(' ','-')}_{axis}_ULS_{part}"
        root = COMMON/"Prepared"/id_
        p=root/"Identity.json"
        evidence = {}
        if p.is_file():
            meta = _json(p)
            j,b = meta["job"],meta["binding"]
            plan=j["plan"]
            _check(b["job"]==j["id"]==id_ and j["layout"]==m and
                   plan["event"]==event and plan["orientation"]==axis and plan["peak_part"]==part and
                   j["plate_schedule_mm"]==[55]*5+[36]*20 and
                   plan["duration_s"]==q["length_s"] and plan["dt_s"]==.0025 and plan["tolerance"]==1e-7 and
                   (plan["modes"],plan["cd"],plan["cd_factor"],plan["alpha"],plan["host_policy"])==(96,5200,1,.4,"REPLACE")
                   and setup["cases"][m]["model_sha256"]==b["model_sha256"]==j["model_sha256"] and
                   _read(COMMON/"Bars"/m/"Verified.json")==meta["bars_sha256"] and
                   _read(root/id_.removeprefix("OutriggerBeamsT1_")/"Inputs.json")==meta["inputs_sha256"]==b["inputs_sha256"],
                   "Preparation differs "+id_)
            evidence=dict(start_s=plan["start_s"],inputs_sha256=b["inputs_sha256"],bars_sha256=meta["bars_sha256"],
                          x_sha256=j["motion_x_sha256"], y_sha256=j["motion_y_sha256"])
        priority = {"Kocaeli XY":"1 Observed force","Kocaeli YX":"1 Reverse force test",
                    "Kobe YX":"1 M2 model speed" if m=="M2" else "Remaining",
                    "Loma Prieta XY":"2 M6 force and travel" if m=="M6" else "2 Energy",
                    "Gorkha XY":"2 Travel","Loma Prieta YX":"3 Single-leg work"}.get(event+" "+axis,"Remaining")
        selected.append(dict(layout=m,event=event,axis=axis,part=part,trial_priority=priority,
                             sequence=i,state=q["state"],prepared=bool(evidence),duration_s=q["length_s"],
                             model_sha256=setup["cases"][m]["model_sha256"],job=id_,
                             **{k:evidence.get(k,"")for k in ("start_s","inputs_sha256","bars_sha256","x_sha256","y_sha256")}))
    _check(len(selected)==len({r["job"] for r in selected})==57,"Queue coverage")
    return sorted(selected,key=lambda r:(r["trial_priority"],r["sequence"]))


def _compare(samples):
    row = samples[0]
    _check(len(samples)==20 and all((r["layout"],r["motion"],r["axis"],r["time"])==
           ("M2","Loma Prieta","XY",row["time"]) for r in samples), "Review new intervals separately")
    saved, = [r for r in _csv(REPORTS/"REVIEW_45/Windows.csv") if
              (r["layout"],r["earthquake"],r["direction"])==("M2","Loma Prieta","XY")]
    root = OUT/"Depth650_4000/Cases/M2/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/saved["run"]
    old = _json(root/"Inputs.json")
    new = _json(COMMON/"Runs"/row["run"]/row["run"].removeprefix("OutriggerBeamsT1_")/"Inputs.json")
    _check(old["records"]==new["records"] and old["devices"]==new["devices"]
           and old["plan"]["start_s"]==new["plan"]["start_s"] and new["plan"]["scale"]==1,
           "Different device or motion")
    axis = root/"NONLINEAR_RC/XY"
    legs,states,time,error = trial_devices._measure(axis,trial_devices._inventory(axis,"M2"),row["time"],False)
    _check(abs(time-row["time"])<1e-8,"Different end time")
    for key in ("force_kN","travel_mm","speed_m_s","work_kJ"):
        fn=sum if key=="work_kJ" else max
        a,b=fn(r[key] for r in legs.values()),fn(r[key] for r in samples)
        yield dict(measure=key,P36=a,T1=b,change_pct=100*(b/a-1),through_s=time,
                   P36_states=states,T1_states=row["states"],stage=row["stage"],P36_modes=40,T1_modes=96)


def _main(folder, cutoff):
    _check(__debug__, "Do not disable model checks")
    folder.mkdir(exist_ok=False)
    samples = trial_devices.sample(OUT,cutoff_s=cutoff)
    _check(samples and all(r["stage"]!="GAP" for r in samples),"Missing Trial 1 states")
    data=_csv(folder.parent/"Native/Replay.csv")
    _check(max(float(r["max_error_kN"]) for r in data)<1e-6,"Material mismatch")
    _save(folder/"Trial.csv",samples)
    _save(folder/"Summary.csv",list(_envelopes(data,samples)))
    _save(folder/"Members.csv",list(_members()))
    _save(folder/"Tests.csv",_tests())
    _save(folder/"Comparison.csv",list(_compare(samples)))
    _save(folder/"Assignments.csv",ifc_check.check(OUT))


if __name__=="__main__":
    _main(Path(sys.argv[1]),float(sys.argv[2]))
