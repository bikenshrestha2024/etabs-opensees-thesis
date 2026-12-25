"""Size480 cage coordination and isolated IS 16700 reference checks.
[REF docs/source/components/nbc105/size480_cages.py.md]
"""
import argparse
import csv
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
import math
from pathlib import Path
import webbrowser

import numpy as np
from scipy.spatial import cKDTree

from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105.size480_detail import b, q, rc, require, study, detailing


def limit(min_axial):
    """IS 16700 §8.5.8, M45 only. Axial force is compression positive.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    return 2. if min_axial is None or min_axial < 0 else 4.


def ld(db, diagonal=False):
    """NBC Table 4.3 Fe500, M45. Coupling diagonals per §5.5.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    return (54 if diagonal else 36)*db


def splice(clear, depth, db, hoop, pitch, column):
    """Conservative symmetric hinge exclusions per Annex A §4.5.1.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    offset = max(2*depth, clear/4)
    window = max(clear-2*offset, 0)
    required = pitch*db/50  # equal longitudinal and transverse steel grade
    links = pitch <= 150 and rc.bar_area(hoop) >= required
    return dict(clear_mm=clear, exclusion_mm=offset, window_mm=window, lap_mm=ld(db),
                Atr_mm2=required, provided_mm2=rc.bar_area(hoop), links_ok=links,
                one_group=links and window >= ld(db), two_groups=links and window >= 2*ld(db),
                proposal="Continuous through joint, qualify mechanical connections" if column else
                "Continue through supports, avoid laps in hinge zones")


def shear(name, design, a):
    """Replay paired action envelopes. Keep the all-state trigger for the ULS shear comparison.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    indices = defaultdict(list)
    for j, cut in enumerate(a.walls):
        if cut["kind"] == "PIER":
            indices[cut["member"]].append(j)
    labels = a.names[:len(a.wall_g)]
    families = np.array([b.family(key) for key in labels])
    require(set(families) == set(b.FAMILIES[:5]), "Missing wall combinations")
    result = []
    for w in design["walls"]:
        ix = indices[w["pier"]]
        g, e = a.wall_g[:, ix], a.wall_e[:, ix]
        p = (-g[..., 0]-abs(e[..., 0])).min(axis=(1, 2))
        v = (abs(g[..., 1])+abs(e[..., 1])).max(axis=(1, 2))
        area = w["thickness_mm"]*.8*w["length_mm"]
        stress = v*1000/area
        require(w["fck_MPa"] == 45 and np.isfinite(p).all() and np.isfinite(v).all()
                and math.isclose(min(p), w["N_min_kN"], abs_tol=1e-5)
                and math.isclose(max(v), w["V_kN"], abs_tol=1e-5)
                and math.isclose(max(stress)/limit(min(p)), w["is_shear_use"], rel_tol=1e-6),
                "Unmatched recorded pier actions")
        uls = np.array(["SLS" not in f for f in families])
        strength = limit(min(p))
        full = max(stress)/strength
        k = np.argmax(np.where(uls, stress, -1))
        factored = stress[k]/strength
        require((full > 1) == bool(w["reference_flags"]), "Different reference flag")
        result.append(dict(layout=name, pier=w["pier"], level=1+round(w["z_m"]/3.8),
            previous=full > 1, peak_pair=labels[np.argmax(v)], all_use=full, min_N_kN=min(p),
            tension_pair=labels[np.argmin(p)], limit_MPa=strength, uls_pair=labels[k], ULS_V_kN=v[k],
            ULS_MPa=stress[k], ULS_use=factored, ULS_exceeds=factored > 1,
            min_ULS_N_kN=min(p[uls]), ULS_only_trigger_use=stress[k]/limit(min(p[uls])),
            width_at_fixed_ULS_mm=w["thickness_mm"]*factored,
            reduce_ULS_percent=100*max(0., 1-1/max(1., factored)),
            **{f:max(stress[families == f])/strength for f in b.FAMILIES[:5]}))
    return result


@lru_cache(None)
def transfer_options(size):
    """Separated Fe500 bars for a local sensitivity, with no reduction in steel area.

    [REF NBC105-2025 Annex A §4.2.2 p.65, §4.3 pp.68-69]
    """
    options = []
    for cage in rc.column_cages(size,56):
        try:
            points = column_points(size,cage.diameter,cage.per_side,cage.bundle,cage.corner)
        except ValueError:
            continue
        if max(np.diff(centres(size,cage.diameter,cage.per_side,cage.bundle)))+cage.diameter+32 > 300:
            continue
        options.append((f"{cage.count} D{cage.diameter:g}",points))
    if size == 1250:
        # 40 and 20 independent D36 bars. Four additional D20 at inner corners.
        pts = []
        for pos in ((-551,-475,-399,-323,-232,0,232,323,399,475,551),
                    (-475,-348,-116,116,348,475)):
            for a in (pos[0],pos[-1]):
                pts.extend((a,y,18) for y in pos)
                pts.extend((x,a,18) for x in pos[1:-1])
        pts.extend((x,y,10) for x in (-399,399) for y in (-399,399))
        options.append(("60 D36 + 4 D20",tuple(pts)))
    menu = []
    for label,points in options:
        steel = sum(rc.bar_area(2*r) for x,y,r in points)
        if not .01 <= steel/size**2 <= .04:
            continue
        points = tuple((round(x,8),round(y,8),r) for x,y,r in points)
        require(set(points)=={(y,x,r) for x,y,r in points}=={(-x,y,r) for x,y,r in points},
                "Asymmetric transfer cage")
        gap = min(math.hypot(x-u,y-v)-r-s for i,(x,y,r) in enumerate(points) for u,v,s in points[:i])
        require(gap >= 25-1e-6 and all(max(abs(x),abs(y))+r+56 <= size/2+.001 for x,y,r in points),
                "Transfer bar clearance or cover")
        curve = rc.interaction(size,size,[(size/2+y,rc.bar_area(2*r)) for x,y,r in points],45,500)
        menu.append((steel,label,points,curve,gap))
    return sorted(menu,key=lambda x:x[0])


