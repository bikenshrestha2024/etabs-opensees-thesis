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
    cols = {c["column"]:rc.saved_cage(c) for c in design["columns"]}
    require(len(cols) == 450 and len(diag) == 100, "Incomplete schedule")
    return dict(updates=adjust(case.payload,design,a),iso=shear(name, design, a), diagonal=diag, edges=cols)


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
    """Bar centres of a square column cage in mm from the column axis.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    a = size/2-56-db/2
    default = tuple(np.linspace(-a,a,n))
    r = db*bundle/2+12.5
    lanes = windows(6,tuple((x-r,x+r) for x in default))
    if min(abs(x-y)-r for x in default for y in lanes) >= 0:
        return default
    if bundle == 2 and n == 8:
        positive = [90.,250.,364.,a]
    elif bundle == 2 and n % 2 == 0:    # two beam-bar lanes at the axis, two on each side, the other pairs spread evenly
        positive = [80.,*np.linspace(230.,a,n//2-1)]
    else:
        positive = np.linspace(170. if n%2 else 110., a, n//2)
    out = tuple(sorted(list(positive)+[-x for x in positive]+[0.]*(n%2)))
    require(len(out)==n and min(np.diff(out)) >= db*bundle+40, "Check transverse lanes")
    return out


def cage_layers(size, cage):
    """Depth in mm and steel area of every bar row. Third corner bars count with the outer rows, as in the column design.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    area = rc.bar_area(cage.diameter)
    return [(size/2+y, area*(cage.bundle*cage.per_side+2*cage.corner if j in (0,cage.per_side-1) else 2*cage.bundle))
            for j,y in enumerate(centres(size,cage.diameter,cage.per_side,cage.bundle))]


def cage_points(size, cage):
    """Plan position and envelope radius in mm of every bar or pair, with the third bar inside each corner.

    A pair in contact has the envelope radius of one bar diameter. Its third bar touches both bars on the inner side of the corner.
    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    db, a = cage.diameter, size/2-56-cage.diameter/2
    pos = centres(size,db,cage.per_side,cage.bundle)
    radius = db/2 if cage.bundle == 1 else db
    points = [(x,y,radius) for x in pos for y in (-a,a)]
    points += [(x,y,radius) for x in (-a,a) for y in pos[1:-1]]
    if cage.corner:
        inner = a-db*math.sqrt(3/8)
        points += [(x,y,db/2) for x in (-inner,inner) for y in (-inner,inner)]
    return points


def adjust(data, design, actions):
    """Recheck symmetric position changes with all paired axial and bending actions.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    place = {int(f["tag"])-q.FRAME_SOLVER_TAG_BASE:j for j,f in enumerate(actions.frames)}
    updates = {}
    for c in design["columns"]:
        size, db, n, bundle = c["size_mm"], c["bar_mm"], c["bars_per_side"], c["bundle"]
        pos = centres(size, db, n, bundle)
        if np.allclose(np.diff(pos),pos[1]-pos[0]):
            continue
        cage = rc.saved_cage(c)
        curve = rc.interaction(size,size,cage_layers(size,cage),45,500)
        v, cases = actions.sets("frame",place[c["segment"]],[0,4,5])
        height = data["frames"][c["segment"]]["length"]
        require(c["fck_MPa"]==45 and math.isclose(height,3.8), "Check column basis")
        ratios = rc.column_use(cage,-v[:,0],v[:,1],v[:,2],size=size,edge=56,fck=45,fy=500,
                               height_mm=height*1000,curve=curve)
        mr = rc.moment_capacity(curve,-v[cases>0,0])
        require(np.isfinite(ratios).all() and np.isfinite(mr).all(), "Cage axial range")
        updates[c["column"]] = dict(PMM=max(ratios),Mr=min(mr))
        link = max(np.diff(pos))+db*bundle+32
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


