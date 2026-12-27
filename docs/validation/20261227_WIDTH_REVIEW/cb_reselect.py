"""Re-evaluate the inclined reinforcement with the original case forces and stud grids.

From the project root run python -B ../outputs/WidthReview/cb_reselect.py.
No solver invocation, changed mass, time history or new section assignment.
See CBReview.md for the interpretation of the indices and remaining holds.
"""
import os, sys, json, csv, math, importlib.util
from collections import defaultdict
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,str(Path.cwd()))
import numpy as np
from verify import root,base,read,sha,near
from components.nbc105 import reinforcement_design as rd
from components.nbc105.linear_foundation_combinations import WALL_ACTIONS
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT


def write(name,rows):
    with (root/(name+".csv")).open("w",encoding="utf-8",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def module(width):
    spec=importlib.util.spec_from_file_location("cb"+str(width),base/f"Level{width}/Plate/wall.py")
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def check_actions(width,layout):
    model=base/f"Level{width}/U{width}"/layout
    digest,=[r["model_sha256"] for r in read(width,"Build/Weights") if r["layout"]==layout]
    assert sha(model/"OpenSees_Complete_Model_Data_V118.json")==digest
    folders=rd.design_folders(model,digest)
    reg={r["case"]:r for r in read(width,"Plate/Sources") if r["layout"]==layout}
    assert set(folders)==set(reg) and len(reg)==49
    for case,folder in folders.items():
        assert reg[case]["wall_sha256"]==sha(folder/WALL_ACTIONS)
        receipt=json.loads((folder/FOUNDATION_RECEIPT).read_bytes())
        assert receipt["model_sha256"]==digest and receipt["coupling_beam_basis"]=="TBI"
        assert receipt["wall_concrete"]=="BESIDE_PLATE" and len(receipt["physical_supports"])==32
    act=rd.Actions(folders)
    assert act.wall_g.shape==act.wall_e.shape==(25,475,2,6)
    forces=np.abs(act.wall_g)+np.abs(act.wall_e)
    assert np.isfinite(forces).all()
    old={r["beam"]:r for r in read(width,"Plate/Headers") if r["layout"]==layout}
    assert len(old)==100
    rows=[]
    for idx,item in enumerate(act.walls):
        if item["kind"]!="COUPLING_BEAM":
            continue
        k=item["member"]
        floor=round(float(item["z_high_m"])/3.8)
        previous=old[k]
        assert int(previous["floor"])==floor and previous["model_sha256"]==digest
        L=float(item["length_m"])
        assert L==2 and item["material"]=="M45" and float(item["thickness_m"])==.6
        near(float(item["z_high_m"])-float(item["z_low_m"]),1.5)
        demand=forces[:,idx]
        V,N=rd.diagonal_forces(demand,L)
        # Retain the case, station and simultaneous N bound with max(V, 2M/L).
        # These are component bounds. No gravity portion goes to extra bars.
        def uses(angle):
            return rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=angle)/float(previous["As_mm2"])
        old_angle=float(previous["angle_deg"])
        original=uses(old_angle)
        near(original.max(),previous["use"])
        output=dict(width_mm=width,layout=layout,floor=floor,beam=k,original_use=original.max(),
                    original_angle_deg=old_angle,As_mm2=float(previous["As_mm2"]))
        for a in [27.,27.1,9.6]:
            if a==9.6:
                us=uses(9.6) if floor==25 else (uses(27.1) if floor in (3,4,5) else original)
            else:
                us=uses(a) if floor in (3,4,5) else original
            i,j=np.unravel_index(us.argmax(),us.shape)
            out={"use":us[i,j],"case":act.names[i],"end":("left","right")[j],
                 "N_kN":N[i,j],"V_kN":demand[i,j,1],"M_kNm":demand[i,j,4],
                 "V_or_2M_over_L_kN":V[i,j],"over_of_50":int(np.sum(us>1))}
            output.update({("R96" if a==9.6 else str(int(10*a)))+"_"+key:value for key,value in out.items()})
        rows.append(dict(output,model_sha256=digest,status="FIXED_FORCE_REVIEW"))
    assert len(rows)==100 and len({r["beam"] for r in rows})==100
    print(width,layout,"original, 27.0, 27.1, +roof 9.6",[(int(sum(r[f]>1 for r in rows)),round(float(max(r[f]for r in rows)),8))
           for f in ("original_use","270_use","271_use","R96_use")],flush=True)
    return rows


