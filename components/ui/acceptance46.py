"""Saved-window evidence for the Form 46 decision. [REF docs/source/components/ui/acceptance46.py.md]"""
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path

from components.ui import nbc_book, run_checks, size_results as sizes, transfer_beams, transfer_walls

STORE = nbc_book.ROOT / "docs/validation/20270102_FORM46"
FOLDER = nbc_book.REPORT.parent / "NLTHA_ACCEPTANCE"
NAME = "Form46_NLTHA_Acceptance_M0-M6"


def report(ext):
    """Only expose the indexed review copy. [REF docs/source/components/ui/acceptance46.py.md]"""
    from components.ui.studio_results import _verified
    if ext not in ("xlsx", "docx"):
        raise ValueError("Unknown review format")
    path = FOLDER / (NAME + "." + ext)
    key = path.relative_to(nbc_book.PUBLIC).as_posix()
    found = [r for r in sizes._rows(nbc_book.PUBLIC / "INDEX.csv") if r["file"] == key and r["state"] == "public copy"]
    if len(found) != 1 or not _verified(path, found[0]["sha256"]):
        raise ValueError("The report is absent or differs from the indexed copy.")
    return path


def _hash(data):
    # Automatic publication can reorder previously reviewed summary rows.
    def ordered(rows):
        return sorted(rows, key=lambda r: json.dumps(r,sort_keys=True))
    data = {k:ordered(v) for k,v in data.items()} if isinstance(data,dict) else ordered(data)
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _snapshot(data, folder=STORE):
    info = json.loads((folder / "Manifest.json").read_bytes())
    def read(name):
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != info["files"][name]:
            raise ValueError("Changed 46 review data")
        return json.loads(gzip.decompress(raw))
    saved, original = read("Saved.json.gz"), read("Original.json.gz")
    ids = set(saved)
    subset = {k: [r for r in data[k] if r["run"] in ids] for k in ("Response","Checks","Dampers")}
    if _hash(subset) != info["summary"] or set(sizes._unique_responses(subset)) != ids:
        raise ValueError("Published checks or interval identity changed. Renew the review before using this edition.")
    compact = {key: run_checks._verified(key+".csv") for key in ("Coupling","Piers")}
    for key, source in compact.items():
        rows = [r for r in source if r["run"] in ids]
        if _hash(rows) != info[key]:
            raise ValueError("Transfer evidence missing or mismatched")
        compact[key] = rows
    walls, beams = compact["Piers"], compact["Coupling"]
    for case in original.values():
        walls.extend(case["walls"])
        beams.extend(case["beams"])
    for source, field, count in ((walls,"pier",225),(beams,"beam",100)):
        seen = defaultdict(set)
        for r in source:
            seen[r["run"]].add(r[field])
        if len(source) != count*len(saved) or set(seen) != ids or any(len(v)!=count for v in seen.values()):
            raise ValueError("Missing or duplicate transfer location")
    for r in beams:
        r["hoop_mm"], r["pitch_mm"], r["sets"] = saved[r["run"]]["hoops"][r["opening"]]
    return saved, walls, beams


def _devices(r):
    for member, f, v, x, work, spring, err in r["devices"]:
        force, stroke = f*1.15*1.3**.4, x*1300+10
        yield {"Device":member, "Force D/C":force/3000, "Stroke D/C":stroke/125,
               "Force (kN)":f, "Factored (kN)":force, "Terminal (mm)":x*1000, "Travel (mm)":stroke,
               "Terminal speed (m/s)":v, "Inferred dashpot (m/s)":(f/5200)**2.5,
               "Dashpot work (kJ)":work, "Spring change (kJ)":spring, "Work residual (kJ)":err,
               "Qualification":"Open · confirm cycles, temperature, speed, energy, stroke, force and supports"}


def _braces(r):
    for member, tension, compression, ext, short, dy, le, db, ls in r["braces"]:
        yield {"Brace":member,"Tension (kN)":tension,"Compression (kN)":compression,
               "Extension D/C":max(0.,ext-dy)/le,"Shortening D/C":max(0.,short-db)/ls,
               "Extension (mm)":ext,"Yield (mm)":dy,"Allowance T (mm)":le,
               "Shortening (mm)":short,"Buckling (mm)":db,"Allowance C (mm)":ls,
               "Connections":"Open · qualify gusset, receiver, pin rotation, fracture and capacity-design force"}


