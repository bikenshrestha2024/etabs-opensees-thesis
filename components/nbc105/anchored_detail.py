"""Discrete reinforcement options for the anchored Common480 replay.
[REF docs/source/components/nbc105/anchored_detail.py.md]
"""
from functools import lru_cache
import math

from components.nbc105.size480_cages import ld, rc, require, transfer_options


def links(h, gross, core, spacing):
    """NBC Annex A §4.3.3, M45, Fe500. One leg in mm². [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    require(0 < h <= 300.001 and 0 < core < gross and 0 < spacing <= 100, "Confinement dimensions")
    return max(.18*(gross/core-1), .05)*spacing*h*45/500


def column_chain(name, data, saved, previous):
    """Carry area down each stack. Fit separate bars and overlapping links at every floor. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    previous = {r["column"]:r for r in previous}
    above = {}
    for col in sorted(saved["columns"], key=lambda c:-c["storey"]):
        size, tag = col["size_mm"], col["column"]
        frame = data["frames"][col["segment"]]
        i,j = frame["nodes"]
        upper = above.get(j,0.)
        require((col["storey"]==25)==(not upper) and i not in above, "Column chain disconnected")
        target = max(upper, previous[tag]["steel_pct"]*size*size/100)
        for area,label,points,curve,gap in transfer_options(size):
            if area < target-.001:
                continue
            # Link outside dimensions between adjacent restrained bars.
            edge = max(y for x,y,r in points)
            row = sorted((x,r) for x,y,r in points if y==edge)
            h = max(v-u+r+s+32 for (u,r),(v,s) in zip(row,row[1:]))
            if h <= 300.001:
                break
        else:
            raise ValueError(f"No separated cage for {name} column {tag}")
        above[i] = area
        db = max(r*2 for x,y,r in points)
        small = min(r*2 for x,y,r in points)
        pitch = min(100,8*small,size/4)
        ash = links(h,size**2,(size-80)**2,pitch)
        require(ash <= rc.bar_area(16), "Increase column link area")
        clear = 1000*frame["length"]-1000
        yield dict(layout=name,column=tag,storey=col["storey"],size_mm=size,
                   source=rc.bar_text(col),previous=previous[tag]["bars"],proposed=label,
                   steel_pct=100*area/size**2,clear_mm=gap,above_mm2=upper,
                   h_mm=h,link_mm=16,pitch_mm=pitch,Ash_required=ash,Ash_provided=rc.bar_area(16),
                   lo_mm=max(size,clear/6,450),confined="Full height and through joint",
                   foundation_confinement_mm=300 if col["storey"]==1 else 0,
                   straight_Ld_mm=ld(db),splice="Continuous through joints. Qualify mechanical splices separately",
                   xy_radius_mm=" | ".join(f"{x:.6f} {y:.6f} {r:g}" for x,y,r in points))