def verticals(d, checks):
    """Centrelines in global mm. Vertical bars are assumed continuous through the joint.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    name = d["layout"]
    col = {}
    base, splices = [], []
    for key, c in d["columns"].items():
        cage = d["edges"][key]
        n, bundle = cage.per_side, cage.bundle
        size, db, h = c["size"], c["diameter"], c["hoops"]
        require(math.isclose(cage.area, c["area"]), "Cage count mismatch")
        # A bundled pair occupies an envelope. Exact orientation requires its fabrication section.
        pos = centres(size,db,n,bundle)
        points = cage_points(size,cage)
        col[c["nodes"][1]] = (points, bundle)
        if c["storey"] == 1:
            base.append(foundation(name,"Column",key,db,c["nodes"][0]))
        splices.append(dict(layout=name, member=key, storey=c["storey"], db=db, bundle=bundle,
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
        for j, t in enumerate(np.linspace(edge,z-edge,r["nx"])):
            for x in (lo+t,hi-t):
                for y in (-300+edge,300-edge):
                    add(x,y,db)
                if j in (0,r["nx"]-1):
                    add(x,0,db)
        for j in range(r["web_cells"]):
            for y in (-240+web/2,240-web/2):
                add(lo+z+(j+.5)*r["web_pitch"],y,web)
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


def joints(d, checks, schedule, anchors):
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
            margin = math.inf
            tails = []
            for layer,n in enumerate([r["outer"], r["inner"]]):
                if not n:
                    continue
                top = r["edge_mm"]+12.5+50*layer
                for bottom in (False, True):
                    # Stagger opposing tails even when the 12db extensions overlap in elevation.
                    run = (875 if is_wall else width-75)-100*layer-50*bottom
                    if turns:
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
            records.append(dict(layout=d["layout"], beam=key, end=end, storey=r["storey"],
                support=a["support"], kind=a["detail"], bundle=bundle,
                x_m=ref["xyz"][i][0], y_m=ref["xyz"][i][1], axis=r["direction"],
                lanes_mm=" / ".join(f"{v:g}" for v in lanes), vertical_gap_mm=round(margin,3),
                mandrel_mm=200 if turns else 0, tail_mm=300 if turns else 0,
                runs_mm=" / ".join(f"{v:g}" for v in tails), length_a_mm=round(a["required_mm"],3),
                far_cover_target_mm=width-40 if turns else "", check_b="REVIEW 4.4.2(b)" if turns else "Through"))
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

def design(studies):
    """Route the bars of the common schedule and check paths, splices and starters.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    t = detailing(studies,route=True)
    beams = {r["beam"]:r for r in t["Schedule"]}
    anchors = {(r["beam"],r["end"]):r for r in t["Anchorage"]}
    output = {k:t[k] for k in ("Schedule","BeamChecks","Columns","Joints","WallChecks")}
    output.update(Summary=[],IS_Piers=[],Diagonals=[],SupportReactions=[],Starters=[],
                  ColumnSplices=[],BeamSplices=[],JointPaths=[],WallSplices=[])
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
        paths,foot,col,views = joints(d,t["WallChecks"],beams,anchors)
        output["JointPaths"].extend(paths)
        output["Starters"].extend(foot)
        output["ColumnSplices"].extend(col)
        output["SupportReactions"].extend(d["supports"])
        output["IS_Piers"].extend(d["iso"])
        output["Diagonals"].extend(d["diagonal"])
        for score,r,p,lines in views:
            examples.append(dict(label=f"{name} {r['support']} | L{r['storey']} | grid ({r['x_m']}, {r['y_m']})",
                                 bars=np.round(p,2).tolist(),lines=[[np.round(v,2).tolist() for v in axis] for axis in lines]))
        output["Summary"].append(dict(layout=name,previous=sum(x["previous"] for x in d["iso"]),
            ESM_ULS=sum(x["ESM_ULS"]>1 for x in d["iso"]),MRSM_ULS=sum(x["MRSM_ULS"]>1 for x in d["iso"]),
            IS_peak=max(x["ULS_use"] for x in d["iso"]),
            separate_coupling=sum(x["separate_flag"] for x in d["diagonal"]),
            beam_flags=base["beam_flags"],column_flags=base["column_flags"],joint_flags=base["joint_flags"],
            beam_peak=max(base[k] for k in b.FAMILIES),revised_columns=len(d["updates"]),
            path_interferences=sum(x["interference"] for x in paths),
            nominal_below_10mm=sum(x["vertical_gap_mm"]<10 for x in paths),
            min_Fz_kN=min(x["min_Fz_kN"] for x in d["supports"]),
            model=d["model"],config=d["config"],source_design=d["design"]))
    return output, examples


def page(t,examples):
    """Build the page of the results as HTML text.

    [REF docs/source/components/nbc105/size480_cages.py.md]
    """
    import json
    links = " ".join(f'<a href="{key}.csv">{key} ({len(v):,})</a>' for key,v in t.items())
    fields = list(t["Summary"][0])[:-3]
    header = "".join(f"<th>{k.replace('_',' ')}</th>" for k in fields)
    rows = "".join("<tr>"+"".join(f"<td>{round(r[k],4) if isinstance(r[k],float) else r[k]}</td>"
                                   for k in fields)+"</tr>" for r in t["Summary"])
    return """<!doctype html><html lang="en"><meta charset="utf-8"><title>Size480 | Cage review</title>
<style>body{font:16px/1.5 system-ui;color:#132f45;max-width:1450px;margin:auto;padding:2%}
aside{background:#fff2ce;padding:16px}select{padding:8px}th,td{padding:6px;text-align:right;border-bottom:1px solid #cdd}
th{background:#15334a;color:white}table{font-size:14px;border-collapse:collapse}a{display:inline-block;padding:6px;color:#075d61}
canvas{background:#eff4f8;width:100%;max-width:950px;display:block;touch-action:none;cursor:grab}</style>
<h1>Size480 · Cage coordination and separate IS review</h1>
<aside>Research design only. IS wall and coupling shear exceptions, hook projection under NBC §4.4.2(b),
splice qualification, 3D shop coordination and foundation design remain open. Counts refer to member or end records.
Nominal path checks exclude links, slab reinforcement, diagonal cages and installation tolerances.</aside>
<h2>Layout comparison</h2><div style="overflow:auto"><table><thead><tr>"""+header+"</tr></thead>"+rows+"""</table></div>
<p>IS ratios use ULS shear with the any-combination axial trigger. The ESM and MRSM counts overlap.
Column, beam and joint flags refer to the recalculated strength screens. Negative vertical reactions require uplift review.</p>
<h2>Joint views</h2><select id="picker"></select>
<p>Drag to rotate a representative wall or column joint from each layout. Blue and orange show beam centre lines.
Grey shows vertical bar positions. Line weights are schematic. Dimensions in the tables are mm.</p>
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
 v.bars.forEach(([x,y])=>line([[x,y,-100],[x,y,1100]],'#7b889580',3));
 v.lines.forEach((s,i)=>s.forEach(p=>line(p,i?'#bc5618':'#095eaa',3)))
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
    review = max(d for d in (root/"Linear_review").glob("20*") if d.is_dir())
    studies = []
    for i in range(7):
        print(f"Checking M{i}", flush=True)
        studies.append(solve(root, review, f"M{i}"))
    data, views = design(studies)
    require(b.linear_study(root)[1] == source, "Layouts changed during redesign")
    out = root/q.report_folder.NAME/"Cages480"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    for name, rows in data.items():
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
