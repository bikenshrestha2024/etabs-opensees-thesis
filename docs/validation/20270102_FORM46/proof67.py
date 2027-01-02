"""Recheck the Paired M5 proof and the four closed Line-bar Hector Mine windows.

[REF docs/source/docs/validation/20270102_FORM46/proof67.py.md]
"""
import json, math, sys
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parents[2]), str(HERE.parent/"20261231_FINAL_RUNS")]
import column_runs as cols
import confined_columns as cc
from components.nonlinear_time_history.designed_reinforcement import frame_core


def _require(test, message):
    if not test:
        raise ValueError(message)


def _sha(p):
    with p.open("rb") as f:
        return __import__("hashlib").file_digest(f,"sha256").hexdigest()


def _cages(top):
    # Read the closed case only. Never let SavedHistories restore missing files.
    end=json.loads((top/"Finished.json").read_bytes())
    f=top/end["run"]
    history=f/"NONLINEAR_RC/XY/Member_History.f32"
    _require(_sha(history)==end["member_sha256"],"History identity")
    run=dict(place=top.parents[1], job=top.name, axis="XY", layout=top.name.split("_")[1])
    cages=cols.cages(Path(),run)
    for s,fcc in cages.values():
        _require(abs(frame_core(s,36,.002,550,.6)["fcc"]-fcc)<1e-7, "Confinement changed")
        points=sorted((round(y,3),round(z,3),round(a,2)) for y,z,a in s[4])
        _require(points==sorted((z,y,a) for y,z,a in points), "Asymmetric section")
    return run,cages


def _sample(top):
    # Static section postprocessing, one section point at a time in a private process.
    _,cages=_cages(top)
    class Serial:
        map=staticmethod(map)
    surfaces=cc.surfaces(cages,Serial())
    return {key:dict(section_sha256=sha256(json.dumps(cages[key]).encode()).hexdigest(),
                     axial_kN=list(n),angles_deg=list(angles),strength_kNm=values.tolist())
            for key,(n,angles,values) in surfaces.items()}


def _column_rows(job, sections, capacity):
    import numpy as np
    held=cols.load(Path(),job)
    ch=held["group"]["channels"]
    _require(len(held["tags"])==450 and set(sections)==set(capacity),"Column map")
    for key,item in capacity.items():
        _require(item["section_sha256"]==sha256(json.dumps(sections[key]).encode()).hexdigest(),"Column cage")
    for j,(tag,name) in enumerate(zip(held["group"]["tags"], held["group"]["members"],strict=True)):
        key=held["tags"][tag]["matched_id"]
        story=1+held["full"]["storey_of"][str(tag)]
        get=lambda c: np.array(held["values"][:,j,ch.index(c)],float)
        n=-get("N")
        cap=cc.axial_limit(sections[key][0],45.)
        a=capacity[key]
        surface=tuple(np.asarray(a[k]) for k in ("axial_kN","angles_deg","strength_kNm"))
        yield dict(check="axial_use",member=name,storey=story,demand=n.max(),limit=cap,use=n.max()/cap)
        for end in ("I","J"):
            my,mz=get("MY_"+end),get("MZ_"+end)
            u=cc.both_axes(n,my,mz,surface)
            i=int(u.argmax())
            demand=float(np.hypot(my[i],mz[i]))
            _require(np.all(np.isfinite(u)) and u[i]>0,"Concurrent interaction")
            yield dict(check="both_axes_use",member=name,storey=story,use=u[i],demand=demand,limit=demand/u[i],
                       end=end,N_kN=n[i],My_kNm=my[i],Mz_kNm=mz[i],time_s=float(held["time"][i]))



def _balance(top):
    import csv
    data=top/json.loads((top/"Finished.json").read_bytes())["run"]/"NONLINEAR_RC/XY"
    with (data/"Wall_Pier_Checks.csv").open(encoding="utf-8-sig") as stream:
        piers=list(csv.DictReader(stream))
    _require(len(piers)==len({r["pier"] for r in piers})==225,"Pier coverage")
    ratios=[]
    for r in piers:
        net=float(r["thickness_mm"])-float(r["plate_mm"])
        ref=.62*math.sqrt(45)
        stress=1e3*float(r["rc_peak_abs_kN"])/(.8*float(r["length_mm"])*net)
        ratios.append(stress/ref)
        _require(net==float(r["net_rc_mm"]) and math.isclose(ref,float(r["rc_reference_MPa"]))
                 and math.isclose(stress,float(r["rc_peak_stress_MPa"])),"Net section")
        parts=sum(float(r["signed_"+key+"_kN"]) for key in ("plate","rc","link"))
        _require(abs(float(r["signed_total_kN"])-parts)<1.e-6,"Concurrent forces")
    i=ratios.index(max(ratios))
    return dict(net_rc=ratios[i],net_location=piers[i]["pier"],over=sum(v>1 for v in ratios),
                energy_percent=100*json.loads((data/"Energy_Balance.json").read_bytes())["max_relative_error"])