def actions():
    rows=[]
    for layout in ("M0","M1","M3","M5","M2","M4","M6"):
        for width in (750,800):
            rows.extend(check_actions(width,layout))
    assert len(rows)==1400
    write("CBCuts",rows)
    return rows

def zones(width):
    # Same projected exclusion check as Level*/Plate/recheck.py options().
    # Each seat includes the panels in the current storey and the one above.
    zones=defaultdict(list)
    count=0
    for panel in read(width,"Plate/GridAudit"):
        line,_,span=panel["pier"].split("_")
        lo,hi=(int(v)*1000 for v in span[1:].split("-"))
        k=int(panel["floor"])
        x=np.fromstring(panel["x_candidates_mm"],dtype=float,sep=" ")+lo
        z=np.fromstring(panel["z_candidates_mm"],dtype=float,sep=" ")+3800*(k-1)
        for face,key in [(-1,"minus_face"),(1,"plus_face")]:
            mask=np.array([list(v) for v in panel[key].split()])
            assert mask.shape==(len(z),len(x)) and set(np.unique(mask))<={"0","1"}
            a,b=(mask=="1").nonzero()
            count+=len(a)
            if not line.startswith("X"):
                continue
            for edge in (lo,hi):
                if edge in (6000,18000):
                    continue
                for level in (k-1,k):
                    if level>0:
                        zones[line,level,edge].append((face*(1 if edge==lo else -1),
                            np.abs(x[b]-edge),z[a]-(3800*level-750)))
    assert count==217000 and len(zones)==200
    return zones


def seat(d,index,adj):
    line,floor,edge=index
    a=8 if edge in (8000,10000) else 14
    beam=f"{line}_Z{3.8*floor-1.5:g}_gap{a}-{a+2}"
    angle=math.radians(d["angle_deg"])
    projected=[]
    for sign,dx,z in adj:
        normal=abs(z*math.cos(angle)-sign*(1000+dx)*math.sin(angle))
        projected.append(np.maximum(dx-d["seat_projection_mm"],normal-d["group_height_mm"]/2))
    offsets=np.concatenate(projected)
    gap=offsets-16
    db=d["db_mm"]
    avail=(1942-db*math.sin(angle)/2)/math.cos(angle)
    if floor==25:
        avail=min(avail,(d["face_cover_mm"]-40)/math.sin(angle))
    return dict(beam=beam,floor=floor,station_mm=edge,shank_entries=int(sum(offsets<=9.5)),
                head_box_overlap=int(sum(gap<=0)),inside_work_zone=int(sum(gap<=25)),
                min_box_gap_mm=min(gap),anchor_available_mm=avail,max_Ld_db=avail/(1.5*db),
                square_end_margin_mm=1942-d["square_end_projection_mm"])

def dimensions(d):
    b,db,s=d["link_mm"],d["db_mm"],d["link_pitch_mm"]
    w,h=d["group_width_mm"],d["group_height_mm"]
    leg_limit=min(100.,(w+80.)/4,6*db,50.)
    # The 50 mm ceiling is the project's conservative detailing check.
    link_floor=max(8,db/4)
    cover=d["face_cover_mm"]
    tip=d["roof_tip_cover_mm"]
    ok=(b>=link_floor and s<=leg_limit and w<=300 and d["link_index"]<=1
        and d["hook_gap_mm"]>0 and d["link_layer_clear_mm"]>0
        and d["clear_mm"]>=max(25,db) and d["face_reserved_mm"]>=88.5 and
        cover>=40 and (tip=="" or tip>=40) and d["seat_margin_mm"]>=0)
    return dict(angle_deg=d["angle_deg"],db_mm=db,bars_each=d["bars_per_diagonal"],
                pitch_mm=d["pitch_mm"],clear_mm=d["clear_mm"],group_width_mm=w,group_height_mm=h,
                link_diameter_mm=b,link_pitch_mm=s,link_min_screen_mm=link_floor,link_pitch_screen_mm=leg_limit,
                link_count=d["overlapping_links"],link_550_use=d["link_index"],
                link_415_sensitivity=d["link_index"]*550/415,hook_gap_mm=d["hook_gap_mm"],
                link_layer_clear_mm=d["link_layer_clear_mm"],cover_mm=cover,roof_tip_mm=tip,
                face_stack_margin_mm=d["face_reserved_mm"]-88.5,anchor_mm=d["anchor_mm"],
                staggered_seat_margin_mm=d["seat_margin_mm"],detail_proxy_ok=ok)