def source_columns(name, data, design, actions, sensitivities):
    """Replay the immutable saved bars before any trial placement or rerouting.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    from types import SimpleNamespace
    place = {int(f["tag"])-q.FRAME_SOLVER_TAG_BASE:j for j,f in enumerate(actions.frames)}
    records, tests, choices = [], [], []
    for col,screen in zip(design["columns"],sensitivities,strict=True):
        tag, size, cage = col["column"],col["size_mm"],rc.saved_cage(col)
        require(screen["column"]==tag and cage.count==col["bars"] and
                math.isclose(cage.area/size**2,col["steel_ratio"]) and
                col.get("longitudinal_fy_MPa",500)==500 and col["fck_MPa"]==45, "Source steel mismatch")
        index = place[col["segment"]]
        height = data["frames"][col["segment"]]["length"]*1000
        def evaluate(values, area, curve):
            result = rc.column_use(SimpleNamespace(area=area),-values[:,0],values[:,1],values[:,2],
                                   size=size,edge=56,fck=45,fy=500,height_mm=height,curve=curve)
            require(np.isfinite(result).all(),"Column demand outside interaction curve")
            return result
        curve = rc.column_curve(size,cage,56,45,500)
        plain,ids = actions.sets("frame",index,[0,4,5])
        family = np.array([b.family(actions.names[i]) for i in ids])
        ratios = evaluate(plain,cage.area,curve)
        row = dict(layout=name,column=tag,storey=col["storey"],size_mm=size,bars=col["bars"],
                   db_mm=col["bar_mm"],source_group=col["bundle"],extra_corner=col.get("corner_bars",0),
                   steel_pct=100*cage.area/size**2)
        for key in ("Gravity","ESM_ULS","MRSM_ULS","ESM_SLS","MRSM_SLS","Frame25","Frame25_PD"):
            k = np.argmax(np.where(family==key,ratios,-1))
            require(family[k]==key,"Incomplete action family")
            row[key] = ratios[k]
            if key=="MRSM_ULS":
                row.update(pair=actions.names[ids[k]],compression_kN=-plain[k,0],My_kNm=plain[k,1],Mz_kNm=plain[k,2])
        records.append(row)
        if screen["brace_factor"] <= 1:
            continue
        trial = dict(layout=name,column=tag,storey=col["storey"],source_bars=rc.bar_text(col))
        blocks = [plain]
        for method in ("ESM","MRSM"):
            factor = screen[method+"_only_factor"]
            raised,idx = actions.sets("frame",index,[0,4,5],factor=factor)
            require(np.array_equal(idx,ids),"Changed envelope order")
            subset = raised[family==method+"_ULS"]
            trial[method+"_factor"] = factor
            trial[method+"_source"] = max(evaluate(subset,cage.area,curve))
            trial[method+"_separated"] = screen[method+"_only_transfer"]
            blocks.append(subset)
        tests.append(trial)
        if max(trial[k] for k in ("ESM_source","MRSM_source","ESM_separated","MRSM_separated")) <= 1:
            continue
        loads = np.vstack(blocks)
        pick = dict(layout=name,column=tag,storey=col["storey"],size_mm=size,source=trial["source_bars"],
                    proposed="OPEN",steel_pct="",clear_mm="",peak="",xy_radius_mm="")
        for area,label,points,pm,gap in transfer_options(size):
            if area < cage.area-.001:
                continue
            peak = max(evaluate(loads,area,pm))
            if peak <= 1:
                pick.update(proposed=label,steel_pct=area*100/size**2,clear_mm=gap,peak=peak,
                            xy_radius_mm=" | ".join(f"{x:.6f} {y:.6f} {r:g}" for x,y,r in points))
                break
        choices.append(pick)
    require(len(records)==len({r["column"] for r in records})==450,"Missing or repeated column")
    return records, tests, choices


def source_hook(width, top, bottom):
    """Size a confined stub in 25 mm increments for each source layer, dimensions in mm.

    [REF NBC105-2025 Annex A §4.4.2(a,b), Figs.4-11 and 4-12, pp.72–73]
    """
    require(width in (1100,1250),"Unexpected column face")
    layers = []
    for count,db,n in (top,bottom):
        require(n in (1,2) and count>=n and db in (16,20,25,32),"Unsupported beam layer")
        layers.extend([db]*n)
    db = max(layers)
    # Larger bars bend furthest out. 8db inside mandrel is a trial geometry.
    runs = []
    layers.sort()
    for i,dia in enumerate(layers):
        run = width+5*dia+10
        if i:
            run = max(run,runs[-1]+(dia+layers[i-1])/2+max(dia,25))
        runs.append(run)
    length = 25*math.ceil((max(runs)-width+db/2+40+16)/25)
    a = 500*db/(4.85*math.sqrt(45))
    target = width-40
    # Reserve beam cover and link on both sides of the vertical tail.
    depth_left = 1000-2*(40+16)-db-(max(top[2],bottom[2])-1)*(db+max(db,25))-16.5*db
    return dict(top=" / ".join(map(str,top)),bottom=" / ".join(map(str,bottom)),
                db_mm=db,required_a_mm=a,required_b_mm=target,extension_mm=length,
                runs_small_to_large_mm=positions(runs),tails_small_to_large_mm=positions([12*d for d in layers]),min_margin_mm=min(runs)-max(a,target),
                tail_for_largest_mm=12*db,depth_left_mm=depth_left,extra_D_kN=.48*length/1000*25,
                projection_ok=min(runs)>=max(a,target) and depth_left>=0)


def source_anchors(d,paths):
    """Use actual end zones, never substitute the D25 coordination schedule.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    rows = []
    for p in paths:
        if p["support"]!="column" or p["kind"]!="hook":
            continue
        key,end = p["beam"],p["end"]
        beam = d["beams"][key]
        i = int(end=="J")
        zone = d["source_ends"][str(key),("START","END")[i]]
        width = beam["widths"][i]
        plan = source_hook(width,zone["top"],zone["bottom"])
        # Resultant of the new segment about the column centre, global axes.
        dx,dy = np.subtract(beam["xyz"][i][:2],beam["xyz"][1-i][:2])/6
        rows.append(dict(layout=d["layout"],beam=key,end=end,storey=p["storey"],node=beam["nodes"][i],
                         **plan,width_mm=width,dx=dx,dy=dy,x_m=p["x_m"],y_m=p["y_m"]))
    require(len(rows)==len({(r["beam"],r["end"]) for r in rows})==550,"Exterior end count changed")
    return rows


def capture(name, case, design, a):
    """Keep the paired actions, bar layouts and shear demands of one layout for the cage check.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    diag = []
    for v in design["coupling_beams"]:
        count, db = v["diagonal_bars"]
        if db == 36:
            count, db = 2*math.ceil(count*(36/32)**2/2), 32
        require(count*rc.bar_area(db) >= v["diagonal_needed_mm2"], "Check coupling steel")
        require(v["fck_MPa"] == 45, "Check coupling grade")
        left, right = v["opening_m"]
        avail = min(left-6, 18-right)*1000-56-db/2
        diag.append(dict(layout=name, beam=v["beam"], required=v["diagonals_required"],
            count=count, db=db, area_use=v["diagonal_needed_mm2"]/(count*rc.bar_area(db)), anchor_mm=ld(db, True), end_run_mm=avail,
            straight_reserve_mm=avail-ld(db, True), hoop_max_mm=100,
            all_state_lower_bound=v["is_shear_use"], separate_flag=bool(v["reference_flags"]),
            scope="Check inclination, opening trim, confinement and crossing groups"))
    import copy
    source = copy.deepcopy(design["columns"])
    # Local trial only. The saved layout and the nonlinear job inputs stay intact.
    for member in design["columns"]:
        tag = int(member["column"])
        if name in ("M0","M2") and tag in (56,76,216,236):
            level, candidate = 5, rc.Cage(7,32)
        elif name=="M3" and tag in (50,70,90,110,210,230):
            level, candidate = 12, rc.Cage(8,36,2,1)
        else:
            continue
        require(member["storey"]==level and member["size_mm"]==1250, "Changed column assignment")
        if member["bars"]*rc.bar_area(member["bar_mm"]) < candidate.area:
            member.update(bars_per_side=candidate.per_side,bar_mm=candidate.diameter,bars=candidate.count,
                          bundle=candidate.bundle,corner_bars=candidate.corner,steel_ratio=candidate.area/1250**2)
    cols = {c["column"]:(c["bars_per_side"], c["bundle"], c.get("corner_bars",0)) for c in design["columns"]}
    require(len(cols) == 450 and len(diag) == 100, "Incomplete schedule")
    screens = column_families(name,case.payload,design,a)
    actual, tests, choices = source_columns(name,case.payload,dict(columns=source),a,screens)
    ends = {(str(v["beam"]),v["zone"]):v for v in design["beams"] if v["zone"] in ("START","END")}
    require(len(ends)==1500, "Missing source beam end")
    return dict(source_columns=actual, annex_b=tests, transfer_options=choices, source_ends=ends,
                updates=adjust(case.payload,design,a),iso=shear(name, design, a), diagonal=diag, edges=cols,
                method_pmm=screens)


def reactions(review, name, root):
    """Vertical and horizontal reactions of the supports from the saved runs.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    values = defaultdict(list)
    for row in q.read_csv(review/"Combinations.csv"):
        if row["layout"] != name or not row["file"] or not row["case"].startswith(("ULS_GRAVITY","ESM_","MRSM_")):
            continue
        p = Path(row["file"]).resolve()
        require(p.is_relative_to((root/name).resolve()), "Foreign reaction file")
        rows = [r for r in q.read_csv(p) if r["support_tag"].isdecimal()]
        require(len(rows) == 32 and {int(r["support_tag"]) for r in rows} == set(PROJECT_PRIMARY_32),
                "Invalid foundation reaction tags")
        for r in rows:
            require(r["combination"] == row["case"], "Wrong reaction case")
            values[int(r["support_tag"])].append(r)
    output = []
    for tag, rows in sorted(values.items()):
        require(len({r["combination"] for r in rows}) == len(rows) == 49, "Incomplete reactions")
        for state in ("ULS", "SLS"):
            group = [r for r in rows if state in r["combination"]]
            item = dict(layout=name, support=tag, state=state, cases=len(group))
            for key in ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"):
                v = [float(r[key]) for r in group]
                require(np.isfinite(v).all(), "Invalid reaction")
                for label, ix in (("min", np.argmin(v)), ("max", np.argmax(v))):
                    item[label+"_"+key] = v[ix]
                    item[label+"_"+key+"_case"] = group[ix]["combination"]
            output.append(item)
    require(len(output) == 64, "Missing supports")
    return output