def wall_option(row, action, forces):
    """Re-evaluate boundary compression, shear and both moment axes for changed cages. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    from components.nbc105.size480_detail import curves
    w,n,_ = action
    if row["use"] <= 1:
        return dict(row)
    require((row["zone_mm"],row["count"],row["db"],row["nx"],row["ny"])==(1200,26,25,12,3),
            "Review new wall geometry before selecting bars")
    area = rc.bar_area(25)
    trial = dict(row,count=28,nx=13,total_mm2=row["total_mm2"]+4*area,
                 ratio=28*area/(600*1200),web_pitch=row["web_mean_mm"],
                 end_capacity_kN=(.4*45*(600*1200-28*area)+.67*500*28*area)/1000)
    _,minor = curves(1200,25,13,3,row["web_db"],row["web_cells"])
    trial["minor"] = max(rc.use(w["M_out_of_plane_kNm"],rc.moment_capacity(minor,[min(n),max(n)])))
    shear = forces.rc_wall_shear_design(thickness_mm=600,wall_length_mm=6000,fck_mpa=45,fy_mpa=500,
            vertical_ratio=trial["total_mm2"]/(600*6000),horizontal_spacing_mm=100.,
            factored_shear_kn=w["V_kN"],rectangular=True)
    need = shear["required_horizontal_mm2"]
    trial["horizontal_needed_mm2_m"] = max(row["horizontal_needed_mm2_m"],10*need if need is not None else math.inf)
    from components.nbc105.size480_cages import recheck
    recheck([dict(layout=row["layout"],wall=[action])],[trial])
    return trial


@lru_cache(None)
def groups(db, count):
    """Two diagonal groups side by side, 600 by 1500 section and 2000 clear span. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    options = []
    # 40 cover, 16 mm transverse steel, 40 mm separation between two cages.
    for across in range(2,5):
        if count % across:
            continue
        deep = count//across
        if deep < 2:
            continue
        pitch = db+max(25,db)
        width = 32+db+(across-1)*pitch
        depth = 32+db+(deep-1)*pitch
        if width>240 or depth>500:
            continue
        # Fit the projected outer group depth at each wall face.
        angle = math.radians(33.)
        while angle>0 and 2000*math.tan(angle)+depth/math.cos(angle)>1420:
            angle -= math.radians(.25)
        if angle<=0:
            continue
        # Two overlapping closed hoops can restrain the deeper groups.
        # Both surround at least one shared row. Stagger the two planes.
        split = depth>300
        along = (deep//2)*pitch+32+db if split else depth
        h = max(width,along)
        spacing = min(50, (width+80)//4, (depth+80)//4)
        if h>300:
            continue
        ash = links(h,(width+80)*(depth+80),width*depth,spacing)
        if ash>rc.bar_area(16):
            continue
        options.append((angle,across,deep,width,depth,ash,spacing,h,2 if split else 1))
    return tuple(options)


def diagonal(name,v,source):
    """§5.5 diagonal area including conservative axial and equivalent shear envelopes. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    require(all(math.isclose(v[k],x) for k,x in (("span_m",2),("depth_m",1.5),("thickness_m",.6))),
            "Check coupling geometry")
    options = []
    for db in (16,20,25,32):
        reserve = min(v["opening_m"][0]-6,18-v["opening_m"][1])*1000-56-db/2-ld(db,True)
        if reserve<0:
            continue
        for count in range(4,33,2):
            area = count*rc.bar_area(db)
            if area < source["count"]*rc.bar_area(source["db_mm"])-.001:
                continue
            for angle,a,d,width,depth,ash,spacing,h,sets in groups(db,count):
                need = 1000*(v["design_shear_kN"]/math.sin(angle)+abs(v["N_kN"])/math.cos(angle))/(1.74*500)
                use = need/area
                options.append(((use>1, area if use<=1 else use, use),dict(
                    layout=name,beam=v["beam"],original_db=source["db_mm"],original_count=source["count"],
                    count=count,db_mm=db,across=a,deep=d,angle_deg=math.degrees(angle),
                    hoops_per_group=sets,h_mm=h,cage_width_mm=width,cage_depth_mm=depth,link_mm=16,spacing_mm=spacing,
                    Ash_required=ash,Ash_provided=rc.bar_area(16),anchorage_mm=ld(db,True),
                    reserve_mm=reserve,N_kN=v["N_kN"],equivalent_V_kN=v["design_shear_kN"],
                    required_mm2=need,area_mm2=area,use=use)))
    require(options, "No coupling group fits "+v["beam"])
    return min(options,key=lambda x:x[0])[1]

def finish(tables):
    """Assemble the usable schedules independently from the frozen bar counts. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    import json
    starter_and_trim(tables)
    for r in tables["RevisedBeamZones"]:
        faces = [rc.Face(*json.loads(r[k])) for k in ("top","bottom")]
        check = True
        free = []
        for face in faces:
            n = math.ceil(face.count/face.layers)
            db = face.diameter
            free.append(480-2*41-n*db-(n-1)*max(25,db))
            ratio = face.area/(480*rc.effective_depth(1000,face,41))
            check &= face.count>=2 and db>=12 and rc.beam_minimum_ratio(45,500)<=ratio<=.025
        hinge = r["zone"]!="MIDDLE"
        check &= not hinge or faces[1].area>=.5*faces[0].area
        d = max(rc.effective_depth(1000,f,41) for f in faces)
        pitch = min(100,r["spacing_mm"])
        tables["BeamLinks"].append(dict(layout=r["layout"],beam=r["beam"],zone=r["zone"],
            storey=r["storey"],top=r["top"],bottom=r["bottom"],free_width_mm=min(free),
            hoop_mm=r["hoop_mm"],legs=r["legs"],pitch_mm=pitch,first_link_mm=50,
            close_zone_mm=math.ceil(2*d),hook_deg=135,tail_mm=max(65,6*r["hoop_mm"]),
            straight_Ld_mm=ld(max(f.diameter for f in faces)),
            fit=bool(check and min(free)>=0 and r["hoop_mm"]>=8 and not r["hoop_review"]
                     and r["hoop_use"]<=1)))
    for r in tables["RevisedAnchorage"]:
        # Check the loaded stub envelope including hook tail clearances.
        width = r["required_b_mm"]+40
        runs = [float(v) for v in r["runs_small_to_large_mm"].split(" / ")]
        tails = [float(v) for v in r["tails_small_to_large_mm"].split(" / ")]
        db = r["db_mm"]
        cover = width+float(r["common_mm"])-max(runs)-db/2-16
        gap = min(b-a-(x+y)/24 for a,b,x,y in zip(runs,runs[1:],tails,tails[1:]))
        # Overlapping short hoops around the extension, through the full depth.
        ash = links(260,480*1000,400*920,75)
        tables["StubLinks"].append(dict(layout=r["layout"],beam=r["beam"],end=r["end"],
            storey=r["storey"],loaded_mm=r["common_mm"],hook_runs_mm=r["runs_small_to_large_mm"],
            hook_tails_mm=r["tails_small_to_large_mm"],hook_gap_mm=gap,tip_cover_mm=cover,
            inside_bend_diameter_mm=8*db,link_mm=16,pitch_mm=75,max_h_mm=260,Ash_required=ash,
            Ash_provided=rc.bar_area(16),depth_left_mm=r["depth_left_mm"],
            fit=bool(r["fits"] and gap>=25-.001 and cover>=40-.001 and width>=20*db
                     and ash<=rc.bar_area(16))))


def counts(select):
    """Separate fitted section results from unresolved detail and secondary checks. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    columns, joints = select("DetailColumns"),select("DetailJointReview")
    walls, diagonals = select("DetailWalls"),select("DetailDiagonals")
    beams, stubs = select("BeamLinks"),select("StubLinks")
    require(tuple(map(len,(columns,walls,diagonals,beams,stubs,select("ColumnCages"))))==
            (450,225,100,1750,550,450) and joints, "Incomplete detailing replay")
    return dict(cage_over=sum(r["peak"]>1 or r["hoop_use"]>1 or bool(r["hoop_review"]) for r in columns),
        cage_peak=max(r["peak"] for r in columns),
        cage_joint_open=sum(r["weak"] or r["shear_open"] for r in joints),
        cage_step_open=len({r["column"] for r in joints if r["transition_review"]}),
        beam_fit_open=sum(not r["fit"] for r in beams),stub_fit_open=sum(not r["fit"] for r in stubs),
        boundary_over=sum(r["use"]>1 or not .008<=r["ratio"]<=.06 or r["Ash_req_mm2"]>r["Ash_mm2"] for r in walls),
        boundary_peak=max(r["use"] for r in walls),boundary_practical_review=sum(r["ratio"]>.04 for r in walls),
        coupling_over=sum(r["use"]>1 or r["reserve_mm"]<0 for r in diagonals),
        coupling_peak=max(r["use"] for r in diagonals),
        detail_annex_over=sum(r["transfer"]>1 for r in select("DetailAnnexB")),
        detail_uncapped_over=sum(r["uncapped"]>1 for r in select("DetailAnnexB")),
        IS_coupling_over=sum(r["use"]>1 for r in select("ISCoupling")))

def starter_and_trim(tables):
    """Required projection into the mat and interrupted web steel. Annex A §§4.3, 5.6–5.9. [REF docs/source/components/nbc105/anchored_detail.py.md]"""
    from components.nbc105.size480_cages import foundation
    edges = {}
    for r in tables["ColumnCages"]:
        if r["storey"]==1:
            db = max(2*float(p.split()[2]) for p in r["xy_radius_mm"].split("|"))
            tables["DetailStarters"].append(foundation(r["layout"],"Column",r["column"],db))
    for r in tables["DetailWalls"]:
        if r["storey"]==1:
            for kind,db in (("Boundary",r["db"]),("Web",r["web_db"])):
                tables["DetailStarters"].append(foundation(r["layout"],kind,r["pier"],db))
        if r["pier"].startswith("X"):
            line,z,span = r["pier"].split("_")
            edges[r["layout"],line,round(float(z.split("-")[-1]),4),span] = r
    for r in tables["DetailDiagonals"]:
        line,z,span = r["beam"].split("_")
        key = r["layout"],line,round(float(z[1:]),4)
        require(span in ("gap8-10","gap14-16"),"Verify the interrupted wall length")
        pair = ("X6-8","X10-14") if span=="gap8-10" else ("X10-14","X16-18")
        sides = [edges[(*key,x)] for x in pair]
        require(sides[0]["storey"]==sides[1]["storey"],"Check opening level")
        # Estimate the bars interrupted in each curtain using the denser adjoining web.
        # Split both curtains equally over the two edges. No credit for boundary steel.
        vertical = max(math.ceil(2000/w["web_mean_mm"]-1.e-8)*rc.bar_area(w["web_db"]) for w in sides)
        horizontal = 23*rc.bar_area(20)
        tables["OpeningTrim"].append(dict(layout=r["layout"],opening=r["beam"],storey=sides[0]["storey"],
            width_mm=2000,height_mm=2300,each_jamb_mm2=vertical,each_header_sill_mm2=horizontal,
            D25_per_jamb=2*math.ceil(vertical/(2*rc.bar_area(25))-1.e-8),
            D25_per_header_sill=2*math.ceil(horizontal/(2*rc.bar_area(25))-1.e-8),
            vertical_extent_mm=3800,horizontal_Ld_each_mm=ld(25),
            status="Check actual interrupted bars, sill support, trim fit and intersections"))
