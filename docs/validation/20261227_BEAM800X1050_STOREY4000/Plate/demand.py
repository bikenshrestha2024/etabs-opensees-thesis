"""Verify direct wall actions, paired diagonal force bounds and projected contact.

Run 'demand.py --models' for a geometry-only check or 'demand.py' after all
four signed loading sets are available. Add --jambs after seated wall sizing.
No global analysis, assignment change or alternate reaction path occurs here.
"""
import argparse,csv,hashlib,json,math,sys
from collections import defaultdict
from plate_check import transfer,strip_rows,capped
from mass import here,ref,source,layouts,profile,wall,read,save,H,X,mapping,np
from components.nbc105 import reinforcement_design as rd
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
from components.nbc105.linear_foundation_combinations import WALL_ACTIONS

def sha(path):
    with path.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()

def identity(layout,folder):
    model=folder/source
    assert mapping(model,False)==mapping(ref/"U800"/layout/source,True)
    cfg=json.loads((folder/"OpenSees_Complete_Model_Config_V118.json").read_bytes())
    c=cfg["connection_weights"]
    assert c["layout"]==layout and c["storey_height_m"]==4.00 and c["beam_depth_m"]==1.05
    assert cfg["roof_trial"]["reinforcement_trial_MPa"]==550
    assert c["studs"]==[[r["pier"],int(r["node"]),float(r["net_kN"])]for r in read(here/"NodeMass.csv")]
    assert math.isclose(sum(s[2]for s in c["studs"]),c["studs_kN"])
    d=json.loads(model.read_bytes())
    assert all((q["physical_width_m"],q["physical_depth_m"])==(.8,1.05)
               for q in d["frames"]if q["category"]=="BEAM")
    assert all(math.isclose(q["length"],4.00)for q in d["frames"]if q["category"]=="COLUMN")
    for p in read(here/"Mass.csv"):
        coords=[(d["nodes"][str(n)],f)for key,n,f in c["studs"]if key==p["pier"]]
        for axis in (0 if p["pier"].startswith("X") else 1,2):
            target=float(p["net_kN"])*float(p["XYZ"[axis]+"_m"])
            assert math.isclose(sum(x[axis]*f for x,f in coords),target,abs_tol=1e-6)
    return sha(model)

