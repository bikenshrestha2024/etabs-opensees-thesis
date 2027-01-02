"""Verified concrete, rotation and connection evidence. [REF docs/source/components/ui/strain46.py.md]"""
from collections import Counter
import csv
import gzip
import hashlib
import json
from math import isclose

HASH = "147744cf03c6d9ba7a3578cd059aa9f148c1db372700d8aec98e1bcdb2c80ad7"
LABELS = {"Beam core":"beam_core", "Beam cover":None, "Column core":"column_core",
          "Column cover":None, "Boundary":"wall_core", "Web":"wall_core"}


def extension(folder):
    """Read the M3 increment without replaying any earlier interval. [REF docs/source/components/ui/strain46.py.md]"""
    raw = (folder/"Update56.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "4181d19949126755fe7181442b8b1f24f9654295dbc8c730d3447707464f8a0d":
        raise ValueError("Hector Mine M3 transfer archive changed")
    return json.loads(gzip.decompress(raw))


def _increments(folder):
    raw = (folder/"Update58.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "771baf25ac2a8a5774f8ca8b94974d02711506b4583f105f20494b7d73f6b874":
        raise ValueError("Hector Mine transfer archive changed")
    current = (folder/"Update61.json.gz").read_bytes()
    if hashlib.sha256(current).hexdigest() != "7b8378703f6ec8e552ae9d6a7d17a5964bd653fdf1f961b0a7feae61f1a03e84":
        raise ValueError("Hector Mine XY part 1 transfer archive changed")
    return [extension(folder), *json.loads(gzip.decompress(raw)), *json.loads(gzip.decompress(current))]


def _read(path, data, fingerprint):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HASH:
        raise ValueError("Native recorder evidence changed")
    obj = json.loads(gzip.decompress(raw))
    names = {r["run"] for r in obj["records"]}
    subset = {k:[r for r in data[k] if r["run"] in names] for k in ("Response","Checks","Dampers")}
    if len(names)!=44 or len(obj["records"])!=44 or fingerprint(subset)!=obj["summary"]:
        raise ValueError("Native summary or run identity changed")
    for more in _increments(path.parent):
        run = more["native"]["run"]
        if run in names or fingerprint({k:[r for r in data[k] if r["run"]==run] for k in subset})!=more["summary"]:
            raise ValueError("Hector Mine summary identity changed")
        names.add(run)
        obj["records"].append(more["native"])
        obj["transfers"].append(more["transfer"])
    return obj


def _csv(folder, path):
    with (folder.parent/path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _details(folder, connections):
    tests = []
    for group,name,demand,cap,unit,rule in connections:
        tests.append({"Group":group, "Check":name, "Demand":demand, "Limit":cap, "Unit":unit,
                      "Ratio":demand/cap, "Status":"Above reference" if demand>cap else "Conditional",
                      "Assumption":rule, "Acceptance":"Open"})
    layers = _csv(folder,"20261231_BEAM_BARS/Tables/Column_Fit.csv")
    conflicts = []
    for r in layers:
        count = int(r["bars"].split("Ø")[0])
        room = int(r["room_for"])
        if count>room:
            conflicts.append({"Beam":r["beam"], "Storey":int(r["storey"]), "End":r["end"], "Face":r["face"],
                              "Layer":r["bars"], "Bars":count, "Single layer places":room,
                              "Excess":count-room, "Status":"Review placement, anchorage and restraint"})
    ties = []
    for r in _csv(folder,"20261231_MEMBER_DETAILS/Tables/Wall_Ends.csv"):
        need,area = float(r["ash_needed_mm2"]),float(r["ash_one_leg_mm2"])
        ties.append({"Pier (mm)":float(r["pier_mm"]),"Plate (mm)":float(r["plate_mm"]),
                     "End bars":r["end_bars"], "Piers":int(r["piers"]), "Gap (mm)":float(r["widest_leg_gap_mm"]),
                     "Required (mm²)":need, "One leg (mm²)":area, "Ratio":need/area,
                     "Status":"Check tie continuity, anchorage and restraint at the central plate"})
    if len(layers)!=2500 or len(conflicts)!=58 or sum(x["Piers"] for x in ties)!=225:
        raise ValueError("Current joint or tie schedule changed")
    return {"Connection studies":tests, "Joint layer fit":conflicts, "Boundary ties":ties}


def coupling_row(x):
    """Display concurrent transfer forces for one opening. [REF docs/source/components/ui/strain46.py.md]"""
    return {"Storey":int(x["storey"]),"Beam":x["beam"],"Ratio":float(x["ratio"]),
            "Reduced D/C":float(x["design_ratio"]),"Local time (s)":float(x["time_s"]),
            "V (kN)":float(x["V_kN"]),"N (kN)":float(x["N_kN"]),"M (kN·m)":float(x["M_kNm"]),
            "Angle (°)":float(x["angle_deg"]),"Demand (kN)":float(x["demand_kN"]),
            "Vn (kN)":float(x["nominal_kN"]),"0.87Vn (kN)":float(x["design_kN"]),
            "Opening":x["opening"],"Samples":int(x["samples"])}


def _transfer(obj, by_run, saved):
    from components.ui import transfer_walls
    ids = {r["run"]:r["identity"] for r in obj["records"] if r["run"] not in saved}
    if len(ids)!=14 or Counter(r["run"] for r in obj["transfers"])!=Counter(ids.keys()):
        raise ValueError("Unexpected additional transfer runs")
    piers, openings = [], []
    for r in obj["transfers"]:
        name = r["run"]
        fields = {k:by_run[name][k] for k in ("Layout","Interval","Bars")}
        if (r["identity"]!=ids[name] or len(r["walls"])!=225 or len(r["beams"])!=100
                or len({x["beam"] for x in r["beams"] if x["run"]==name})!=100):
            raise ValueError("Additional transfer identity or coverage changed")
        walls = transfer_walls.evaluate([dict(x,run=name) for x in r["walls"]])
        piers.extend({**fields,**x,"Cuts SHA256":r["cuts"]} for x in walls)
        openings.extend({**fields,**coupling_row(x),"Run":name,"Member SHA256":r["members"]} for x in r["beams"])
    return {"New pier checks":piers, "New coupling checks":openings}


def verify(folder, data, fingerprint, saved, tabs):
    """Keep project screens and direct recorder measurements distinct. [REF docs/source/components/ui/strain46.py.md]"""
    obj = _read(folder/"Native54.json.gz",data,fingerprint)
    by_run = {r["Run"]:r for r in tabs["Decision"]}
    actions = {(r["run"],r["check"]):float(r["use"]) for r in data["Checks"]}
    floors = {(r["Family"], r["Member"]): r["Storey"] for r in tabs["Frame detailing"]}
    hardware = tabs["Braces and FVDs"]
    strains, frames, motions, braces, devices = [], [], [], [], []
    for r in obj["records"]:
        name = r["run"]
        d = by_run[name]
        if name in saved:
            if (r["design"],r["table"]) != (saved[name]["installed_sha"],saved[name]["table_sha"]):
                raise ValueError("Native assignment differs from the installed schedule")
        elif r["table"]!="73f67f23a16815fbef427c998e441042c1994a2b62c99419a53fe16115acb2d1" or d["Bars"]!="latest":
            raise ValueError("Verify additional installed schedule")
        fields = {k:d[k] for k in ("Layout","Interval","Bars")}
        schedule = d["Schedule"] if name in saved else "Line bars"
        trace = {"Schedule":schedule,"Run":name}
        if set(r["peaks"])!=set(LABELS) or len(r["frames"])!=1200:
            raise ValueError("Incomplete native measurements")
        if (r["mismatches"] or r["peaks"]["Boundary"][0]>=r["peaks"]["Web"][0]
                or abs(r["peaks"]["Web"][0]-actions[name,"wall_core"])>6.e-6):
            raise ValueError("Review wall regions and published precision before labeling the governing panel")
        # Core and cover peaks can be at different ends or times.
        for label,key in LABELS.items():
            ratio,value,limit,member,level,where,strength = r["peaks"][label]
            wall = label in ("Boundary","Web")
            if not isclose(value/limit,ratio):
                raise ValueError("Mismatch in native strain ratio")
            strains.append({**fields, "Member":"Shear wall" if wall else label.split()[0],
                            "Region":label, "Ratio":ratio, "Compression":value, "Limit":limit,
                            "Strength (MPa)":strength, "Location":("Shell " if wall else "")+member,
                            "Storey":level, "Recorder":where.strip(" /"), "Readings":r["counts"][label],
                            "At or over":len(r["crossed"].get(label, [])),
                            "Project index":actions[name,key] if key else None,
                            "Basis":("Plain web reference. Wall index combines web and boundary." if label=="Web" else
                                     "Confined panel. Wall index combines web and boundary." if wall else
                                     "Concrete04 fibre. Project index uses corner bars." if key else
                                     "Concrete01 cover fibre. Check spalling and bar support."), **trace})
        for family,member,core,cover,low,high in r["frames"]:
            frames.append({**fields,"Member":family,"ID":member,"Storey":floors[family,member],
                           "Core D/C":core, "Cover D/C":cover, "Rotation low (mrad)":low,
                           "Rotation high (mrad)":high, **trace})
        x = r["other"]
        for family,recorded in (("Steel brace",[b[1] for b in x["braces"]]),("Damper",[v[0] for v in x["devices"]])):
            expected = [p["Member"] for p in hardware if p["Family"]==family and d["Layout"] in p["Layouts"].split()]
            if Counter(recorded)!=Counter(expected):
                raise ValueError("Missing brace or FVD observations")
        ratio,beam,level,turn,onset,loss = x["hinge"]
        if abs(ratio-actions[name,"coupling_turn"])>1e-5:
            raise ValueError("Hinge onset mismatch")
        motions.append({**fields,"Panel mismatches":r["mismatches"],"States":r["states"],"Opening beam":beam,
                        "Storey":level,"Rotation (mrad)":turn, "Onset (mrad)":onset,
                        "Tail (mrad)":loss, "Hinge D/C":ratio, "At onset":x["loss"],
                        "All onsets (mrad)":", ".join(f"{n:.4f}" for n in x["ranges"]),
                        "Gravity work (kJ)":x["gravity"], "End kinetic (kJ)":x["kinetic"],
                        "Closure D/C":x["closure"], "Status":"Short window. Full-record stability open.",
                        **trace, "Identity SHA256":r["identity"],"Recorder evidence SHA256":r["sha"],
                        "Model SHA256":r["model"], "Design SHA256":r["design"], "Table SHA256":r["table"]})
        for fraction,member,travel,ref,slender,pull,push in x["braces"]:
            braces.append({**fields,"Brace":member,"Range (mm)":travel,"Reference (mm)":ref,
                           "Ratio":fraction,"KL/r":slender,"Tension (kN)":pull,"Compression (kN)":push,
                           "Status":"Outside calibration. Verify cumulative fracture and connections.",**trace})
        for member,force,terminal,speed,inferred,bound,work,residual in x["devices"]:
            devices.append({**fields,"Device":member,"Force (kN)":force,"Travel (mm)":terminal,
                            "Force D/C":force*1.15*1.3**.4/3000,"Stroke D/C":(terminal*1.3+10)/125,
                            "Terminal (m/s)":speed,"Inferred (m/s)":inferred,"Dashpot bound (mm)":bound,
                            "Work (kJ)":work,"Balance gap (kJ)":residual,
                            "Status":"Series model bound only. Supplier qualification open.", **trace})
    return {"Native strains":strains,"Frame fibres":frames,"Window verification":motions,
            "Brace excursion":braces,"FVD verification":devices,**_details(folder,obj["connections"]),
            **_transfer(obj,by_run,saved)}
