"""Common480 linear replay of frozen longitudinal steel and exterior anchorage.
[REF docs/source/components/nbc105/anchored_review.py.md]
"""
import argparse
from collections import defaultdict
import copy
import csv
from datetime import datetime
import html
import json
import math
from pathlib import Path
from types import SimpleNamespace
import webbrowser

import numpy as np

from components.model import anchored480 as anchor
from components.nbc105 import anchored_detail as detail
from components.nbc105.size480_cages import b, q, rc, require
from components.nbc105 import size480_cages as cages

D = b.D


def source(case, name):
    """Reject unbound reinforcement, altered end loads and mismatched sections.

    [REF docs/source/components/nbc105/anchored_review.py.md]
    """
    config = json.loads(case.config_path.read_bytes())
    plan = config.get("anchored480")
    require(plan and plan["source"] == anchor.table("Sections", name)[0],
            "Select the rebuilt Common480 study with exterior anchorage loads")
    path = case.root / "SourceBars480.json"
    require(q.sha256_file(path) == plan["source"]["source_design"], "Source reinforcement changed")
    saved = json.loads(path.read_bytes())
    require(saved["model_sha256"] == plan["source"]["model"] and saved["steel_fy_MPa"] == 500
            and saved["cover_mm"] == D.COVER, "Incorrect reinforcement source")
    require(plan["columns"] == anchor.table("TransferTrial", name), "Column proposal changed")
    ends = [{k:v for k,v in r.items() if k != "node"} for r in plan["ends"]]
    require(ends == anchor.table("SourceAnchorage", name), "Stub proposal changed")
    anchor.stub_loads(plan["ends"], {int(k):xyz for k,xyz in case.payload["nodes"].items()})
    return plan, saved


def profile(col, trial):
    """Return the section represented by the proposed coordinates or saved source idealization.

    [REF NBC105-2025 Annex A §4.2.2, printed p.65. docs/source/components/nbc105/anchored_review.py.md]
    """
    size = col["size_mm"]
    original = rc.saved_cage(col)
    require(col["fck_MPa"] == 45 and col.get("longitudinal_fy_MPa",500) == 500
            and math.isclose(original.area/size**2,col["steel_ratio"]), "Column steel mismatch")
    if trial is None:
        return original, rc.column_curve(size, original, 56, 45, 500), rc.bar_text(col)
    require((trial["column"], int(trial["storey"]), float(trial["size_mm"]), trial["source"]) ==
            (col["column"], col["storey"], size, rc.bar_text(col)), "Wrong column trial")
    coords = np.array([list(map(float, p.split())) for p in trial["xy_radius_mm"].split("|")])
    for area, label, points, curve, gap in cages.transfer_options(size):
        if (label == trial["proposed"] and len(points) == len(coords)
                and np.allclose(coords, points, rtol=0, atol=1.e-6)):
            require(area >= original.area-.001 and .01 <= area/size**2 <= .04 and gap >= 25-.001
                    and math.isclose(area*100/size**2, float(trial["steel_pct"])), "Trial ratio or spacing")
            # Only count the outer face for estimating the available number of tie legs.
            outer = max(y for x,y,r in points)
            section = SimpleNamespace(area=area, diameter=max(r*2 for x,y,r in points),
                                      count=len(points), per_side=sum(y==outer for x,y,r in points))
            return section, curve, label
    raise ValueError("Unrecognized transfer coordinates")