@lru_cache(None)
def centres(size, db, n, bundle):
    """Symmetric extra space between groups at the beam entry. All dimensions in mm.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    a = size/2-56-db/2
    default = tuple(np.linspace(-a,a,n))
    r = db/2+12.5
    lanes = windows(6,tuple((x-r,x+r) for x in default))
    if bundle == 1 and min(abs(x-y)-r for x in default for y in lanes) >= 10:
        return default
    positive = np.linspace(182. if n%2 else 116., a, n//2)
    if (size,db,n,bundle)==(1250,32,14,1):
        positive = np.r_[116.,193.+72*np.arange(6)]
    out = tuple(sorted(list(positive)+[-x for x in positive]+[0.]*(n%2)))
    require(len(out)==n and min(np.diff(out)) >= db+max(25,db), "Check transverse lanes")
    return out


@lru_cache(None)
def column_points(size, db, n, bundle, corner=0):
    """Preserve source steel area with one or two independent, concentric rings.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    require(bundle in (1,2), "Unsupported source count")
    bars = []
    for ring in range(bundle):
        pos = centres(size-2*ring*(db+40),db,n,bundle)
        a = pos[-1]
        bars.extend((x,y,db/2) for x in pos for y in (-a,a))
        bars.extend((x,y,db/2) for x in (-a,a) for y in pos[1:-1])
    require(corner in (0,1), "Review corner reinforcement")
    if corner:
        u = a-db-40
        require(u>0, "No room for corner steel")
        bars.extend((x,y,db/2) for x in (-u,u) for y in (-u,u))
    for i,(x,y,_) in enumerate(bars):
        for u,v,_ in bars[:i]:
            require(math.hypot(x-u,y-v)-db >= max(db,25)-1e-6, "Check isolated verticals")
    return tuple(bars)


def column_families(name, data, design, actions):
    """Separate intact PMM envelopes from the brace transfer sensitivity.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    place = {int(f["tag"])-q.FRAME_SOLVER_TAG_BASE:j for j,f in enumerate(actions.frames)}
    import copy
    factors = b.D.brace_factors(data,actions,place)
    separate = {}
    for method in ("ESM","MRSM"):
        subset = copy.copy(actions)
        subset.names = [k if k.startswith(method+"_ULS_") else "" for k in actions.names]
        separate[method] = b.D.brace_factors(data,subset,place)
    out = []
    for c in design["columns"]:
        index = place[c["segment"]]
        size, db = c["size_mm"], c["bar_mm"]
        cage = rc.saved_cage(c)
        pos = centres(size,db,cage.per_side,cage.bundle)
        if cage.bundle==1 and not cage.corner and np.allclose(np.diff(pos),pos[1]-pos[0]):
            curve = rc.column_curve(size,cage,b.D.COVER["COLUMN"]+b.D.HOOP_ALLOWANCE,45,500)
        else:
            bars = column_points(size,db,cage.per_side,cage.bundle,cage.corner)
            curve = rc.interaction(size,size,[(size/2+y,rc.bar_area(db)) for _,y,_ in bars],45,500)
        row = dict(layout=name,column=c["column"],storey=c["storey"],brace_factor=factors.get(index,1.))
        for prefix,factor in (("",1.),("transfer_",row["brace_factor"]),
                              ("ESM",separate["ESM"].get(index,1.)),("MRSM",separate["MRSM"].get(index,1.))):
            v,cases = actions.sets("frame",index,[0,4,5],factor=factor)
            ratios = rc.column_use(cage,-v[:,0],v[:,1],v[:,2],size=size,edge=56,fck=45,fy=500,
                                   height_mm=1000*data["frames"][c["segment"]]["length"],curve=curve)
            labels = np.array([b.family(actions.names[i]) for i in cases])
            if prefix in separate:
                row[prefix+"_only_factor"] = factor
                use = max(ratios[labels==prefix+"_ULS"])
                require(math.isfinite(use), "Invalid separate method response")
                row[prefix+"_only_transfer"] = use if factor>1 else ""
                continue
            for family in (("ESM_ULS","MRSM_ULS") if prefix else b.FAMILIES[:5]):
                value = max(ratios[labels==family])
                require(math.isfinite(value),"Invalid column interaction")
                row[prefix+family] = value if not prefix or factor>1 else ""
        out.append(row)
    return out


def adjust(data, design, actions):
    """Recheck symmetric position changes with all paired axial and bending actions.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    place = {int(f["tag"])-q.FRAME_SOLVER_TAG_BASE:j for j,f in enumerate(actions.frames)}
    updates = {}
    for c in design["columns"]:
        size, db, n, bundle = c["size_mm"], c["bar_mm"], c["bars_per_side"], c["bundle"]
        pos = centres(size, db, n, bundle)
        if bundle == 1 and not c.get("corner_bars") and np.allclose(np.diff(pos),pos[1]-pos[0]):
            continue
        cage = rc.saved_cage(c)
        layers = [(size/2+y,rc.bar_area(db)) for _,y,_ in column_points(size,db,n,bundle,cage.corner)]
        curve = rc.interaction(size,size,layers,45,500)
        v, cases = actions.sets("frame",place[c["segment"]],[0,4,5])
        height = data["frames"][c["segment"]]["length"]
        require(c["fck_MPa"]==45 and math.isclose(height,3.8), "Check column basis")
        ratios = rc.column_use(cage,-v[:,0],v[:,1],v[:,2],size=size,edge=56,fck=45,fy=500,
                               height_mm=height*1000,curve=curve)
        mr = rc.moment_capacity(curve,-v[cases>0,0])
        require(np.isfinite(ratios).all() and np.isfinite(mr).all(), "Cage axial range")
        updates[c["column"]] = dict(PMM=max(ratios),Mr=min(mr))
        link = max(np.diff(pos))+db+32
        require(link <= 300, "Check revised cross ties")
        h = c["hoops"]
        h.update(hoop_mm=16., legs=n, spacing_mm=100., middle_spacing_mm=100., link_mm=link,
                 ash_provided_mm2=rc.bar_area(16), ash_needed_mm2=max(.05,.18*((size/(size-80))**2-1))*100*link*45/500)
    return updates


def solve(root, review, name):
    """Study of one layout with the extra data of the cage check.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    d = study(root,review,name,capture=capture)
    for key, updated in d["updates"].items():
        d["columns"][key].update(updated)
    d["supports"] = reactions(review,name,root)
    return d

def foundation(name, kind, member, db, tag=""):
    """Trial straight starter into an M45 mat. Reserve 75 cover + two D32 mat layers + 40 clear.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    reserve = 75+2*32+40
    return dict(layout=name, kind=kind, member=member, support=tag, db=db,
                Ld_mm=ld(db), minimum_depth_mm=ld(db)+reserve,
                yielding_sensitivity_mm=1.25*ld(db)+reserve,
                confinement_into_mat_mm=300, status="Verify mat, base joint and starter locations")