def extract(layout,folder,digest):
    folders=rd.design_folders(folder,digest)
    assert len(folders)==49
    sources=[]
    meta=dict(layout=layout,model_sha256=digest)
    for name,d in folders.items():
        r=json.loads((d/FOUNDATION_RECEIPT).read_bytes())
        assert r["model_sha256"]==digest and r["coupling_beam_basis"]=="TBI"
        assert r["wall_concrete"]=="BESIDE_PLATE" and len(r["physical_supports"])==32
        sources.append(dict(**meta,case=name,wall_sha256=sha(d/WALL_ACTIONS)))
    a=rd.Actions(folders)
    demand=np.abs(a.wall_g)+np.abs(a.wall_e)
    assert demand.shape==(25,475,2,6)and np.isfinite(demand).all()
    beams=[];piers={}
    masses={r["pier"]:r for r in read(here/"Mass.csv")}
    for j,item in enumerate(a.walls):
        name=item["member"]
        L=float(item["length_m"])
        hi=float(item["z_high_m"])
        lo=float(item["z_low_m"])
        assert item["material"]=="M45" and float(item["thickness_m"])==.6
        f=demand[:,j]
        if item["kind"]=="COUPLING_BEAM":
            level=round(hi/4.00)
            assert L==2 and math.isclose(hi-lo,1.5,abs_tol=1e-6) and math.isclose(hi,4.00*level,abs_tol=1e-6)
            V,N=rd.diagonal_forces(f,L)
            for variant in ("original","R96"):
                cage=profile(level,variant)
                theta=cage["angle_deg"]
                need=rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=theta)
                i,b=np.unravel_index(need.argmax(),need.shape)
                def envelope(angle):
                    return float(rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=angle).max()/cage["As_mm2"])
                # Bound the adverse change of slope at the SAME forces. Each component
                # varies convexly between 0 and 90 degrees, hence so does the envelope.
                tolerance=""
                rise=""
                if need.max()<=cage["As_mm2"]:
                    lo_angle,hi_angle=1.e-6,theta
                    for _ in range(42):
                        mid=(lo_angle+hi_angle)/2
                        if envelope(mid)>1:lo_angle=mid
                        else:hi_angle=mid
                    tolerance=theta-hi_angle
                    rise=1000*(math.tan(math.radians(theta))-math.tan(math.radians(hi_angle)))
                beams.append(dict(**meta,beam=name,variant=variant,floor=level,case=a.names[i],face=b,
                    V_kN=f[i,b,1],M_kNm=f[i,b,4],V_or_2M_over_L_kN=V[i,b],N_kN=N[i,b],
                    peak_V_out_kN=f[:,:,2].max(),peak_T_kNm=f[:,:,3].max(),peak_M_out_kNm=f[:,:,5].max(),
                    gross_E_shear_MPa=np.abs(a.wall_e[:,j,:,1]).max()/900,angle_deg=theta,
                    bar_diameter_mm=cage["db_mm"],bars_each=cage["bars_per_diagonal"],
                    required_mm2=need[i,b],provided_mm2=cage["As_mm2"],
                    use_minus_0p1_deg=envelope(theta-.1),adverse_angle_to_unity_deg=tolerance,
                    half_span_rise_to_unity_mm=rise,
                    use=need[i,b]/cage["As_mm2"],status="HOLD"))
        else:
            assert item["kind"]=="PIER" and name in masses
            k=int(masses[name]["floor"])
            assert math.isclose(L*1000,float(masses[name]["width_mm"]),abs_tol=1e-4)
            i,b=np.unravel_index(f[:,:,1].argmax(),f[:,:,1].shape)
            if name not in piers or piers[name]["V_kN"]<f[i,b,1]:
                piers[name]=dict(**meta,pier=name,floor=k,case=a.names[i],face=b,cut=item["cut"],
                    width_mm=round(L*1000),V_kN=f[i,b,1],N_bound_kN=f[i,b,0],M_bound_kNm=f[i,b,4],
                    all_shear_web_index=f[i,b,1]/(.9*.6*.345*36*L*1000),status="HOLD")
    assert len(beams)==200 and set(masses)==set(piers)
    assert {r["beam"]for r in beams}=={r["beam"]for r in read(here/"Seats.csv")}
    print(layout,"peak original and R96",[(max(r["use"]for r in beams if r["variant"]==v),
          sum(r["use"]>1 for r in beams if r["variant"]==v))for v in ("original","R96")],flush=True)
    return {"Headers":beams,"Piers":list(piers.values()),"Sources":sources}

def contact(piers):
    audit={r["pier"]:r for r in read(here/"GridAudit.csv")}
    load={r["pier"]:r for r in read(here/"Transfer.csv") if r["mode"]=="exchange"}
    assert len(load)==len(audit)==225
    checks=[]
    for r in piers:
        g=audit[r["pier"]]
        ctrl=load[r["pier"]]
        w,h=int(g["width_mm"]),int(g["height_mm"])
        V=r["V_kN"]
        ratio=V/float(ctrl["expected_steel_kN"])
        shank=transfer.Q*float(ctrl["elastic_index"])*ratio
        req=shank*1000/(.45*45*19)
        row=dict(**r,peak_shank_kN=shank,shear_use=shank/transfer.Q,remaining_steel_tension_kN=transfer.T*
                 max(0,1-(shank/transfer.Q)**(5/3))**.6,required_contact_mm=req,
                 effective_50pct_use=req/75,effective_75pct_use=req/112.5,effective_100pct_use=req/150,
                 elastic_slip_mm=float(ctrl["envelope_max_slip_mm"])*ratio)
        z,n=strip_rows(w,h,g)
        cap=min(transfer.Q,.45*45*19*75/1000)
        row["group_50pct_use"]=V/(cap*sum(n))
        trial=[capped(w,h,z,n,e,K,"exchange",0,cap,V/w)for e in (.5,.7)for K in (25,100,400)]if row["group_50pct_use"]<1 else []
        row.update(ideal_slip_50pct_mm=max((t["required_slip_mm"]for t in trial),default=""),
                    saturated_50pct=max((t["saturated"]for t in trial),default=""),
                    residual_kN=max((t["residual_kN"]for t in trial),default=""))
        checks.append(row)
    return checks