def peaks(a, where, ratios, *, frame=True):
    """Preserve case signs and identify the largest concurrent response per family. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    require(len(where)==len(ratios) and np.isfinite(ratios).all(), "Unbounded interaction")
    grouped = np.full(len(a.names), -1.)
    np.maximum.at(grouped,where,ratios)
    out = {}
    for label in b.FAMILIES:
        if not frame and label.startswith("Frame25"):
            out[label] = ""
            continue
        value = max(grouped[i] for i,key in enumerate(a.names) if b.family(key)==label)
        require(value >= 0, "Missing "+label)
        out[label] = value
    out["peak"] = max(x for x in out.values() if x != "")
    return out


def beam_use(values, top, bottom):
    """Concurrent bending and equivalent torsion. [REF IS 456:2000 §41.4.2]"""
    n,m,t = values.T
    twist = rc.torsion_moment(t,480,1000)
    return np.maximum.reduce([rc.use(np.maximum(0., demand),
        rc.moment_capacity(rc.beam_curve(480,1000,x,y,41,45,500),-n))
        for x,y,demand in ((top,bottom,twist+m),(bottom,top,twist-m))])


def beam_trial(row, values, width, extension, floor_area):
    """Local alternative within the loaded stub envelope, for review only.

    [REF NBC105-2025 Annex A §§4.1.2,4.4.2, printed pp.60–61,72. docs/source/components/nbc105/anchored_review.py.md]
    """
    top, bottom = rc.Face(*row["top"]), rc.Face(*row["bottom"])
    def options(original):
        for f in rc.beam_faces(480,41):
            d = rc.effective_depth(1000,f,41)
            if max(original.area,floor_area,rc.beam_minimum_ratio(45,500)*480*d)<=f.area<=rc.BEAM_MAX_RATIO*480*d:
                yield f
    def bars(f):
        return [f.count,f.diameter,f.layers]
    pairs = [(t,z) for t in options(top) for z in options(bottom) if
             row["zone"]=="MIDDLE" or z.area>=.5*t.area]
    pairs.sort(key=lambda p:(sum(f.area for f in p),sum(f.layers for f in p)))
    for t,z in pairs:
        ratio = float(beam_use(values,t,z).max())
        if not ratio<=1:
            continue
        hook = cages.source_hook(width,bars(t),bars(z)) if extension else None
        if hook and (not hook["projection_ok"] or hook["extension_mm"]>extension):
            continue
        return dict(trial_top=str(bars(t)),trial_bottom=str(bars(z)),trial_use=ratio,
                    available_mm=extension or "",required_mm=hook["extension_mm"] if hook else "",
                    status="See revised shear and joint checks. Verify continuity.")
    return dict(trial_top="",trial_bottom="",trial_use="",available_mm=extension or "",required_mm="",status="Open")


def beams(name, data, saved, plan, a, place, spans, keep, out):
    """Evaluate saved beam faces. Preserve their arrangement even when a demand exceeds capacity.

    [REF NBC105-2025 Annex A §§4.1,4.4.2, printed pp.60–63,72–73]
    """
    schedule = {(r["beam"],r["zone"]):r for r in saved["beams"]}
    require(len(schedule)==len(saved["beams"])==1750 and not a.adjacent, "Unexpected beam schedule")
    ends = {(r["beam"],r["end"]):r for r in plan["ends"]}
    for s in spans:
        retained = set(s["segments"]) <= keep
        floor_area = .25*max(rc.Face(*schedule[s["beam"],k]["top"]).area
                              for k in s["zones"] if k!="MIDDLE")
        for kind in dict.fromkeys(s["zones"]):
            r = schedule.pop((s["beam"],kind))
            require((r["width_mm"],r["depth_mm"],r["fck_MPa"])==(480,1000,45)
                    and r["segments"]==[j for j,k in zip(s["segments"],s["zones"]) if k==kind],
                    "Beam geometry changed")
            top, bottom = rc.Face(*r["top"]), rc.Face(*r["bottom"])
            values, where = D.zone_actions(data,a,place,s,kind)
            use = beam_use(values,top,bottom)
            result = peaks(a,where,use,frame=retained)
            at = [place[i] for i in r["segments"]]
            envelope = np.abs(a.frame_g[:,at])+np.abs(a.frame_e[:,at])
            shear = max(float(envelope[...,2].max()),r["V_capacity_kN"])
            torque = float(envelope[...,3].max())
            hoop = rc.select_beam_hoops(shear,torque,width=480,depth=1000,edge=41,
                tension=min(top,bottom,key=lambda f:f.area),fck=45,fy=500,hinge=kind!="MIDDLE",
                smallest_bar=min(top.diameter,bottom.diameter),tie_centre=31)
            out["BeamZones"].append(dict(layout=name,beam=s["beam"],zone=kind,
                storey=round(r["z_m"]/3.8),top=str(r["top"]),bottom=str(r["bottom"]),
                governs=a.names[where[np.argmax(use)]],V_kN=shear,T_kNm=torque,
                hoop_use=hoop["use"],hoop_review=hoop["reason"],
                hoop_mm=hoop.get("hoop_mm"),legs=hoop.get("legs"),spacing_mm=hoop.get("spacing_mm"),**result))
            end = {"START":"I","END":"J"}.get(kind)
            row = ends.pop((s["beam"],end),None)
            if result["peak"]>1:
                proposal = beam_trial(r,values,float(row["width_mm"]) if row else None,
                                      float(row["common_extension_mm"]) if row else None,floor_area)
                out["BeamTrials"].append(dict(layout=name,beam=r["beam"],zone=kind,storey=round(r["z_m"]/3.8),
                    frozen_top=str(r["top"]),frozen_bottom=str(r["bottom"]),use=result["peak"],
                    governing=a.names[where[np.argmax(use)]],**proposal))
            if row:
                i = 0 if end=="I" else -1
                tag = data["frames"][s["segments"][i]]["nodes"][i]
                width = 2000*s["half_width_m"][i]
                check = cages.source_hook(width,r["top"],r["bottom"])
                require(row["node"]==tag and float(row["width_mm"])==width
                        and all(str(check[k])==row[k] for k in ("top","bottom","runs_small_to_large_mm",
                                "tails_small_to_large_mm")), "Wrong beam or anchorage layers")
                out["Anchorage"].append(dict(layout=name,beam=s["beam"],end=end,storey=row["storey"],
                    common_mm=row["common_extension_mm"],D_kN=row["common_D_kN"],
                    fits=check["projection_ok"] and float(row["common_extension_mm"])>=check["extension_mm"],
                    **check))
    require(not ends and not schedule, "Missing or extra beam zones")


def columns(name,data,saved,plan,a,place,out):
    """Replay P-M-M with separate method-specific transfer factors and full-factor sensitivity.

    [REF NBC105-2025 Annex A §§4.2–4.4, Annex B §6.2, printed p.94. IS 456:2000 §39.6]
    """
    factors = {}
    for method in ("ESM","MRSM"):
        subset = copy.copy(a)
        subset.names = [key if key.startswith(method+"_ULS_") else "" for key in a.names]
        factors[method] = D.brace_factors(data,subset,place)
    trial = {r["column"]:r for r in plan["columns"]}
    strengths, above = {}, {}
    require(len(trial)==len(plan["columns"]), "Repeated proposal")
    joints = D._joints(data,saved["beams"])
    for col in saved["columns"]:
        tag, size, segment = col["column"],col["size_mm"],col["segment"]
        f = data["frames"][segment]
        require(str(f["object"])==tag and f["category"]=="COLUMN" and size==1000*f["physical_width_m"]
                ==1000*f["physical_depth_m"] and D._grade(f["properties"]["E"])==45, "Wrong column")
        index = place[segment]
        update = trial.pop(tag,None)
        steel, curve, label = profile(col,update)
        def evaluate(values):
            return rc.column_use(steel,-values[:,0],values[:,1],values[:,2],size=size,edge=56,
                                 fck=45,fy=500,height_mm=f["length"]*1000,curve=curve)
        values, ids = a.sets("frame",index,[0,4,5])
        ratios = evaluate(values)
        shear = max(float((abs(a.frame_g[:,index,...,1:3])+abs(a.frame_e[:,index,...,1:3])).max()),
                    col["V_capacity_kN"])
        hoop = rc.select_column_hoops(shear,-values[:,0].max(),size=size,edge=56,cover=40,
                                     cage=steel,fck=45,fy=500,clear_mm=f["length"]*1000-1000)
        row = dict(layout=name,column=tag,storey=col["storey"],size_mm=size,
            changed=bool(update),bars=label,steel_pct=100*steel.area/size**2)
        out["Columns"].append(dict(**row,governs=a.names[ids[np.argmax(ratios)]],
            V_kN=shear,hoop_use=hoop["use"],hoop_review=hoop["reason"],hoop_mm=hoop.get("hoop_mm"),
            legs=hoop.get("legs"),spacing_mm=hoop.get("spacing_mm"),**peaks(a,ids,ratios)))
        mr = float(rc.moment_capacity(curve,-values[:,0]).min())
        require(math.isfinite(mr) and mr>0, "Check axial range")
        strengths[f["nodes"][1]] = (mr,hoop,col,steel.area)
        above[f["nodes"][0]] = (mr,steel.area)
        for method, rule in factors.items():
            if index not in rule:
                continue
            mask = np.array([a.names[j].startswith(method+"_ULS_") for j in ids])
            def raised(factor):
                v,order = a.sets("frame",index,[0,4,5],factor=factor)
                require(np.array_equal(order,ids), "Different order of combinations")
                return float(evaluate(v[mask]).max())
            out["AnnexB"].append(dict(**row,method=method,factor=rule[index],
                ordinary=max(ratios[mask]),transfer=raised(rule[index]),uncapped=raised(D.BRACE_NEIGHBOUR)))
    require(len(strengths)==len(above)==450 and not trial, "Incomplete column mapping")
    for node,(mr,hoop,col,area) in strengths.items():
        higher,more = above.get(node,(0.,0.))
        faces = sum(map(len,joints[node].values()))
        for axis,sides in joints[node].items():
            need = D._beam_sum(sides)
            strength = {4:1.5,3:1.2}.get(faces,1.)*480*col["size_mm"]*math.sqrt(45)/1000
            def face(side, key):
                n,db,_ = sides[side][key]
                return n*rc.bar_area(db)
            tension = max(face(s,"top")+(face(-s,"bottom") if -s in sides else 0.) for s in sides)
            demand = 1.25*.5*tension-rc.OVERSTRENGTH*need/data["frames"][col["segment"]]["length"]
            supplied = math.floor(1000/hoop.get("spacing_mm",100))*hoop.get("legs",0)*rc.bar_area(hoop.get("hoop_mm",0))
            out["JointReview"].append(dict(layout=name,column=col["column"],storey=col["storey"],
                axis="XY"[axis],ratio=(mr+higher)/need,roof=node not in above,
                weak=node in above and mr+higher<=rc.COLUMN_BEAM_RATIO*need,
                V_kN=demand,concrete_kN=strength,required_mm2=max(demand-strength,0.)*2,
                provided_mm2=supplied,shear_open=max(demand-strength,0.)*2>supplied,
                transition_review=more>area+1))


def alternate(name,data,saved,plan,a,place,spans,keep,out):
    """Recompute the local bar trial, capacity shear, hoops and adjoining joints.

    [REF docs/source/components/nbc105/anchored_review.py.md]
    """
    revised = copy.deepcopy(saved)
    changes = {(r["beam"],r["zone"]):r for r in out["BeamTrials"] if r["layout"]==name and r["trial_top"]}
    mapped = {(r["beam"],r["zone"]):r for r in revised["beams"]}
    for key,pick in changes.items():
        row = mapped[key]
        row.update(top=json.loads(pick["trial_top"]),bottom=json.loads(pick["trial_bottom"]))
        top,bottom = rc.Face(*row["top"]),rc.Face(*row["bottom"])
        for label,x,y in (("hogging",top,bottom),("sagging",bottom,top)):
            row[f"Mr_{label}_kNm"] = float(rc.moment_capacity(rc.beam_curve(480,1000,x,y,41,45,500),0.))
    for s in spans:
        key = s["beam"]
        ends = [mapped[key,k] for k in ("START","END")]
        minimum = .25*max(rc.Face(*r["top"]).area for r in ends)
        clear = s["end_m"]-s["start_m"]-sum(s["half_width_m"])
        sway = rc.OVERSTRENGTH*D._beam_sum({-1:ends[0],1:ends[1]})/clear
        gravity = a.shear_gravity[[place[i] for i in s["segments"]]]
        turn = (gravity[-1,1,4]-gravity[0,0,4])/(s["end_m"]-s["start_m"])
        for kind in dict.fromkeys(s["zones"]):
            row = mapped[key,kind]
            ix = [j for j,k in enumerate(s["zones"]) if k==kind]
            row["V_capacity_kN"] = float(abs(gravity[ix,:,2]-turn).max())+sway
            if min(rc.Face(*row[side]).area for side in ("top","bottom"))<minimum:
                out["Continuity"].append(dict(layout=name,beam=key,zone=kind,minimum_mm2=minimum))
    joints = D._joints(data,revised["beams"])
    for col in revised["columns"]:
        frame = data["frames"][col["segment"]]
        demand = max((D._beam_sum(s) for node in frame["nodes"] for s in joints[node].values()),default=0.)
        col["V_capacity_kN"] = rc.OVERSTRENGTH*demand/frame["length"]
    # A changed end may use less of the same loaded extension. Never change the applied length.
    rerouted = copy.deepcopy(plan)
    for end in rerouted["ends"]:
        key = end["beam"],("START" if end["end"]=="I" else "END")
        if key in changes:
            row = mapped[key]
            hook = cages.source_hook(float(end["width_mm"]),row["top"],row["bottom"])
            for field in ("top","bottom","runs_small_to_large_mm","tails_small_to_large_mm"):
                end[field] = hook[field]
    alt = defaultdict(list)
    beams(name,data,revised,rerouted,a,place,spans,keep,alt)
    columns(name,data,revised,rerouted,a,place,alt)
    for table in ("BeamZones","JointReview","Columns","Anchorage"):
        out["Revised"+table].extend(alt[table])
    # Keep the original trial intact. Recompute PMM, shear and joints for the continuous option.
    cages_new = list(detail.column_chain(name,data,revised,alt["Columns"]))
    out["ColumnCages"].extend(cages_new)
    updated = defaultdict(list)
    columns(name,data,revised,dict(rerouted,columns=cages_new),a,place,updated)
    for table in ("Columns","JointReview","AnnexB"):
        out["Detail"+table].extend(updated[table])
    for cage,row in zip(cages_new,sorted(updated["Columns"],key=lambda c:-c["storey"]),strict=True):
        require(cage["column"]==row["column"], "Cage order")
        cage["pitch_mm"] = min(cage["pitch_mm"],row["spacing_mm"])
        cage["min_legs"] = row["legs"]
        require(row["hoop_mm"]<=cage["link_mm"], "Check column tie size")


def core(name,fresh,a,out):
    """Recheck the discrete wall cages and fixed coupling diagonals against the new envelopes.

    [REF NBC105-2025 Annex A §§5.2–5.5, printed pp.76–80]
    """
    from components.nbc105.size480_detail import curves, wall_actions
    wall = wall_actions(fresh,a)
    source = {r["pier"]:r for r in anchor.table("WallChecks",name)}
    rows = []
    for w,n,m in wall:
        r = source.pop(w["pier"])
        z = w["end_zone_mm"]
        require(float(r["zone_mm"])==z and w["length_mm"]==5*z and w["thickness_mm"]==600
                and w["fck_MPa"]==45 and r["horizontal"]=="2 curtains D20 at 100", "Changed wall")
        row = dict(layout=name,pier=w["pier"],storey=int(r["storey"]),zone_mm=z,
                   trigger=w["end_zone_required"],web_pitch=float(r["web_mean_mm"]))
        for key in ("count","db","nx","ny","web_db","web_cells","hoop_db","pitch_mm"):
            row[key] = int(r[key])
        for key in ("total_mm2","ratio","end_capacity_kN","Ash_mm2"):
            row[key] = float(r[key])
        _,minor = curves(z,row["db"],row["nx"],row["ny"],row["web_db"],row["web_cells"])
        shear = D.rc_wall_shear_design(thickness_mm=600,wall_length_mm=5*z,fck_mpa=45,fy_mpa=500,
            vertical_ratio=row["total_mm2"]/(600*5*z),horizontal_spacing_mm=100.,
            factored_shear_kn=w["V_kN"],rectangular=True)
        needed = shear["required_horizontal_mm2"]
        row.update(minor=max(rc.use(w["M_out_of_plane_kNm"],rc.moment_capacity(minor,[min(n),max(n)]))),
                   compression_kN=w["end_zone_push_kN"],shear_use=w["shear_use"],
                   horizontal_needed_mm2_m=max(10*needed if needed is not None else math.inf,
                                                w["horizontal_needed_mm2_per_m"]),
                   horizontal=r["horizontal"],core_review=w["core_review"])
        rows.append(row)
    require(not source,"Missing wall")
    cages.recheck([dict(layout=name,wall=wall)],rows)
    out["WallCages"].extend(rows)
    for row,action in zip(rows,wall,strict=True):
        require(row["pier"]==action[0]["pier"], "Wall order")
        out["DetailWalls"].append(detail.wall_option(row,action,D))
    schedule = {r["beam"]:r for r in anchor.table("Diagonals",name)}
    require(len(schedule)==100, "Missing coupling beams")
    for v in fresh["coupling_beams"]:
        r = schedule.pop(v["beam"])
        count,db = int(r["count"]),float(r["db"])
        left,right = v["opening_m"]
        reserve = min(left-6,18-right)*1000-56-db/2-cages.ld(db,True)
        require(math.isclose(reserve,float(r["straight_reserve_mm"])) and v["width_matches_wall"],
                "Changed opening or wall support")
        out["Diagonals"].append(dict(layout=name,beam=v["beam"],count=count,db_mm=db,
            V_kN=v["V_kN"],M_kNm=v["M_kNm"],required_mm2=v["diagonal_needed_mm2"],
            use=v["diagonal_needed_mm2"]/(count*rc.bar_area(db)),straight_reserve_mm=reserve))
        out["DetailDiagonals"].append(detail.diagonal(name,v,out["Diagonals"][-1]))
        if v["diagonal_needed_mm2"]>count*rc.bar_area(db):
            n = 2*math.ceil(v["diagonal_needed_mm2"]/(2*rc.bar_area(db)))
            out["DiagonalTrials"].append(dict(layout=name,beam=v["beam"],db_mm=db,count=count,trial=n,
                trial_use=v["diagonal_needed_mm2"]/(n*rc.bar_area(db)),straight_reserve_mm=reserve,
                status="Local area trial. Verify confinement and fit."))
        out["ISCoupling"].append(dict(layout=name,beam=v["beam"],use=v["is_shear_use"],
                                     reference_flags=v["reference_flags"]))
    require(not schedule,"Missing coupling beam")


def layout(root,review,name,out):
    """Use the direct model, its 49 combinations and independent frame actions.

    [REF docs/source/components/nbc105/anchored_review.py.md]
    """
    from components.nbc105.size480_detail import stability
    def audit(*args):
        out["Stability"].extend(stability(*args))
    case,fresh,a,place,spans,keep,drifts,sens,sha = b.extract(root,review,name,stability_check=audit)
    from components.ui import element_sizes
    inventory = element_sizes.inventory(case)
    out["SizeByLevel"].extend(element_sizes.storeys(case,inventory))
    first, second = element_sizes.lines(inventory)
    out["PhysicalSizes"].append(dict(layout=name,concrete=first,devices_and_stubs=second))
    plan,saved = source(case,name)
    require(saved["combinations"]==fresh["combinations"], "Load combinations changed")
    out["ISShear"].extend(cages.shear(name,fresh,a))
    out["SignedDrifts"].extend(drifts)
    out["Frame25"].extend(sens)
    core(name,fresh,a,out)
    columns(name,case.payload,saved,plan,a,place,out)
    beams(name,case.payload,saved,plan,a,place,spans,keep,out)
    alternate(name,case.payload,saved,plan,a,place,spans,keep,out)
    return dict(layout=name,model=case.model_sha256,config=case.config_sha256,design=sha)


def summary(tables):
    """Count ordinary interaction, hoop design and separate sensitivities independently. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    rows = []
    for i in range(7):
        name = f"M{i}"
        def select(key):
            return [r for r in tables[key] if r["layout"]==name]
        col, zone, joints, ends = map(select, ("Columns","BeamZones","JointReview","Anchorage"))
        side, shear, linear = map(select, ("AnnexB","ISShear","Linear"))
        require((len(col),len(zone),len(ends),len(shear),len(linear))==(450,1750,550,225,4)
                and len(select("Stability"))==24 and len(select("SignedDrifts"))==32,
                "Incomplete anchored results for "+name)
        old = {(r["state"],r["axis"]):r for r in anchor.table("Linear",name)}
        for r in linear:
            ref = old[r["state"],r["axis"]]
            for key in ("gravity_kN","W_kN"):
                require(math.isclose(float(r[key])-float(ref[key]),1817.4,abs_tol=.001), "Check "+key)
        rows.append(dict(layout=name,gravity_kN=round(float(linear[0]["gravity_kN"]),3),
            weight_kN=round(float(linear[0]["W_kN"]),3),
            **{method+"_"+state+"_pct":max(float(r[method+"_pct"]) for r in linear if r["state"]==state)
               for state in ("ULS","SLS") for method in ("ESM","MRSM")},
            revised_beam_over=sum(r["peak"]>1 for r in select("RevisedBeamZones")),
            revised_hoop_over=sum(bool(r["hoop_review"]) or r["hoop_use"]>1
                                  for r in select("RevisedBeamZones")+select("RevisedColumns")),
            revised_joint_over=sum(r["weak"] or r["shear_open"] for r in select("RevisedJointReview")),
            revised_hook_open=sum(not r["fits"] for r in select("RevisedAnchorage")),
            revised_floor_open=len(select("Continuity")),
            wall_over=sum(r["use"]>1 for r in select("WallCages")),
            diagonal_over=sum(r["use"]>1 for r in select("Diagonals")),
            column_changes=sum(r["changed"] for r in col),column_peak=max(r["peak"] for r in col),
            column_over=sum(r["peak"]>1 for r in col),beam_peak=max(r["peak"] for r in zone),
            beam_over=sum(r["peak"]>1 for r in zone),hoop_review=sum(bool(r["hoop_review"]) or r["hoop_use"]>1 for r in col+zone),
            weak=sum(r["weak"] for r in joints),joint_shear=sum(r["shear_open"] for r in joints),
            transitions=len({r["column"] for r in joints if r["transition_review"]}),
            hook_open=sum(not r["fits"] for r in ends),hook_margin_mm=min(r["min_margin_mm"] for r in ends),
            annex_transfer_over=sum(r["transfer"]>1 for r in side),
            uncapped_over=sum(r["uncapped"]>1 for r in side),IS_ULS_over=sum(r["ULS_exceeds"] for r in shear),
            IS_all_over=sum(r["previous"] for r in shear), **detail.counts(select)))
    return rows