@lru_cache(None)
def wall_locations(z, db, nx, cells):
    """Boundary from pier edge, web from same origin. Reflect boundary at far end.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    edge = 56+db/2
    end = np.linspace(edge,z-edge,nx)
    web = z+(np.arange(cells)+.5)*3*z/cells
    if z == 400:
        end[0] = 76
    elif z == 1200:
        end[0] = 78
        end[1:] = np.linspace(295,z-edge,nx-1)
    elif z == 800 and cells == 24:
        half = np.r_[86,221,np.linspace(290,1150,10)]
        web = np.r_[2000-half[::-1],2000+half]
    return tuple(end), tuple(web)


def recheck(studies, rows):
    """Move vertical steel along the wall only. Minor-axis coordinates are unchanged.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    actions = {(d["layout"],w["pier"]):(w,n,m) for d in studies for w,n,m in d["wall"]}
    curves = {}
    for row in rows:
        w,n,m = actions[row["layout"],row["pier"]]
        z,db,nx,cells,web = key = tuple(row[k] for k in ("zone_mm","db","nx","web_cells","web_db"))
        end, curtain = wall_locations(z,db,nx,cells)
        require(row["ny"] == 3, "Unknown boundary bar count")
        if key not in curves:
            layers = [(x,(3 if j in (0,nx-1) else 2)*rc.bar_area(db)) for j,x in enumerate(end)]
            layers += [(5*z-x,a) for x,a in layers]
            layers.extend((x,2*rc.bar_area(web)) for x in curtain)
            require(math.isclose(sum(a for _,a in layers),row["total_mm2"]), "Wall area mismatch")
            curves[key] = rc.interaction(600,5*z,layers,45,500)
        major = max(rc.use(np.asarray(m),rc.moment_capacity(curves[key],np.asarray(n))))
        use = max(major,row["minor"],row["compression_kN"]/row["end_capacity_kN"],row["shear_use"],
                  row["horizontal_needed_mm2_m"]/(20*rc.bar_area(20)),w["joint_steel_needed_mm2"]/row["total_mm2"])
        h = max(max(np.diff(end)),244-db/2)+db+32
        ash = max(.18*(600*z/((z-80)*520)-1),.05)*75*h*45/500
        gap = min(min(np.diff(end)),244-db/2)-db
        require(math.isfinite(use) and h<=300 and ash<=row["Ash_mm2"] and gap>=max(db,25)
                and min(np.diff(curtain))-web>=max(web,25), "Check wall detail")
        row.update(major=major,use=use,clear_mm=gap,h_mm=h,Ash_req_mm2=ash,
                   end_mm=positions(end),web_mm=positions(curtain),web_max_mm=max(np.diff(curtain)))
        row["web_mean_mm"] = row.pop("web_pitch")


def positions(values):
    """Positions in mm as one text for the tables. [REF docs/source/components/nbc105/size480_cages.py.md]"""
    return " / ".join(f"{x:.6f}" for x in values)


def parallel_clearance(p, axis, tail, lanes):
    """Tail to each vertical. Separate bars, 20 mm assumed aggregate, IS 456 §26.3.2.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    gap = np.hypot(p[:,axis,None]-tail,p[:,1-axis,None]-lanes)-p[:,2,None]-12.5
    return float(gap.min()), float((gap-np.maximum(25,2*p[:,2,None])).min())


@lru_cache(None)
def tail_runs(wall, width, outer, inner, steel):
    """Keep the top and bottom hooks in separate planes, stagger by at least 50 mm.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    p = np.array(steel)
    start = 875 if wall else width-75
    runs = []
    for lanes in (outer,outer,inner,inner):
        if not lanes:
            break
        candidates = np.arange(start, 384.21-1e-6, -1)
        require(len(candidates)>0, "Insufficient hook envelope")
        for run in candidates:
            if parallel_clearance(p,0,run-width/2,lanes)[1] >= 0:
                break
        else:
            run = start
        runs.append(run)
        start = run-50
    return runs


def verticals(d, checks):
    """Centrelines in global mm. Vertical bars are assumed continuous through the joint.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    name = d["layout"]
    col = {}
    base, splices = [], []
    for key, c in d["columns"].items():
        n, bundle, corner = d["edges"][key]
        size, db, h = c["size"], c["diameter"], c["hoops"]
        require(math.isclose(((4*n-4)*bundle+4*corner)*rc.bar_area(db), c["area"]), "Cage count mismatch")
        pos = centres(size,db,n,bundle)
        points = column_points(size,db,n,bundle,corner)
        col[c["nodes"][1]] = (points, bundle)
        if c["storey"] == 1:
            base.append(foundation(name,"Column",key,db,c["nodes"][0]))
        splices.append(dict(layout=name, member=key, storey=c["storey"], db=db, rings=bundle, extra_per_corner=corner,
                     inner_centres_mm=positions(centres(size-2*(db+40),db,n,bundle)) if bundle==2 else '',
                     centres_mm=" / ".join(f"{x:.3f}" for x in pos), revised=key in d["updates"],
                     **splice(1000*c["height"]-1000, size-56-db/2, db, h["hoop_mm"], h["spacing_mm"], True)))
    wall = defaultdict(list)
    for r in checks:
        if r["layout"] != name:
            continue
        plane, _, interval = r["pier"].split("_")
        axis = int(plane[0] == "Y")
        centre = float(plane[1:])*1000
        lo, hi = [float(x)*1000 for x in interval[1:].split("-")]
        z, db, web = r["zone_mm"], r["db"], r["web_db"]
        require(math.isclose(hi-lo, 5*z), "Wall position differs")
        if r["storey"] == 1:
            for part, diameter in (("Boundary", db), ("Web", web)):
                base.append(foundation(name,part,r["pier"],diameter))
        def add(x, y, dia):
            wall[r["storey"]].append((centre+y, x, dia/2) if axis else (x, centre+y, dia/2))
        edge = 56+db/2
        end, curtain = wall_locations(z,db,r['nx'],r['web_cells'])
        for j, t in enumerate(end):
            for x in (lo+t,hi-t):
                for y in (-300+edge,300-edge):
                    add(x,y,db)
                if j in (0,r["nx"]-1):
                    add(x,0,db)
        for x in curtain:
            for y in (-240+web/2,240-web/2):
                add(lo+x,y,web)
    return col, {i:np.array(v) for i,v in wall.items()}, base, splices


@lru_cache(None)
def hook(run, top, bottom):
    """D25 90-degree trial, 200 mm inside mandrel. Depth measured down from beam top.

    [REF NBC105-2025 Annex A §4.4.2, printed pp. 70-74; docs/source/components/nbc105/size480_cages.py.md]
    """
    require(run >= 500*25/(4.85*math.sqrt(45)), "Insufficient projection")
    radius = 112.5
    angle = np.linspace(0, math.pi/2, 37)
    arc = np.column_stack((run-radius+radius*np.sin(angle),top+radius*(1-np.cos(angle))))
    points = np.vstack(([0.,top],arc,[run, top+radius+300]))
    if bottom:
        points[:,1] = 1000-points[:,1]
    return points


@lru_cache(None)
def windows(count, obstacles):
    """Joint-local trial lanes. Maximise transverse clearance while retaining 25 mm between bars.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    for gap in range(30,-33,-1):
        lanes = []
        pos = -186.5
        for _ in range(count):
            for lo, hi in obstacles:
                if lo-gap < pos < hi+gap:
                    pos = hi+gap
            if pos > 186.5:
                break
            lanes.append(pos)
            pos += 50
        if len(lanes) == count:
            return lanes
    raise ValueError("No route inside beam")


def cross_gap(a, b):
    """Minimum between two polyline families. Each list holds paths parallel to one plan axis.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    # Intersections with a perpendicular plane need checking also along the straight lengths.
    if not a or not b:
        return None
    def sample(lines):
        start = np.vstack([p[:-1] for p in lines])
        step = np.vstack([np.diff(p,axis=0) for p in lines])
        n = np.ceil(np.linalg.norm(step,axis=1)/5).astype(int)
        frac = (np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n))/np.repeat(n,n)
        return np.vstack((start.repeat(n,axis=0)+step.repeat(n,axis=0)*frac[:,None],
                          [p[-1] for p in lines]))
    return float(cKDTree(sample(a)).query(sample(b))[0].min()-25)


def vertical_clearances(walls):
    """All pairs in the same storey, including intersections of perpendicular walls.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    rows = []
    for level,p in sorted(walls.items()):
        # Include every pair whose possible gap is below the largest diameter / aggregate rule.
        ij = cKDTree(p[:,:2]).query_pairs(2*max(25,2*p[:,2].max()),output_type="ndarray")
        a, b = p[ij[:,0]],p[ij[:,1]]
        gap = np.linalg.norm(a[:,:2]-b[:,:2],axis=1)-a[:,2]-b[:,2]
        needed = np.maximum(25,2*np.maximum(a[:,2],b[:,2]))
        rows.append(dict(storey=level, verticals=len(p), overlaps=int(sum(gap<0)),
                         spacing_flags=int(sum(gap<needed-1e-6))))
    return rows