def _cover_strain():
    """Strain at which plain cover is lost, from the material cards of the runs. [REF docs/source/components/ui/acceptance46.py.md]"""
    from components.nbc105.member_strengths import _cover_lost
    return abs(_cover_lost())


def _frames(r):
    for a in r["frames"]:
        yield {"Family":a["kind"], "Locations":a["count"], "Core index":a["core"][0],
               "Core location":a["core"][1], "Steel yield index":a["bars"][0], "Bar location":a["bars"][1],
               "Above first yield":a["yielded"], "Cover D/C":a["strain"]/_cover_strain() if a["strain"] is not None else None,
               "Cover member":a["member"], "Cover crossings":a["lost"], "Cover strain":a["strain"],
               "Recorder rotation (rad)":a["rotation"][0], "Rotation location":a["rotation"][1],
                 "Review":"Combined wall index. Native strains separates each material region." if a["kind"]=="WALL" else
                    "Core index uses corner bars. Compare Native strains and check cover loss and bar support."}


def _modal(r):
    for a,i,period,mass,n90,m90 in r["modes"]:
        bound = min(.01, r["record_dt"], period/100, r[a+"90"])
        yield {"Axis":a, "Dominant mode":i, "Dominant period (s)":period, "Mass increment (%)":mass,
               "90% mode":n90,"Mass at mode (%)":m90,"T90 (s)":r[a+"90"], "Largest dt (s)":r["max_dt"],
               "Trial bound (s)":bound,"Step D/C":r["max_dt"]/bound, "Mass coefficient (1/s)":r["alpha"],
               "Stiffness coefficient (s)":r["beta"],"Region method":r["damping_method"],
               "Excluded elements":r["excluded"],"Initial min (%)":100*r["min_damping"],
               "Initial max (%)":100*r["max_damping"],"Beam axial ratio":r["axial_ratio"],
               "Basis":"Diagnostic only. Largest mass increment as T1 proxy. Verify modal direction and damping."}


def _sections(r):
    for k,tag,f,ep,eu,e0,el,pitch in r["sections"]:
        yield {"Family":k,"Model tag":tag,"Cube (MPa)":45,"Unconfined basis (MPa)":36,"Confined (MPa)":f,
               "Core peak (%)":100*ep if ep else None,"Core cutoff (%)":100*eu if eu else None,
               "Peak before cutoff":None if k=="WALL_WEB" else bool(ep and eu and 0<ep<eu),
               "Plain peak (%)":100*e0 if e0 else None,"Cover limit (%)":100*el if el else None,
               "Hoop pitch (mm)":pitch,"Rebar (MPa)":550,"Basis":"Assigned layout parameters. Confirm cyclic calibration."}


def _window(r):
    yield {"Steps":r["steps"], "Rejected attempts":r["retries"], "Largest dt (s)":r["max_dt"],
           "Available bound (s)":r["bound"], "Step D/C":r["max_dt"]/r["bound"],
           "Record dt (s)":r["record_dt"], "Global T1 (s)":r["T1"], "T90 X (s)":r["X90"], "T90 Y (s)":r["Y90"],
           "Directional T1 verified":r["directional"], "Common factor on matched pair":r["ratio"],
           "Factor in range":.33<=r["ratio"]<=3.,
           "Paired commands and hashes":r["axis"], "Duration of record (s)":r["record_s"],
           "Supports":r["support"], "Confined assignment":r["core"], "Damping (%)":r["damping"]*100,
           "Region":r["region"], "Tolerance":r["tolerance"], "Relaxation configured":r["relaxed"] is not None,
           "Status":"Open · verify original matching, directional T1, P–Δ, gravity, damping and degradation"}


def _visible(r):
    row = {"X drift (%)":100*r["X"],"Y drift (%)":100*r["Y"],"Peak drift D/C":max(r["X"],r["Y"])/.025}
    for key,title,unit in (("ax","X","g"),("ay","Y","g"),("twist","Twist","mrad")):
        x, s, t = r[key]
        row.update({f"{title} ({unit})":x, title+" storey":s, title+" time (s)":t})
    row["Residual drift"] = "Open · short window ends during response"
    row["Stability"] = "Open · confirm gravity support and P–Δ throughout full histories"
    yield row