def page(tables):
    """Portable summary. Full precision and governing cases are in the linked tables. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    def table(fields):
        head = "".join(f"<th>{label}</th>" for _,label in fields)
        body = []
        for r in tables["Summary"]:
            line = []
            for key,_ in fields:
                v = r[key]
                flag = key.endswith(("_over","_open","review")) or key in ("weak","joint_shear","transitions")
                style = " class=flag" if flag and v else ""
                text = f"{v:.5f}" if isinstance(v,float) else str(v)
                line.append(f"<td{style}>{html.escape(text)}</td>")
            body.append("<tr>"+"".join(line)+"</tr>")
        return f"<div><table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    def grid(fields):
        return table([("layout","Layout"),*fields])
    links = "".join(f'<a href="{key}.csv">{key} ({len(rows)})</a>' for key,rows in tables.items() if rows)
    return f"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Common480 | Anchored replay</title>
<style>body{{max-width:1150px;margin:3% auto;padding:1rem;font:16px/1.55 system-ui;color:#142b42}}
h1,h2{{line-height:1.2}}div{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
td,th{{padding:.55em;text-align:right}}th{{background:#143a54;color:white}}
tr:nth-child(even){{background:#eef4f6}}.flag{{background:#ffe0b3;color:#752500;font-weight:bold}}
a{{display:inline-block;color:#006268;background:#e1f2f0;margin:.3em;padding:.5em}}</style>
<h1>Common480 · SHS 350 × 350 × 20</h1>
<p>Linear study with 550 exterior beam extensions per layout. Gross added dead load and seismic weight
are each 1,817.4 kN. The existing nodes carry the vertical forces, eccentric moments and lumped masses.
The model retains the original cracked stiffness. The devices have no viscous credit.</p>
<h2>Physical sizes</h2>
<p>{html.escape(tables['PhysicalSizes'][0]['concrete'])} · M45 · Fe500</p>
<p><a href="SizeByLevel.csv">Sizes by storey · 175 levels</a> The count before @ is the number of objects.
FVD Cd uses kN/(m/s)<sup>α</sup>. K uses kN/m.</p>
<div><table><tr><th>Layout</th><th>Braces, devices and exterior extensions</th></tr>
{''.join('<tr><td>'+r['layout']+'</td><td>'+html.escape(r['devices_and_stubs'])+'</td></tr>' for r in tables['PhysicalSizes'])}
</table></div>
<h2>Direct OpenSeesPy response</h2>
<p>Maximum edge drift in percent over both directions. Use MRSM for ULS. The ULS ESM values are comparisons.
See Linear for limits, mass participation, force scaling and drift flags. SignedDrifts includes the independent
IS 16700 §7.2(d) initial load cases. Frame25 and Stability cover the separate moment frame.</p>
{grid([("gravity_kN","D + L · kN"),("weight_kN","Seismic W · kN"),("ESM_ULS_pct","ESM ULS"),
("MRSM_ULS_pct","MRSM ULS"),("ESM_SLS_pct","ESM SLS"),("MRSM_SLS_pct","MRSM SLS")])}
<h2>Revised reinforcement and confinement</h2>
<p>Use the following schedules together for the 20 mm tube with loaded exterior extensions.
The original checks below are retained for comparison. The 16 mm ribbed study uses different forces.</p>
<p><a href="BeamLinks.csv">Beam bars and links</a> · <a href="StubLinks.csv">Exterior hooks</a> ·
<a href="ColumnCages.csv">Column bars and ties</a> · <a href="DetailJointReview.csv">Joints</a> ·
<a href="DetailWalls.csv">Wall boundaries</a> · <a href="DetailDiagonals.csv">Coupling groups</a> ·
<a href="OpeningTrim.csv">Opening steel allowances</a> · <a href="DetailStarters.csv">Starter depths</a></p>
{grid([("revised_beam_over","Beam strength over"),("beam_fit_open","Beam fit open"),
("stub_fit_open","Stub fit open"),("cage_peak","Column peak"),("cage_over","Columns over"),
("cage_joint_open","Joints open"),("cage_step_open","Steel increases")])}
{grid([("boundary_peak","Wall peak"),("boundary_over","Walls over"),
("boundary_practical_review","Above 4%"),("coupling_peak","Diagonal peak"),("coupling_over","Diagonals over")])}
<p>NBC 105:2025 Annex A §§4.1–4.5 and §§5.3–5.5. Column steel area is carried down each stack with
separated bars. ColumnCages gives the proposed full-height confinement. DetailColumns reports the shear
check before adopting the stronger link. StubLinks checks projections and spacing in section.
Coupling groups include axial force, a geometry-limited inclination and a 54-diameter straight length allowance.
The 1,575 wall rows retain an axial envelope review. Verify the full load range, actual bends,
overlapping links, opening trims, splices and foundation anchorage in three dimensions.
These section checks do not establish NLTHA performance or release a construction design.</p>
<h2>Original proposal before revisions</h2>
<p>Each layout has 450 columns and 1,750 beam zones. The ratios use the registered longitudinal steel
with the coordinate changes in TransferTrial. Beam use includes equivalent torsion. Values above 1 require review.
The hoop schedule is calculated anew. BeamTrials and DiagonalTrials, when listed, are local options
and do not replace any reported exceedance. Automatic section choices in AutoDesign are a separate comparison.</p>
{grid([("column_changes","Cages changed"),("column_peak","Column peak"),("column_over","Columns over"),
("beam_peak","Beam peak"),("beam_over","Zones over"),("hoop_review","Hoops open"),("wall_over","Piers over"),("diagonal_over","Diagonals over")])}
{grid([("weak","Weak joints"),("joint_shear","Joint shear open"),("transitions","Steel increases above"),
("hook_open","Hook projections open"),("hook_margin_mm","Minimum margin · mm")])}
<p>Transition counts identify levels where longitudinal area increases upward. The hook check covers
projection and vertical depth under NBC 105:2025 Annex A §4.4.2. Local confinement, splices, actual
bar routing, support overlap and construction detailing need independent review.</p>
<h2>Local beam revisions</h2>
<p>These additional checks use BeamTrials where an alternative fits the loaded extension. They retain
the original beam sizes and column proposal. Hoop selection includes the revised capacity shear.
The area check considers the quarter-area rule, excluding full routing and lap checks.</p>
{grid([("revised_beam_over","Zones over"),("revised_hoop_over","Hoops open"),("revised_joint_over","Joint flags"),
("revised_hook_open","Projection flags"),("revised_floor_open","Area flags")])}
<h2>Separate sensitivities</h2>
<p>Revised column schedules and separate IS coupling comparison</p>
{grid([("detail_annex_over","Annex B capped over"),("detail_uncapped_over","Uncapped over"),("IS_coupling_over","IS coupling over")])}
<p>Original column schedules and separate IS pier comparison</p>
<p>Annex B §6.2 counts column and method pairs exceeding unity, including the project brace-yield cap and
a separate uncapped case. IS 16700 §8.5.8 counts pier checks above its reference limit.
These counts are separate from ordinary RC interactions.</p>
{grid([("annex_transfer_over","Transfer over"),("uncapped_over","Uncapped over"),
("IS_ULS_over","IS ULS over"),("IS_all_over","IS all over")])}
<h2>Evidence and schedules</h2><p>{links}</p>
<p>Research check only. No design release, nonlinear analysis or damper approval is implied.</p></html>"""


