"""Fixed-section sensitivities for signed saved windows. [REF docs/source/components/ui/review55.py.md]"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import re

from components.ui import transfer_beams
from components.nonlinear_time_history import aci_wall_shear
from components.validation.check_sources import READINGS

TRANSFER = "51cfcf6cfab632a7e583b16894e8936516b20eca6de11b617c9ae9066f3965ae"
MOTION = "906306862c98fe6cd09a1985f8be0429a5290f60449aceffdd4cabf28146cb77"
COVER = "b13aaec23e6ba7fc770284cc88f943febf60c0bc4322a265f05acfebbce5e383"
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


STUDY_NOTES = dict(NOTES)
# What a value above 1 means, from the one list of rules. The building decision itself stays open.
_DECIDES = {r.name: f" {r.why} {r.clause}." for r in READINGS}
NOTES.update({"Building review":"Whole wall uses 345 MPa and N–M only. Transfer includes |N|. Tension path includes positive N only.",
              "Paired estimates":"Saved-force and curvature estimates. Select Paired proof for solved repeats or Section replay for independent checks.",
              "Wall envelopes":"N–M only at 375 sampled cuts per run. Model 345, expected 379.5, reduced 310.5 MPa. V shown separately.",
              "Signed transfer":"Forces at the tension-path peak. Compression transfer and diagonal anchorage remain open.",
              "Transfer by schedule":"Separate schedules and layouts. Peaks may come from different motions."})
for _table, _name in (("Net RC shear", "Shear in the net concrete of a wall"), ("Plate interaction", "Steel plate alone, N, M and V"), ("Wall envelopes", "Whole wall section at 345 MPa"),
                      ("Signed transfer", "Coupling beam, shear with pull"), ("Cover response", "Concrete cover of a beam")):
    NOTES[_table] += _DECIDES[_name]
NOTES["Building review"] += " Full shear uses the plate alone. Net RC is a separate reference. Verify the load path."
NOTES["Plate full shear"] = ("Full pier shear on steel only. The factor 1.3 is a project screen. "
                             "AISC 341-22 H6 strength requires stiffening, boundary and connection checks.")


def _require(ok, label):
    if not ok:
        raise ValueError("Fixed-size evidence mismatch in " + label)


def _archive(path, digest):
    raw = path.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == digest, path.name)
    return json.loads(gzip.decompress(raw))


def _index(rows, windows):
    records = {x["run"]: x for x in rows}
    _require(len(rows) == len(records) == len(windows) == 55 and set(records) == set(windows)
             and all(x["identity"] == windows[k]["Identity SHA256"] for k,x in records.items()), "window identity")
    return records


def _base(row):
    return {k: row[k] for k in ("Layout", "Interval", "Bars", "Run")}


def _covers(folder, data, native):
    path = folder.parent / "20261231_MEMBER_DETAILS/Tables/Cover_Audit.csv"
    crossings = [r for r in data if r["Cover D/C"]>1]
    named = {(r["Layout"]+" "+r["Interval"].removesuffix(" part 1"),r["Member"],r["ID"]) for r in crossings}
    with path.open(encoding="utf-8-sig",newline="") as file:
        audited = [x for x in csv.DictReader(file) if (x["run"],x["kind"],x["member"]) in named and x["flagged"]=="1"]
    _require(len(audited)==len(crossings)==3,"cover count")
    # The table grows with every finished run. Only the rows of this study are frozen.
    frozen = "\n".join(",".join(f"{k}={v}" for k,v in x.items()) for x in sorted(audited,key=lambda x:-float(x["ratio"])))
    _require(hashlib.sha256(frozen.encode()).hexdigest()==COVER, "cover reconstruction")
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
    from components.ui.strain46 import _increments
    additions = _increments(folder)
    records = _index(_archive(folder/"Transfer55.json.gz",TRANSFER)+[x["record"] for x in additions],windows)
    extra = _archive(folder/"Motion55.json.gz",MOTION)
    motion = _index(extra["motion"]+[x["motion"] for x in additions],windows)
    out = {k:[] for k in STUDY_NOTES}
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
    _require([len(out[k]) for k in STUDY_NOTES]==[3,108,180,12375,sum(x["RC ratio"]>1 for x in out["Net RC shear"]),
             sum(x["Plate ratio"]>1 for x in out["Net RC shear"]),6,5500,100,2296,600,2750],"row totals")
    return out


def plate_shear(folder, data):
    """Replay the steel-only path and distinguish simultaneous and separate peaks.

    [REF ANSI/AISC 341-22 §§H6.3, H6.5b–c and H6.6c–d]
    [REF docs/source/components/ui/review55.py.md]
    """
    raw = _archive(folder/"Plate61.json.gz", "45af64945b4d75ff2270131d6a959ceb1de72e3e9cba9d53ca2d1756f18b8aea")
    windows = {r["Run"]:r for r in data["Window verification"]}
    _require(set(raw) == set(windows), "full-shear windows")
    result = []
    for row in data["Net RC shear"]:
        run, pier = row["Run"], row["Pier"]
        source = raw[run]
        _require(source["identity"] == windows[run]["Identity SHA256"], "plate identity")
        level, length, t, z, time, total, steel, rc, link, peak, use = source["piers"].pop(pier)
        area = t * length
        nominal = .6 * FY * area / 1000
        strength = .9 * nominal
        demand = 1.3 * abs(total)
        _require((level,length,t) == (row["Storey"],row["L (mm)"],row["Plate (mm)"])
                 and abs(total-steel-rc-link) < 1.e-6 and abs(rc) <= peak + 1.e-6
                 and abs(peak-row["RC (kN)"]) < 1.e-5 and abs(demand/strength-use) < 1.e-8, "full-shear operands")
        result.append({**_base(row),"Pier":pier,"Storey":level,"Full shear D/C":demand/strength,
                       "Net RC reference D/C":row["RC ratio"], "RC expected D/C":row["Expected D/C"],
                       "Peak time (s)":time, "Cut (m)":z, "Total V (kN)":total,
                       "Plate V (kN)":steel, "RC V (kN)":rc, "Link V (kN)":link,
                       "Balance (kN)":total-steel-rc-link,"L (mm)":length, "Plate (mm)":t, "Area (mm²)":area,
                       "Fy (MPa)":FY, "Vn (kN)":nominal,"φVn (kN)":strength,"Factor":1.3,"Demand (kN)":demand,
                       "Raw D/C":abs(total)/strength,"RC peak (kN)":peak,"RC time (s)":row["RC time (s)"],
                       "Storey envelope D/C":source["storey_peak"],
                       "Basis":"Steel alone for whole pier. Storey envelope is the run maximum. H6 qualification open."})
    _require(not any(s["piers"] for s in raw.values()), "unmatched pier")
    return result


def paired_study(folder, performance):
    """Cross-check the five study readings against the signed review. [REF docs/source/components/ui/review55.py.md]"""
    import io

    text = (folder.parent/"20270102_PAIR_BARS/Tables/Readings.csv").read_text(encoding="utf8")
    _require(hashlib.sha256(text.encode()).hexdigest() ==
             "9b46b1be8c685ed72d63cb47fe9299f0da63f8136d47fb14b7339f6300ee0701", "paired study source")
    keys = ("Net RC D/C", "Plate N–M–V D/C", "Whole wall D/C", "Tension path D/C", "Beam cover D/C")
    windows = [r for r in performance["Building review"] if r["Schedule"] != "Pending"]
    result = []
    for row, key in zip(csv.DictReader(io.StringIO(text)), keys, strict=True):
        values = [r[key] for r in windows if r[key] is not None]
        high = float(row["highest"])
        estimate = float(row["paired"]) if row["paired"] else None
        _require(len(values) == len(windows) and (key == "Beam cover D/C" or abs(high-max(values)) <= .0000051),
                 "paired comparison " + key)
        result.append({"Comparison":row["name"], "Recorded D/C":max(values), "Study baseline":high,
                       "Paired estimate":estimate, "Basis":row["paired_basis"] if estimate is not None
                       else "No reduction credited from longitudinal bar changes.",
                       "Project check":row["decides"], "Project D/C":float(row["decides_use"]),
                       "Reference case":row["where"], "Project case":row["decides_where"],
                       "Review":"Cover study uses a reconstruction. The recorded value uses concrete fibres."
                       if key == "Beam cover D/C" else row["compares"],
                       "Source":row["clause"], "Design":"Open"})
    return result


def performance(data, source):
    """Join by run identity. [REF docs/source/components/ui/review55.py.md]"""
    from collections import defaultdict
    verified = {r["Run"]:r for r in data["Window verification"]}
    def grouped(*names):
        result = defaultdict(list)
        for name in names:
            for r in data.get(name, []):
                result[r["Run"]].append(r)
        return result

    actions = grouped("Action checks","Later screens")
    walls = grouped("Net RC shear")
    plates = grouped("Plate full shear")
    hinges = grouped("Diagonal equilibrium")
    devices = grouped("Taylor 20870")
    from components.ui import section58
    pairs = section58.verified(source)
    corrected = section58.envelopes(source)
    diagonal = {(r["Run"],r["Beam"]):r for r in data["Diagonal equilibrium"]}
    decisions, wall_results, transfer_results = [], [], []
    caps = {}
    for d in data["Decision"]:
        run = d["Run"]
        checks = actions[run]
        _require(len(checks)==len({x["Key"] for x in checks}) and
                 max(x["D/C"] for x in checks)==d["Project D/C"], "project rows")
        key = {"Layout":d["Layout"],"Interval":d["Interval"],"Bars":d["Bars"]}
        signed = pairs.get(run, {}).get("coupling_signed")
        whole = corrected.get(run)
        result = {**key, "Design":"Open", "Project D/C":d["Project D/C"], "Full shear D/C":None,
                  "Net RC D/C":None, "Plate at RC pier D/C":None,
                  "Whole wall D/C":whole["Model Fy D/C"] if whole else None,
                  "Plate N–M–V D/C":None, "Transfer D/C":None,
                  "Tension path D/C":signed["use"] if signed else None, "Beam cover D/C":None,
                  "FVD force D/C":None, "Schedule":"Pending", "Checks":len(checks),
                  "RC pier":"", "Full shear pier":"", "Plate pier":"", "Opening":"", "Hinge D/C":None,
                  "Evidence":"Quick summary only", "Section review":"Matched" if whole else "Pending wall replay",
                  "Full records":"Required", "Run":run}
        decisions.append(result)
        if whole:
            wall_results.append({**key, "Model Fy D/C":whole["Model Fy D/C"], "Expected D/C":whole["Expected D/C"],
                                 "Reduced Fy D/C":whole["Reduced Fy D/C"], "Modulus MPa":200000, **whole,
                                 "Scope":"Corrected plate stiffness. Original D/C retained for audit. Shear and anchors separate."})
        if run not in verified:
            continue
        w = verified[run]
        _require(all(key[k]==w[k] for k in key) and len(walls[run])==225 and len(hinges[run])==100,
                 "window join")
        peak = max(walls[run],key=lambda x:x["RC ratio"])
        full = max(plates[run],key=lambda x:x["Full shear D/C"])
        at_rc, = [x for x in plates[run] if x["Pier"] == peak["Pier"]]
        storey, = [x for x in checks if x["Key"] == "wall_shear_storey"]
        _require(abs(full["Full shear D/C"]-d["Pier shear D/C"]) <= .0000051
                 and abs(full["Storey envelope D/C"]-storey["D/C"]) <= .0000051, "pier and storey envelope")
        result.update({"Full shear D/C":full["Full shear D/C"], "Plate at RC pier D/C":at_rc["Full shear D/C"],
                       "Full shear pier":full["Pier"]})
        plate = max(walls[run],key=lambda x:x["Plate ratio"])
        beam = max(hinges[run],key=lambda x:x["With M D/C"])
        if signed:
            origin = diagonal[run,signed["place"]]
            a = math.radians(origin["Angle (°)"])
            vn = 2*origin["Each FyA (kN)"]*math.sin(a)
            n,v,m = (signed[k] for k in ("N_kN","V_kN","M_kNm"))
            span = 2.
            combined = abs(v)+2*abs(m)/span+max(n,0)*math.tan(a)
            # Each published force is rounded to 0.1. Allow half one last digit in the ratio.
            error = .05*(1+2/span+math.tan(a))/vn + .0000051
            _require(abs(combined/vn-signed["use"])<=error and origin["Storey"]==signed["storey"]
                     and abs(signed["beside"]-beam["With M D/C"])<=.0000051,"signed beam envelope")
            transfer_results.append({**key,"Beam":signed["place"],"Opening":origin["Opening"],"Storey":origin["Storey"],
                                     "Time (s)":signed["time_s"],"Tension path D/C":signed["use"],
                                     "Abs N peak D/C":signed["beside"],"Abs N beam":beam["Beam"],
                                     "Abs N time (s)":beam["With M time (s)"],"N (kN)":n,"V (kN)":v,"M (kNm)":m,
                                     "Angle (°)":origin["Angle (°)"],"Span m":span,"Vn (kN)":vn,
                                     "Replay kN":combined,"Replay ratio":combined/vn,"Tolerance":error,
                                     "Excess kN":max(0,combined-vn),"Run":run})
        shear, = [x for x in checks if x["Key"]=="plate_shear"]
        # The dimensionless global peak bounds each cut. Allow one printed unit of rounding.
        caps[run] = max(shear["D/C"]+.00001,shear.get("Division") or 0.)
        result.update({"Net RC D/C":peak["RC ratio"], "Plate N–M–V D/C":plate["Plate ratio"],
                       "Transfer D/C":beam["With M D/C"], "Beam cover D/C":d["Beam cover native D/C"],
                       "FVD force D/C":max((x["Force D/C"] for x in devices[run]),default=None),
                       "Schedule":w["Schedule"],"RC pier":peak["Pier"],"Plate pier":plate["Pier"],
                       "Opening":beam["Opening"],"Hinge D/C":w["Hinge D/C"],
                       "Evidence":"Short interval · transfer and native strains"})
    _require(set(caps)==set(verified), "missing decisions")
    # For a rectangular plate the interaction gives a required thickness norm.
    # The original shear coordinate cannot exceed either the norm or the peak shear envelope.
    for r in data["Shear transfer"]:
        t = r["Plate (mm)"]
        initial = r["Original need (mm)"]/t
        step = r["Added bound (mm)"]/t
        s = min(initial,math.sqrt(3)*.54*caps[r["Run"]]/1.1)
        bound = math.sqrt(initial**2 + 2*s*step + step**2)
        _require(bound <= r["Bound 1.1Fy"]+1e-10,"redistribution bound")
        r.update({"Peak shear cap":caps[r["Run"]], "Initial t ratio":initial,
                  "Shear coordinate cap":s, "Step ratio":step, "Tight t at 1.1Fy":bound,
                  "Tight t at Fy":1.1*bound, "Tight t at 0.9Fy":1.1*bound/.9})
    for r in data["Plate interaction"]:
        _require(r["Pier"].startswith("X") and "_Z0-2.5_" in r["Pier"] and r["z (m)"]==0,
                 "moment origin")
        # Relocate only the resultant origin. No substitute for the base cut or interior stresses.
        m = r["Plate M (kNm)"] + 1.25*r["Plate V (kN)"]
        length = r["L (mm)"]
        area = length*r["Plate (mm)"]
        v = abs(r["Plate V (kN)"])*1000/area
        def index(f):
            q = math.sqrt(f*f-3*v*v)
            return max(4*abs(m)*1e6/(area*length*q)+(1000*r["Plate N (kN)"]/(area*q))**2,v/(.6*f))
        r.update({"Origin rise (m)":1.25,"Translated M (kNm)":m,"Origin index at 1.1Fy":index(EXPECTED),
                  "Origin index at Fy":index(FY), "Interpretation":"Same base force, shifted origin only. No anchorage credit."})
    details = {r["Member"]:r for r in data["Coupling detailing"]}
    for r in data["Diagonal equilibrium"]:
        g = details[r["Opening"]]
        angle = math.radians(r["Angle (°)"])
        vn = 2*r["Each FyA (kN)"]*math.sin(angle)
        _require(g["Storey"]==r["Storey"] and math.isclose(g["Angle (°)"],r["Angle (°)"]), "beam detail")
        # Annex A 5.5.2(a). Gross area and a first-sample baseline are sensitivities.
        width,depth,span = g["Width (mm)"],g["Depth (mm)"],g["Length (m)"]*1000
        trigger = .1*math.sqrt(g["Cube (MPa)"])*span/depth
        v0 = r["Initial V (kN)"]
        peak = vn*r["Shear D/C"]
        lower = max(abs(r["V (kN)"]-v0),peak-abs(v0))
        upper = peak+abs(v0)
        limit = trigger*width*depth/1000
        r.update({"Width mm":width,"Depth mm":depth,"Span mm":span,"Cube MPa":g["Cube (MPa)"],
                  "Trigger MPa":trigger,"Gross trigger kN":limit,"Peak |V| kN":peak,
                  "Lower ΔV kN":lower,"Upper ΔV kN":upper,
                  "Trigger screen":"Above" if lower>limit else "Uncertain" if upper>limit else "Below",
                  "Shear / 0.87Vn":r["Shear D/C"]/.87,
                  "NBC scope":"A §5.5.2 sensitivity. Confirm earthquake component, factored shear and 1.5 Ld."})
    groups = defaultdict(list)
    for r in decisions:
        if r["Run"] in verified:
            groups[r["Layout"],r["Schedule"]].append(r)
    summary = []
    for (layout,schedule),rows in sorted(groups.items()):
        summary.append({"Layout":layout,"Schedule":schedule,"Windows":len(rows),
                        **{k:max((r[k] for r in rows if r[k] is not None),default=None) for k in
                           ("Project D/C","Net RC D/C","Whole wall D/C","Plate N–M–V D/C","Transfer D/C",
                            "Tension path D/C","Beam cover D/C","FVD force D/C")},
                        "Section review":"Matched" if all(r["Section review"]=="Matched" for r in rows) else "Pending",
                        "Full records":0,"Design":"Open"})
    return {"Building review":decisions,"Transfer by schedule":summary,
            "Wall envelopes":wall_results,"Signed transfer":transfer_results}


NOTES["Calculation audit"] = ("Published and recomputed use the stated unit. Project D/C identifies a ranked action. "
                              "Matches confirms arithmetic only. See Finding for limitations.")


def calculation_audit(folder, data, source):
    """Bind every replay to its own signed window. [REF docs/source/components/ui/review55.py.md]"""
    records = _archive(folder/"Audit61.json.gz", "4de6e733f51c4ebd3aced723e613e3007e6551897e428df12b4f28b1de5a80a3")
    windows = {r["Run"]:r for r in data["Window verification"]}
    _require(set(records)==set(windows) and len(windows)==55, "calculation windows")
    actions = [r for r in source["Checks"] if r["run"] in windows]
    project = {(r["run"],r["check"]):float(r["use"]) for r in actions}
    _require(len(project)==len(actions)==1334, "project actions")
    result, seen = [], set()
    names = {"Building":"Overall building","Joint":"Column","Shear walls":"Shear wall",
             "Coupling beams":"Coupling beam","Steel plates":"Steel plate"}
    for run, window in windows.items():
        record = records[run]
        _require(record["identity"]==window["Identity SHA256"], "audit identity")
        for row in record["rows"]:
            key = run,row["Check"]
            _require(row["Run"]==run and key not in seen and row["project"]==project.get(key), "audit action")
            seen.add(key)
            value = row["Recomputed"]
            delta = value-row["project"] if value is not None and row["project"] is not None else None
            result.append({**_base(window),"Member":names.get(row["Family"],row["Family"]),
                           "Check":row["Check"],"Status":row["Status"],"Project D/C":row["project"],
                           "Published":row["Published"],"Recomputed":value,"Unit":row["Unit"],
                           "Difference vs project":delta,"Count":row["Count"],
                           "Basis":row["Basis"],"Finding":row["Finding"]})
    _require(set(project)<=seen and len(result)==3581, "audit coverage")
    return result
