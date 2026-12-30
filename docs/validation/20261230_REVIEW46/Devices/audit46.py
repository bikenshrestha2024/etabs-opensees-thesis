"""Read-only FVD audit of the Review 45 baseline. Run from the main repository with -B."""
from pathlib import Path
import os,sys,hashlib,json,csv,io,math,gzip,shutil,collections
import psutil
if not __debug__:
    raise RuntimeError("Enable Python assertions")
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
sys.dont_write_bytecode=True
if os.name=="nt": psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
import numpy as np
ROOT=Path.cwd().resolve()
OUT=ROOT.parent/"outputs"
BASE=ROOT/"REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_45"
HERE=Path(__file__).resolve().parent
MATRIX=OUT/"Study42/Trials/Matrix.json"
CASES=OUT/"Depth650_4000/Cases"
SYMS={"M2":20,"M4":20,"M6":40}
CD=5200.
K=362478.46104403114
ALPHA=.4
RATING=3000.
TRAVEL=125.
sources={}

def sha(f):
    with f.open("rb") as s:return hashlib.file_digest(s,"sha256").hexdigest()

def source(f,expected=None):
    if f not in sources:
        relative=f.relative_to(ROOT.parent)
        sources[f]=dict(path=relative.as_posix(),bytes=f.stat().st_size,sha256=sha(f))
    if expected:
        assert sources[f]["sha256"]==expected, f
    return f

def read(f):
    return json.loads(source(f).read_bytes())

def rows(f):
    with source(f).open(encoding="utf-8-sig",newline="") as s:
        yield from csv.DictReader(s)

def close(x,y,rtol=1e-8,atol=1e-7):
    np.testing.assert_allclose(x,y,rtol=rtol,atol=atol,equal_nan=False)

def pack(data):
    assert data
    buf=io.StringIO(newline="")
    w=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    return buf.getvalue().encode()

def write(f,records):
    data=pack(records)
    if f.suffix==".gz":
        data=gzip.compress(data,mtime=0,compresslevel=6)
    if f.exists():
        assert f.read_bytes()==data, f"Existing evidence differs: {f}"
    else:
        with f.open("xb") as s:s.write(data)

def sizing(force,terminal):
    assert math.isfinite(force) and math.isfinite(terminal)
    return abs(force)*1.15*1.30**ALPHA,abs(terminal)*1300+10

def inventory(devices,layout):
    assert layout in SYMS
    dev={d["tag"]:d for d in devices}
    assert len(dev)==len(devices)==SYMS[layout]
    assert len(set(d["source_frame"] for d in devices))==len(dev)
    expect={(13,"X"):8,(13,"Y"):12}
    if layout=="M6":expect.update({(25,"X"):8,(25,"Y"):12})
    assert collections.Counter((d["storey"],d["axis"])for d in devices)==expect
    assert all(d["kind"]=="FVD" and d["cd_factor"]==1. and d["nominal_cd"]==CD and
               d["parameters"]==dict(Cd=CD,K=K,alpha=ALPHA) for d in devices)
    return dev

def capture(records,t,dev):
    assert len(t)>1 and t[0]==0 and np.isfinite(t).all() and np.all(np.diff(t)>0)
    tags=sorted(dev)
    ix={tag:i for i,tag in enumerate(tags)}
    a=np.full((len(t),len(tags),3),np.nan)
    seen=collections.Counter()
    for r in records:
        tag=int(r["element_tag"])
        assert tag in dev and dev[tag]["source_frame"]==r["source_frame"]
        assert r["device_kind"]=="FVD" and r["force_response_type"]=="basicForce"
        assert r["qualification"]=="DEMAND_ONLY" and r["sign_convention"]=="UNVERIFIED"
        i=seen[tag]
        assert i<len(t) and abs(float(r["time_s"])-t[i])<=1.e-10
        a[i,ix[tag]]=[float(r[k])for k in ("signed_force_kN","relative_displacement_m","relative_velocity_m_s")]
        seen[tag]+=1
    assert set(dev)==set(seen) and set(seen.values())=={len(t)} and np.isfinite(a).all()
    return a.transpose(2,0,1)

def mechanics(t,f,u,v):
    dt=np.diff(t)[:,None]
    def trap(x):return .5*(x[1:]+x[:-1])*dt
    w=np.cumsum(.5*(f[1:]+f[:-1])*np.diff(u,axis=0),axis=0)
    wv=trap(f*v).sum(axis=0)
    dash=np.sign(f)*(abs(f)/CD)**(1/ALPHA)
    wd=trap(f*dash).sum(axis=0)
    spring=(f[-1]**2-f[0]**2)/(2*K)
    reconstructed=np.cumsum(trap(dash),axis=0)+(f[1:]-f[:1])/K
    relative=u[1:]-u[:1]
    pos=1000*abs(reconstructed-relative).max(axis=0)
    neg=1000*abs(-reconstructed-relative).max(axis=0)
    return w,wv,wd,spring,w[-1]-wd-spring,pos,neg

