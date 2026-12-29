"""Study 44. Read archived M6 P36 Loma Prieta YX windows only. No engine import.
Run from outputs/Study44/Response with Python 3.11+, psutil and NumPy.
Default compares outputs. --emit adds missing CSVs here, never overwrites.
Study26/Axial/axial26.py supplies the sampled plate interaction convention.
The RC references reproduce components/nonlinear_time_history/composite_shear.py
and components/nbc105/annex_a_rc_detailing.py. They confer no composite capacity.
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv, io, json, sys, hashlib, math, os
import psutil
if not __debug__:
    raise RuntimeError("Assertions required")
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import numpy as np

here = Path(__file__).resolve().parent
out = here.parents[1]
base = out / "Depth650_4000/Cases/M6"
held = out / "Study21/Held/YX"
tables = defaultdict(list)
seen = {}
def source(path):
    if path not in seen:
        with path.open("rb") as f:
            seen[path] = hashlib.file_digest(f,"sha256").hexdigest()
    return seen[path]

def doc(p):
    source(p)
    return json.loads(p.read_bytes())

def rows(p):
    source(p)
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def close(a,b,rel=1e-8):
    assert math.isclose(float(a),float(b),rel_tol=rel,abs_tol=1e-10), (a,b)

def add(table,**fields):
    tables[table].append(dict(beam_EA=ea,**fields))

identity = doc(held/"Identity.json")
assert identity["changed_parameters"] == ["beam_axial_stiffness_ratio"] and not identity["preflight_only"]
assert identity["orientation"] == "YX" and identity["layout"] == "M6"
assert source(base/"OpenSees_Complete_Model_Data_V118.json") == identity["model_sha256"]
assert source(base/"OpenSees_Complete_Model_Config_V118.json") == identity["config_sha256"]
old = base/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/identity["source"]
new, = held.glob("M6_Loma-Prieta_YX_ULS_*")
runs = (old,new)
A,B = [doc(x/"Inputs.json") for x in runs]
assert B == dict(A,plan=dict(A["plan"],beam_axial=1.0))
assert A["plan"]["beam_axial"] == 1e-5 and A["layout"] == "M6" and len(A["devices"]) == 40
assert A["model_sha256"] == identity["model_sha256"] and A["config_sha256"] == identity["config_sha256"]
cfg = "Nonlinear_RC_Config.json"
C,D = [doc(x/cfg) for x in runs]
paths = {"output_dir","live_control_folder","wall_boundary_manifest","reinforcement_design"}
assert {k for k in C.keys()|D.keys() if C.get(k)!=D.get(k)} - paths == {"beam_axial_stiffness_ratio"}
for f in ("Reinforcement_Design.json","Wall_Boundary_Zones.json",
          "NONLINEAR_RC/YX/OpenSees_Bidirectional_Input_Commands.json","NONLINEAR_RC/YX/Designed_Reinforcement_In_Model.json"):
    assert source(old/f) == source(new/f)
start, duration = 4.355,7.5
assert (identity["start_s"],identity["duration_s"],identity["dt_s"]) == (start,duration,0.0025)
assert (A["plan"]["start_s"],A["plan"]["duration_s"],A["plan"]["orientation"]) == (start,duration,"YX")
assert A["plan"]["event"]=="Loma Prieta" and A["plan"]["peak_window"] and A["plan"]["peak_part"]==1
records = {v["component"]:v for v in A["records"]}
assert set(records)=={"A","B"} and len(A["records"])==2

def motion():
    cmd = doc(d/"OpenSees_Bidirectional_Input_Commands.json")
    assert cmd["orientation"]=="YX" and cmd["common_pair_scale_dimensionless"]==conf["scale"]==1
    assert cmd["simultaneous_two_horizontal_inputs"] and not cmd["vertical_dof_3_used"]
    path = d/"Base_Motion_Audit.csv"
    source(path)
    with path.open(encoding="utf-8-sig") as stream:
        assert stream.readline().split(",")[:3]==["time_s","ground_X_m_s2","ground_Y_m_s2"]
    values=np.loadtxt(path,skiprows=1,delimiter=",",usecols=(0,1,2))
    clock = values[:,0]
    assert len(clock)==states and clock[0]==0 and np.all(np.diff(clock)>0)
    close(clock[-1],duration)
    compare=np.array([float(q["time_s"])for q in rows(d/"BaseShear_RoofDisplacement_YX.csv")])
    np.testing.assert_allclose(clock,compare,rtol=0,atol=1e-10)
    for i,(axis,comp,c) in enumerate(zip("XY","BA",cmd["commands"],strict=True),1):
        assert (c["dof"],c["global_axis"],c["source_component"],c["source_units"])==(i,axis,comp,"g")
        assert c["path_dt_s"]==records[comp]["dt"]==.005 and c["path_factor_m_s2"]==9.81
        f=Path(c["source_path"])
        assert f==Path(conf["y_path" if axis=="X" else "x_path"]) and source(f)==records[comp]["source_sha256"]
        raw=np.loadtxt(f,skiprows=5,usecols=(0,1))
        assert raw[0,0]==0 and raw[-1,0]>=start+duration
        np.testing.assert_allclose(np.diff(raw[:,0]),.005,rtol=0,atol=1e-12)
        expected=9.81*np.interp(start+clock,raw[:,0],raw[:,1])
        err=np.max(abs(expected-values[:,i]))
        assert err<1e-9
        p=np.argmax(abs(values[:,i]))
        add("Motion",run=run.name,scope="ULS matched diagnostic window",orientation="YX",axis=axis,
            component=comp,file=f.name,sha256=source(f),source_dt_s=.005,pair_scale=1,conversion_m_s2_per_g=9.81,
            start_s=start,end_s=start+duration,accepted_states=states,max_abs_error_m_s2=err,
            peak_abs_m_s2=abs(values[p,i]),peak_record_s=round(start+clock[p],9))
    return clock

def rc_check(w,force):
    """Existing net RC comparison at the largest sampled residual with constant link force."""
    length,t=w["length_mm"],w["net_mm"]
    dia,spacing=w["horizontal_bars"]
    supplied=math.pi*dia**2/2
    fck=w["fck_MPa"]
    limit=.62*math.sqrt(fck)
    demand=stress=None
    state="LINK_UNRESOLVED"
    if force is not None:
        depth=.8*length
        stress=force*1000/(t*depth)
        pt=100*w["vertical_steel_mm2"]/(length*t)
        beta=max(.8*fck/(6.89*pt),1)
        tc=.85*math.sqrt(.8*fck)*(math.sqrt(1+5*beta)-1)/(6*beta)
        if stress>=limit:
            state="AT_OR_ABOVE_STRESS_REFERENCE"
        else:
            demand=max(.0025*t*spacing,(force*1000-tc*t*depth)/(.87*550*(depth/spacing)))
            state="ABOVE_BAR_REFERENCE" if demand>supplied else "WITHIN_RC_REFERENCE"
    return dict(net_RC_mm=t,RC_peak_stress_MPa=stress,RC_reference_MPa=limit,spacing_mm=spacing,
                RC_required_mm2=demand,RC_provided_mm2=supplied,RC_sample_status=state)

def histories():
    idx=doc(d/"Member_History_Index.json")
    assert idx["data"]=="Member_History.f32" and idx["number"].startswith("float32, little endian")
    assert idx["step_s"]==.02 and idx["units"]=="kN, m, rad, s"
    file=d/idx["data"]
    source(file)
    mat=np.memmap(file,mode="r",dtype="<f4").reshape(-1,idx["columns"])
    assert len(mat)==376 and np.array_equal(mat[:,0],(np.arange(376)*.02).astype("<f4"))
    assert np.max(abs(clock[np.searchsorted(clock,mat[:,0].astype(float)-1e-6)]-mat[:,0]))<1e-6
    blocks={}
    first=1
    for g in idx["groups"]:
        count=len(g["members"])
        ch=g["channels"]
        assert g["first"]==first-1 and len(ch)==len(set(ch)) and g["category"] not in blocks
        last=first+count*len(ch)
        block=mat[:,first:last].reshape(len(mat),count,len(ch))
        assert np.isfinite(block).all()
        blocks[g["category"]]=(g,block)
        first=last
    assert first==idx["columns"]
    return blocks,mat

def wall_response():
    sections=doc(d/"Wall_Pier_Section_Forces.json")
    assert sections["samples"]==states and sections["through_s"]==duration
    cuts={f"{q['pier']}@{q['z_m']:g}":q for q in sections["cuts"]}
    design=doc(run/"Reinforcement_Design.json")
    assert design["model_sha256"]==identity["model_sha256"] and design["steel_fy_MPa"]==550
    walls={x["pier"]:x for x in design["walls"]}
    group,data=blocks["PIER"]
    assert len(cuts)==len(sections["cuts"])==len(group["members"])==375 and set(cuts)==set(group["members"])
    assert len(walls)==len(design["walls"])==225 and {x["pier"]for x in cuts.values()}==set(walls)
    assert group["channels"]==["V_kN","N_kN","M_kNm","V_OUT_kN","M_OUT_kNm","T_kNm",
                                 "V_PLATE_kN","N_PLATE_kN","M_PLATE_kNm","V_OUT_PLATE_kN","M_OUT_PLATE_kNm","T_PLATE_kNm"]
    checks=rows(d/"Wall_Shear_ACI_Checks.csv")
    piers={q["member"]:q for q in checks if q["scope"]=="PIER"}
    floors=[q for q in checks if q["scope"]=="STOREY"]
    assert len(checks)==275 and set(piers)==set(walls) and len(floors)==50 and all(q["decides"]=="plate"for q in checks)
    old_piers=rows(d/"Wall_Pier_Checks.csv")
    planes=rows(d/"Wall_Plane_Checks.csv")
    assert len(old_piers)==225 and {q["pier"]for q in old_piers}==set(walls)
    assert len(planes)==len({v["plane"]for v in planes})==125
    assert all((not v["steel_needed_mm2"])==(v["screen"]=="STRESS_ABOVE_LIMIT") for v in old_piers)
    store=d/"Storey_Forces_History.csv"
    source(store)
    with store.open(encoding="utf-8-sig")as stream:
        names=next(csv.reader(stream))
    keys=[f"S{q['storey']}_walls_V{q['member'].split()[1]}_kN" for q in floors]
    assert set(keys)=={f"S{i}_walls_V{ax}_kN"for i in range(1,26)for ax in "XY"}
    fs=np.loadtxt(store,delimiter=",",skiprows=1,usecols=[0]+[names.index(k)for k in keys])
    np.testing.assert_allclose(fs[:,0],clock,rtol=0,atol=1e-9)
    for k,q in enumerate(floors,1):
        capacity=sum(w["plate_shear_kN"]for name,w in walls.items()
                     if piers[name]["storey"]==q["storey"] and name[0]==q["member"].split()[1])
        close(q["use"],1.3*max(abs(fs[:,k]))/capacity)
    results=[]
    peaks=defaultdict(float)
    for i,tag in enumerate(group["members"]):
        cut=cuts[tag]
        key=cut["pier"]
        w=walls[key]
        assert (w["plate_mm"],w["thickness_mm"],w["net_mm"],w["fck_MPa"])==(36,600,564,45)
        L=w["length_mm"]
        cap=.9*.6*345*36*L/1000
        close(w["plate_shear_kN"],cap)
        total,V,N,M=data[:,i,[0,6,7,8]].astype(float).T
        for key1,x in zip(("shear_kN","plate_shear_kN","plate_vertical_kN","plate_moment_kNm"),(total,V,N,M)):
            lo,hi=np.array(cut[key1],dtype="<f4")
            assert lo<=x.min()<=x.max()<=hi
        whole=max(map(abs,cut["shear_kN"]))
        plate=max(map(abs,cut["plate_shear_kN"]))
        score=1.3*whole/cap
        peaks[key]=max(peaks[key],score)
        # Same-state samples. A variable link leaves Vtotal - Vplate unresolved.
        link_min,link_max=cut["link_shear_kN"]
        assert math.isfinite(link_min) and math.isfinite(link_max) and link_min<=link_max
        fixed=(link_min==link_max)
        residual=total-V
        rcpeak=max(abs(residual-link_min)) if fixed else None
        pt,pp=np.argmax(abs(total)),np.argmax(abs(V))
        at_peak=(np.float32(cut["peak_shear_time_s"])==matrix[pt,0] and np.float32(whole)==abs(total[pt]))
        # Sampled in-plane Study26 comparison. No independent extrema combined.
        reduced=.9*345*np.sqrt(np.maximum(1-3*(V*1000/(.9*345*36*L))**2,1e-9))
        score_nm=np.maximum((N*1000/(reduced*36*L))**2+abs(M)*1e6/(reduced*36*L**2/4),abs(V)/cap)
        p=np.argmax(score_nm)
        rec=lambda n:round(start+float(matrix[n,0]),6)
        result=dict(cut=tag,storey=piers[key]["storey"],plate_mm=36,length_mm=L,plate_Fy_MPa=345,
            plate_strength_kN=cap,all_step_peak_total_abs_kN=whole,all_step_peak_record_s=round(start+cut["peak_shear_time_s"],9),
            pier_screen=score,all_step_plate_abs_kN=plate,all_step_plate_shear_ratio=plate/cap,
            sampled_plate_abs_kN=abs(V[pp]),plate_peak_sample_record_s=rec(pp),total_at_plate_peak_kN=total[pp],
            sampled_total_kN=total[pt],sample_record_s=rec(pt),matches_all_step_peak=bool(at_peak),
            plate_at_total_sample_kN=V[pt],residual_at_total_sample_kN=residual[pt],
            link_kN=link_min if fixed else None,RC_at_total_sample_kN=residual[pt]-link_min if fixed else None,
            RC_sample_max_abs_kN=rcpeak,**rc_check(w,rcpeak),sampled_NMV_reference=score_nm[p],NMV_record_s=rec(p),
            NMV_N_kN=N[p],NMV_M_kNm=M[p],NMV_V_kN=V[p])
        results.append(result)
        add("Cuts",**result)
    for key,v in peaks.items():
        close(piers[key]["use"],v)
    for p in old_piers:
        close(float(p["stress_MPa"])/float(p["stress_limit_MPa"]),p["stress_ratio"])
    highest=lambda seq,key:max(seq,key=lambda v:float(v[key]))
    loc=highest(results,"pier_screen")
    stor=highest(floors,"use")
    combined=highest(results,"sampled_NMV_reference")
    all_shear=highest(results,"all_step_plate_shear_ratio")
    sampled=highest(results,"sampled_plate_abs_kN")
    exceeded=[v["cut"] for v in results if v["sampled_NMV_reference"]>1]
    types=Counter(v["RC_sample_status"] for v in results)
    add("Walls",storey_rows=len(floors),max_storey=stor["storey"],direction=stor["member"],storey_ratio=stor["use"],
        piers=len(piers),max_pier_cut=loc["cut"],pier_ratio=loc["pier_screen"],pier_and_storey_exceed=sum(float(v["use"])>1 for v in checks),
        all_step_plate_shear_max_ratio=all_shear["all_step_plate_shear_ratio"],max_ratio_cut=all_shear["cut"],
        all_step_peak_plate_kN=max(x["all_step_plate_abs_kN"] for x in results),
        sampled_peak_plate_kN=sampled["sampled_plate_abs_kN"],sampled_peak_cut=sampled["cut"],
        sampled_peak_record_s=sampled["plate_peak_sample_record_s"],sampled_NMV_ref=combined["sampled_NMV_reference"],
        ref_location=combined["cut"],ref_record_s=combined["NMV_record_s"],ref_over_cuts=len(exceeded),
        ref_over_piers=len({k.split("@")[0]for k in exceeded}),solid_RC_pier_ref_max=highest(old_piers,"stress_ratio")["stress_ratio"],
        solid_RC_plane_ref_max=highest(planes,"stress_ratio")["stress_ratio"],
        solid_RC_stress_above_piers=sum(float(v["stress_ratio"])>1 for v in old_piers),
        solid_RC_stress_above_planes=sum(float(v["stress_ratio"])>1 for v in planes),
        solid_RC_area_blank_piers=sum(not v["steel_needed_mm2"] for v in old_piers),
        sampled_RC_link_unresolved=types["LINK_UNRESOLVED"],sampled_RC_stress_at_or_above=types["AT_OR_ABOVE_STRESS_REFERENCE"],
        sampled_RC_bars_above=types["ABOVE_BAR_REFERENCE"],sampled_RC_within=types["WITHIN_RC_REFERENCE"],
        sampled_peak_matches_all_step=sum(v["matches_all_step_peak"] for v in results),
        limitation="Horizontal bar area omitted outside the RC stress range. Variable link forces prevent a concrete-only split. Sampled references only.")

def material_response():
    report=doc(d/"Designed_Reinforcement_In_Model.json")
    assert report["design_sha256"]==source(run/"Reinforcement_Design.json")
    assert report["wall_shells"]==report["wall_shells_with_steel_plate"]==len(report["wall_plate_m_by_shell"])==3200
    assert set(report["wall_plate_m_by_shell"].values())=={.036}
    layouts={q["section_tag"]:q for q in report["layouts"] if "section_tag" in q}
    yield_eps=report["steel_fy_MPa"]/report["steel_E_MPa"]
    assert report["steel_fy_MPa"]==550
    member=rows(d/"Member_States.csv")
    tab={int(q["element"]):q for q in member}
    samples=rows(d/"Material_States.csv")
    samp={int(q["element"]):q for q in samples}
    assert len(member)==len(tab)==len(samples)==len(samp)==6950 and set(samp)==set(tab)
    native=full["native"]
    shear=strut=None
    for category in ("BEAM","COLUMN","WALL"):
        group,series=blocks[category]
        tags=group["tags"]
        assert len(tags)==len(set(tags)) and set(tags)=={k for k,v in tab.items() if v["category"]==category}
        assert all(samp[t]["category"]==category and samp[t]["member"]==tab[t]["member"] for t in tags)
        strain=defaultdict(dict)
        def gather(key,rec,z):
            assert set(rec["tags"])<=set(tags)
            for tag,val in zip(rec["tags"],z,strict=True):
                vals=strain[key].setdefault(tag,[])
                vals.append(float(val))
        for rec in native:
            filename=rec["file"]
            if not filename.startswith(category.title()+"_Peak_"):
                continue
            if category=="WALL":
                if "_Panel_Strain_" not in filename and "_Panel_Strut" not in filename:
                    continue
            elif not any(k in filename for k in ("_Bar_","_Cover_","_Core_")):
                continue
            file=d/filename
            source(file)
            env=np.loadtxt(file).reshape(3,len(rec["tags"]),len(rec["channels"]))
            assert np.isfinite(env).all() and np.allclose(env[2],np.maximum(abs(env[0]),abs(env[1])))
            channels=rec["channels"]
            if "concrete_strain" in channels:
                gather("strut",rec,env[0,:,channels.index("concrete_strain")])
            elif "strain_vertical" in channels:
                gather("low",rec,env[0,:,channels.index("strain_vertical")])
                gather("high",rec,env[1,:,channels.index("strain_vertical")])
                gather("gamma",rec,env[2,:,channels.index("strain_shear")])
            elif "bar_strain" in channels:
                gather("low",rec,env[0,:,channels.index("bar_strain")])
                gather("high",rec,env[1,:,channels.index("bar_strain")])
            else:
                key="core" if "core_strain" in channels else "cover"
                gather(key,rec,env[0,:,channels.index(key+"_strain")])
        def envelope(k):
            count=(10 if k=="strut" else 5) if category=="WALL" else 8
            assert set(strain[k])==set(tags) and all(len(z)==count for z in strain[k].values())
            return (np.max if k in ("gamma","high")else np.min)([strain[k][t]for t in tags],axis=1)
        low,high=envelope("low"),envelope("high")
        ratio=np.maximum(-low,high)/yield_eps
        peak=tags[int(ratio.argmax())]
        for col,data in (("yield_ratio",ratio),("compression_strain",low),("tension_strain",high)):
            np.testing.assert_allclose([float(tab[t][col])for t in tags],data,rtol=1e-5,atol=1e-10)
        cover_min=at_strength=lost=core=crushed=None
        if category!="WALL":
            limits=[layouts[report["frame_section"][str(t-full["frame_tag_base"])]]for t in tags]
            cover=envelope("cover")
            cap=np.array([v["eps_cover_lost"]for v in limits])
            cover_min=cover.min()
            at_strength=sum(-cover>=np.array([v["eps_c0"]for v in limits]))
            lost=sum(-cover>=cap)
            core_ratio=-envelope("core")/np.array([v["eps_cu"]for v in limits])
            core=core_ratio.max()
            crushed=sum(core_ratio>=1)
            for i in np.flatnonzero((-cover>=cap)|(core_ratio>=1)|((category=="COLUMN")&(ratio>=1))):
                tag=tags[i]
                q=tab[tag]
                t=samp[tag]["COVER_LOST_s"]
                x=series[:,i,:]
                y,z=np.array(limits[i]["fibre_points_m"]["COVER"],dtype=np.float32)
                def col(k):
                    return x[:,group["channels"].index(k)]
                sampled=np.minimum(*[col("EPS_"+end)-(z*abs(col("KY_"+end))+y*abs(col("KZ_"+end))) for end in "IJ"])
                close(sampled.min(),samp[tag]["cover_compression_strain"],1e-5)
                reached=np.flatnonzero(-sampled>=cap[i])
                assert bool(t)==bool(reached.size)
                if t:
                    close(t,matrix[reached[0],0],1e-6)
                add("Flags",family=category,storey=q["storey"],member=q["member"],element=tag,
                    native_cover_min=cover[i],loss_limit_abs=cap[i],native_cover_lost=bool(-cover[i]>=cap[i]),
                    sampled_cover_min=sampled.min(),first_loss_sample_record_s=round(start+float(t),6)if t else None,
                    native_core_ratio=core_ratio[i],bar_first_yield_ref=ratio[i],sample_status=samp[tag]["state"])
        else:
            shear=envelope("gamma").max()
            strut=envelope("strut").min()
        tally=lambda key:sum(bool(samp[t][key+"_s"])for t in tags)
        add("Material",family=category,elements=len(tags),native_strain_source="5 vertical panels" if category=="WALL" else "8 corner bars",
            native_min_strain=low.min(),native_max_strain=high.max(),native_first_yield_ref=ratio.max(),
            native_yield_ref_count=sum(ratio>=1),governing_floor=tab[peak]["storey"],member=tab[peak]["member"],element=peak,
            native_cover_min=cover_min,native_cover_at_strength=at_strength,native_cover_lost=lost,
            native_frame_core_ratio=core,native_frame_core_crushed=crushed,wall_native_abs_gamma=shear,
            wall_native_strut_min=strut,sampled_cracked=tally("CRACKED"),sampled_cover_at_strength=tally("COVER_AT_STRENGTH"),
            sampled_steel_yielded=tally("STEEL_YIELDED"),sampled_cover_lost=tally("COVER_LOST"),
            sampled_core_at_strength=tally("CORE_AT_STRENGTH"),sampled_core_crushed=tally("CORE_CRUSHED"))

for run,ea,conf,key in zip(runs,(1e-5,1.),(C,D),("baseline","trial")):
    assert source(run/cfg)==identity[key] and conf["beam_axial_stiffness_ratio"]==ea
    d=run/"NONLINEAR_RC/YX"
    completed=doc(run/"Completed.json")
    case,=completed["summary"]["cases"]
    assert completed["status"]=="NONLINEAR_RC_PROCESS_FINISHED" and case==doc(d/"Case_Summary.json")
    assert case["model_sha256"]==identity["model_sha256"] and case["status"]=="COMPLETED_TRUNCATED_TRIAL"
    assert (case["pair_id"],case["orientation"],case["record_start_s"],case["limit_state"])==("Loma Prieta","YX",start,"ULS")
    diag=case["diagnostics"]
    gate=doc(d/"Accepted_History_Completion_Gate.json")
    assert gate==case["completion_gate"] and gate["accepted_channels_finite"] and gate["time_monotonic"]
    assert gate["status"]=="TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["achieved_time_s"]==duration and gate["max_accepted_step_s"]<=.0025000001
    assert diag["accepted_test_tolerance"]==1e-7 and diag["final_relaxed_tolerance"] is None and not diag.get("relaxed_tolerance_steps")
    states=gate["accepted_states"]
    assert states==diag["accepted_steps"]+1
    inventory=doc(d/"Nonlinear_Member_Inventory.json")
    assert not inventory["problems"] and inventory["status"]=="ALL_NONLINEAR_AND_CONFINED"
    assert inventory["beam_axial"]["ratio"]==ea and inventory["beam_axial"]["released_beams"]==(3300 if ea<1 else 0)
    full=doc(d/"Full_Recorder_Index.json")
    assert full["samples"]==states and full["through_s"]==duration and full["status"]=="COMPLETE"
    assert not full["unavailable_responses"] and not full["unread_elements"]
    clock=motion()
    blocks,matrix=histories()
    count={k:len(v[0]["members"])for k,v in blocks.items()}
    assert count=={"BEAM":3300,"COLUMN":450,"WALL":3200,"COUPLING BEAM":100,"BRACE":72,"PIER":375}
    fvd=doc(d/"Supplemental_FVD_Installation.json")["devices"]
    assert Counter(v["storey"]for v in fvd)=={13:20,25:20}
    assert len({v["tag"]for v in fvd})==40 and all(v["parameters"]["Cd"]==5200 and v["parameters"]["alpha"]==.4 for v in fvd)
    add("Coverage",run=run.name,model_sha256=case["model_sha256"],gate=gate["status"],record_duration_s=gate["full_record_duration_s"],
        window_s=duration,steps=states-1,bisections=diag["bisections"],tolerance=diag["accepted_test_tolerance"],relaxed=False,
        period_1_s=case["periods_inspected_s"][0],damping=case["inherent_damping_ratio"],alphaM=case["rayleigh_alphaM"],
        betaKcomm=case["rayleigh_betaKcomm"],history_rows=len(matrix),sample_dt_s=.02,columns=matrix.shape[1],
        beam_channels=len(blocks["BEAM"][0]["channels"]),beam_segments=count["BEAM"],column_segments=count["COLUMN"],
        wall_shells=count["WALL"],cuts=count["PIER"],signed_plate_channels=6,coupling_beams=count["COUPLING BEAM"],
        brace_segments=count["BRACE"],FVD_legs=len(fvd),Cd=5200,alpha=.4,recorder_status=full["status"])
    wall_response()
    material_response()
    del matrix,blocks
for f,digest in seen.items():
    bucket=next((q.name for q in runs if q in f.parents),"COMMON")
    tables["Sources"].append(dict(run=bucket,file=f.name,bytes=f.stat().st_size,sha256=digest))
assert len({(v["run"],v["file"])for v in tables["Sources"]})==len(seen)
assert set(tables)=={"Sources","Motion","Coverage","Walls","Material","Flags","Cuts"}
assert sys.argv[1:] in ([],["--emit"])
writes={}
for name,report_rows in tables.items():
    file=here/(name+"YX.csv")
    text=io.StringIO(newline="")
    writer=csv.DictWriter(text,fieldnames=list(report_rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(report_rows)
    content=text.getvalue()
    assert not any(v in content for v in (":/","\\","/home/","/Users/"))
    if file.exists():
        assert file.read_bytes()==content.encode("utf8"), file.name
    else:
        assert sys.argv[1:]==["--emit"], file.name
        writes[file]=content
    print(file.name,len(report_rows))
for file,content in writes.items():
    with file.open("x",encoding="utf8",newline="")as stream:
        stream.write(content)