def _case(top, capacity, supplemental):
    import check_runs as cr
    import real_sections
    from components.nonlinear_time_history import bar_pack
    import csv
    read=lambda p: json.loads(p.read_bytes())
    job,sections=_cages(top)
    ident=read(top/"Identity.json")
    end=read(top/"Finished.json")
    f=top/end["run"]
    data=f/"NONLINEAR_RC/XY"
    capture=read(top/"Capture.json")
    receipt=f/"SignedCuts/Receipt.json"
    gate=end["gate"]
    case=read(data/"Case_Summary.json")
    plan=ident["job"]["plan"]
    root=top.parents[2] if supplemental else top.parents[1]
    tag="third" if supplemental else "second"
    config=bar_pack.setup_folder(root,ident["setup_sha256"])
    _require(bar_pack.bar_set(f)==tag and _sha(config/"Bars"/job["layout"]/"Verified.json")==ident["bars_sha256"],"Schedule")
    _require(_sha(f/"Inputs.json")==ident["inputs_sha256"] and _sha(receipt)==capture["receipt_sha256"]
             and read(receipt)["identity"]==capture["binding"]==ident["binding"],"Receipts")
    _require(case["status"]=="COMPLETED_TRUNCATED_TRIAL" and case["energy_balance_status"]=="PASS"
             and gate["time_monotonic"] and gate["accepted_channels_finite"] and not gate["full_record_completed"]
             and gate["achieved_time_s"]==plan["duration_s"] and gate["accepted_states"]==capture["states"]
             and plan["orientation"]=="XY" and plan["scale"]==1,"Completion and timing")
    if supplemental:
        line=read(root/"Runs"/top.name/"Identity.json")
        _require(line["job"]["plan"]==plan and line["setup_sha256"]!=ident["setup_sha256"]
                 and all(line["job"][k]==ident["job"][k] for k in
                         ("motion_x_sha256","motion_y_sha256","source_x_sha256","source_y_sha256","model_sha256")),
                 "Baseline proof pairing")
    rows=cr.walls(top)
    rows.extend(_column_rows(job,sections,capacity))
    joint=cr.joint(top)
    rows.append(joint)
    measures=(*cr.measures(),cr.JOINTS)
    results=[]
    for family,action,key in measures:
        matches=[r for r in rows if r["check"]==key]
        if not matches:
            continue
        _require(all(math.isfinite(r["use"]) and r["limit"]>0 and
                     math.isclose(r["demand"]/r["limit"],r["use"],abs_tol=1e-9) for r in matches),key)
        r=max(matches,key=lambda x:x["use"])
        results.append(dict(family=family,action=action,count=len(matches),**r))
    from components.ui import size_results
    _require({r["check"] for r in results}==size_results._required(job["layout"]),"Action set")
    with (data/"Material_States.csv").open(encoding="utf-8-sig") as stream:
        low=min((r for r in csv.DictReader(stream) if r["category"]=="BEAM"),key=lambda r: float(r["cover_compression_strain"]))
    return dict(run=top.name,kind="Proof" if supplemental else "Main",bars=tag,identity=end["identity_sha256"],
                setup=ident["setup_sha256"],history=end["member_sha256"],start=plan["start_s"],seconds=plan["duration_s"],
                states=capture["states"],checks=results,sections=real_sections.read(top),
                cover=-float(low["cover_compression_strain"])/.006,beam=low["member"],**_balance(top))


def _targets(root):
    yield root/"Proof/Runs/OutriggerBeamsT3_M5_Northridge_XY_ULS_1",True
    for m in ("M0","M1","M2","M3"):
        yield root/"Runs"/f"OutriggerBeamsT3_{m}_Hector-Mine_XY_ULS_2",False


if __name__=="__main__":
    queue=Path(sys.argv[1]).resolve()/"OutriggerBeams/T3/Nonlinear_M0_M6"
    targets=list(_targets(queue))
    surfaces=_sample(targets[0][0])
    checked=[_case(t,surfaces,b) for t,b in targets]
    with Path(sys.argv[2]).open("x",encoding="utf-8") as stream:
        json.dump(dict(capacity=surfaces,cases=checked),stream,allow_nan=False,separators=(",",":"),default=float)