def publish(root, review, studies, out):
    """Bind results to the exact solution and report the two independent design bases. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    out.update(cages.section_register(studies,root))
    out["AutoDesign"] = out.pop("SourceChecks")
    for row in out["Sections"]:
        row["auto_design"] = row.pop("source_design")
        row["frozen_design"] = anchor.table("Sections",row["layout"])[0]["source_design"]
    out["Linear"] = cages.linear_review(studies,review)
    out.update(cages.verify_methods(review,out["Linear"]))
    detail.finish(out)
    out["Summary"] = summary(out)
    dest = root/q.report_folder.NAME/"Anchored480"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest.mkdir(parents=True)
    for key,rows in out.items():
        if not rows:
            continue
        with (dest/(key+".csv")).open("w",encoding="utf-8-sig",newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    report = dest/"Anchored480.html"
    report.write_text(page(out),encoding="utf-8",newline="\n")
    from components.inputs.output_contract import atomic_json
    atomic_json(dest/"Snapshot.json",dict(sources=q.sha256_file(review/"Sources.csv"),
        sections=q.sha256_file(dest/"Sections.csv"),report=q.sha256_file(report)))
    q.report_folder.save_index(dest, [
        dict(layout="M0-M6",stage="Anchored480",report=p.stem,basis=root.name,file=p.name,
             saved=datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
             size_kB=round(p.stat().st_size/1000,2),state="Research",sha256=q.sha256_file(p),source="")
        for p in sorted(dest.iterdir())])
    return report


def run(root):
    """Recheck the selected seven models from the GUI, either Studio or the command line. [REF docs/source/components/nbc105/anchored_review.py.md]"""
    root, identity = b.linear_study(root)
    review = max((p.parent for p in root.glob("Linear_review/20*/Review.html")
                  if p.with_name("Storeys.csv").is_file()),default=None)
    require(review, "Build the M0–M6 recorder dashboard first")
    studies, out = [], defaultdict(list)
    for name in anchor.layout.PRESETS:
        print("Replaying",name,flush=True)
        studies.append(layout(root,review,name,out))
        out["TransferTrial"].extend(anchor.table("TransferTrial",name))
    require(b.linear_study(root)[1]==identity, "Study changed during verification")
    return publish(root,review,studies,out)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--open",action="store_true")
    args = parser.parse_args()
    report = run(args.root)
    print(f"[RESULT] {report}")
    if args.open:
        webbrowser.open(report.as_uri())