def _energy(r):
    f = r["energy"]
    yield {"Closure D/C":r["error"]/r["energy_limit"],"Peak relative error":r["error"],
           "Numerical tolerance":r["energy_limit"],"Input (kJ)":f["input_kJ"],"Gravity (kJ)":f["gravity_work_kJ"],
           "Kinetic (kJ)":f["kinetic_kJ"],"Rayleigh (kJ)":f["rayleigh_kJ"],
           "Strain and hysteresis (kJ)":f["strain_hysteretic_kJ"],"Devices (kJ)":f["device_kJ"],
           "Balance error (kJ)":f["error_kJ"],"Basis":"Final terms. Peak ratio = max |error| / max |input| over the window."}

def _check_response(row, checks, r, devices, braces):
    calc = {"drift":max(r["X"],r["Y"])/.025}
    for vals, key in ((devices, "damper_force"),(devices,"damper_stroke"),(braces,"brace_extension"),(braces,"brace_shortening")):
        col = key.split("_")[1].title() + " D/C"
        if vals:
            calc[key] = max(d[col] for d in vals)
        elif key in checks:
            raise ValueError("Missing device or brace evidence")
    for key, value in calc.items():
        if not math.isclose(float(checks[key]["use"]), value, abs_tol=.000006):
            raise ValueError(f"Unmatched {key} in {row['run']}")


