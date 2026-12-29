"""Compare completed Kocaeli windows with identical orientations, source records and durations."""
from pathlib import Path
import csv, json, sys, math, hashlib

def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))
def single(records, **keys):
    row, = (r for r in records if all(r[k]==v for k,v in keys.items()))
    return row
def save(p, values):
    with p.open("x",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(values)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main(new, preview=False):
    out=Path("../outputs")
    here=out/"Study43"
    repo=Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
    before=repo/"REVIEW_42"
    pr=repo/"REVIEW_41"
    verified=Path("docs/validation/20261229_REVIEW42/Trials/Audit")
    baseline=out/"Depth650_4000/Cases"
    changes=rows(new/"NewChecks.csv")
    evidence=rows(new/"Windows.csv")
    assert len(evidence)==len({r["run"]for r in evidence})
    assert changes and all(r["layout"] in ("M3","M4") and r["earthquake"]=="Kocaeli" and r["direction"]=="XY" for r in changes)
    reports=[pr,before,new]
    records=[r for p in reports for r in rows(p/"Governing.csv")]
    motions=[dict(r,layout=r.get("layout","M0"))for p in reports for r in rows(p/"Motion.csv")]
    checks=rows(new/"ReviewChecks.csv")
    results=[];shear=[];sets={};cards={};devices={}
    for name in sorted({r["layout"] for r in records}):
        r=single(records,layout=name)
        motion=single(motions,layout=name)
        audit=(verified if name in ("M0","M1","M2")else here/"Audit")/(name+"_Kocaeli_XY")
        info,=rows(audit/"Summary.csv")
        assert info["layout"]==name and info["run"]==r["run"]==motion.get('run',r["run"])
        assert int(info["sampled_plate_channels"])==6 and int(info["simultaneous_shear"])==375
        assert info["errors"]=="" and int(info["unavailable_responses"])==int(info["unread_elements"])==0
        assert info["energy_balance"]==motion["energy_balance_status"]=="PASS"
        assert abs(float(info["tolerance"])-1e-7)<1e-14 and info["full_record"]=="False"
        win=single(evidence,run=r["run"])
        assert (win["archive_sha256"] or (preview and name in ("M3","M4"))) and win["model_sha256"]==info["model_sha256"]
        inp=baseline/name/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/r["run"]/"Inputs.json"
        assert sha(inp)==win["inputs_sha256"]
        c=cards[name]=json.loads(inp.read_bytes())
        assert c["records"]==cards["M0"]["records"]
        plan=c["plan"]
        assert (plan["event"],plan["orientation"],plan["duration_s"],plan["start_s"])==("Kocaeli","XY",7.5,2.125)
        assert plan["limit_state"]=="ULS" and plan["dt_s"]==.0025
        assert set(map(float,info["plate_mm"].split()))=={36.}
        assert len(c["devices"])==int(info["fvd"])
        if c["devices"]:
            dev=rows(audit/"Devices.csv")
            devices[name]={(x["tag"],x["member"],x["axis"]):x for x in dev}
            assert len(devices[name])==len(dev)==20
        cuts=rows(audit/"Pier.csv")
        assert len(cuts)==len({x["pier"]for x in cuts})==375
        for t in cuts:
            residual=float(t["V_total_kN"])-sum(float(t[k]) for k in ["V_plate_kN","V_RC_kN","V_link_kN"])
            assert abs(residual)<1e-6 and abs(residual-float(t["residual_kN"]))<1e-6
        for kind,cut in [("Max pier ratio",single(cuts,pier=r["cut"])),("Max force magnitude",max(cuts,key=lambda t:abs(float(t['V_total_kN']))))]:
            total=float(cut['V_total_kN'])
            if kind=="Max pier ratio":
                assert abs(total-float(r["total_kN"]))<1e-6 and abs(float(cut["record_s"])-float(r["peak_record_s"]))<1e-6
            shear.append(dict(layout=name,selection=kind,cut=cut["pier"],record_s=cut["record_s"],total_kN=total,
                              plate_kN=cut["V_plate_kN"],rc_kN=cut["V_RC_kN"],link_kN=cut["V_link_kN"],
                              fraction=float(cut["V_plate_kN"])/total,residual_kN=cut["residual_kN"]))
        group=[x for x in checks if x["run"]==r["run"]]
        assert len(group)==len({x['key']for x in group})
        checks_by_key={x["key"]:x for x in group}
        measured=dict(layout=name,run=r['run'],accepted=int(info['accepted_states']),snapshots=int(info['member_snapshots']),
                      screens=sum(x['role']=='Screen' for x in group),within=sum(x['role']=='Screen' and x['status']=='WITHIN'for x in group),
                      reviews=sum(x['status']=='REVIEW' for x in group),missing=sum(x['status']=='NO DATA'for x in group))
        for key in ("max_floor_edge_drift_X","max_floor_edge_drift_Y","peak_base_shear_X_kN","peak_base_shear_Y_kN","peak_roof_UX_m","peak_roof_UY_m"):
            measured[key]=float(motion[key])
        for key in ("beam_shear_torsion","column_shear","coupling_turn","wall_shear_pier","plate_shear","plate_use","beam_yield","brace_compression","damper_force","damper_stroke"):
            measured[key]=checks_by_key.get(key,{}).get("ratio","")
        assert abs(float(measured["wall_shear_pier"])-float(r["dc36"]))<1e-8
        for key in ("brace","fvd","fvd_force_kN","terminal_travel_mm","tension_ref_exceeded","compression_ref_exceeded"):
            measured[key]=info.get(key,"")
        results.append(measured)
    assert cards['M2']['devices']==cards['M4']['devices'] and cards['M2']['plan']==cards['M4']['plan']
    assert devices['M2'].keys()==devices['M4'].keys()
    linked=[]
    for tag,member,axis in sorted(devices['M2']):
        rec=dict(tag=tag,member=member,axis=axis)
        for layout in ['M2','M4']:
            v=devices[layout][tag,member,axis]
            assert v['sign_status']=='UNVERIFIED' and v['energy_sign_approved']=='False'
            rec[layout+'_force_kN']=max(abs(float(v['min_force_kN'])),abs(float(v['max_force_kN'])))
            rec[layout+'_travel_mm']=float(v['terminal_travel_mm'])
        for key in ('force_kN','travel_mm'):
            rec[key+'_change']=rec['M4_'+key]/rec['M2_'+key]-1
        linked.append(rec)
    save(new/"KocaeliComparison.csv",results)
    save(new/"Forces.csv",shear)
    save(new/"DevicePairs.csv",linked)
    print(len(results),"P36 windows",len(linked),"matched devices",len(shear),"cuts")
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]), Path(sys.argv[1]).name=="Pre43")
