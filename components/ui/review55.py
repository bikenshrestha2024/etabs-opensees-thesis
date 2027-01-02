"""Fixed-section sensitivities for the signed 44-window edition. [REF docs/source/components/ui/review55.py.md]"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import re

from components.ui import transfer_beams
from components.nonlinear_time_history import aci_wall_shear

TRANSFER = "51cfcf6cfab632a7e583b16894e8936516b20eca6de11b617c9ae9066f3965ae"
MOTION = "906306862c98fe6cd09a1985f8be0429a5290f60449aceffdd4cabf28146cb77"
COVER = "8f722c410012bba525857f0e07f106b20bd086e325c98533dce4c27bd5b86d5e"
FY = 345.
EXPECTED = 1.1 * FY

NOTES = {
    "Cover response": "Direct fibre peaks and sampled reconstructions. Cover lies outside the hoops.",
    "Beam routing": "Proposed bar paths only. Verify hoop restraint and 3D clearance.",
    "Routing strength": "Same bars at two levels. Bending at zero axial force only.",
    "Net RC shear": "Single-pier peak stresses. The reduced limit is a suite-mean sensitivity only.",
    "Shear transfer": "Hypothetical same-centroid shift. No redistribution credited.",
    "Plate interaction": "Concurrent cut resultants. Check recovery against local plate stresses.",
    "Plate restraint": "Ideal equal bays only. Confirm actual restraints, local buckling and anchors.",
    "Diagonal equilibrium": "Two symmetric cages taking N and V alone. Check moment and anchorage separately.",
    "Cage fit": "Fixed angle, two bars across. Required count uses the full transfer reference.",
    "Brace cycles": "Sampled section kinematics at one segment. Fracture and ends remain open.",
    "Taylor 20870": "Metric catalogue comparison only. Verify stiffness, velocity, heat and tests.",
    "Window stability": "Kinematic sensitivity only. End drift is unsettled. Stability remains open.",
}


def _require(ok, label):
    if not ok:
        raise ValueError("Fixed-size evidence mismatch in " + label)


def _archive(path, digest):
    raw = path.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == digest, path.name)
    return json.loads(gzip.decompress(raw))


def _index(rows, windows):
    records = {x["run"]: x for x in rows}
    _require(len(rows) == len(records) == len(windows) == 44 and set(records) == set(windows)
             and all(x["identity"] == windows[k]["Identity SHA256"] for k,x in records.items()), "window identity")
    return records


def _base(row):
    return {k: row[k] for k in ("Layout", "Interval", "Bars", "Run")}


def _covers(folder, data, native):
    path = folder.parent / "20261231_MEMBER_DETAILS/Tables/Cover_Audit.csv"
    # Normalise Git CRLF conversion before checking the source.
    raw = path.read_bytes()
    _require(any(hashlib.sha256(b).hexdigest()==COVER for b in
                 (raw, raw.replace(b"\r\n",b"\n"), raw.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n"))), "cover reconstruction")
    audited = [x for x in csv.DictReader(raw.decode("utf-8-sig").splitlines()) if x["flagged"]=="1"]
    crossings = [r for r in data if r["Cover D/C"]>1]
    _require(len(audited)==len(crossings)==3,"cover count")
    result = []
    for r in sorted(crossings,key=lambda r:-r["Cover D/C"]):
        x, = [q for q in audited if q["member"]==r["ID"] and q["kind"]==r["Member"]
              and q["schedule"]==r["Bars"] and q["run"]==r["Layout"]+" "+r["Interval"].removesuffix(" part 1")]
        cover, inside = [next(y for y in native if y["Run"]==r["Run"] and y["Region"]==region)
                         for region in ("Beam cover","Beam core")]
        _require(all(y["Location"]==r["ID"] and math.isclose(y["Ratio"],r[field])
                     for y,field in ((cover,"Cover D/C"),(inside,"Core D/C"))), "critical concrete fibres")
        limit, core = cover["Limit"], inside["Limit"]
        _require(math.isclose(limit,float(x["limit"])) and math.isclose(core,float(x["core_limit"])), "core basis")
        result.append({**_base(r), "Beam":r["ID"], "Storey":r["Storey"], "Element":x["element"],
            "Sampled end":x["end"], "Recorder":cover["Recorder"], "Cover (MPa)":cover["Strength (MPa)"],
            "Core (MPa)":inside["Strength (MPa)"], "Cover strain":cover["Compression"], "Cover limit":limit,
            "Cover D/C":r["Cover D/C"], "Core strain":inside["Compression"], "Core limit":core,
            "Core D/C":r["Core D/C"], "To cutoff (%)":100*(1-1/r["Cover D/C"]),
            "Sampled cover":float(x["strain"]), "Sampled core":float(x["core"]),
            "First sample (s)":float(x["first"]), "Sample peak (s)":float(x["at"]),
            "Samples over":int(x["samples"]), "Status":"Check cover loss and bar support. Core limit applies only inside hoops."})
    return result


def _walls(rows, records, out):
    # P28 Ø19 shank screening ceiling. No assumed installed group or available reserve.
    from components.nbc105.p25_h6 import steel_limits
    shank, _ = steel_limits(19)
    for r in rows:
        source, pier = records[r["Run"]], r["Pier"]
        length, t = r["L (mm)"], r["Installed (mm)"]
        key = {**_base(r), "Pier":pier, "Storey":r["Storey"], "L (mm)":length, "Plate (mm)":t}
        points, sx, sy, tau, pitch = source["plate"][pier]
        shear, cap = r["RC (kN)"], r["RC limit (kN)"]
        stress = 1000*shear / (length*(600-t))
        limit = aci_wall_shear.limit(45.,550.,math.pi/(3*pitch),single=True)
        out["Net RC shear"].append({**key, "RC time (s)":r["RC time (s)"], "RC (kN)":shear,
            "RC limit (kN)":cap, "RC ratio":shear/cap, "Net (MPa)":stress, "Ø20 pitch (mm)":pitch,
            "Bars (MPa)":limit.bars, "Expected (MPa)":limit.expected, "Expected D/C":stress/limit.expected,
            "Mean limit (MPa)":limit.allowed, "Peak vs mean D/C":stress/limit.allowed,
            "Plate ratio":r["Plate ratio"], "Plate points":points, "Max |σ11| (MPa)":sx, "Max |σ22| (MPa)":sy,
            "Max |τ12| (MPa)":tau, "J2 lower bound":max(math.sqrt(3)*max(sx,sy)/2, math.sqrt(3)*tau)/FY})
        if shear > cap:
            delta = shear-cap
            # Lipschitz bound on required plate thickness at fixed N,M. Covers either shear sign.
            step = math.sqrt(3)*1000*delta/(length*EXPECTED)
            need = r["Need 1.1Fy (mm)"]
            bound = (need+step)/t
            out["Shear transfer"].append({**key, "RC before diversion":shear/cap, "Shift (kN)":delta,
                "Plate ratio":r["Plate ratio"], "Original need (mm)":need, "Added bound (mm)":step,
                "Bound 1.1Fy":bound, "Bound Fy":1.1*bound, "Bound 0.9Fy":1.1*bound/.9,
                "Ø19 ceiling (kN)":shank, "Minimum spare shanks":math.ceil(delta/shank),
                "Status":"No credit. Verify interface, cyclic anchorage, compatible deformation and collectors."})
        if r["Plate ratio"] <= 1:
            continue
        total,v,n,m,rc,link = source["events"][pier]
        area = length*t
        axial, bend, shear_stress = abs(n)*1000/area, 4*abs(m)*1e6/(length*area), abs(v)*1000/area
        required = .5*(bend+math.hypot(bend,2*axial))
        left = math.sqrt(EXPECTED**2-3*shear_stress**2)
        ratio = max(bend/left+(axial/left)**2, shear_stress/(.6*EXPECTED))
        fraction = max(0.,1-left/required)
        force = fraction*(abs(n)/2+abs(m)/(.0006*length))
        _require(length==2000 and r["Storey"]==1 and abs(total-v-rc-link)<1.e-5
                 and math.isclose(ratio,r["Plate ratio"]), "plate interaction")
        out["Plate interaction"].append({**key, "Time (s)":r["Plate time (s)"], "z (m)":r["Plate z (m)"],
            "Total V (kN)":total, "Plate V (kN)":v, "RC V (kN)":rc, "Link V (kN)":link,
            "Plate N (kN)":n, "Plate M (kNm)":m, "Plate ratio":ratio,
            "No shear D/C":bend/EXPECTED+(axial/EXPECTED)**2, "Required at V=0 (MPa)":required,
            "J2 axial ceiling (MPa)":2*FY/math.sqrt(3), "Max |σ22| (MPa)":sy,
            "N and M shift (%)":fraction*100, "Larger end (kN)":force, "6Ø36 gross (kN)":6*math.pi*18**2*.55,
            "Status":"Reconcile shell nodal forces and membrane stresses. No free jamb capacity assumed."})


def _beams(rows, openings, records, motion, out):
    worst = {}
    for r in rows:
        name = r["Opening"]
        if name not in worst or worst[name]["Ratio"] < r["Ratio"]:
            worst[name] = r
        time,v,n,m,pair,inc,ideal,vr,n0,v0,at = records[r["Run"]]["actions"][r["Beam"]]
        tc,nc,mc,vc,chord = motion[r["Run"]]["chords"][r["Beam"]]
        a = math.radians(r["Angle (°)"])
        u, w = n/(2*math.cos(a)),v/(2*math.sin(a))
        cap = r["Vn (kN)"]/(2*math.sin(a))
        _require(math.isclose(max(abs(u+w),abs(u-w))/cap,pair), "diagonal equilibrium")
        out["Diagonal equilibrium"].append({**_base(r),"Opening":name, "Beam":r["Beam"], "Storey":r["Storey"],
            "Angle (°)":r["Angle (°)"], "Time (s)":time, "V (kN)":v, "N (kN)":n, "M (kNm)":m,
            "Cage A (kN)":u+w, "Cage B (kN)":u-w, "Each FyA (kN)":cap, "Pair D/C":pair,
            "Initial N (kN)":n0, "Initial V (kN)":v0, "Increment D/C":inc,
            "Ideal D/C":ideal, "Ideal time (s)":at, "Shear D/C":vr,
            "With M D/C":r["Ratio"], "With M time (s)":r["Local time (s)"],
            "Chord time (s)":tc, "Chord N (kN)":nc, "Chord M (kNm)":mc, "Chord V (kN)":vc,
            "Hypothetical chord D/C":chord, "Reduced chord D/C":chord/.87,
            "Chord assumption":"Full anchorage required. Existing 150 mm tails receive no credit."})
    for r in openings:
        x = worst[r["Opening"]]
        n,db,_,_ = map(int,re.findall(r"\d+",r["Installed"]))
        hoop,pitch,sets = map(int,re.findall(r"\d+",r["Hoops"]))
        _require(math.isclose(x["Angle (°)"],r["Angle (°)"]) and math.isclose(x["Vn (kN)"],r["Vn (kN)"]), "installed angle")
        count = 2*math.ceil(n*max(1,x["Ratio"])/2)
        g = transfer_beams._geometry(r["Storey"],count,db,x["Angle (°)"],hoop,pitch,sets,across=2)
        out["Cage fit"].append({"Opening":r["Opening"], "Beam":x["Beam"], "Storey":r["Storey"], "Peak run":x["Run"],
            "Installed":r["Installed"], "Hoops":r["Hoops"], "Angle (°)":x["Angle (°)"], "Ratio":x["Ratio"],
            "Study only":g["name"], "Study D/C":x["Ratio"]*n/count, "Width (mm)":g["width"],
            "Available (mm)":g["clear"], "Depth (mm)":g["depth"], "Cover (mm)":g["cover"],
            "Reach (mm)":g["reach"], "Margin (mm)":1920-g["reach"],
            "Projection":"Fits" if g["fits"] else "Outside",
            "Status":"Check cage detailing, Fe550 development, opening joint and cyclic transfer."})


def _members(data, windows, records, motion, out):
    br = {(r["Run"],r["Brace"]):r for r in data["Brace excursion"]}
    devices = {(r["Run"],r["Device"]):r for r in data["FVD verification"]}
    slender = .053*200000/(1.25*FY)
    flexure = 1.1*1.25*FY*(406.4**3-366.4**3)/6e6
    for run,r in windows.items():
        key = _base(r)
        for member,tag,angle,lo,hi,variation,turns in records[run]["cycles"]:
            b = br.pop((run,member))
            out["Brace cycles"].append({**key, "Brace":member, "Segment":tag, "Angle (°)":angle,
                "Min strain":lo, "Max strain":hi, "Range":hi-lo, "Total variation":variation,
                "Reversals":turns, "Travel range (mm)":b["Range (mm)"], "KL/r":b["KL/r"],
                "D/t":406.4/20, "D/t limit":slender, "Compactness D/C":406.4/20/slender,
                "LRFD option (kNm)":flexure, "Status":"Assumes A1085. Check end rotation or flexure, cyclic tests and fracture."})
        for member,values in motion[run]["devices"].items():
            f = devices.pop((run,member))
            f0,slide,reverse,err,rev_err = values
            _require(f0==0 and err<rev_err and slide<=f["Dashpot bound (mm)"]+1.e-5, "damper sign")
            out["Taylor 20870"].append({**key, "Device":member, "Force (kN)":f["Force (kN)"],
                "Force D/C":f["Force D/C"], "Terminal (mm)":f["Travel (mm)"], "Stroke D/C":f["Stroke D/C"],
                "Reconstructed (mm)":slide, "Motion error (mm)":err, "Opposite error (mm)":rev_err,
                "Dashpot bound (mm)":f["Dashpot bound (mm)"], "Bound D/C":(1.3*f["Dashpot bound (mm)"]+10)/125,
                "Terminal (m/s)":f["Terminal (m/s)"], "Inferred (m/s)":f["Inferred (m/s)"],
                "Work (kJ)":f["Work (kJ)"], "K (kN/m)":362478.46104403114, "Rating (kN)":3000, "Stroke ± (mm)":125,
                "Status":"Candidate only. Verify assembly K, C, exponent, stroke, heat, support and supplier tests."})
        for level,axis,weight,shear,time,drift,peak,edge,last,twist in motion[run]["stories"]:
            out["Window stability"].append({**key, "Storey":level, "Axis":axis, "Weight above (kN)":weight,
                "Peak V (kN)":shear, "At (s)":time, "Drift at peak V":drift, "Max drift":peak, "Max edge":edge,
                "Last drift":last, "Max twist (mrad)":1000*twist, "At peak V index":weight*drift/shear,
                "Separate peak index":weight*peak/shear,
                "Status":"Form 47 weights. Verify actual concurrent gravity, torsion and full-duration stability."})
    _require(not br and not devices,"brace and device coverage")


def tables(folder, data):
    """Join immutable evidence by job and element. [REF docs/source/components/ui/review55.py.md]"""
    windows = {r["Run"]:r for r in data["Window verification"]}
    records = _index(_archive(folder/"Transfer55.json.gz",TRANSFER),windows)
    extra = _archive(folder/"Motion55.json.gz",MOTION)
    motion = _index(extra["motion"],windows)
    out = {k:[] for k in NOTES}
    out.update(extra["routes"])
    out["Cover response"] = _covers(folder,data["Frame fibres"],data["Native strains"])
    for rows,field,channel in ((data["Wall and plate"]+data["New pier checks"],"Pier","plate"),
                               (data["Coupling actions"]+data["New coupling checks"],"Beam","actions")):
        _require({(r["Run"],r[field]) for r in rows} ==
                 {(run,key) for run,item in records.items() for key in item[channel]}, "member coverage")
    _walls(data["Wall and plate"]+data["New pier checks"],records,out)
    for row in data["Connection studies"]:
        if row["Group"] != "Buckling study":
            continue
        bays = math.ceil(row["Ratio"])
        out["Plate restraint"].append({"Panel":row["Check"], "Pier (mm)":row["Demand"],
            "Ideal spacing (mm)":row["Limit"], "Unbraced ratio":row["Ratio"],
            "Internal lines":bays-1, "Study bay (mm)":row["Demand"]/bays,
            "Width ratio":row["Ratio"]/bays,
            "Status":"Ideal strip shear only. Verify continuous supports, N–M–V, concrete damage and cyclic restraint."})
    _beams(data["Coupling actions"]+data["New coupling checks"],data["Opening review"],records,motion,out)
    _members(data,windows,records,motion,out)
    _require([len(out[k]) for k in NOTES]==[3,108,180,9900,1014,23,6,4400,100,1724,460,2200],"row totals")
    return out