def tables():
    """One read-only decision dataset shared by Studio and Office. [REF docs/source/components/ui/acceptance46.py.md]"""
    data = sizes.read(sizes.FOLDER)
    saved, walls, beams = _snapshot(data)
    # Translate only after the legacy snapshot and its original strings have been authenticated.
    saved = {key:dict(row, version="Line bars") if row["version"] == "Latest · line bars" else row
             for key,row in saved.items()}
    summaries = {r["run"]:r for r in sizes.by_run(data)}
    if len(summaries) != len(data["Response"]):
        raise ValueError("Duplicated or missing run")
    wall_rows = transfer_walls.evaluate(walls)
    beam_rows = transfer_beams.evaluate(beams)
    by_pier, by_beam, by_check = defaultdict(list),defaultdict(list),defaultdict(dict)
    for w in wall_rows:
        by_pier[w["Run"]].append(w)
    for h in beams:
        by_beam[h["run"]].append(h)
    for row in data["Checks"]:
        if row["check"] in by_check[row["run"]]:
            raise ValueError("Duplicate project action")
        by_check[row["run"]][row["check"]] = row
    tabs = {k:[] for k in ("Decision","Action checks","Independent review","Installed schedule","Original beam zones","Motion and model","Drift and acceleration",
                          "Modal and damping","Concrete laws","Energy","Material states","Wall and plate",
                          "Coupling actions","Opening review","Brace demands","FVD demands","Record coverage","References")}
    meta = {n:{"Layout":u["layout"],"Interval":f'{u["event"]} {u["direction"]} part {u["part"]}',"Bars":u["bars"]}
            for n,u in summaries.items()}
    def add(tab, key, item):
        tabs[tab].append({**meta[key],**item,"Run":key})
    def peak(group, key):
        return max(float(r[key]) for r in group)
    operands = {}
    refs = run_checks._references(data, sizes.FOLDER.parent / "Runs", matched_pages=operands)
    for ref in refs:
        if ref["run"] in saved:
            add("References",ref["run"],{"Member":ref["Member"],"Check":ref["Check"],
                "Ratio":ref["use"] if ref["use"]>=0 else None,"Location":ref["Element"],"Storey":ref["Storey"],
                "Decided by":ref["Decided by"],"Follow-up":ref.get("Finding"),"Source":ref["Code or source"]})
    for row in run_checks.column_evidence(data):
        operands.setdefault(row["run"],{})["axial_use"] = dict(demand=row["sample_force_kN"],
                                                                limit=row["sample_cap_kN"],unit="kN")
    from components.ui import assessment46, current_detail46, strain46
    for key, row in summaries.items():
        checks, w, h = by_check[key], by_pier[key], by_beam[key]
        r = saved.get(key)
        status = {"Schedule":r["version"] if r else "Pending","Decision":"Open" if r else "Awaiting saved review","Project D/C":row["use"],
                  "Screen":row["result"],"Governing":row["member"],
                  "Pier shear D/C":float(checks["wall_shear_pier"]["use"]),
                  "RC and links D/C":float(checks["wall_concrete_share"]["use"]),
                  "Plate strain D/C":float(checks["plate_strain"]["use"]),
                  "Hinge rotation D/C":float(checks["coupling_turn"]["use"]),
                  "Cover D/C":max(a["strain"]/_cover_strain() for a in r["frames"] if a["strain"] is not None) if r else None,
                  "Full records":"Open","Basis":"Current sizes retained. Check load paths in Independent review."}
        add("Decision",key,status)
        if not r:
            continue
        add("Installed schedule",key,{"Schedule":r["version"],"Frame zones":2228,
            "Different from earlier baseline within earlier group":len(r["original_zones"]) if row["bars"]=="earlier" else None,
            "Design SHA256":r["installed_sha"],"Tables SHA256":r["table_sha"],
            "Scope":"Schedules differ at S13. Current detailing tables describe the paired bars of new runs."})
        for member,zone,section in r["original_zones"]:
            add("Original beam zones",key,{"Beam":member,"Zone":zone,"Installed section ID":section,
                "Original legs":4,"Later baseline legs":6,"Hoop (mm)":16,
                "Scope":"Earlier group only. Read Frame detailing for the paired bars of new runs."})
        for check, c in checks.items():
            source = operands.get(key,{}).get(check,{})
            use = float(c["use"])
            demand, limit = (float(source[f]) if source.get(f) not in (None,"") else None for f in ("demand","limit"))
            division = demand/limit if demand is not None and limit and limit>0 else None
            family = sizes.RECORDED.get(c["member"], c["member"])
            add("Action checks",key,{"Family":family,"Action":c["compared"],"D/C":use,
                "Storey":c["storey"],"Location":c["place"],"Demand":demand,"Limit":limit,"Unit":source.get("unit"),
                "Division":division,"Arithmetic":"Summary only" if division is None else
                "Matches" if abs(division-use)<5.01e-6 else "Inspect","Key":check,
                "Review":("Combined wall index. See Native strains for the web and boundary separately." if check == "wall_core" else
                          "Corner bar proxy. See Native strains for recorded core compression." if check in ("beam_core","column_core")
                          else nbc_book.DECISIONS[family])})
        for tab, fn in (("Modal and damping",_modal),("Concrete laws",_sections),
                        ("Motion and model",_window),("Drift and acceleration",_visible),("Energy",_energy),
                        ("Material states",_frames),("Brace demands",_braces),("FVD demands",_devices)):
            for line in fn(r):
                add(tab,key,line)
        _check_response(row, checks, r, list(_devices(r)), list(_braces(r)))
        for a in w:
            add("Wall and plate",key,a)
        for x in h:
            add("Coupling actions",key,strain46.coupling_row(x))
        for label, val, text in (
            ("Net wall shear",peak(w,"RC ratio"),"Verify simultaneous concrete, link and steel transfer and collectors."),
            ("Plate interaction",peak(w,"Plate ratio"),"Verify N–M–V, interface strength, studs, anchorage, restraint and transitions."),
            ("Coupling transfer",peak(h,"ratio"),"Verify end equilibrium, cage development, shear and confinement."),
            ("Cover strain",status["Cover D/C"],"Review cover loss, tie restraint, bar instability and cyclic ductility."),
            ("Beam and column rotations",None,"Validate plastic rotations against applicable member-specific cyclic limits."),
            ("Joints and receivers",None,"Check development, joint shear, restraint and collector reactions at compatible times."),
            ("Stability and gravity",None,"Confirm gravity, P–Δ, torsion, degradation, foundation and vertical capacity through full histories."),
            ("Motion qualification",None,"Verify matched spectra, lower common scale, directional periods and both orientations."),
            ("Full record",None,"Check full-duration peaks, settled residual drift and independent record statistics."),
            ("Performance limits",None,"Confirm allowable floor accelerations, twist, component damage and SLS response."),
            ("Brace connections",None,"Check full force, overstrength, fracture, gussets and unbalanced receiver actions."),
            ("Device qualification",None,"Require tested force, stroke, velocity, energy, temperature, cycles and support limits.")):
            if (label=="Brace connections" and not r["braces"]) or (label=="Device qualification" and not r["devices"]):
                continue
            deciding={"Net wall shear":"wall_concrete_share","Plate interaction":"plate_strain",
                      "Coupling transfer":"coupling_turn"}.get(label)
            add("Independent review",key,{"Topic":label,"Ratio":val,
                 "Decided by":checks[deciding]["compared"] if deciding else None,
                 "Run screen D/C":float(checks[deciding]["use"]) if deciding else None,
                 "Status":"Above reference" if val and val>1
                 else "Inside reference" if val is not None else "Open","Required evidence":text,"Acceptance":"Open"})
        shifts = {s["direction"] for k,s in summaries.items() if k in saved and
                  saved[k]["version"]==r["version"] and all(s[z]==row[z] for z in ("event","layout","bars"))}
        add("Record coverage",key,{"Earthquake":row["event"],"Schedule":r["version"],"XY present":"XY" in shifts,"YX present":"YX" in shifts,
            "Analysis (s)":next(float(z["length_s"]) for z in data["Response"] if z["run"]==key),
            "Record (s)":r["record_s"], "Status":"Short windows only. Avoid counting parts or swaps as independent records."})
    for x in beam_rows:
        add("Opening review",x["Run"],x)
    tabs.update(current_detail46.tables())
    measured = strain46.verify(STORE,data,_hash,saved,tabs)
    verified = {r["Run"]:r for r in measured["Window verification"]}
    for row in tabs["Decision"]:
        run = row["Run"]
        if run not in saved and run in verified:
            row.update(Schedule=verified[run]["Schedule"], Decision="Reviewed window · open",
                       Basis="Recorded strains and transfer checked. Project actions in Later screens. Full records required.")
    evidence = assessment46.rows(tabs)
    direct = {(r["Run"],r["Region"]):r for r in measured["Native strains"]}
    for row in tabs["Decision"]:
        for region in ("Beam core", "Column core", "Boundary", "Web", "Beam cover", "Column cover"):
            row[region+" native D/C"] = direct.get((row["Run"],region),{}).get("Ratio")
    for row in evidence:
        key = row["Evidence"]
        region = {"Action checks / beam_core":"Beam core", "Action checks / column_core":"Column core",
                  "Action checks / wall_core":"Boundary"}.get(key)
        if row["Consideration"]=="Unconfined cover strain":
            region = row["Member"]+" cover"
        record = direct.get((row["Run"],region))
        row["Native D/C"] = record["Ratio"] if record else None
        if row["Status"]=="Verify mapping" and record:
            row.update(Consideration="Boundary strain and combined wall index", Status="Mapped",
                       **{"Basis or follow-up":"D/C combines web and end panels. Native D/C is the confined boundary only."})
        elif row["Status"]=="Proxy only" and record:
            row["Basis or follow-up"]="D/C uses corner bar strain. Native D/C uses concrete fibres at the section ends."
    later = [x for d in tabs["Decision"] if d["Run"] not in saved
             for x in assessment46.later(d, by_check[d["Run"]])]
    for row in later:
        run = row["Run"]
        row["Schedule"] = verified[run]["Schedule"] if run in verified else "Pending"
        if run in verified:
            row["Status"] = "Above project limit" if row["D/C"] > 1 else "Within project limit"
        if (run,"Beam core") in direct and row["Key"]=="wall_core":
            row["Consideration"]="Combined wall strain index · web governs"
        for region,check in (("Beam core","beam_core"),("Column core","column_core"),
                             ("Boundary","wall_core"),("Web","wall_core")):
            obs = direct.get((run,region)) if row["Key"]==check else None
            row[region+" native D/C"] = obs["Ratio"] if obs else None
    from components.ui import matched62, review55
    studies = review55.tables(STORE, {**tabs, **measured})
    reviewed = [r for r in later if r["Run"] in verified]
    result = {"Decision": tabs["Decision"], "Assessment overview": list(assessment46.overview(evidence + reviewed)),
            "Member assessment": evidence, **measured, **studies, **({"Later screens": later} if later else {}), **tabs}
    result["Plate full shear"] = review55.plate_shear(STORE, result)
    performance = review55.performance(result, data)
    return {**performance, "Plate full shear":result["Plate full shear"],
            "Calculation audit":review55.calculation_audit(STORE, result, data),
            "Paired estimates":review55.paired_study(STORE, performance),
            **matched62.proof_tables(STORE.parent,data), **result}