def report(rows):
    summary,options,seats=[],[],[]
    for width in (750,800):
        W=module(width)
        g=zones(width)
        ref={(r["beam"],int(r["station_mm"])):r for r in read(width,"Plate/SeatOptions")if r["mark"]=="main"}
        assert len(ref)==200
        route=read(width,"Plate/Routes")
        assert len(route)==200 and all(float(r["H_face_stack_mm"])==88.5 for r in route)
        for index,adj in g.items():
            k=index[1]
            original=seat(W.detail(k),index,adj)
            r=ref[original["beam"],index[2]]
            for field in ["head_box_overlap","inside_work_zone","min_box_gap_mm","max_Ld_db","square_end_margin_mm"]:
                near(original[field],r[field])
            choice=(36,5,27.1,72,30,32) if k in (3,4,5) else ((32,5,9.6,70,32,36) if k==25 else None)
            d=W.detail(k,choice)
            seats.append(dict(width_mm=width,scenario="R96",**seat(d,index,adj),**dimensions(d),status="HOLD"))
        for i in range(7):
            q=[r for r in rows if int(r["width_mm"])==width and r["layout"]==f"M{i}"]
            assert len(q)==100 and len({r["beam"]for r in q})==100
            for key in ("original","270","271","R96"):
                use=lambda r:float(r[key+"_use"])
                critical=max(q,key=use)
                summary.append(dict(width_mm=width,layout=f"M{i}",scenario=key,
                    beams_over=sum(use(r)>1 for r in q),
                    L3_5_over=sum(use(r)>1 and int(r["floor"])in(3,4,5) for r in q),
                    roof_over=sum(use(r)>1 and int(r["floor"])==25 for r in q),
                    peak_use=use(critical),beam=critical["beam"],floor=critical["floor"],status="HOLD"))
        for group,levels,key,trial in [
             ("L3_5",(3,4,5),str(int(a*10)),(36,5,a,p,c,32))
             for a in (27.,27.1) for p in (72,73,74) for c in (29,30,31)
        ]+[("Roof",(25,),"R96",(32,5,9.6,70,32,36))]:
            checks=[seat(W.detail(idx[1],trial),idx,adj) for idx,adj in g.items() if idx[1]in levels]
            d=W.detail(levels[0],trial)
            assert len(checks)==8*len(levels) and d["link_mm"]==10
            actions=[r for r in rows if int(r["width_mm"])==width and int(r["floor"])in levels]
            assert len(actions)==28*len(levels)
            options.append(dict(width_mm=width,group=group,c_mm=trial[4],**dimensions(d),
                     peak_use=max(float(r[key+"_use"])for r in actions),
                     over=sum(float(r[key+"_use"])>1 for r in actions),
                     shank_entries=sum(r["shank_entries"]for r in checks),
                     head_box_overlap=sum(r["head_box_overlap"]for r in checks),
                     inside_work_zone=sum(r["inside_work_zone"]for r in checks),
                     seats_with_entries=sum(r["inside_work_zone"]>0 for r in checks),
                     min_box_gap_mm=min(r["min_box_gap_mm"]for r in checks),
                     max_Ld_db=min(r["max_Ld_db"]for r in checks),
                     square_end_margin_mm=min(r["square_end_margin_mm"]for r in checks),status="HOLD"))
    assert len(summary)==56 and len(options)==38 and len(seats)==400
    write("CBSummary",summary)
    write("CBOptions",options)
    write("CBSeats",seats)
    for width in (750,800):
        for key in ("original","270","271","R96"):
            q=[r for r in summary if r["width_mm"]==width and r["scenario"]==key]
            print(width,key,sum(r["beams_over"] for r in q),max(r["peak_use"] for r in q))


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Assertions are required")
    report(actions())
