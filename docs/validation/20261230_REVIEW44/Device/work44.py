"""M6 P36 Loma Prieta YX beam axial sensitivity. Offline and read only for all inputs.

Python 3.12, psutil, numpy. Run python -B work44.py [outputs_root].
By default the source root is two directories above this script's folder.
Existing CSVs are byte-verified. Different results are never overwritten.
FVD terminal work is a signed recorder consistency check. The native device
sign and local axes remain unverified. No strength or qualification decision.
"""
from collections import Counter
from pathlib import Path
import csv, hashlib, io, json, math, os, sys
import psutil
if not __debug__:
    raise RuntimeError("Run with assertions enabled")
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
if os.name=="nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE="M6_Loma-Prieta_YX_ULS_1798410015055772200_29596"
TRIAL="M6_Loma-Prieta_YX_ULS_1798502609250507800_16356"
def read(p):return json.loads(p.read_bytes())
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def records(p):
    with p.open(encoding="utf-8-sig",newline="") as f:yield from csv.DictReader(f)
def close(a,b):
    np.testing.assert_allclose(a,b,atol=1e-8,rtol=1e-10,equal_nan=False)
def diff(x,y):
    return {k for k in x.keys()|y.keys() if k not in x or k not in y or x[k]!=y[k]}
def render(data):
    f=io.StringIO(newline="")
    w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator="\n")
    w.writeheader();w.writerows(data)
    return f.getvalue().encode("utf8")