def stub_option(width, runs, p, axis, side, lanes):
    """Separate NBC Fig. 4-12 trial. Keep the entire bend beyond the original column face.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    require(len(runs) in (2,4), "Expected top and bottom hook pairs")
    length = 350
    paths = [width+275-50*i for i in range(len(runs))]
    # Smallest projection has its tangent 12.5 mm outside the original column.
    clear = min(parallel_clearance(p,axis,side*(x-width/2),lanes)[1] for x in paths)
    return dict(extension_mm=length, option_runs_mm=positions(paths),
                tangent_past_face_mm=min(paths)-112.5-width,
                beyond_b_mm=min(paths)-(width-40), end_to_link_clear_mm=length-275-12.5-25-16,
                parallel_surplus_mm=clear, gross_added_D_kN=.48*1.*length/1000*25,
                status="Alternative only. Check confinement, facade, loading and reanalyse.")


def joints(d, checks, schedule, anchors, options=None):
    """Check beam paths against vertical steel and perpendicular beam paths at shared supports.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    col, walls, bases, splices = verticals(d, checks)
    groups = defaultdict(list)
    for key, ref in d["beams"].items():
        for i, node in enumerate(ref["nodes"]):
            groups[node].append((key,i))
    rows, views = [], {}
    for node, members in groups.items():
        paths = [[], []]
        records = []
        for key,i in members:
            ref, r = d["beams"][key], schedule[key]
            axis, side = ref["axis"], 2*i-1
            width = ref["widths"][i]
            end = "IJ"[i]
            a = anchors[key,end]
            is_wall = a["support"] == "wall"
            if is_wall:
                p = walls[r["storey"]].copy()
                p[:,:2] -= np.array(ref["xyz"][i][:2])*1000
                p = p[(abs(p[:,1-axis])<=300) & (side*p[:,axis] >= -300) & (side*p[:,axis] <= 610)]
                bundle = 1
            else:
                points, bundle = col[node]
                p = np.array(points)
            require(len(p), "Joint without vertical steel")
            if is_wall:
                # Include both wall axes in the section plot.
                full_wall = walls[r["storey"]].copy()
                full_wall[:,:2] -= np.array(ref["xyz"][i][:2])*1000
                full_wall = full_wall[(abs(full_wall[:,:2]) <= 650).all(axis=1)]
            turns = a["detail"] == "hook"
            offsets = tuple(sorted(set((y-rad-12.5,y+rad+12.5) for y,rad in p[:,[1-axis,2]])))
            lanes = windows(r["outer"], offsets)
            if turns:
                steel = tuple(sorted((side*v[axis],v[1-axis],v[2]) for v in p))
                lengths = tail_runs(is_wall,width,tuple(lanes),tuple(lanes[:r["inner"]]),steel)
            margin = parallel = surplus = math.inf
            tails = []
            for layer,n in enumerate([r["outer"], r["inner"]]):
                if not n:
                    continue
                top = r["edge_mm"]+12.5+50*layer
                for bottom in (False, True):
                    # Stagger opposing tails even when the 12db extensions overlap in elevation.
                    if turns:
                        run = lengths[len(tails)]
                        clear, extra = parallel_clearance(p,axis,side*(run-width/2),lanes[:n])
                        parallel, surplus = min(parallel,clear), min(surplus,extra)
                        tails.append(run)
                        local = hook(run,top,bottom)
                    else:
                        y = 1000-top if bottom else top
                        local = np.array([[0,y],[width,y]])
                    for lane in lanes[:n]:
                        xyz = np.empty((len(local),3))
                        xyz[:,axis] = side*(local[:,0]-width/2)
                        xyz[:,1-axis] = lane
                        xyz[:,2] = local[:,1]
                        paths[axis].append(xyz)
                        # Projection is exact against full-height vertical centre lines.
                        long = np.maximum(np.maximum(min(xyz[:,axis])-p[:,axis],p[:,axis]-max(xyz[:,axis])),0.)
                        margin = min(margin,float(min(np.hypot(long,p[:,1-axis]-lane)-p[:,2]-12.5)))
            if turns and not is_wall and options is not None:
                options.append(dict(layout=d["layout"],beam=key,end=end,storey=r["storey"],
                    **stub_option(width,tails,p,axis,side,lanes)))
            # Equation (b) is checked independently of the shorter equation (a).
            records.append(dict(projection_short_mm=max(0.,width-40-min(tails)) if turns else 0.,
                min_projection_mm=min(tails) if turns else width,
                projection_a_ok=(min(tails) if turns else width) >= a["required_mm"],
                layout=d["layout"], beam=key, end=end, storey=r["storey"],
                support=a["support"], kind=a["detail"], column_rings="" if is_wall else bundle,
                parallel_gap_mm=round(parallel,4) if turns else "", parallel_short_mm=max(0.,-surplus),
                tail_to_tail_clear_mm=min(-np.diff(tails))-25 if turns else "",
                lane_clear_mm=min(np.diff(lanes))-25,
                x_m=ref["xyz"][i][0], y_m=ref["xyz"][i][1], axis=r["direction"],
                lanes_mm=" / ".join(f"{v:g}" for v in lanes), vertical_gap_mm=round(margin,3),
                mandrel_mm=200 if turns else 0, tail_mm=300 if turns else 0,
                runs_mm=" / ".join(f"{v:g}" for v in tails), length_a_mm=round(a["required_mm"],3),
                far_cover_target_mm=width-40 if turns else "", check_b=("VERIFY CORE" if min(tails)>=width-40 else "SHORT") if turns else "Through"))
        gap = cross_gap(*paths) if any(v["kind"] == "hook" for v in records) else None
        for row in records:
            row.update(cross_gap_sample_mm="" if gap is None else round(gap,3),
                       interference=row["vertical_gap_mm"] < 0 or (gap is not None and gap < -.001))
        rows.extend(records)
        # Keep representative trace geometry only, without solver tags.
        if any(v["kind"] == "hook" for v in records):
            score = min([r["vertical_gap_mm"] for r in records]+[gap if gap is not None else 999])
            kind = records[0]["support"]
            if kind not in views or score < views[kind][0]:
                views[kind] = (score,records[0],full_wall if is_wall else p,paths)
    require(len(rows)==1500, "Incomplete end inventory")
    return rows, bases, splices, list(views.values())
