"""Offline header comparison. Only the completed L5R40 M5 Kocaeli XY window.

Uses the end moments in report_tables._coupling, the diagonal equation from
Study42/Components/check42.py headers and project rc_section_design.diagonal_groups.
The separate Wall46 alternatives never modify the building.
"""
from pathlib import Path
import math
import json
import csv
import io
import hashlib
import os
import sys

if not __debug__:
    raise ValueError("Assertions required")
for k in ("MKL_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
import numpy as np
sys.path.insert(0, str(Path.cwd()))
from components.nbc105 import rc_section_design as rc
from components.nonlinear_time_history.aci_wall_shear import coupling_beam_limit

BASE = Path.cwd().parent / "outputs"
DEST = BASE / "Study46/Hinges"
JOB = "L5R40_M5_Kocaeli_XY_ULS_1"
TRIAL = BASE / "Study42/Trials/Runs" / JOB
SOURCES = []


def source(f, expected):
    with f.open("rb") as fp:
        digest = hashlib.file_digest(fp,"sha256").hexdigest()
    assert digest == expected, f
    SOURCES.append(dict(file=f.relative_to(BASE).as_posix(), bytes=f.stat().st_size, sha256=digest))
    return f


def doc(f, expected):
    return json.loads(source(f, expected).read_bytes())


def rows(f, expected):
    with source(f, expected).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(x, y, rtol=1e-10, atol=1e-9):
    np.testing.assert_allclose(np.asarray(x,dtype=float), np.asarray(y,dtype=float), rtol=rtol,atol=atol)


def signed_history(f, names):
    with f.open(encoding="utf-8-sig") as stream:
        keys = next(csv.reader(stream))
    raw = np.loadtxt(f,delimiter=",",skiprows=1)
    assert len(set(keys)) == len(keys) == 201 and raw.shape == (3161,201) and np.isfinite(raw).all()
    t = raw[:,0]
    assert t[0] == 0 and np.all(np.diff(t)>0) and np.max(np.diff(t))<=.002500001 and abs(t[-1]-7.5)<1e-9
    return t, *(raw[:,[keys.index("L"+n+suffix) for n in names]] for suffix in ("_V_kN", "_slip_m"))


def read_data():
    SOURCES.clear()
    finish = doc(TRIAL/"Finished.json","e5cf8774453a0694463fea004cf540ece2c5ea280afe955ba42c98a1d7b1b37f")
    ident = doc(TRIAL/"Identity.json",finish["identity_sha256"])
    assert ident["job"]["id"] == JOB and ident["binding"]["start_s"] == 2.125
    run = TRIAL / finish["run"]
    data = run / "NONLINEAR_RC/XY"
    completed = doc(run/"Completed.json",finish["completed_sha256"])
    gate = finish["gate"]
    assert gate == completed["summary"]["cases"][0]["completion_gate"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["accepted_states"] == 3161 and gate["time_monotonic"] and gate["accepted_channels_finite"]
    cfg = doc(run/"Nonlinear_RC_Config.json","ca59dd388e52247c090ba1c2ccd6ff007c8d498f57d717a84842be1375e1160b")
    assert cfg["coupling_beam_hinge_stiffness_factor"] == 20 and cfg["coupling_beam_hinge_pinching"] == "TESTED"
    design = doc(run/"Reinforcement_Design.json",cfg["expected_reinforcement_sha256"])
    strength = doc(run/"Coupling_Beam_Strength.json",cfg["coupling_beam_demand_sha256"])
    assert design["model_sha256"] == strength["model_data_sha256"] == ident["job"]["model_sha256"]
    assert strength["nmodes"] == strength["modal_static_solves"] == 96
    assert min(strength["effective_modal_mass_ratio"][ax] for ax in "XY") >= .9
    assert strength["geometry"] == dict(depth_m=1.5, fck_mpa=45., ln_m=2., tw_m=.6)
    assert design["steel_fy_MPa"] == 550
    mapping = rows(BASE/"Study42/Adapter/L5R40/HeaderMap.csv","4de4843e0aa1ec03127ac3ca0720cd39da1b8b2b0c20a34f38433458a31a7730")
    checks = rows(data/"Coupling_Beam_Checks.csv","e08bdaecd8e37cf8781f1de31ae79908e1d15711e0dc06054756892661b147f1")
    index = doc(data/"Member_History_Index.json","601a22073792ffebbcce10faee0d98dbb0dac8dbde6e3f89bf2e83b0cfada25f")
    g, = [r for r in index["groups"] if r["category"]=="COUPLING BEAM"]
    assert g["channels"] == ["V_kN","N_kN","V_OUT_kN","T_kNm","M_kNm","M_OUT_kNm","slip_m"]
    full = doc(data/"Full_Recorder_Index.json","d606a604d4ecfa28182ed86078a6f2224788abc8a21424ccff0f3868e00cb720")
    names = doc(data/"Wall_Coupling_Targets.json","c9a4c816cf771b0c7cdeabd6d7abaea580467032461c29d1d6ef8773cb06ce25")["hinges"]
    assert len(names)==len(set(names))==len(set(g["tags"]))==100 and names==g["members"]
    assert g["length_m"] == [2.]*100 and dict(zip(names,g["tags"],strict=True))==full["coupling_hinges"]
    assert full["samples"]==3161 and full["status"]=="COMPLETE"
    assert len(mapping)==len(checks)==len(design["coupling_beams"])==len(strength["lintels"])==100
    objects = {r["object"]:r for r in mapping}
    beams = {r["beam"]:r for r in design["coupling_beams"]}
    lintels = {r["object"]:r for r in strength["lintels"]}
    assert {r["opening"] for r in mapping} == set(beams) and len(beams)==100
    assert set(names)==set(objects)==set(lintels) and [r["beam"]for r in checks]==names
    f = source(data/"Coupling_Beam_History.csv","81a528eae1d4f709cca9078a5d392ab988b8613a4981ca9e8ca27e75f1828ffb")
    t,v,s = signed_history(f,names)
    base = rows(data/"BaseShear_RoofDisplacement_XY.csv","995327337f19ccb3d742a96247cd7c84b35e7bff9d7416b1479b986ad0ea72e1")
    check(t,[r["time_s"]for r in base],0,1e-10)
    hist = source(data/"Member_History.f32",finish["member_sha256"])
    assert hist.stat().st_size == 376*4*index["columns"]
    records = np.memmap(hist,dtype="<f4",mode="r",shape=(376,index["columns"]))
    first = g["first"] + 1
    snap = np.array(records[:,first:first+700],dtype=float).reshape(376,100,7)
    assert np.isfinite(snap).all()
    check(records[:,0], np.arange(376)*.02, 0, 5e-7)
    ix = np.searchsorted(t.astype("<f4"), records[:,0])
    assert len(set(ix)) == 376 and np.array_equal(t[ix].astype("<f4"),records[:,0])
    check(v[ix],snap[:,:,0],7e-8,1e-9)
    check(s[ix],snap[:,:,6],7e-8,1e-12)
    force = source(data/"Coupling_Beam_Peak_Force.out","9bc1d08e9652f99684ab7262512b7d8852cb0ff612383a84146f79a67964431f")
    deform = source(data/"Coupling_Beam_Peak_Deformation.out","7e28bacfca29efc71e264058e75165b7ce1d649fe60493d6d492486b6dadc088")
    f = np.loadtxt(force).reshape(3,100,12)
    h = np.loadtxt(deform).reshape(3,100,6)
    assert np.isfinite(f).all() and np.isfinite(h).all()
    check(f[0,:,:6],-f[1,:,6:])
    check(f[1,:,:6],-f[0,:,6:])
    for z in (f,h):
        check(z[2],np.maximum(abs(z[0]),abs(z[1])))
    for z,series in ((f[:,:,8],v),(h[:,:,0],s)):
        check(z[:2],[series.min(0), series.max(0)],6e-7,1e-12)
    # Midspan local spring order from member_histories. Native reactions use the opposite end.
    e = f[:,:,[8,6,7,9,10,11]]
    check(snap[:,:,:6],np.clip(snap[:,:,:6],e[0],e[1]),8e-7,1e-7)
    return names,g["tags"],objects,beams,lintels,checks,t,ix,v,s,snap,e[2],h[2,:,0]


def diagonals(v, n, m, count, db, angle, length=2.):
    a = math.radians(angle)
    area = count * math.pi * db**2 / 4
    nominal = 2 * .55 * area * math.sin(a)
    left, right = m+v*length/2, m-v*length/2
    veq = np.maximum(abs(v), 2*np.maximum(abs(left),abs(right))/length)
    check(veq,abs(v)+2*abs(m)/length)
    use = (veq/math.sin(a)+abs(n)/math.cos(a))*1000/(1.74*550*area)
    check(use,rc.diagonal_steel_mm2(veq,n,fy=550.,angle_deg=angle)/area)
    return nominal, veq, use


def candidate(level):
    """Physical dimensions align with X walls in Wall46. No assigned width or load changes."""
    width = 700 if level<=13 else 650
    depth, count, angle = (1900,14,31) if level<=12 else (1600,12,26)
    plate = 80 if level<=3 else 55 if level<=5 else 36
    db = 36
    # Conservative adjacent web face allowance = 40 cover + 20 transverse + 32 vertical.
    available = (width-plate)/2-92-db
    choices = rc.diagonal_groups(db,count,width_limit=available,depth=depth,
                                 span=2000,fck=45,fy=550,steepest=angle)
    valid = [r for r in choices if math.isclose(math.degrees(r[0]),angle) and r[1]==2]
    assert valid and valid[0][6]==50 and valid[0][8]==2
    assert valid[0][3]<=available and valid[0][5]<=math.pi*16**2/4
    clear = (3800 if level in (13,25) else 4000)-depth
    return width,depth,count,db,angle,clear


def compare():
    names,tags,objects,beams,lintels,checks,t,ix,v,s,snap,limits,slip_peak=read_data()
    out = []
    for k,name in enumerate(names):
        row, m, c = objects[name], lintels[name], checks[k]
        assert row["story"]==m["story"]==c["storey"] and row["bay"]==m["bay"]==c["bay"]
        level=int(row["story"].removeprefix("Story"))
        b=beams[row["opening"]]
        count, db=b["diagonal_bars"]
        a=b["diagonal_angle_deg"]
        check([count,db,a,b["diagonal_provided_mm2"]],[row["diagonal_count"],row["bar_mm"],row["angle_deg"],count*math.pi*db**2/4])
        V,N,O,T,M,OM,S=snap[:,k].T
        vn,veq,ratio=diagonals(V,N,M,count,db,a)
        design=.87*vn
        check([vn,vn,design,design,design,m["elastic_vu_kN"]],
              [row["hinge_nominal_kN"],c["capacity_kN"],row["design_strength_kN"],b["design_strength_kN"],m["vu_kN"],row["elastic_CQC_kN"]])
        check(m["elastic_vu_kN"]/design,row["CQC_over_design_strength"])
        peak_n,peak_m=limits[k,1],limits[k,4]
        islip=int(np.argmax(abs(s[:,k])))
        iv=int(np.argmax(abs(v[:,k])))
        maxv=abs(v[iv,k])
        turn=abs(s[islip,k])/2
        check([limits[k,0],slip_peak[k]/2,limits[k,0]/vn],[c["shear_kN"],c["hinge_rotation_rad"],c["shear_ratio"]])
        check([maxv,turn],[limits[k,0],slip_peak[k]/2],6e-7,1e-12)
        plateau=float(c["plateau_rad"])
        loss=float(c["strength_loss_rad"])
        assert 0<plateau<loss
        assert c["screen"]==("BEYOND_STRENGTH_LOSS" if turn>loss else "BEYOND_PLATEAU" if turn>plateau else "YIELDED" if maxv>=.999*vn else "NOT_YIELDED")
        p=int(ratio.argmax())
        width,depth,qty,dia,angle,clear=candidate(level)
        cvn,cveq,c_ratio=diagonals(V,N,M,qty,dia,angle)
        assert qty*dia**2>=count*db**2 and cvn>=vn
        cj=int(c_ratio.argmax())
        # Conservative independent maxima, strictly separate from any measured state.
        # Inflate rounded peak outputs by one part per million to cover output precision.
        nmax,mmax=peak_n*1.000001,peak_m*1.000001
        vb=maxv*1.000001
        _,upper_veq,upper=diagonals(vb,nmax,mmax,count,db,a)
        _,_,candidate_upper=diagonals(vb,nmax,mmax,qty,dia,angle)
        assert upper>=ratio[p] and candidate_upper>=c_ratio[cj]
        stress=upper_veq*1000/(width*depth)
        out.append(dict(object=name,tag=tags[k],opening=row["opening"],storey=level,bay=row["bay"],
            bars=count,bar_mm=db,angle_deg=a,nominal_kN=vn,design_kN=design,
            CQC_ratio=m["elastic_vu_kN"]/design,state=c["screen"],
            signed_V_kN=v[iv,k],V_record_s=t[iv]+2.125,shear_nominal_ratio=maxv/vn,
            shear_design_ratio=maxv/design,slip_mm=s[islip,k]*1000,slip_record_s=t[islip]+2.125,
            rotation_rad=turn,plateau_rad=plateau,loss_rad=loss,rotation_ratio=turn/plateau,loss_ratio=turn/loss,
            sampled_record_s=t[ix[p]]+2.125,sampled_state=ix[p],sampled_N_kN=N[p],sampled_V_kN=V[p],
            sampled_M_kNm=M[p],end_plus_kNm=M[p]+V[p],end_minus_kNm=M[p]-V[p],Veq_kN=veq[p],
            sampled_design_ratio=ratio[p],sampled_nominal_ratio=.87*ratio[p],
            native_abs_N_kN=peak_n,native_abs_M_kNm=peak_m,native_abs_T_kNm=limits[k,3],
            native_abs_Vout_kN=limits[k,2],native_abs_Mout_kNm=limits[k,5],
            upper_Veq_kN=upper_veq,upper_design_ratio=upper,
            original_ACI_V_reference=maxv*1000/(600*1500*coupling_beam_limit(45)),
            candidate_width_mm=width,candidate_depth_mm=depth,candidate_opening_mm=clear,
            candidate_bars=qty,candidate_bar_mm=dia,candidate_angle_deg=angle,
            candidate_nominal_kN=cvn,candidate_design_kN=.87*cvn,
            candidate_record_s=t[ix[cj]]+2.125,candidate_N_kN=N[cj],candidate_V_kN=V[cj],candidate_M_kNm=M[cj],
            candidate_sampled_ratio=c_ratio[cj],candidate_upper_design_ratio=candidate_upper,
            candidate_ACI_Veq_bound=stress/coupling_beam_limit(45),
            candidate_wall_stress_reference=stress/(.62*math.sqrt(45))))
    assert all(sum(r["storey"]==k for r in out)==4 for k in range(1,26))
    metrics=("CQC_ratio","shear_nominal_ratio","shear_design_ratio","rotation_ratio","loss_ratio",
             "sampled_design_ratio","sampled_nominal_ratio","upper_design_ratio","original_ACI_V_reference",
             "candidate_sampled_ratio","candidate_upper_design_ratio","candidate_ACI_Veq_bound",
             "candidate_wall_stress_reference")
    summary=dict(job=JOB,beams=len(out),states=len(t),samples=len(ix),
                 yielded=sum(r["state"]=="YIELDED"for r in out),peak_abs_V_kN=max(abs(r["signed_V_kN"])for r in out),
                 peak_abs_slip_mm=max(abs(r["slip_mm"])for r in out),peak_rotation_rad=max(r["rotation_rad"]for r in out),
                 max_V_rounding_kN=np.max(abs(v[ix]-snap[:,:,0])),max_slip_rounding_m=np.max(abs(s[ix]-snap[:,:,6])))
    for metric in metrics:
        worst=max(out,key=lambda r:r[metric])
        summary[metric]=worst[metric]
        summary[metric+"_object"]=worst["object"]
        summary[metric+"_above"]=sum(r[metric]>1 for r in out)
    return out,[summary]


def write(name,rows,verify):
    f=DEST/name
    stream=io.StringIO(newline="")
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    payload=stream.getvalue().encode("utf8")
    if verify or f.exists():
        assert f.read_bytes()==payload,name
    else:
        with f.open("xb") as fp:
            fp.write(payload)


if __name__=="__main__":
    if sys.argv[1:] not in ([],["--check"]):
        raise SystemExit("headers46.py [--check]")
    out,summary=compare()
    assert DEST==DEST.resolve()
    if not sys.argv[1:]:
        DEST.mkdir(parents=True,exist_ok=True)
    for name,table in (("Header.csv",out),("HeaderSummary.csv",summary),("HeaderSources.csv",SOURCES)):
        write(name,table,bool(sys.argv[1:]))
    print(summary[0])