def inspect(d,ea,key,identity):
    if psutil.virtual_memory().available < 2*2**30:raise RuntimeError("Defer audit until memory is available")
    h=d/"NONLINEAR_RC/YX"
    iso=h.parent/"isolated_model"
    inputs=read(d/"Inputs.json")
    cfg=read(d/"Nonlinear_RC_Config.json")
    summary=read(h/"Case_Summary.json")
    gate=read(h/"Accepted_History_Completion_Gate.json")
    done=read(d/"Completed.json")
    plan=inputs["plan"]
    assert done["status"]=="NONLINEAR_RC_PROCESS_FINISHED" and summary in done["summary"]["cases"]
    assert summary["completion_gate"]==gate and gate["status"]=="TRUNCATED_DIAGNOSTIC"
    assert gate["time_monotonic"] and gate["accepted_channels_finite"] and not gate["full_record_completed"]
    assert inputs["layout"]==identity["layout"]=="M6"
    assert (plan["event"],plan["orientation"],plan["limit_state"])==("Loma Prieta","YX","ULS")
    assert all(plan[k]==identity[k] for k in ("event","orientation","start_s","duration_s","dt_s","tolerance"))
    assert (plan["start_s"],plan["duration_s"],plan["dt_s"],plan["tolerance"])==(4.355,7.5,.0025,1e-7)
    assert digest(d/"Nonlinear_RC_Config.json")==identity[key]
    assert plan["beam_axial"]==cfg["beam_axial_stiffness_ratio"]==ea
    assert [r["component"] for r in inputs["records"]]==["B","A"]
    diag=summary["diagnostics"]
    assert diag["accepted_test_tolerance"]==1e-7 and diag["final_relaxed_tolerance"] is None
    assert not diag.get("relaxed_tolerance_steps")
    inv=read(h/"Nonlinear_Member_Inventory.json")["beam_axial"]
    assert inv["beams"]==3300 and inv["ratio"]==ea and inv["released_beams"]==(0 if ea==1 else 3300)
    model_file=iso/"OpenSees_Complete_Model_Data_V118.json"
    cfg_file=iso/"OpenSees_Complete_Model_Config_V118.json"
    assert digest(model_file)==inputs["model_sha256"]==identity["model_sha256"]==summary["model_sha256"]
    assert digest(cfg_file)==inputs["config_sha256"]==identity["config_sha256"]
    wall=read(cfg_file)["core_trial"]
    assert wall["wall_plate_mm"]==36 and wall.get("plate_schedule_mm",[36]*25)==[36]*25
    frames=read(model_file)["frames"]
    assert Counter(t["category"]for t in frames)==Counter(BEAM=3300,COLUMN=450,BRACE=112)
    ix=read(h/"Full_Recorder_Index.json")
    assert ix["status"]=="COMPLETE" and not ix["unread_elements"] and not ix["unavailable_responses"]
    assert ix["frame_tag_base"]==100001
    tags={i:e for i,e in enumerate(frames,100001)}
    br={i:str(e["object"]) for i,e in tags.items() if e["category"]=="BRACE"}
    installation=read(h/"Supplemental_FVD_Installation.json")
    assert installation["installed_before_gravity"] and installation["host_policy"]=="REPLACE"
    assert installation["devices"]==inputs["devices"]
    dev={b["tag"]:b for b in inputs["devices"]}
    order=sorted(dev)
    assert len(dev)==len(inputs["devices"])==identity["fvd_count"]==40
    assert order==sorted(ix["devices"])
    assert Counter(b["storey"] for b in dev.values())==Counter({13:20,25:20})
    assert all(b["parameters"]==dict(Cd=5200,K=362478.46104403114,alpha=.4) and b["cd_factor"]==1 for b in dev.values())
    hosts={b["source_frame"]for b in dev.values()}
    removed={v:t for t,v in br.items()if v in hosts}
    assert set(removed)==hosts and len(hosts)==40
    assert all(b["node_i"] in tags[removed[b["source_frame"]]]["nodes"] for b in dev.values())
    retained={t:name for t,name in br.items()if name not in hosts}
    buckling=read(h/"Buckling_Braces.json")["braces"]
    assert len(retained)==len(buckling)==72 and retained=={b["tag"]:str(b["source"])for b in buckling}
    final=summary["final_frame_actions"]
    missing=sorted(final["unavailable_frame_tags"])
    assert missing==sorted(removed.values())==sorted(installation["removed_host_element_tags"])
    expected=set(tags)-set(missing)
    assert len(expected)==final["recorded_frame_count"]==3822
    ends={(t,k) for t in expected for k in ("I","J")}
    table=h/"Concurrent_Final_Frame_Actions.csv"
    assert digest(table)==summary["response_artifacts_sha256"][table.name]
    for row in records(table):
        ends.remove((int(row["element_tag"]),row["end"]))
        assert float(row["time_s"])==final["time_s"]==gate["achieved_time_s"]==7.5
        assert all(math.isfinite(float(row[c])) for c in ("N_kN","Vy_kN","Vz_kN","T_kNm","My_kNm","Mz_kNm"))
    assert not ends
    t=np.array([float(r["time_s"])for r in records(h/"BaseShear_RoofDisplacement_YX.csv")])
    n=len(t)
    assert gate["accepted_states"]==ix["samples"]==diag["accepted_steps"]+1==n
    dt=np.diff(t)
    assert t[0]==0 and t[-1]==7.5 and 0<dt.min()<=dt.max()<=.002500001
    pos={tag:i for i,tag in enumerate(order)}
    x=np.full((n,40,3),np.nan)
    seen=Counter()
    for row in records(h/"Device_Accepted_Step_History.csv"):
        tag=int(row["element_tag"]);i=seen[tag];seen[tag]+=1
        assert row["source_frame"]==dev[tag]["source_frame"] and row["device_kind"]==dev[tag]["kind"]=="FVD"
        assert row["force_response_type"]=="basicForce" and row["sign_convention"]=="UNVERIFIED"
        assert row["qualification"]=="DEMAND_ONLY" and abs(float(row["time_s"])-t[i])<=1e-12
        x[i,pos[tag]]=[float(row[k])for k in ("signed_force_kN","relative_displacement_m","relative_velocity_m_s")]
    assert np.isfinite(x).all() and set(seen.values())=={n}
    f,u,v=x.transpose(2,0,1)
    # Terminal line integral and time integral use the actual adaptive clock.
    def integral(power):
        return np.sum(.5*(power[1:]+power[:-1])*dt[:,None],axis=0)
    work=np.cumsum(.5*(f[1:]+f[:-1])*np.diff(u,axis=0),axis=0)
    w=work[-1];wv=integral(f*v)
    # Gap-free Maxwell sensitivity only. A negative instantaneous terminal
    # power need not mean reversed sign, since the series spring returns work.
    viscous=np.sign(f)*(abs(f)/5200)**(1/.4)
    wd=integral(f*viscous)
    spring=(f[-1]**2-f[0]**2)/(2*362478.46104403114)
    residual=w-wd-spring
    reconstructed=np.cumsum(.5*(viscous[1:]+viscous[:-1])*dt[:,None],axis=0)+(f[1:]-f[:1])/362478.46104403114
    motion_error=np.max(abs(reconstructed-(u[1:]-u[:1])),axis=0)*1000
    maxima=np.max(abs(x),axis=0)
    reports=sorted(records(h/"Device_Demand_Summary.csv"),key=lambda r:int(r["element_tag"]))
    assert [int(r["element_tag"])for r in reports]==order
    assert all(int(r["samples"])==n and r["energy_sign_approved"]=="False" for r in reports)
    for field,vals in (("signed_force_displacement_work_kNm",w),("signed_force_velocity_work_kNm",wv),
                       ("peak_force_kN",maxima[:,0]),("peak_displacement_m",maxima[:,1]),("peak_velocity_m_s",maxima[:,2])):
        close(vals,[float(r[field])for r in reports])
    errors=[]
    for file,field in (("Energy_Balance.csv","device_kJ"),("Energy_By_Member_Kind.csv","Dampers_kJ")):
        saved=list(records(h/file))
        close(t,[float(r["time_s"])for r in saved])
        actual=[float(r[field])for r in saved]
        err=np.r_[0,work.sum(axis=1)]-actual
        close(err,0)
        errors.append(float(abs(err).max()))
    energy=read(h/"Energy_Balance.json")
    close(w.sum(),energy["final"]["device_kJ"])
    saved=sorted((r for r in records(h/"Member_Energy.csv") if r["kind"]=="Dampers"),key=lambda r:int(r["element"]))
    assert [int(r["element"])for r in saved]==order
    rounded=np.array([float(r["energy_kJ"])for r in saved])
    np.testing.assert_allclose(w,rounded,rtol=6e-7,atol=1e-7)
    devices=[]
    for j,tag in enumerate(order):
        b=dev[tag];host=b["source_frame"]
        row=dict(beam_EA_factor=ea,tag=tag,host=host,replaced_tag=removed[host],storey=b["storey"],axis=b["axis"],
                 node_i=b["node_i"],node_j=b["node_j"],states=n,sign="UNVERIFIED",min_force_kN=f[:,j].min(),max_force_kN=f[:,j].max())
        for label,values,scale in (("force_kN",f,1),("terminal_mm",u,1000),("speed_m_s",v,1)):
            step=abs(values[:,j]).argmax()
            row["signed_at_peak_"+label]=values[step,j]*scale
            row[label+"_record_s"]=plan["start_s"]+t[step]
        row.update(Fdu_kJ=w[j],Fvdt_kJ=wv[j],native_member_kJ=rounded[j],dashpot_est_kJ=wd[j],
            spring_change_kJ=spring[j],residual_kJ=residual[j],reconstruction_max_error_mm=motion_error[j])
        devices.append(row)
    total=dict(model="P36",layout="M6",event="Loma Prieta",orientation="YX",start_s=plan["start_s"],
        end_s=plan["start_s"]+t[-1],beam_EA_factor=ea,states=n,accepted_steps=n-1,
        FVDs=len(dev),replaced_host_tags=len(missing),unexplained_missing_tags=0,retained_braces=len(retained),
        terminal_frames=len(expected),terminal_ends=2*len(expected),Fdu_kJ=w.sum(),Fvdt_kJ=wv.sum(),
        min_member_Fdu_kJ=w.min(),dashpot_est_kJ=wd.sum(),spring_change_kJ=spring.sum(),residual_kJ=residual.sum(),
        reconstruction_max_error_mm=motion_error.max(),all_step_balance_max_diff_kJ=errors[0],
        all_step_damper_sum_max_diff_kJ=errors[1],rounded_member_max_diff_kJ=abs(w-rounded).max(),
        global_max_relative_error=energy["max_relative_error"],sign="UNVERIFIED",scope="Truncated diagnostic, terminal demand only")
    for z in (13,25):
        parts=[r for r in devices if r["storey"]==z]
        total[f"storey{z}_Fdu_kJ"]=sum(r["Fdu_kJ"]for r in parts)
    for field in ("force_kN","terminal_mm","speed_m_s"):
        col="signed_at_peak_"+field
        peak=max(devices,key=lambda r:abs(r[col]))
        total[col]=peak[col]
        total[field+"_tag"]=peak["tag"]
        total[field+"_record_s"]=peak[field+"_record_s"]
    for name in ("max_floor_edge_drift_X","max_floor_edge_drift_Y","peak_base_shear_X_kN","peak_base_shear_Y_kN"):
        total[name]=summary[name]
    files=[d/"Inputs.json",d/"Completed.json",d/"Nonlinear_RC_Config.json",model_file,cfg_file,table]
    files+=[d/name for name in ("Coupling_Beam_Strength.json","Wall_Boundary_Zones.json","Reinforcement_Design.json")]
    files+=[h/name for name in ("Full_Recorder_Index.json","Nonlinear_Member_Inventory.json","Supplemental_FVD_Installation.json",
        "Buckling_Braces.json","Case_Summary.json","Accepted_History_Completion_Gate.json","BaseShear_RoofDisplacement_YX.csv",
        "Device_Accepted_Step_History.csv","Device_Demand_Summary.csv","Energy_Balance.csv","Energy_Balance.json",
        "Energy_By_Member_Kind.csv","Member_Energy.csv")]
    hashes=[dict(beam_EA_factor=ea,run=d.name,file=f.name,bytes=f.stat().st_size,sha256=digest(f))for f in files]
    return total,devices,hashes,inputs,cfg