def verify_methods(review, linear):
    """Recalculate base shears and compare both methods to the 25-storey envelopes.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    import json
    from components.nbc105.clause_07_modal_response_spectrum import cqc_correlation_matrix

    def key(row):
        return row["layout"],row["state"],row["axis"]

    def match(actual, expected, what):
        require(math.isclose(float(actual),float(expected),rel_tol=1e-7,abs_tol=1e-8), f"Mismatch in {what}")

    def raw(source, kind):
        path = Path(source[kind]).resolve()
        require(path.is_relative_to((review.parents[1]/source["layout"]).resolve()), "Foreign solver output")
        return json.loads(path.read_text(encoding="utf-8-sig"))

    sources = {key(s):s for s in q.read_csv(review/"Sources.csv")}
    levels = q.read_csv(review/"Storeys.csv")
    pairs = []
    for row in linear:
        name,state,axis = k = key(row)
        s = sources[k]
        esm, modal, cases = (raw(s,x) for x in ("ESM","modal","MRSM"))
        require(esm["model_sha256"]==modal["model_sha256"]==s["model"]
                and esm["config_sha256"]==modal["model_config_sha256"]==s["config"]
                and esm["limit_state"]==modal["limit_state"]==state, "Different linear model")
        force = float(row["Cd"])*float(row["W_kN"])
        info = esm["esm_axes"][axis]
        for field,value in (("base_shear_kN",force),("seismic_weight_kN",row["W_kN"]),("adopted_s",row["T_ESM_s"])):
            match(info[field],value,field)
        match(force,row["ESM_kN"],"ESM §6")
        match(esm["summary"][axis]["design_drift"]*100,row["ESM_pct"],"ESM edge drift")
        match(modal[f"cumulative_U{axis}_percent"],row["mass_pct"],"mass")
        require(str(info["eligible"])==row["ESM_eligible"], "ESM applicability changed")
        floors = sorted((x for x in levels if key(x)==k),key=lambda x:int(x["storey"]))
        require([int(x["storey"]) for x in floors]==list(range(1,26)), "Missing storey")
        for method in ("ESM","MRSM"):
            match(max(float(x[method+"_edge_pct"]) for x in floors),row[method+"_pct"],method+" drift")
        envelope = np.zeros(25)
        for sign,code in ((0,"0"),(1,"plus"),(-1,"minus")):
            label = axis+"_E"+code
            v = cases[label]
            require(v["model_sha256"]==s["model"] and v["modal_numeric_sha256"]==modal["modal_numeric_sha256"]
                    and v["limit_state"]==state and v["axis"]==axis and v["accidental_eccentricity_sign"]==sign
                    and v["combination"].startswith("CQC"), "Different spectrum basis")
            damping = v["spectrum_basis"]["modal_damping_ratio"]
            omega = [x["omega_rad_s"] for x in v["modal_rows"]]
            shear = np.asarray(v["modal_base_shears_kN"])
            require(len(omega)==len(shear)==modal["returned_modes"], "Missing modes")
            rho = cqc_correlation_matrix(omega,damping)
            base = math.sqrt(shear @ rho @ shear)
            scale = max(1.,force/base)
            match(base,v["unscaled_modal_base_shear_kN"],"raw CQC")
            match(force,v["reference_ESM_base_shear_kN"],"reference shear")
            match(scale,v["force_scale"],"§7.5 force factor")
            match(scale*base,v["scaled_modal_base_shear_kN"],"MRSM base")
            match(v["displacement_scale_from_7_5"],1,"unscaled displacement")
            require([x["story_number"] for x in v["stories"]]==list(range(1,26)), "Incomplete modal storeys")
            drift = np.array([x["design_drift_ratio"]*100 for x in v["stories"]])
            envelope = np.maximum(envelope,drift)
            pairs.append(dict(layout=name,state=state,case=label,modes=len(omega),damping=damping,
                              ESM_kN=force,CQC_kN=base,scale=scale,MRSM_kN=scale*base,
                              MRSM_peak_pct=max(drift),mass_pct=v["mass_participation_percent"]))
        for floor,value in zip(floors,envelope,strict=True):
            match(value,floor["MRSM_edge_pct"],"MRSM floor envelope")
    combinations = [{k:v for k,v in r.items() if k!="file"} for r in q.read_csv(review/"Combinations.csv")]
    for name in {r["layout"] for r in linear}:
        labels = [x["case"] for x in combinations if x["layout"]==name and x["status"]=="SOLVER_OUTPUT"]
        require(len(set(labels))==len(labels)==49 and "ULS_GRAVITY" in labels, "Incomplete combinations")
        for method in ("ESM","MRSM"):
            for state,count in (("ULS",16),("SLS",8)):
                require(sum(x.startswith(f"{method}_{state}_") for x in labels)==count, "Incomplete "+method)
    return dict(MethodChecks=pairs,Storeys=levels,Combinations=combinations)


def linear_review(studies,review):
    """Retain the recorded method eligibility, scaling and drift with each coordinated schedule.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    layouts = {d["layout"]:d for d in studies}
    def indexed(file):
        rows = q.read_csv(review/file)
        out = {(r["layout"],r["state"],r["axis"]):r for r in rows}
        require(len(out)==len(rows)==28, "Incomplete linear review")
        return out
    direct, sources = indexed("Direct.csv"), indexed("Sources.csv")
    gravity = {r["layout"]:r for r in q.read_csv(review/"Gravity.csv")}
    rows = []
    for name, d in layouts.items():
        g = gravity[name]
        require(int(g["supports"])==32 and abs(float(g["load_kN"])-float(g["reaction_kN"]))<.01,
                "Gravity reaction mismatch")
        for state in ("ULS","SLS"):
            for axis in ("X","Y"):
                key = name,state,axis
                r,s = direct[key],sources[key]
                require((s["model"],s["config"])==(d["model"],d["config"]), "Stale linear review")
                v = {k:float(r[k]) for k in ("ESM_pct","MRSM_pct","limit_pct","mass_pct","MRSM_raw_kN",
                                              "scale","MRSM_kN","ESM_kN")}
                require(all(math.isfinite(x) and x>0 for x in v.values())
                        and math.isclose(v["MRSM_raw_kN"]*v["scale"],v["MRSM_kN"],rel_tol=1e-6),
                        "Invalid linear values")
                rows.append(dict(**r,gravity_kN=g["load_kN"],gravity_residual_kN=g["residual_kN"],
                    drift_over=max(v["ESM_pct"],v["MRSM_pct"])>v["limit_pct"],
                    mass_short=v["mass_pct"]<90, shear_short=v["MRSM_kN"]<v["ESM_kN"]-.01))
    return rows



def section_register(studies,root):
    """Bind the report to the actual seven designs and retained models, independent of folder names.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    import json
    from components.model.outrigger_layout import MODEL, CONFIG
    rows, checks = [], []
    for d in studies:
        name = d["layout"]
        folder = root/name
        path = b.D.latest_design(folder,d["model"])
        require(path and q.sha256_file(path)==d["design"] and q.sha256_file(folder/MODEL)==d["model"]
                and q.sha256_file(folder/CONFIG)==d["config"], "Model or reinforcement changed during check")
        saved = json.loads(path.read_bytes())
        require(saved["model_sha256"]==d["model"] and saved["steel_fy_MPa"]==500, "Different bar design")
        members = saved["beams"]+saved["columns"]+saved["walls"]+saved["coupling_beams"]+saved["slabs"]
        require(all(v["fck_MPa"]==45 for v in members)
                and {(v["width_mm"],v["depth_mm"]) for v in saved["beams"]}=={(480,1000)}
                and {v["size_mm"] for v in saved["columns"]}=={1100,1250}
                and {v["thickness_mm"] for v in saved["walls"]}=={600}
                and {(round(v["thickness_m"]*1000),round(v["depth_m"]*1000))
                     for v in saved["coupling_beams"]}=={(600,1500)}
                and {v["thickness_mm"] for v in saved["slabs"]}=={140}, "Different concrete sections")
        braces = {(v["section"],v["brace_layout"]) for v in saved["braces"]}
        dampers = {(v["Cd"],v["alpha"],v["K_kN_m"]) for v in saved.get("dampers",[])}
        require(len(braces)==int(name in ("M1","M3","M4","M5","M6")) and
                len(dampers)==int(name in ("M2","M4","M6")), "Device or brace layout changed")
        section, pattern = next(iter(braces),("",""))
        cd, alpha, stiffness = next(iter(dampers),("","",""))
        rows.append(dict(layout=name,beam_mm="480 x 1000",square_columns_mm="1100 / 1250",slab_mm=140,
                         wall_mm=600,coupling_mm="600 x 1500",concrete="M45",bars="Fe500",
                         brace=section,pattern=pattern,Cd=cd,alpha=alpha,K_kN_m=stiffness,
                         model=d["model"],config=d["config"],source_design=d["design"]))
        for family,v in saved["summary"].items():
            checks.append(dict(layout=name,family=family,designed=v["designed"],flags=v["not_satisfied"],
                               highest_use=v.get("highest_use",""),governing=v.get("highest_use_member","")))
    require(len({(r["brace"],r["pattern"]) for r in rows if r["brace"]})==1
            and len({(r["Cd"],r["alpha"],r["K_kN_m"]) for r in rows if r["Cd"]})==1,
            "Mixed steel or device properties across layouts")
    return dict(Sections=rows,SourceChecks=checks)


def common_stubs(rows):
    """Equal geometry at corresponding ends across M0–M6. Unfactored additional loads only.

    [REF NBC105-2025 Annex A Fig.4-12 p.73, §5.2 Table 5-1]
    """
    by_end = defaultdict(list)
    for r in rows:
        by_end[r["beam"],r["end"]].append(r)
    for group in by_end.values():
        require(len(group)==7 and {r["layout"] for r in group}=={f"M{i}" for i in range(7)}
                and len({(r["storey"],r["width_mm"],r["dx"],r["dy"],r["x_m"],r["y_m"])
                         for r in group})==1, "Exterior support geometry differs")
        length = max(r["extension_mm"] for r in group)
        weight = .48*length/1000*25
        for r in group:
            arm = (r["width_mm"]+length)/2000
            r.update(common_extension_mm=length,common_D_kN=weight,Fz_kN=-weight,
                     Mx_kNm=-r["dy"]*arm*weight,My_kNm=r["dx"]*arm*weight)


def reinforcement_links(root, sections):
    """Read-only comparison with the input copies prepared by the nonlinear runner.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    import json
    rows = []
    for ref in sections:
        name = ref["layout"]
        folder = root/name/"07_NONLINEAR_TIME_HISTORY"/"DAMPED_OUTRIGGER"
        folders = sorted(p.parent for p in folder.glob("*/Inputs.json"))
        for path in folders or [None]:
            state, actual, key = "No run", "", ""
            match = False
            if path:
                state = next((s for s in ("Failed","Completed") if (path/(s+".json")).exists()),"Unfinished")
                try:
                    info = json.loads((path/"Inputs.json").read_bytes())
                    key = info["model_sha256"]
                    cfg = json.loads((path/"Nonlinear_RC_Config.json").read_bytes())
                    steel = path/"Reinforcement_Design.json"
                    actual = q.sha256_file(steel)
                    match = (info["layout"] == name and info["config_sha256"] == ref["config"]
                             and key == cfg["expected_model_sha256"] == ref["model"]
                             and actual == cfg["expected_reinforcement_sha256"] == ref["source_design"]
                             and Path(cfg["reinforcement_design"]).resolve() == steel.resolve())
                except (OSError,KeyError,ValueError,TypeError):
                    state += " / incomplete inputs"
            rows.append(dict(layout=name,run=path.name if path else "",state=state,
                             alignment=("MATCH" if match else "CHECK") if path else "NO COPY",
                             model=key,source_design=ref["source_design"],run_design=actual))
    return rows