def openings(digests):
    steel=read(here.parent/"Build/PierSizing.csv")
    by=defaultdict(list)
    for r in steel:
        assert digests[r["layout"]]==r["model_sha256"] and float(r["rebar_MPa"])==550
        assert float(r["plate_mm"])==36 and float(r["net_mm"])==564
        by[r["pier"]].append(r)
    assert len(by)==225 and all({r["layout"]for r in rows}==set(digests) for rows in by.values())
    results=[]
    for seat in read(here/"Seats.csv"):
        k=int(seat["floor"])
        line,_,span=seat["beam"].split("_")
        edge=int(seat["station_mm"])
        extents=("6-8","10-14")if span=="gap8-10"else("10-14","16-18")
        keys=[f"{line}_Z{(k-1)*H/1000:g}-{(k*H-1500)/1000:g}_X{a}"for a in extents]
        target=keys[0 if edge in (8000,14000)else 1]
        adjacent=by[keys[0]]+by[keys[1]]
        def interrupted(length,field):
            values=[]
            for r in adjacent:
                db,p=json.loads(r[field])
                # Two curtains, half assigned to each edge of the opening.
                values.append(math.ceil(length/p)*wall.area(db))
            return max(values)
        def ordinary(r):
            db,p=json.loads(r["horizontal_bars"])
            return 1500*wall.area(db)/p
        def end(r):
            n,d=json.loads(r["end_bars"]or"[0,0]")
            return n*wall.area(d)
        v=interrupted(2000,"web_bars")
        h=interrupted(X,"horizontal_bars")
        nominal=float(by[target][0]["length_mm"])*.2
        Vneed=max(end(r)for r in by[target])+v
        # Upper and lower interruptions share a header, one half per edge per two faces.
        Hneed=max(ordinary(r)for r in adjacent)+h
        n=math.ceil(Hneed/wall.area(28))
        count=17 if k<=10 or k>=18 else 16
        pitch=(1500-2*40-28)/(max(2,n)-1)
        results.append(dict(beam=seat["beam"],pier=target,station_mm=edge,floor=k,variant=seat["variant"],
                 height_open_mm=X,H_interrupted_edge_mm2=h,V_interrupted_edge_mm2=v,
                 V_total_need_mm2=Vneed,V_nominal_pct=100*Vneed/(600*nominal),
                 V_zone_at_4pct_mm=Vneed/(.04*600),H_need_per_face_mm2=Hneed,
                 D28_required_per_face=n,existing_D28_per_face=count,existing_use=Hneed/(count*wall.area(28)),
                 single_layer_pitch_mm=pitch,clear_spacing_mm=pitch-28,develop_at_40db_mm=1120,
                 face_stack_margin_mm=seat["face_strip_remaining_mm"],status="HOLD"))
    assert len(results)==400
    save("Anchorage",results)

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--models",action="store_true")
    cli.add_argument("--jambs",action="store_true")
    cli.add_argument("--folder",default="Cases",choices=("Preview","Cases"))
    cli.add_argument("--layout",choices=layouts)
    a=cli.parse_args()
    if not __debug__:raise ValueError("Assertions required")
    if a.folder!="Cases":assert a.models
    digests={};out=defaultdict(list)
    for name in (layouts if a.layout is None else [a.layout]):
        case=here.parent/a.folder/name
        digest=identity(name,case)
        print(name,digest,"model verified",flush=True)
        digests[name]=digest
        if a.models or a.jambs:continue
        for table,rows in extract(name,case,digest).items():out[table].extend(rows)
    if a.models:return
    if a.jambs:
        assert a.layout is None
        openings(digests)
        return
    out["Contact"]=contact(out["Piers"])
    prefix=(a.layout+"_")if a.layout else ""
    for k,rows in out.items():
        save(prefix+k,rows)
    for key in ("all_shear_web_index","shear_use","effective_50pct_use","effective_75pct_use"):
        print(key,max(r[key]for r in out["Contact"]),sum(r[key]>1 for r in out["Contact"]))
if __name__=="__main__":main()