def main(out):
    test=out/"Study21/Held/YX"/TRIAL
    source=out/"Depth650_4000/Cases/M6/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/SOURCE
    ident=test.parent/"Identity.json"
    pin=read(ident)
    assert pin["source"]==SOURCE and pin["ratios"]==[1e-5,1.] and pin["changed_parameters"]==["beam_axial_stiffness_ratio"]
    a,ad,ah,ai,ac=inspect(source,1e-5,"baseline",pin)
    b,bd,bh,bi,bc=inspect(test,1.,"trial",pin)
    assert diff(ai,bi)=={"plan"} and diff(ai["plan"],bi["plan"])=={"beam_axial"}
    assert diff(ac,bc)=={"beam_axial_stiffness_ratio","output_dir","live_control_folder","wall_boundary_manifest","reinforcement_design"}
    for field in ("Coupling_Beam_Strength.json","Wall_Boundary_Zones.json","Reinforcement_Design.json"):
        assert digest(source/field)==digest(test/field)
    for aa,bb in zip(ad,bd,strict=True):
        assert all(aa[q]==bb[q]for q in ("tag","host","replaced_tag","node_i","node_j","storey","axis"))
    ah.append(dict(beam_EA_factor="pair",run="both",file=ident.name,bytes=ident.stat().st_size,sha256=digest(ident)))
    data={HERE/name:render(group)for name,group in (("Aggregate.csv",[a,b]),("Devices.csv",ad+bd),("Evidence.csv",ah+bh))}
    for path,content in data.items():
        if path.exists() and path.read_bytes()!=content:raise ValueError("Prior output differs: "+path.name)
    for path,content in data.items():
        if not path.exists():
            with path.open("xb")as fp:fp.write(content)
        print(path.name,len(content),"bytes",digest(path)[:12])

if __name__=="__main__":
    if len(sys.argv)>2:raise SystemExit("usage: work44.py [outputs_root]")
    main(Path(sys.argv[1]) if len(sys.argv)==2 else HERE.parent.parent)