def shared_panel(t):
    """Keep the exact saved bars, alternative steel and stub loading distinct.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    lines = []
    for ref in t["Sections"]:
        name = ref["layout"]
        def subset(key):
            return [r for r in t[key] if r["layout"]==name]
        fixed = subset("SharedColumns")
        links = subset("ReinforcementLinks")
        ends = subset("SourceAnchorage")
        tests, trials = subset("AnnexB"), subset("TransferTrial")
        values = [name, *(f'{max(r[k] for r in fixed):.4f}' for k in ("Gravity","ESM_ULS","MRSM_ULS","Frame25_PD")),
                  sum(r["MRSM_source"]>1 for r in tests),len(trials),sum(r["proposed"]=="OPEN" for r in trials),
                  sum(not r["projection_ok"] for r in ends), f'{sum(r["common_D_kN"] for r in ends):,.1f}',
                  sum(r["alignment"]=="MATCH" for r in links),sum(r["alignment"]=="CHECK" for r in links)]
        lines.append("<tr>"+"".join(f"<td>{v}</td>" for v in values)+"</tr>")
    headers = ("Layout","Gravity","ULS ESM","ULS MRSM","Frame 25% P-Δ","B · MRSM over","B · trials",
               "B · open PMM","Stub short","Added D kN","Matched copies","Check copies")
    return """<h2>Saved column bars · axial force and biaxial bending</h2>
<p>First four ratios use the saved reinforcement. Values over 1 exceed the interaction limit.
MRSM governs the ULS method. ESM remains a comparison. Frame 25% is the independent frame with P-Δ.</p>
<div style="overflow:auto"><table><thead><tr>"""+"".join(f"<th>{v}</th>" for v in headers)+"""</tr></thead>
<tbody>"""+"".join(lines)+"""</tbody></table></div>
<p><a href="SharedColumns.csv">Saved column schedule and paired demands</a>
<a href="ReinforcementLinks.csv">Model, configuration and reinforcement copies</a>
<a href="SourceAnchorage.csv">Fig. 4-12 stubs and additional joint loads</a></p>
<p>Stub short counts remaining projection or depth exceptions after a proposed extension.
Added D uses the same extension at corresponding ends in all seven layouts. Check confinement and rerun with the added mass and eccentric loads before adoption.
The drawings below show the earlier D25 study.</p>
<p>Annex B is a separate transfer sensitivity. B · MRSM over uses the saved bars.
Trials cover exceedances of the source or separated bars under either method. Open PMM counts trials without a local solution.
The trial bars have no effect on the shared model or on existing jobs. Verify joints, ties, splices and adjacent storeys before use.</p>
<p>""" + ("<a href='AnnexB.csv'>Annex B sensitivity</a>" if t["AnnexB"] else "") + (
        "<a href='TransferTrial.csv'>Local trial coordinates</a>" if t["TransferTrial"] else "") + """
<a href="IS_Piers.csv">Separate IS pier shear</a><a href="Diagonals.csv">Coupling shear</a></p>"""


def design(studies, review):
    """Route the bars of the common schedule and check paths, splices and starters.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    t = detailing(studies,route=True)
    recheck(studies,t["WallChecks"])
    beams = {r["beam"]:r for r in t["Schedule"]}
    anchors = {(r["beam"],r["end"]):r for r in t["Anchorage"]}
    output = {k:t[k] for k in ("Schedule","BeamChecks","Columns","Joints","WallChecks","BuildingPD","Stability")}
    output.update(SharedColumns=[],AnnexB=[],TransferTrial=[],SourceAnchorage=[],Summary=[],Linear=linear_review(studies,review),BeamUtilization=[],ColumnUtilization=[],WallVerticals=[],StubOption=[],IS_Piers=[],Diagonals=[],SupportReactions=[],Starters=[],
                  ColumnSplices=[],BeamSplices=[],JointPaths=[],WallSplices=[])
    output.update(verify_methods(review,output["Linear"]))
    output.update(section_register(studies,review.parents[1]))
    output["ReinforcementLinks"] = reinforcement_links(review.parents[1],output["Sections"])
    output["MemberChecks"] = [{k:v for k,v in row.items() if k!="file"}
                              for row in q.read_csv(review/"MemberChecks.csv")]
    for key,r in beams.items():
        output["BeamSplices"].append(dict(beam=key,level=r["storey"],
            **splice(r["clear_m"]*1000,r["effective_depth_mm"],25,16,100,False)))
    for w in t["WallChecks"]:
        for kind,db in [("End",w["db"]),("Web",w["web_db"])]:
            output["WallSplices"].append(dict(layout=w["layout"],pier=w["pier"],kind=kind,
                db=db, tension_mm=ld(db), pitch_mm=75, leg_mm=16, Atr_mm2=75*db/50,
                proposal="Continuous at opening and base, qualify staggered couplers outside yielding zones"))
    examples = []
    for d,base in zip(studies,t["Summary"],strict=True):
        name = d["layout"]
        print("Routing "+name,flush=True)
        paths,foot,col,views = joints(d,t["WallChecks"],beams,anchors,output["StubOption"])
        output["SharedColumns"].extend(d["source_columns"])
        output["AnnexB"].extend(d["annex_b"])
        output["TransferTrial"].extend(d["transfer_options"])
        output["SourceAnchorage"].extend(source_anchors(d,paths))
        output["JointPaths"].extend(paths)
        output["Starters"].extend(foot)
        output["ColumnSplices"].extend(col)
        output["ColumnUtilization"].extend(d["method_pmm"])
        output["SupportReactions"].extend(d["supports"])
        output["IS_Piers"].extend(d["iso"])
        output["Diagonals"].extend(d["diagonal"])
        for score,r,p,lines in views:
            examples.append(dict(label=f"{name} {r['support']} | L{r['storey']} | grid ({r['x_m']}, {r['y_m']})",
                                 bars=np.round(p,2).tolist(),lines=[[np.round(v,2).tolist() for v in axis] for axis in lines]))
        own = [r for r in t["WallChecks"] if r["layout"]==name]
        vertical = vertical_clearances(verticals(d,own)[1])
        output["WallVerticals"].extend(dict(layout=name,**r) for r in vertical)
        output["BeamUtilization"].append(dict(layout=name,**{k:base[k] for k in b.FAMILIES}))
        output["Summary"].append(dict(layout=name,
            standalone_transfer_flags=sum(any(v[k] != "" and v[k]>1 for k in
                ("ESM_only_transfer","MRSM_only_transfer")) for v in d["method_pmm"]),
            contacts=sum(x["vertical_gap_mm"]==0 for x in paths),
            nominal_below_10mm=sum(x["vertical_gap_mm"]<10 for x in paths),
            parallel_flags=sum(x["parallel_short_mm"]>1e-6 or x["lane_clear_mm"]<25-1e-6
                               or (x["kind"]=="hook" and x["tail_to_tail_clear_mm"]<25-1e-6) for x in paths),
            wall_spacing=sum(x["spacing_flags"] for x in vertical),
            projection_a_short=sum(not x["projection_a_ok"] for x in paths),
            projection_b_short=sum(x["projection_short_mm"]>0 for x in paths),
            wall_flags=sum(x["use"]>1 or not x["code_ratio_ok"] for x in own),
            wall_peak=max(x["use"] for x in own),
            IS_previous=sum(x["previous"] for x in d["iso"]),
            IS_ESM_ULS=sum(x["ESM_ULS"]>1 for x in d["iso"]),IS_MRSM_ULS=sum(x["MRSM_ULS"]>1 for x in d["iso"]),
            IS_peak=max(x["ULS_use"] for x in d["iso"]),
            separate_coupling=sum(x["separate_flag"] for x in d["diagonal"]),
            beam_flags=base["beam_flags"],column_flags=base["column_flags"],joint_flags=base["joint_flags"],
            beam_peak=max(base[k] for k in b.FAMILIES),revised_columns=len(d["updates"]),
            path_interferences=sum(x["interference"] for x in paths),
            min_Fz_kN=min(x["min_Fz_kN"] for x in d["supports"]),
            model=d["model"],config=d["config"],source_design=d["design"]))
    common_stubs(output["SourceAnchorage"])
    return output, examples