def read_device(r,review):
    if psutil.virtual_memory().available<4.25*2**30 or shutil.disk_usage(OUT).free<18*2**30:
        raise RuntimeError("Defer until resources are available")
    layout,axis=r["layout"],r["direction"]
    parent=CASES/layout/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    d=parent/r["run"]
    assert d.resolve().parent==parent.resolve()
    done=read(d/"Completed.json")
    assert done["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
    h=d/"NONLINEAR_RC"/axis
    inp=read(source(d/"Inputs.json",r["inputs_sha256"]))
    p=inp["plan"]
    cfg=read(d/"Nonlinear_RC_Config.json")
    assert (inp["layout"],p["event"],p["orientation"],str(p["peak_part"]))==(layout,r["earthquake"],axis,r["part"])
    assert p["limit_state"]=="ULS" and p["peak_window"] and p["beam_axial"]==1.e-5 and p["dt_s"]==.0025
    assert p["tolerance"]==cfg["convergence_tolerance"]==1.e-7 and cfg["final_relaxed_tolerance"] is None
    g=read(h/"Accepted_History_Completion_Gate.json")
    summary=read(h/"Case_Summary.json")
    diag=summary["diagnostics"]
    assert summary in done["summary"]["cases"] and summary["completion_gate"]==g
    assert diag["accepted_test_tolerance"]==1.e-7 and not diag.get("relaxed_tolerance_steps")
    assert g["status"]=="TRUNCATED_DIAGNOSTIC" and g["time_monotonic"] and g["accepted_channels_finite"]
    assert not g["full_record_completed"] and summary["energy_balance_status"]=="PASS"
    assert inp["model_sha256"]==r["model_sha256"]==summary["model_sha256"]==done["model_sha256"]
    iso=h.parent/"isolated_model"
    core=read(source(iso/"OpenSees_Complete_Model_Config_V118.json",inp["config_sha256"]))["core_trial"]
    assert core["wall_plate_mm"]==36 and core.get("plate_schedule_mm",[36]*25)==[36]*25
    model=read(source(iso/"OpenSees_Complete_Model_Data_V118.json",r["model_sha256"]))
    native=read(h/"Full_Recorder_Index.json")
    assert native["status"]=="COMPLETE" and not native["unread_elements"] and not native["unavailable_responses"]
    install=read(h/"Supplemental_FVD_Installation.json")
    assert cfg["supplemental_fvd"]==dict(devices=inp["devices"],host_policy="REPLACE")
    assert install["devices"]==inp["devices"] and install["host_policy"]=="REPLACE" and install["installed_before_gravity"]
    dev=inventory(inp["devices"],layout)
    tags=sorted(dev)
    assert tags==sorted(native["devices"])
    br={str(fr["object"]):(i,fr) for i,fr in enumerate(model["frames"],native["frame_tag_base"])if fr["category"]=="BRACE"}
    expected={br[a["source_frame"]][0] for a in dev.values()}
    assert sorted(expected)==sorted(install["removed_host_element_tags"])==sorted(summary["final_frame_actions"]["unavailable_frame_tags"])
    remain=read(h/"Buckling_Braces.json")["braces"]
    assert {i for i,fr in br.values()}-expected=={a["tag"]for a in remain}
    assert len(remain)=={"M2":0,"M4":36,"M6":72}[layout]
    axes={}
    for tag,b in dev.items():
        i,j=b["node_i"],b["node_j"]
        assert i in br[b["source_frame"]][1]["nodes"]
        x,y,z=(np.asarray(model["nodes"][str(j)])-model["nodes"][str(i)])
        along,other=(x,y) if b["axis"]=="X" else (y,x)
        close([abs(along),other,z],[3.,0.,3.8])
        axes.setdefault(j,[]).append((tag,b["axis"],b["storey"],along))
    assert len(axes)*2==len(dev)
    for pair in axes.values():
        a,b=pair
        assert a[1:3]==b[1:3] and a[3]*b[3]<0
    clock=h/f"BaseShear_RoofDisplacement_{axis}.csv"
    t=np.array([float(x["time_s"])for x in rows(clock)])
    assert len(t)==g["accepted_states"]==diag["accepted_steps"]+1==native["samples"]
    close(t[-1],g["achieved_time_s"]);close(t[-1],p["duration_s"])
    assert np.diff(t).max()<=p["dt_s"]+1.e-8
    f,u,v=capture(rows(h/"Device_Accepted_Step_History.csv"),t,dev)
    w,wv,wd,spring,resid,pos,neg=mechanics(t,f,u,v)
    reports=sorted(rows(h/"Device_Demand_Summary.csv"),key=lambda x:int(x["element_tag"]))
    assert [int(x["element_tag"])for x in reports]==tags
    assert all(int(x["samples"])==len(t) and x["energy_sign_approved"]=="False" and
               x["source_frame"]==dev[k]["source_frame"] for k,x in zip(tags,reports))
    for col,val in (("peak_force_kN",abs(f).max(axis=0)),("peak_velocity_m_s",abs(v).max(axis=0)),
                    ("peak_displacement_m",abs(u).max(axis=0)),("signed_force_velocity_work_kNm",wv),
                    ("signed_force_displacement_work_kNm",w[-1]),("maxwell_spring_energy_change_kNm",spring),
                    ("maxwell_dashpot_energy_estimate_kNm",wd),("maxwell_energy_residual_kNm",wv-wd-spring)):
        close(val,[float(x[col])for x in reports])
    ledger=[]
    for file,key in (("Energy_Balance.csv","device_kJ"),("Energy_By_Member_Kind.csv","Dampers_kJ")):
        records=list(rows(h/file))
        close(t,[float(y["time_s"]) for y in records])
        error=abs(np.r_[0.,w.sum(axis=1)]-[float(y[key])for y in records])
        close(error,0.)
        ledger.append(error.max())
    close(w[-1].sum(),read(h/"Energy_Balance.json")["final"]["device_kJ"])
    members=sorted((x for x in rows(h/"Member_Energy.csv")if x["kind"]=="Dampers"),key=lambda y:int(y["element"]))
    assert [int(x["element"])for x in members]==tags
    close(w[-1],[float(x["energy_kJ"])for x in members],rtol=6.e-7)
    devices=[]
    common=dict(layout=layout,earthquake=r["earthquake"],direction=axis,part=r["part"],run=r["run"])
    for j,tag in enumerate(tags):
        b=dev[tag]
        i,k,l=[abs(a[:,j]).argmax() for a in (f,u,v)]
        force,travel=sizing(f[i,j],u[k,j])
        devices.append(dict(**common,storey=b["storey"],axis=b["axis"],bay=b["bay"],tag=tag,host=b["source_frame"],
            node_i=b["node_i"],node_j=b["node_j"],states=len(t),Cd=CD,alpha=ALPHA,K_kN_m=K,
            signed_force_kN=f[i,j],force_record_s=p["start_s"]+t[i],terminal_at_force_mm=u[i,j]*1000,
            signed_terminal_mm=u[k,j]*1000,terminal_record_s=p["start_s"]+t[k],force_at_terminal_kN=f[k,j],
            signed_speed_m_s=v[l,j],speed_record_s=p["start_s"]+t[l],design_force_kN=force,design_terminal_mm=travel,
            force_ratio=force/RATING,terminal_ratio=travel/TRAVEL,margin_status="OVER" if force>RATING or travel>TRAVEL else "WITHIN",
            Fdu_kJ=w[-1,j],Fvdt_kJ=wv[j],dashpot_est_kJ=wd[j],spring_change_kJ=spring[j],residual_kJ=resid[j],
            velocity_work_residual_kJ=wv[j]-wd[j]-spring[j],
            positive_sign_error_mm=pos[j],negative_sign_error_mm=neg[j],sign="UNVERIFIED",piston_stroke="NO DATA"))
    totals=aggregate(devices)
    check={x["key"]:x for x in review if x["run"]==r["run"] and x["member"]=="FVD"}
    for mode,key in (("force","damper_force"),("terminal","damper_stroke")):
        ref=check[key]
        close(totals[mode+"_ratio"],float(ref["ratio"]))
        assert int(ref["object"].split()[0])==totals[mode+"_tag"]
        if ref["time_s"]:close(float(ref["time_s"]),totals[mode+"_record_s"],atol=1.e-5)
    return devices,dict(**common,**totals,states=len(t),duration_s=t[-1],max_ledger_error_kJ=max(ledger),
                        model_sha256=r["model_sha256"],inputs_sha256=r["inputs_sha256"])

def aggregate(group):
    assert group
    hard=max(group,key=lambda x:x["force_ratio"])
    far=max(group,key=lambda x:x["terminal_ratio"])
    return dict(windows=len({x["run"]for x in group}),device_windows=len(group),
                unique_legs=len({(x["layout"],x["tag"])for x in group}),rows=sum(x["states"]for x in group),
                margins_over=sum(x["margin_status"]=="OVER"for x in group),
                force_ratio=hard["force_ratio"],design_force_kN=hard["design_force_kN"],raw_force_kN=abs(hard["signed_force_kN"]),
                force_tag=hard["tag"],force_storey=hard["storey"],force_record_s=hard["force_record_s"],force_run=hard["run"],
                terminal_ratio=far["terminal_ratio"],design_terminal_mm=far["design_terminal_mm"],raw_terminal_mm=abs(far["signed_terminal_mm"]),
                terminal_tag=far["tag"],terminal_storey=far["storey"],terminal_record_s=far["terminal_record_s"],terminal_run=far["run"],
                signed_terminal_work_kJ=sum(x["Fdu_kJ"] for x in group),max_work_difference_kJ=max(abs(x["Fdu_kJ"]-x["Fvdt_kJ"])for x in group),
                max_abs_residual_kJ=max(abs(x["residual_kJ"])for x in group),
                max_positive_sign_error_mm=max(x["positive_sign_error_mm"]for x in group),
                opposite_sign_fits_better=sum(x["positive_sign_error_mm"]>=x["negative_sign_error_mm"]for x in group),
                sign="UNVERIFIED",piston_stroke="NO DATA",scope="P36 truncated diagnostics only")

def main():
    assert HERE==OUT/"Study46/Devices"
    source(BASE/"Windows.csv","8e655ad466fb173a1134bbdccc1c73c3618f0da749fd7feb8231266a2cf83227")
    source(BASE/"ReviewChecks.csv","90f331ee4a6b27f56274602c66885431970f6a8675525ad9cbdc57a1f457fa0d")
    source(MATRIX,"067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea")
    for f in ("components/sections/damper_sizing.py","components/sections/devices.py","components/nonlinear_time_history/device_recording.py",
              "tools/kobe_recovery/diagonal_rating.py","tools/kobe_recovery/inverted_design.py"):
        source(ROOT/f)
    source(Path(__file__).resolve())
    inventory_rows=list(rows(BASE/"Windows.csv"))
    review=list(rows(BASE/"ReviewChecks.csv"))
    plans=read(MATRIX)
    assert len(plans)==133 and len(inventory_rows)==48
    key=lambda r:(r["layout"],r["earthquake"],r["direction"],int(r["part"]))
    scheduled={(r["layout"],r["plan"]["event"],r["plan"]["orientation"],r["plan"]["peak_part"]) for r in plans}
    found={key(r):r for r in inventory_rows}
    assert len(scheduled)==len(plans) and len(found)==len(inventory_rows) and found.keys()<=scheduled
    coverage=[]
    for layout,event,axis,part in sorted(scheduled):
        r=found.get((layout,event,axis,part))
        status=("ABSENT" if layout not in SYMS else "REVIEWED" if r else "NO P36 RESULT")
        coverage.append(dict(layout=layout,earthquake=event,direction=axis,part=part,
                    expected_devices=SYMS.get(layout,0),p36_review=status,p36_run=r["run"]if r else "",
                    L5_demand="OUTSIDE REVIEW" if layout in SYMS else "ABSENT"))
    legs=[]; windows=[]
    for r in sorted((x for x in inventory_rows if x["layout"]in SYMS),key=key):
        print("Reading",r["run"],flush=True)
        devices,total=read_device(r,review)
        legs.extend(devices)
        windows.append(total)
    assert len(windows)==20 and len(legs)==len({(x["run"],x["tag"])for x in legs})==520
    assert sum(x["states"]for x in legs)==1282460
    levels=[];summary=[]
    for layout in SYMS:
        selected=[x for x in legs if x["layout"]==layout]
        summary.append(dict(layout=layout,**aggregate(selected)))
        for level in sorted(set(x["storey"]for x in selected)):
            levels.append(dict(layout=layout,storey=level,**aggregate([x for x in selected if x["storey"]==level])))
    summary.append(dict(layout="All",**aggregate(legs)))
    for name,table in [("Summary.csv",summary),("Windows.csv",windows),("Levels.csv",levels),
                      ("Devices.csv.gz",legs),("Coverage.csv",coverage),("Sources.csv",list(sources.values()))]:
        write(HERE/name,table)
    print(len(sources),"sources verified",summary[-1])

if __name__=="__main__":
    main()