def page(t,examples):
    """Build the page of the results as HTML text.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    import json
    links = " ".join(f'<a href="{key}.csv">{key} ({len(v):,})</a>' for key,v in t.items() if v)
    from html import escape
    steel = escape(next(x["brace"] for x in t["Sections"] if x["brace"]))
    fields = list(t["Summary"][0])[:-3]
    header = "".join(f"<th>{k.replace('_',' ')}</th>" for k in fields)
    rows = "".join("<tr>"+"".join(f"<td>{round(r[k],4) if isinstance(r[k],float) else r[k]}</td>"
                                   for k in fields)+"</tr>" for r in t["Summary"])
    return """<!doctype html><html lang="en"><meta charset="utf-8"><title>Size480 | Shared reinforcement</title>
<style>body{font:16px/1.5 system-ui;color:#132f45;max-width:1450px;margin:auto;padding:2%}
aside{background:#fff2ce;padding:16px}select{padding:8px}th,td{padding:6px;text-align:right;border-bottom:1px solid #cdd}
th{background:#15334a;color:white}table{font-size:14px;border-collapse:collapse}a{display:inline-block;padding:6px;color:#075d61}
canvas{background:#eff4f8;width:100%;max-width:950px;display:block;touch-action:none;cursor:grab}</style>
<h1>Size480 · """+steel+""" · ESM and MRSM</h1>
"""+shared_panel(t)+"""
<p><a href="Sections.csv">Shared sections and model hashes</a>
<a href="SourceChecks.csv">Source reinforcement checks</a>
<a href="MemberChecks.csv">Independent sizing by method</a></p>
<p>The source design and independent bar proposal share member dimensions. The proposed bar positions differ.
Check transfer columns separately in ColumnUtilization. No nonlinear inputs are replaced.</p>
<aside>Research design only. IS wall and coupling shear exceptions, hook projection under NBC §4.4.2(b),
splice qualification, 3D shop coordination and foundation design remain open. Counts refer to member or end records.
Use Linear for saved gravity, drift, mass and shear scaling. ESM is a comparison where eligibility is false.
Nominal path checks exclude links, slab reinforcement, diagonal cages and installation tolerances.</aside>
<p>Independent D25 bars · 50 mm minimum centres in each row · 300 mm straight tails.
The 10 mm crossing alert is a project warning. Parallel runs have a separate spacing check.
Projection b short counts ends where at least one hook centre falls short of depth less 40 mm cover.
A zero contact count alone cannot establish anchorage.</p>
<p><a href="StubOption.csv">NBC Fig. 4-12 stub alternative</a> · 350 mm extension at column hooks only. Additional self-weight requires a new model and analysis. The tables and views below retain the original structure.</p>
<h2>Gravity, ESM and MRSM</h2>
<p><a href="Linear.csv">Both directions and limit states</a>
<a href="MethodChecks.csv">Base shear and CQC by eccentricity</a>
<a href="Storeys.csv">All storeys</a>
<a href="Combinations.csv">Signed combinations</a>
<a href="BeamUtilization.csv">Beam utilization by method</a>
<a href="ColumnUtilization.csv">Column PMM and separate brace transfer sensitivity</a></p>
<h2>Independent D25 study · original supports without extensions</h2><div style="overflow:auto"><table><thead><tr>"""+header+"</tr></thead>"+rows+"""</table></div>
<p>IS ratios use ULS shear with the any-combination axial trigger. The ESM and MRSM counts overlap.
Column, beam and joint flags refer to the recalculated strength screens. Negative vertical reactions require uplift review.</p>
<h2>Joint views</h2><select id="picker"></select>
<p>Drag to rotate a representative wall or column joint from each layout. Blue and orange show beam centre lines.
Grey shows vertical bar positions. Widths reflect diameters. Depth order is schematic. Dimensions in the tables are mm.</p>
<canvas width="1000" height="760" id="view"></canvas>
<h2>Calculation tables</h2>"""+links+"""
<p>Use the accompanying method guide for scope and exclusions. The model retains the saved elastic Size480 mesh.
The routes are local trials. Check continuity between ends before detailing. No construction approval.</p>
<script>
const views="""+json.dumps(examples,separators=(",",":"))+""";
const sel=document.querySelector('#picker'),can=document.querySelector('#view'),ctx=can.getContext('2d');
views.forEach((r,i)=>sel.add(new Option(r.label,i)));
let a=.6,b=.38;
function draw(){
 const v=views[+sel.value];ctx.clearRect(0,0,1000,760);
 function line(path,color,w){
  ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=w;
  path.forEach(([x,y,z])=>ctx.lineTo(500+.45*(x*Math.cos(a)-y*Math.sin(a)),
  380+.45*((x*Math.sin(a)+y*Math.cos(a))*Math.sin(b)+(z-500)*Math.cos(b))));ctx.stroke()
 }
 v.bars.forEach(([x,y,r])=>line([[x,y,-100],[x,y,1100]],'#7b889580',.9*r));
 v.lines.forEach((s,i)=>s.forEach(p=>line(p,i?'#bc5618':'#095eaa',11.25)))
}
can.onpointerdown=e=>can.setPointerCapture(e.pointerId);
can.onpointermove=e=>{if(can.hasPointerCapture(e.pointerId)){a+=e.movementX*.012;b+=e.movementY*.012;draw()}};
sel.onchange=draw;draw()
</script></html>"""


def run(root):
    """Run the study of all layouts and save its tables and page.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    root, source = b.linear_study(root)
    review = max((p.parent for p in root.glob("Linear_review/20*/Review.html")
                  if p.with_name("MemberChecks.csv").is_file()), default=None)
    require(review is not None, "Build the M0–M6 recorder dashboard before checking sections")
    studies = []
    for i in range(7):
        print(f"Checking M{i}", flush=True)
        studies.append(solve(root, review, f"M{i}"))
    data, views = design(studies,review)
    require(b.linear_study(root)[1] == source, "Layouts changed during redesign")
    out = root/q.report_folder.NAME/"Cages480"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    for name, rows in data.items():
        if not rows:
            continue
        with (out/(name+".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    report = out/"Cages480.html"
    report.write_text(page(data,views), encoding="utf-8", newline="\n")
    q.report_folder.save_index(out, [
        dict(layout="M0-M6", stage="Cages480", report=p.stem, basis=root.name, file=p.name,
             saved=datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
             size_kB=round(p.stat().st_size/1000, 2), state="Proposal", sha256=q.sha256_file(p), source="")
        for p in sorted(out.iterdir())])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    report = run(args.root)
    print(f"[RESULT] {report}")
    if args.open:
        webbrowser.open(report.as_uri())
