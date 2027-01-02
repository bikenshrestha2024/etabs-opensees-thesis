"""Compare published, schedule-matched windows only. No solver or queue imports.

[REF docs/source/components/ui/matched62.py.md]
[REF NBC105-2025 main code §5.5.3, printed p. 37; §9.3, printed pp. 45–48]
"""
from collections import defaultdict
import csv
import hashlib
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean
from components.nonlinear_time_history.variant_comparison import VARIANTS
from components.nbc105.constants import GRAVITY_M_S2
from components.ui.layout_comparison import REPORT as TITLE

ROOT = Path(__file__).resolve().parents[2]
PROOF_NOTES = {
    "Paired proof":"Northridge XY repeats. Cover uses Material_States. The main queue count excludes proofs.",
    "Section replay":"Five cases. Net RC uses its own peak. Plate and transfer checks are separate from ranked project checks.",
    "Replay actions":"118 action peaks. The M5 Line baseline belongs to the original run. See Section replay for independent checks.",
    "Paired gaps":"Missing parts if planned Paired runs finish and the M5 repeat counts once. No jobs added."}
MODELS = tuple(f"M{i}" for i in range(7))
PAIRS = [("M0", m) for m in MODELS[1:]] + [("M1","M2"),("M3","M4"),("M5","M6")]
METRICS = ("Edge drift (%)","Roof (mm)","Floor acceleration (g)","Base shear (kN)","Floor twist (mrad)")
SCHEDULE = {"new":"latest", "earlier":"earlier", "paired":"paired"}
NAMES = {"latest":"Line bars","earlier":"Earlier","paired":"Paired"}
MEMBERS = ("Beams","Columns","Joints","Shear walls","Steel plates","Coupling beams","Braces","Dampers","Storeys")


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _unique(rows, keys):
    result = {}
    for r in rows:
        k = tuple(r[c] for c in keys)
        _check(k not in result, f"Duplicate {k}")
        result[k] = r
    return result


def _number(v):
    x = float(v)
    _check(isfinite(x) and x >= 0, "Invalid magnitude")
    return x


def change(base, value):
    """A negative number indicates a smaller demand. Zero reference stays unranked. [REF docs/source/components/ui/matched62.py.md]"""
    ref, demand = _number(base), _number(value)
    return 100*(demand/ref-1) if ref else None


def match_key(r, p):
    """Include actual orientation, component order, exact time slice and setup. [REF docs/source/components/ui/matched62.py.md]"""
    _check(all(r[k]==p[k] for k in ("run","layout","event","direction","part")), "Window identity")
    _check(r["layout"] in MODELS and r["direction"] in ("XY","YX") and
           SCHEDULE[r["bars"]]==p["bars"], "Installed bars or axes differ from plan")
    _check(all(_number(r[k])==_number(p[k]) for k in ("start_s","length_s")) and
           float(p["length_s"])>0 and _number(p["scale"])>0, "Window or scale")
    _check(p["record_X"] and p["record_Y"] and p["record_X"]!=p["record_Y"], "Motion components")
    if not p["setup_sha256"] and not p["order"]:
        return None
    _check(len(p["setup_sha256"])==64 and int(p["setup_sha256"],16)>0, "Missing setup verification")
    return (r["event"],r["direction"],r["part"],float(r["start_s"]),float(r["length_s"]),
            p["record_X"],p["record_Y"],float(p["scale"]),p["bars"],p["setup_sha256"])


def _values(row, page, model):
    info = json.loads((page/"Values.json").read_bytes())
    _check(all(str(info[k])==row[k] for k in ("layout","event","direction","part")) and
           all(float(info[k])==float(row[k]) for k in ("start_s","length_s")) and
           info["model_sha256"]==model and info["damping_percent"]==2.5 and not info["full_record"]
           and info["accepted_steps"]>0, "Published case disagrees with signed scope")
    stories = _read(page/"Storeys.csv")
    _check(len(stories)==25 and [int(x["storey"]) for x in stories]==list(range(1,26)), "Floor coverage")
    peaks = {}
    for a in "XY":
        drift = 100*max(_number(s["drift_"+a]) for s in stories)
        roof = _number(stories[-1]["disp_"+a])
        accel = max(_number(s["accel_"+a]) for s in stories)/GRAVITY_M_S2
        base = _number(row["base_shear_"+a+"_kN"])
        _check(abs(drift-float(row[f"drift_{a}_percent"]))<=.000051 and
               abs(roof-float(row[f"top_{a}_mm"]))<=.05001 and
               base==info["base_shear_"+a+"_kN"], "Inconsistent peak data")
        peaks[a] = [drift,roof,accel,base]
    result = {m:max(peaks[a][i] for a in "XY") for i,m in enumerate(METRICS[:4])}
    result[METRICS[4]] = max(_number(s["twist_mrad"]) for s in stories)
    # Directional scalar peaks, with independent clocks. No input or response histories.
    result.update({f"{m} {a}":peaks[a][i] for a in "XY" for i,m in enumerate(METRICS[:4])})
    return result


def summarize(details):
    """Use the same complete cohorts for all nine comparisons. Show event weighting separately. [REF docs/source/components/ui/matched62.py.md]"""
    means = []
    for ref, target in PAIRS:
        matched = [r for r in details if r["Base"]==ref and r["Target"]==target and r["Scope"]=="Common"]
        for m in METRICS:
            values = [r for r in matched if r["Measure"]==m and r["Change %"] is not None]
            if not values:
                continue
            by_event = defaultdict(list)
            for r in values:
                by_event[r["Event"]].append(r["Change %"])
            delta = [r["Change %"] for r in values]
            means.append({"Base":ref,"Target":target,"Measure":m,"Windows":len(values),
                          "Events":len(by_event),"Lower":sum(x<0 for x in delta),
                          "Mean %":fmean(delta),"Event mean %":fmean(fmean(g) for g in by_event.values()),
                          "Min %":min(delta),"Max %":max(delta)})
    return means


def hardware(folder):
    """Verify the installed link geometry in each matched configuration pair. [REF docs/source/components/ui/matched62.py.md]"""
    groups = {m:{} for m in MODELS}
    for r in _read(folder/"20261231_MEMBER_DETAILS/Tables/Members.csv"):
        if r["family"] not in ("Steel brace","Damper"):
            continue
        item = (r["family"],r["storey"],*(r[k] for k in ("x1_m","y1_m","z1_m","x2_m","y2_m","z2_m","length_m")))
        for m in r["layouts"].split():
            _check(r["member"] not in groups[m],"Duplicate link")
            groups[m][r["member"]] = item
    for a,b in PAIRS[6:]:
        left,right = groups[a],groups[b]
        _check(set(left)==set(right) and all(left[k][1:]==right[k][1:] for k in left),"Link mismatch")
    result = []
    for m, expected in zip(MODELS,((0,0),(20,0),(0,20),(56,0),(36,20),(112,0),(72,40))):
        vals = list(groups[m].values())
        counts = tuple(sum(x[0]==family for x in vals) for family in ("Steel brace","Damper"))
        _check(counts==expected,"Changed device count")
        levels = sorted({int(x[1]) for x in vals})
        result.append({"Layout":m,"Configuration":VARIANTS[m],"Levels":", ".join(map(str,levels)) or "None",
                       "Braces":counts[0],"FVDs":counts[1]})
    return result

def sensitivity(rows):
    """Use the existing seven goal groups. Vary the sample, weighting and exclusions independently. [REF docs/source/components/ui/matched62.py.md]"""
    from components.nonlinear_time_history import layout_effects as effects
    complete = effects._full(rows)
    out = []
    for bars in [None] + sorted({r["bars"] for r in complete}):
        cohort = [r for r in complete if bars is None or r["bars"] == bars]
        events = sorted({r["event"] for r in cohort})
        if not events:
            continue
        weights = [("Window", [cohort]), ("Event", [[r for r in cohort if r["event"] == e] for e in events])]
        for label, groups in weights:
            balances = [effects.balance(group) for group in groups]
            for omit in ("", "Column force", "Energy"):
                goals = [g for g in effects.GROUPS if g != omit]
                if not all(all(g in b.get(m,{}) for g in goals) for b in balances for m in MODELS[1:]):
                    continue
                scores = {"M0":0.0, **{m:fmean(fmean(b[m][g] for g in goals) for b in balances) for m in MODELS[1:]}}
                ordered = sorted(scores, key=scores.get)
                gap = scores[ordered[1]]-scores[ordered[0]]
                out.append({"Bars": NAMES[SCHEDULE[bars]] if bars else "All matched",
                            "Windows":len(cohort)//7, "Events":len(events), "Weight":label,
                            "Omit":omit or "—", **scores, "Lowest":ordered[0] if gap > 1e-10 else "Tie",
                            "Next":ordered[1], "Gap (pp)":gap})
    return out


def independent(quick, history):
    """Freeze the first 56 checks. Never project the M6 trace onto another window or schedule. [REF docs/source/components/ui/matched62.py.md]"""
    import re
    page = quick/"Runs/035_M6_Hector_Mine_YX/Values.json"
    _check(hashlib.sha256(page.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==
           "7f8e1fbe714ef4372ad5ba3642e5c23b8cf5cf3054345fd042704de61dc0b60e", "M6 evidence edition changed")
    # The caller verifies the archive digest during reconciliation.
    actions = [r for record in history.values() for r in record["rows"]]
    # Values for the single new window are recorder checks, independent of the displayed project screen.
    # Source receipt, methods and units are in the module reference. Counts cover windows and exclude absent hardware.
    for label, check, new, factor, note in (
        ("Beam core","beam_native_core",0.249459906,1,"Direct confined strain. The ranked screen uses the corner bar proxy."),
        ("Beam cover","beam_native_cover",0.480646333,1,"Plain cover outside hoops. M1 beams 287, 641 and 321 exceed 0.006."),
        ("Column core","column_native_core",0.139524547,1,"Confined material strain. Check simultaneous biaxial interaction separately."),
        ("Column axial","axial_use",0.606037225,1,"All-step compression on 0.80 P0. Confined interaction surfaces remain unavailable."),
        ("Plate full shear","wall_shear_pier",0.52596298,1,"Conditional plate resistance. Verify stiffening, load path and boundary actions."),
        ("Net RC","wall_net_rc",1.31781471,1,"RC component on net area. No credit for jamb links in this diagnostic."),
        ("Plate N-M-V","plate_use",0.84887,1,"Allocated concurrent actions. Check restraint, stability, studs and anchorage."),
        ("Diagonal tension","coupling_signed",1.08830,1,"Shear with moment and axial pull. Verify diagonal development."),
        ("Both signs","coupling_absolute",1.15869,1,"Absolute axial force sensitivity. Separate from hinge rotation."),
        ("Brace yield","brace_tension",0.792857,1,"First yield reference. Check cyclic fracture and end forces."),
        ("Brace buckling","brace_compression",0.900923,1,"First buckling reference. Check post-buckling restraint and cyclic demand."),
        ("FVD force","damper_force",0.770159876,1,"Factored force over 3000 kN. Obtain qualification for the selected Taylor unit."),
        ("FVD travel","damper_stroke",0.22362,1,"Terminal travel with allowance over 125 mm. Separate spring and piston motion."),
        ("Energy error (%)","energy",0.0000630635,100,"Peak absolute residual over peak input. Check residual drift and P–Δ independently."),
    ):
        subset = [r for r in actions if r["Check"]==check]
        old = [r["Recomputed"] for r in subset]
        if check=="axial_use":
            old = [float(re.search(r"All-step compression envelope ([.0-9]+) ", r["Finding"])[1]) for r in subset]
        values = old+[new]
        yield {"Action":label, "Prior peak":factor*max(old), "M6 YX 1":new*factor, "Peak":factor*max(values),
               "Over 1":None if factor!=1 else sum(v>1 for v in values), "Cases":len(values),"Interpretation":note}


def governing(usage, refs):
    """Locate each peak without treating independent references as acceptance criteria. [REF docs/source/components/ui/matched62.py.md]"""
    for data, columns, label in ((usage,MEMBERS,"Project"), (refs,tuple(list(refs[0])[3:]),"Reference")):
        for col in columns:
            values = [r for r in data if r[col] is not None]
            if values:
                top = max(values,key=lambda r:r[col])
                yield {"Basis":label,"Action":col,"Peak":top[col],"Over 1":sum(r[col]>1 for r in values),
                       "Runs":len(values), **{k:top[k] for k in ("Layout","Interval","Bars")}}


def detailing(folder):
    """Check the proposed schedule without changing the analysis. [REF docs/source/components/ui/matched62.py.md]"""
    from math import pi
    source = folder/"20270102_PAIR_BARS/Tables"
    for f,digest in json.loads((source/"Digest.json").read_bytes()).items():
        _check(hashlib.sha256((source/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()==digest,"Schedule digest")
    sections = _unique(_read(source/"Sections.csv"),("id",))
    mapped = _read(source/"Map.csv")
    _check(all(sections[r["matched_id"],]["kind"]==r["kind"] for r in mapped),"Frame section mapping")
    _check(all(_number(r["fck_MPa"])==45 and _number(r["fy_MPa"])==550 for r in sections.values()),"Material grades")
    content = json.loads((source/"WallAndHeader.json").read_bytes())
    walls = list(_unique(content["walls"],("pier",)).values())
    cbs = list(_unique(content["coupling_beams"],("beam",)).values())
    for b in cbs:
        n,d = b["diagonal_bars"]
        _check(abs(n*pi*d*d/4-b["diagonal_provided_mm2"])<.001,"Diagonal area")
    hoops = [w["end_hoops"]["ash_provided_mm2"]/w["end_hoops"]["ash_needed_mm2"] for w in walls]
    fit = _read(source/"Column_Fit.csv")
    _unique(fit,("beam","storey","end","face"))
    short = [{"Beam":x["beam"],"Storey":int(x["storey"]),"End":x["end"],"Face":x["face"],"Paired":x["bars"],
              "Room":int(x["room_for"]),"Short by":int(x["bars"].split("Ø")[0])-int(x["room_for"])}
             for x in fit if int(x["bars"].split("Ø")[0])>int(x["room_for"])]
    # Conditional local sensitivity from the frozen 5+3 route, never a changed installation.
    revised = [r for r in short if r["Beam"] in {"287","295","321","331"} and
               r["Storey"]==13 and r["Paired"]=="8Ø36" and r["Room"]==5]
    for r in short:
        for inset in (147,145):
            r[f"Trial gap at {inset} mm"] = 147+32+6.2857142857-inset-36 if r in revised else None
    limits = [
        ("Beam",len({r["member"] for r in mapped if r["kind"]=="BEAM"}),"Mapped beam IDs","Check layers, bar restraint and revised cover response"),
        ("Column",len({r["member"] for r in mapped if r["kind"]=="COLUMN"}),"Mapped column IDs","Check joints, concurrent P–M2–M3 and stability"),
        ("Wall",len(walls),f"Lowest end hoop provided / required {min(hoops):.5f}","Confirm actual restraint, jamb and plate anchorage"),
        ("Coupling",len(cbs),"Diagonal areas reproduced","Check diagonal transfer and development"),
        ("Layer",len(fit),f'{sum(int(r["bars_to_move"])>0 for r in fit)} with repositioning',"Review individual end and face"),
        ("Shortage",len(short),f'{len({r["Beam"] for r in short})} affected beam IDs',"Single-layer placement needs resolution")]
    if revised:
        limits.append(("5 + 3 trial",len(revised),"S13, Ø36. Gaps 2.286 / 4.286 mm at 147 / 145 mm inset",
                       "Below 5 mm project allowance. Verify full cage and continuity."))
    return {"Paired review":[dict(Item=k,Count=n,Check=what,Open=lim) for k,n,what,lim in limits],
            "Placement":short}


def coverage(plans, usage):
    """Show all planned slot identities even when a result is missing. [REF docs/source/components/ui/matched62.py.md]"""
    finished = {x["Run"]:x for x in usage}
    _unique(list(plans.values()),("layout","event","direction","part"))
    events = list(dict.fromkeys(v["event"] for v in plans.values()))
    _check(len(events)==8 and set((p["layout"],p["event"],p["direction"]) for p in plans.values())==
           {(m,e,d) for m in MODELS for e in events for d in ("XY","YX")}, "Missing bidirectional plan")
    rows, linked, counts = [], [], []
    for m in MODELS:
        complete = [r for r in usage if r["Layout"]==m]
        for event in events:
            line = {"Layout":m,"Event":event}
            paired = []
            for axis in ("XY","YX"):
                runs = [v for v in plans.values() if v["layout"]==m and v["event"]==event and v["direction"]==axis]
                found = [finished[r["run"]] for r in runs if r["run"] in finished]
                line[axis+" done"] = len(found)
                line[axis+" planned"] = len(runs)
                paired.append(all(r["bars"]=="paired" for r in runs))
                line[axis+" peak"] = max((r["Peak D/C"] for r in found),default=None)
                for p in runs:
                    result = finished.get(p["run"])
                    bars = NAMES[p["bars"]]
                    linked.append({"Layout":m,"Event":event,"Direction":axis,"Part":p["part"],
                        "Start s":float(p["start_s"]),"Duration s":float(p["length_s"]),
                        "Plan":bars,"Installed":bars if result else "Unconfirmed",
                        "Status":"Short result" if result else "Pending",
                        "Peak D/C":result["Peak D/C"] if result else None,"Setup":"Shared" if p["setup_sha256"] else "Original"})
            line["Both directions"] = "All parts" if all(line[a+" done"]==line[a+" planned"] for a in ("XY","YX")) else "Pending"
            line["Paired plan both"] = "Yes" if all(paired) else "No"
            labels = {p[k].split("(")[0] for p in runs for k in ("record_X","record_Y")}
            line["Source review"] = ("Verify 85° labels and processing" if labels==
                                     {"RSN879_LANDERS_LCN260","RSN879_LANDERS_LCN345"} else "Check full records")
            line["Full record"] = "Open"
            rows.append(line)
        top = max(complete,key=lambda r:r["Peak D/C"],default=None)
        counts.append({"Layout":m,"Published":len(complete),
            "Pending":sum(r["Layout"]==m and r["Status"]=="Pending" for r in linked),
            "Events with both":sum(r["Layout"]==m and r["Both directions"]=="All parts" for r in rows),
            "Paired plan both":sum(r["Layout"]==m and r["Paired plan both"]=="Yes" for r in rows),
            "Paired results":sum(r["Bars"]=="Paired" for r in complete),
            "Checks":sum(r["Checks"] for r in complete),
            **{member:max((r[member] for r in complete if r[member] is not None),default=None) for member in MEMBERS},
            "Peak D/C":top["Peak D/C"] if top else None,"Interval":top["Interval"] if top else "Pending",
            "Design":"Open"})
    return {"Eight earthquakes":rows,"Layout checks":counts,"Schedules":linked}


def damper_figure(tables):
    """Plot like-for-like estimated heat and measured assembly travel. [REF docs/source/components/ui/matched62.py.md]"""
    from matplotlib.figure import Figure
    chart = Figure(figsize=(9,4.55),facecolor="white")
    left,right = chart.subplots(1,2)
    heat = [v for v in tables.get("FVD heat",()) if v["Sample"]=="Common" and v["Layout / level"]!="All"]
    if not heat:
        left.text(.05,.5,"Awaiting matched damper summaries")
        return chart
    labels = [x["Layout / level"] for x in heat]
    n = heat[0]["Pairs"]
    chart.subplots_adjust(left=.11,right=.96,top=.72,bottom=.19,wspace=.39)
    chart.text(.025,.925,"Damper response by direction",weight="bold",size=16,color="#103d53")
    chart.text(.025,.86,f"{n} common windows per level   /   X has 8 units and Y has 12   /   Means give each window equal weight",size=10,color="#456375")
    for ax, title in [(left,"Estimated dashpot energy per unit (kJ)"),(right,"Peak terminal travel per group (mm)")]:
        ax.set_title(title,loc="left",weight="bold",fontsize=10,color="#103d53",pad=12)
        ax.set_axisbelow(True)
        ax.grid(axis="x",color="#e1e8ec")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,pad=6,colors="#3b5361",labelsize=9)
        ax.set_yticks(range(len(labels)),labels)
        ax.set_ylim(len(labels)-.46,-.55)
        for j,(direction,color) in enumerate([("X","#116a95"),("Y","#c45b18")]):
            vals = [r[direction+" heat kJ per unit"] for r in heat] if ax is left else [
                fmean(row[direction+" peak mm"] for row in tables["FVD level pairs"]
                      if row["Common"]=="Yes" and f'{row["Layout"]} L{row["Level"]}'==label
                      and row["X heat kJ per unit"] is not None) for label in labels]
            bars = ax.barh([i+(j-.5)*.34 for i in range(len(vals))],vals,height=.29,color=color,label=direction)
            ax.bar_label(bars,fmt="%.1f",padding=3,fontsize=9,color="#14384c")
            ax.set_xlim(0,max(ax.get_xlim()[1],max(vals)*1.18))
    left.legend(loc="upper left",bbox_to_anchor=(-.25,-.13),ncol=2,frameon=False)
    chart.text(.25,.046,"Travel is the largest movement at either end of the assembly relative to the other.",size=9,color="#456375")
    return chart


def damper_axes(folder, root, pages, resp, plans, shared):
    """Pair device groups within a single window and floor. [REF docs/source/components/ui/matched62.py.md]"""
    from statistics import median
    roster = defaultdict(set)
    for r in _read(folder/"20261231_MEMBER_DETAILS/Tables/Members.csv"):
        if r["family"] != "Damper":
            continue
        dx,dy,dz = (abs(float(r[k+"2_m"])-float(r[k+"1_m"])) for k in "xyz")
        _check(sorted([dx,dy])==[0,3] and abs(dz-3.8)<1e-6, "Check device geometry")
        for m in r["layouts"].split():
            roster[m,r["storey"],"X" if dx else "Y"].add(r["member"])
    groups = _unique(_read(root/"Dampers.csv"),("run","storey","along"))
    file = folder/"20270102_FORM46/Device_axes64.csv"
    _check(hashlib.sha256(file.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==
           "2b0c720823cd64555e48e5af769e4ae4ced4ebaef2d6eb83c1bc6dcdad5de346","FVD evidence changed")
    extra=file.with_name("Device_axes67.csv")
    _check(hashlib.sha256(extra.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==
           "fd7309b7d2cfd65d67e50d7cddfcbc14f0dd30b6a5847c34eb25ca7e0e260ee6","FVD replay changed")
    heat = _unique(_read(file)+_read(extra),("run","level","axis"))
    _check(set(heat)<=set(groups),"Device audit scope")
    expected = {(n,l,a) for (n,),r in resp.items() for m,l,a in roster if m==r["layout"]}
    _check(set(groups)==expected, "Missing or extra FVD group")
    pairs, devices, motion = [], [], defaultdict(set)
    for (n,),r in resp.items():
        m = r["layout"]
        levels = sorted({l for k,l,_ in roster if k==m})
        if not levels:
            continue
        tag = tuple(r[k] for k in ("layout","event","direction","part"))
        interval = f'{r["event"]} {r["direction"]} · {r["part"]}'
        p = plans[n,]
        if p["setup_sha256"]:
            motion[m,r["event"],r["part"],p["start_s"],p["length_s"],p["scale"],p["bars"],
                   p["setup_sha256"],tuple(sorted((p["record_X"],p["record_Y"])))].add(r["direction"])
        page = pages.get(tag)
        legs = _unique(_read(page/"Dampers.csv"),("frame",)) if page else {}
        _check(not p["setup_sha256"] or page, "Detailed damper page pending")
        if page:
            _check({i for i, in legs}==set.union(*(roster[m,l,a] for l in levels for a in "XY")), "Damper list mismatch")
        for level in levels:
            both = {"Layout":m,"Level":int(level),"Interval":interval,
                    "Bars":NAMES[p["bars"]] if p["setup_sha256"] else "Original",
                    "Common":"Yes" if (m,interval) in shared else "No","Seconds":float(r["length_s"])}
            for axis in "XY":
                q = groups[n,level,axis]
                ids = roster[m,level,axis]
                count = int(q["dampers"])
                _check(tuple(q[k] for k in ("layout","event","direction","part"))==tag and
                       len(ids)==count==(8 if axis=="X" else 12) and q["force_damper"] in ids
                       and q["stroke_damper"] in ids, "Damper direction, count or identity")
                force,travel,speed,work = (_number(q[k]) for k in ("force_kN","stroke_mm","speed_m_s","energy_kJ"))
                source = heat.get((n,level,axis))
                if source:
                    _check(int(source["units"])==count and abs(float(source["work_kJ"])-work)<.05001,
                           "Device summary disagrees with group")
                both[axis+" heat kJ per unit"] = float(source["heat_kJ"])/count if source else None
                both.update({axis+" units":count,axis+" peak kN":force,axis+" peak mm":travel,
                             axis+" peak m/s":speed,axis+" group kJ":work,axis+" kJ per unit":work/count})
                if page:
                    part = [legs[i,] for i in sorted(ids)]
                    for row in part:
                        _check((row["storey"],row["axis"])==(level,axis) and
                               (float(row["Cd"]),float(row["alpha"]))==(5200,.4), "Unexpected FVD input")
                        f = _number(row["force_kN"])
                        v = _number(row["velocity_m_s"])
                        _check(abs(float(row["arm_mm"])*362478.461/1000-f)<.0001 and
                               abs(float(row["law_kN"])-5200*v**.4)<.0001, "Series stiffness or velocity law")
                        devices.append({"Layout":m,"Level":int(level),"Interval":interval,"Axis":axis,
                            "Frame":row["frame"],"Bay":row["bay"],"Force kN":f,"Travel mm":_number(row["stroke_mm"]),
                            "End m/s":v,"Piston m/s inferred":(f/5200)**2.5,"End work kJ":_number(row["energy_kJ"]),
                            "Rigid limit kN":float(row["law_kN"]),"Spring mm":float(row["arm_mm"])})
                    for field,value,tol,driver in (("force_kN",force,.05001,"force_damper"),
                            ("stroke_mm",travel,.00501,"stroke_damper"),("velocity_m_s",speed,.000051,None),
                            ("energy_kJ",work,.05001,None)):
                        values = [float(x[field]) for x in part]
                        calc = sum(values) if field=="energy_kJ" else max(values)
                        _check(abs(calc-value)<tol and (not driver or abs(float(legs[q[driver],][field])-calc)<tol),
                               "Device peak or work mismatch")
            for k,out in (("peak kN","Force"),("peak mm","Travel"),("peak m/s","Speed"),
                          ("group kJ","Group work"),("kJ per unit","Unit work")):
                both[out+" Y/X"] = both["Y "+k]/both["X "+k] if both["X "+k] else None
            pairs.append(both)
    summary = []
    for scope in ("All","Common"):
        eligible = [r for r in pairs if scope=="All" or r["Common"]=="Yes"]
        for tag in ["All"]+sorted({f'{r["Layout"]} L{r["Level"]}' for r in eligible}):
            cases = [r for r in eligible if tag=="All" or tag==f'{r["Layout"]} L{r["Level"]}']
            if not cases:
                continue
            med = lambda k: median(v) if (v:=[r[k+" Y/X"] for r in cases if r[k+" Y/X"] is not None]) else None
            avg = lambda k:fmean(r[k] for r in cases)
            summary.append({"Sample":scope,"Layout / level":tag,"Pairs":len(cases),
                "X kJ per unit":avg("X kJ per unit"),"Y kJ per unit":avg("Y kJ per unit"),
                "Y unit work higher":sum(r["Y kJ per unit"]>r["X kJ per unit"] for r in cases),
                "Median unit Y/X":med("Unit work"),"Median group Y/X":med("Group work"),
                "Median force Y/X":med("Force"),"Median travel Y/X":med("Travel"),"Median speed Y/X":med("Speed"),
                "Y force higher":sum(r["Y peak kN"]>r["X peak kN"] for r in cases),
                "Y travel higher":sum(r["Y peak mm"]>r["X peak mm"] for r in cases)})
    heat_rows = []
    for sample in ("Common","All"):
        for label in ["All","M2 L13","M4 L13","M6 L13","M6 L25"]:
            cases = [r for r in pairs if (sample=="All" or r["Common"]=="Yes") and
                     (label=="All" or label==f'{r["Layout"]} L{r["Level"]}') and
                     all(r[a+" heat kJ per unit"] is not None for a in "XY")]
            if not cases:
                continue
            x,y = [fmean(r[a+" heat kJ per unit"] for r in cases) for a in "XY"]
            heat_rows.append({"Sample":sample,"Layout / level":label,"Pairs":len(cases),"X heat kJ per unit":x,
                              "Y heat kJ per unit":y,"Mean change %":change(x,y),
                              "Y higher":sum(r["Y heat kJ per unit"]>r["X heat kJ per unit"] for r in cases)})
    return {"FVD axes":summary,"FVD heat":heat_rows,"FVD level pairs":pairs,"FVD units":devices,
            "FVD coverage":[{"Floor pairs":len(pairs),"Individual rows":len(devices),
                "Audited device cases":sum(int(v["units"]) for v in heat.values()),
                "Responding":sum(int(v["responding"]) for v in heat.values()),
                "Sign approved":sum(int(v["sign_approved"]) for v in heat.values()),
                "Positive travel":sum(v["Travel mm"]>0 for v in devices),
                "Positive force":sum(v["Force kN"]>0 for v in devices),
                "Positive work":sum(v["End work kJ"]>0 for v in devices),
                "Matched swap sets":sum(axes=={"XY","YX"} for axes in motion.values())}]}


def _verify_action_set(row, batch, sections):
    from components.ui import size_results
    _check(size_results._complete_checks(row,batch), "Missing, invalid or misattributed action")
    for action in ("wall_section","coupling_signed"):
        detail=sections[row["run"],action]
        _check(all(detail[k]==row[k] for k in ("layout","event","direction","part")), "Section identity")
    peak=max(_number(x["use"]) for x in batch)
    _check(row["highest_check"] in {r["member"]+": "+r["compared"][:1].lower()+r["compared"][1:]
           for r in batch if _number(r["use"])==peak}, "Governing action label")
    return peak


def proof_tables(folder, data):
    """Compare repeats without overwriting a production run. [REF docs/source/components/ui/matched62.py.md]"""
    from components.ui import size_results
    proof=_unique(_read(folder/"20270102_PAIR_BARS/Tables/Proof.csv"),("layout","event","direction","bars"))
    source=(folder/"20270102_FORM46/Proof67.json").read_bytes()
    _check(hashlib.sha256(source).hexdigest()=="0989ffa3a836d302d012d2a0a278ac4c9b2574198c34b9b3e5c0ce6e4924e44e","Changed proof replay")
    cases=json.loads(source)["cases"]
    production=_unique(data["Response"],("run",))
    members=_unique(data["Checks"],("run","check"))
    sections=_unique(data["Sections"],("run","check"))
    details,summary,by_layout=[],[],{}
    for case in cases:
        run=case["run"]
        published=(run,) in production
        if not published:
            _check(run=="OutriggerBeamsT3_M3_Hector-Mine_XY_ULS_2","Unpublished baseline")
            plan,=[x for x in _read(folder/"20270102_PAIR_BARS/Tables/Queue.csv") if x["run"]==run]
            _check(plan["bars"]=="latest" and plan["setup_sha256"]==case["setup"],"Pending schedule")
            original=dict(plan,bars="new")
        else:
            original=production[run,]
        layout=original["layout"]
        repeat=case["kind"]=="Proof"
        _check(original["bars"]=="new" and float(original["start_s"])==case["start"] and
               float(original["length_s"])==case["seconds"], "Replay schedule or clock")
        group="Paired proof" if repeat else "Line bars"
        tag={"Layout":layout,"Interval":f'{original["event"]} {original["direction"]} part {original["part"]}',
             "Bars":group,"Evidence":"Separate proof" if repeat else "Reconciled" if published else "Replay only"}
        actions=case["checks"]
        _check(len(actions)==len(size_results._required(layout)) and
               {r["check"] for r in actions}==size_results._required(layout),"Proof action coverage")
        for r in actions:
            base=members.get((run,r["check"]))
            ratio=r["use"]
            family=size_results.RECORDED.get(r["family"],r["family"])
            _check(r["check"] in size_results.FAMILY_CHECKS[family] and isclose(r["demand"]/r["limit"],ratio),
                   "Replay demand or family")
            if published:
                _check(base and r["family"]==base["member"] and
                       (repeat or abs(_number(base["use"])-ratio)<=.0000051), "Replay action mismatch")
            details.append({**tag,"Member":r["family"],"Check":r["check"],"D/C":ratio,
                            "Line D/C":_number(base["use"]) if base else None,"Storey":int(r["storey"]),"Location":str(r["member"]),
                            "Values":r["count"],"Demand":r["demand"],"Limit":r["limit"],
                            "Description":r["action"],"Status":"Above limit" if ratio>1 else "Within limit"})
        top=max(actions,key=lambda r:r["use"])
        beam,wall=case["sections"]
        if repeat:
            by_layout[layout]=case
        elif published:
            for x in (beam,wall):
                saved=sections[run,x["check"]]
                for key in ("use","beside")+(("use_345",) if x is wall else ()):
                    _check(_number(saved[key])==x[key],"Section replay mismatch")
        summary.append({**tag,"States":case["states"],"Checks":len(actions),"Peak D/C":top["use"],
                        "Control":top["check"],"Wall 345 D/C":wall["use_345"],"Net RC D/C":case["net_rc"],
                        "Piers over":case["over"],"Net RC pier":case["net_location"],"Plate N-M-V D/C":wall["beside"],
                        "Pull D/C":beam["use"],"Both signs D/C":beam["beside"],"Cover D/C":case["cover"],
                        "Energy error %":case["energy_percent"],"Design":"Open"})
    rows=[]
    for (layout,event,direction,bars),old in proof.items():
        if bars!="latest":
            continue
        new=proof.get((layout,event,direction,"paired"))
        line,=[r for r in production.values() if (r["layout"],r["event"],r["direction"])==(layout,event,direction)
               and r["part"]=="1" and r["bars"]=="new"]
        wall=sections[line["run"],"wall_section"]
        beam=sections[line["run"],"coupling_signed"]
        _check((_number(old["wall_345"]),_number(old["plate_alone"]),_number(old["pull"]))==
               (_number(wall["use_345"]),_number(wall["beside"]),_number(beam["use"])), "Proof baseline")
        replay=by_layout.get(layout)
        if replay:
            diag,sec=replay["sections"]
            _check(new is not None and replay["run"]==line["run"] and
                   all(_number(new[k])==v for k,v in (("wall_345",sec["use_345"]),("wall_379",sec["use"]),
                       ("plate_alone",sec["beside"]),("pull",diag["use"]),("beam_cover",round(replay["cover"],5))))
                   and new["beam"]==replay["beam"] and new["wall_place"]==sec["place_345"] and
                   float(new["wall_at_s"])==sec["time_345_s"], "Paired proof mismatch")
        for check,key in (("Wall 345 MPa","wall_345"),("Wall 379.5 MPa","wall_379"),("Cover reconstruction","beam_cover"),
                          ("Plate N-M-V","plate_alone"),("Tensile transfer","pull")):
            value=_number(new[key]) if new else None
            rows.append({"Layout":layout,"Interval":f"{event} {direction} part 1","Comparison":check,
                         "Line D/C":_number(old[key]),"Paired estimate":.939 if key=="wall_345" and replay else None,
                         "Paired D/C":value,"Above reference":None if value is None else ("Yes" if value>1 else "No"),
                         "Source":"Recorder replay" if replay else "Published proof" if new else "Pending",
                         "Line beam":old["beam"] if key=="beam_cover" else None,
                         "Paired beam":new["beam"] if new and key=="beam_cover" else None,"Design":"Open"})
    plans=_read(folder/"20270102_PAIR_BARS/Tables/Queue.csv")
    _unique(plans,("layout","event","direction","part"))
    counted={r["run"] for r in cases if r["kind"]=="Proof"}
    gaps=[]
    for m in MODELS:
        _check(sum(r["layout"]==m for r in plans)==19,"Expected 19 planned intervals per layout")
        for e in dict.fromkeys(r["event"] for r in plans):
            group=[r for r in plans if r["layout"]==m and r["event"]==e]
            gap=[r for r in group if r["bars"]!="paired" and r["run"] not in counted]
            closed=sum(r["bars"]=="paired" and (r["run"],) in production for r in group)
            gaps.append({"Layout":m,"Event":e,"Planned":len(group),"Paired planned":sum(r["bars"]=="paired" for r in group),
                         "Paired closed":closed,"Separate replay":sum(r["run"] in counted for r in group),
                         "XY gap":sum(r["direction"]=="XY" for r in gap),"YX gap":sum(r["direction"]=="YX" for r in gap),
                         "Missing parts":", ".join(r["direction"]+" "+r["part"] for r in gap) or "—",
                         "Full record":"Open"})
    return {"Paired proof":rows,"Section replay":summary,"Replay actions":details,"Paired gaps":gaps}


def compare(folder=ROOT/"docs/validation", *, quick=None):
    """Read compact published outputs and separate ranked actions from diagnostics.

    [REF docs/source/components/ui/matched62.py.md]
    """
    import gzip
    if quick is None:
        quick = folder/"20261231_FINAL_RUNS/QuickResults"
    sizes = quick/"Sizes"
    plans = _unique(_read(folder/"20270102_PAIR_BARS/Tables/Queue.csv"), ("run",))
    resp = _unique(_read(sizes/"Response.csv"),("run",))
    _unique(list(resp.values()),("layout","event","direction","part"))
    checks = _unique(_read(sizes/"Checks.csv"), ("run","check"))
    sections = _unique(_read(sizes/"Sections.csv"), ("run","check"))
    _check(set(sections)=={(n,k) for n, in resp for k in ("wall_section","coupling_signed")}, "Section coverage")
    _check(all((key[0],) in resp for key in checks), "Stale check")
    byrun = defaultdict(list)
    for (n,k),item in checks.items():
        byrun[n].append(item)
    roster = hardware(folder)
    pages = {}
    for file in sorted((quick/"Runs").glob("*/Values.json")):
        info = json.loads(file.read_bytes())
        key = (info["layout"],info["event"],info["direction"],str(info["part"]))
        _check(key not in pages,"Duplicate publication page")
        pages[key] = file.parent
    model = {}
    for m in MODELS:
        meta = json.loads(gzip.decompress((folder/f"20270102_NBC_BOOK/{m}.json.gz").read_bytes()))
        model[m] = next(r["Calculation or source"] for r in meta["tables"]["Period basis"] if r["Item"]=="Model SHA256")
    _check(len(set(model.values()))==7,"Model identities")
    groups, usage, scope, metrics, refs = defaultdict(dict), [], [], [], []
    for (n,),row in resp.items():
        m = row["layout"]
        p = plans[n,]
        key = match_key(row,p)
        schedule = NAMES[p["bars"]] if key else "Original"
        interval = f'{row["event"]} {row["direction"]} · {row["part"]}'
        tag = {"Layout":m,"Interval":interval,"Bars":schedule}
        link = roster[int(m[1])]
        families = set(MEMBERS)
        if not link["Braces"]:
            families.remove("Braces")
        if not link["FVDs"]:
            families.remove("Dampers")
        batch = byrun[n]
        _check({r["member"] for r in batch}==families and len(batch)==22+2*bool(link["Braces"])+2*bool(link["FVDs"]),
               "Missing or extra member family or comparison")
        peak = _verify_action_set(row,batch,sections)
        _check(abs(peak-_number(row["highest_use"])) < .00051,"Peak D/C conflict")
        usage.append({**tag, **{member:max((_number(r["use"]) for r in batch if r["member"]==member),default=None)
                                 for member in MEMBERS},"Peak D/C":peak,"Checks":len(batch),"Run":n})
        wall,diag = sections[n,"wall_section"],sections[n,"coupling_signed"]
        refs.append({**tag,"Wall N-M":_number(wall["use_345"]),"Plate N-M-V":_number(wall["beside"]),
                     "Tension transfer":_number(diag["use"]),"Both signs":_number(diag["beside"])})
        if not key:
            scope.append({**tag,"Scope":"Separate original","Reason":"Original critical slice without shared setup ID"})
            continue
        pub = pages.get(tuple(row[k] for k in ("layout","event","direction","part")))
        if not pub:
            scope.append({**tag,"Scope":"Pending","Reason":"Published floor summary absent"})
            continue
        _check(m not in groups[key],"Duplicate window")
        groups[key][m] = {**tag,"Event":row["event"],**_values(row,pub,model[m])}
    details = []
    for key,group in sorted(groups.items()):
        common = set(group)==set(MODELS)
        absent = ", ".join(m for m in MODELS if m not in group)
        for m,r in sorted(group.items()):
            scope.append({k:r[k] for k in ("Layout","Interval","Bars")} |
                         {"Scope":"Common" if common else "Pair only",
                          "Reason":("All seven share settings" if common else "Missing or different setup for "+absent)})
            metrics.append({**r,"Scope":"Common" if common else "Pair only","Start (s)":key[3],"Length (s)":key[4]})
        for ref,target in PAIRS:
            if ref not in group or target not in group:
                continue
            base,row = group[ref],group[target]
            for metric in (*METRICS,*(f"{m} {a}" for a in "XY" for m in METRICS[:4])):
                details.append({"Base":ref,"Target":target,"Measure":metric,"Event":row["Event"],
                                "Interval":row["Interval"],"Bars":row["Bars"],"Scope":"Common" if common else "Pair only",
                                "Reference":base[metric],"Observed":row[metric],"Change %":change(base[metric],row[metric])})
    _check(bool(details),"No matching published windows")
    from components.nonlinear_time_history import layout_effects as effects
    extra = _unique(_read(sizes/"Layouts.csv"), ("run",))
    _check(set(extra)==set(resp), "Awaiting the matching layout table")
    lookup = {(v["layout"],f'{v["event"]} {v["direction"]} · {v["part"]}'):k for k,v in resp.items()}
    for r in metrics:
        key = lookup[r["Layout"],r["Interval"]]
        for col, field in ((METRICS[2]+" X","acceleration_X_g"), (METRICS[2]+" Y","acceleration_Y_g"),
                           (METRICS[4],"twist_mrad")):
            _check(abs(_number(extra[key][field])-r[col]) < 0.000001, "Layout peak disagreement "+field)
    joined = effects.joined(list(resp.values()), list(extra.values()), list(checks.values()))
    _check(all(r[m.key] is not None and isfinite(r[m.key]) for r in joined for m in effects.MEASURES),
           "Missing or invalid layout measure")
    shared = {(r["Layout"],r["Interval"]) for r in metrics if r["Scope"]=="Common"}
    ranked = [r for r in joined if (r["layout"],f'{r["event"]} {r["direction"]} · {r["part"]}') in shared]
    _check(len(ranked)==len(effects._full(joined))==len(shared), "Incompatible complete sets")
    receipts, history = reconcile(folder, checks, pages, resp)
    return {"Common changes":summarize(details),"Weight sensitivity":sensitivity(ranked),
            "Governing":list(governing(usage,refs)),"Paired changes":details,"Responses":metrics,
            "Eligibility":scope,"Member screens":usage,"Transfer references":refs,"Layouts":roster,
            **proof_tables(folder,dict(Response=list(resp.values()),Checks=list(checks.values()),Sections=list(sections.values()))),
            **detailing(folder),
            **coverage(plans,usage),
            **damper_axes(folder,sizes,pages,resp,plans,shared),
            "Evidence":receipts, "Audit 56":list(independent(quick,history))}


def report(ext, root=ROOT):
    """Only open the indexed comparison edition for this repository. [REF docs/source/components/ui/matched62.py.md]"""
    _check(ext in ("xlsx","docx"),"Report type")
    rel = f"STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/{TITLE}.{ext}"
    folder = root/"REPORTS"
    records = [r for r in _read(folder/"INDEX.csv") if r["file"]==rel and r["state"]=="public copy"]
    path = folder/rel
    _check(len(records)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==records[0]["sha256"],
           "Comparison report missing or replaced")
    return path


def reconcile(folder, checks, pages, resp):
    """Tie ranked values to contemporaneous pages and identify summaries outside the recorder replay. [REF docs/source/components/ui/matched62.py.md]"""
    import gzip
    from collections import Counter
    evidence = (folder/"20270102_FORM46/Audit61.json.gz").read_bytes()
    _check(hashlib.sha256(evidence).hexdigest()=="4de6e733f51c4ebd3aced723e613e3007e6551897e428df12b4f28b1de5a80a3",
           "Board 61 audit changed")
    archive = json.loads(gzip.decompress(evidence))
    counts = defaultdict(Counter)
    actions = {(run,r["Check"]):r for run,g in archive.items() for r in g["rows"] if r["project"] is not None}
    _check(len(actions)==1334 and set(actions)<=set(checks),"Archived rank coverage")
    actual = {}
    for (n,),row in resp.items():
        page = pages.get(tuple(row[k] for k in ("layout","event","direction","part")))
        if page:
            actual[n] = _unique(_read(page/"Checks.csv"),("check",))
    for (n,k),r in checks.items():
        value = _number(r["use"])
        receipts = counts[n]
        previous = actions.get((n,k))
        if previous:
            _check(value==previous["project"],"Published ratio changed for "+n+" / "+k)
            receipts[previous["Status"]] += 1
        else:
            receipts["Later"] += 1
        detail = actual.get(n,{}).get((k,))
        if detail:
            _check(abs(_number(detail["use"])-value)<.0000051,"Page disagreement for "+n+" / "+k)
            receipts["On page"] += 1
        else:
            _check((n in archive and n not in actual) or k in ("axial_use","both_axes_use","joint_shear"),
                   "Missing detailed check "+n+" / "+k)
            receipts["Off page"] += 1
    return [{"Run":n,"Ranked":c["On page"]+c["Off page"],"On page":c["On page"],"Separate":c["Off page"],
             "Match":c["Matches"],"Rounding":c["Rounding"],"Surface missing":c["Summary only"],
             "Later":c["Later"]} for n,c in counts.items()], archive


def _show_table(box, tables):
    import tkinter as tk
    from tkinter import ttk
    import os
    header = ttk.Frame(box,padding=8)
    header.pack(fill="x")
    note = tk.StringVar(box)
    def launch(ext):
        try:
            os.startfile(report(ext))
        except (ValueError,OSError) as err:
            note.set(str(err))
    for name,ext in (("Word","docx"),("Excel","xlsx")):
        ttk.Button(header,text=name,command=lambda x=ext:launch(x)).pack(side="right",padx=3)
    def plot():
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        view = tk.Toplevel(box)
        view.title("FVD · X and Y")
        canvas = FigureCanvasTkAgg(damper_figure(tables),master=view)
        canvas.get_tk_widget().pack(fill="both",expand=True)
        canvas.draw()
        view.chart = canvas
    ttk.Button(header,text="X / Y chart",command=plot).pack(side="right",padx=3)
    table = ttk.Combobox(header,state="readonly",values=list(tables),width=22)
    table.current(0)
    table.pack(side="left",padx=4)
    label = ttk.Label(header,text="Measure")
    label.pack(side="left")
    measures = list(dict.fromkeys(r["Measure"] for r in tables["Paired changes"]))
    metric = ttk.Combobox(header,state="readonly",values=measures,width=25)
    metric.current(0)
    metric.pack(side="left",padx=6)
    ttk.Label(box,textvariable=note,foreground="#07576b",padding=6,wraplength=960).pack(fill="x")
    frame = ttk.Frame(box)
    frame.pack(fill="both",expand=True,padx=8,pady=5)
    tree = ttk.Treeview(frame,show="headings",height=14)
    tree.tag_configure("lower",background="#DCF1F0")
    tree.tag_configure("higher",background="#FFF0DD")
    tree.tag_configure("even",background="#EDF4F8")
    tree.grid(row=0,column=0,sticky="nsew")
    frame.rowconfigure(0,weight=1)
    frame.columnconfigure(0,weight=1)
    sx = ttk.Scrollbar(frame,command=tree.xview,orient="horizontal")
    sy = ttk.Scrollbar(frame,command=tree.yview)
    sx.grid(row=1,column=0,sticky="ew")
    sy.grid(row=0,column=1,sticky="ns")
    tree.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
    def refresh(event=None):
        name = table.get()
        rows = tables[name]
        by_metric = name in ("Common changes","Paired changes")
        opts = METRICS if name=="Common changes" else measures
        metric.configure(state="readonly" if by_metric else "disabled",values=opts)
        if metric.get() not in opts:
            metric.current(0)
        if by_metric:
            rows = [r for r in rows if r["Measure"]==metric.get()]
        tree.delete(*tree.get_children())
        if not rows:
            note.set("No eligible rows")
            return
        columns = list(rows[0])
        tree.configure(columns=columns)
        for k in columns:
            tree.heading(k,text=k)
            width = min(405,max(84,len(k)*8+24,max(len(str(r[k])) if isinstance(r[k],str) else 10 for r in rows)*8+16))
            tree.column(k,width=width,stretch=False,anchor="w" if isinstance(rows[0][k],str) else "e")
        for i,row in enumerate(rows):
            delta = row.get("Mean %",row.get("Change %"))
            tag = ("lower" if delta<0 else "higher") if delta else ("even" if i%2 else "")
            def cell(v):
                if v is None:
                    return "—"
                if isinstance(v,float):
                    return f"{v:,.5f}"
                return str(v)
            tree.insert("","end",values=[cell(row[k]) for k in columns],tags=(tag,))
        tree.xview_moveto(0)
        tree.yview_moveto(0)
        hints = {"Weight sensitivity":"Scores average group changes against M0. The gap uses percentage points. A low score does not establish safety.",
                 "Governing":"Peak by action across all published schedules. Over 1 counts windows. Independent references require separate review.",
                 "Evidence":"Separate counts ranked checks outside individual pages. Later counts new summaries after the 55-window replay."}
        hints.update(PROOF_NOTES)
        hints["Schedules"] = "Planned bars are unconfirmed until publication. Original critical windows predate the shared setup. Pending cases have no ratio."
        hints["Eight earthquakes"] = "All parts covers short windows in both orientations only. Blank peak means no published result."
        hints["Audit 56"] = "Frozen 55-window audit plus M6 Hector Mine YX part 1. Over 1 counts crossings of each separate reference. Energy error is a percent."
        hints.update({"FVD axes":"8 X and 12 Y units per level. Mean kJ per unit and median paired Y/X ratios. Work includes spring storage.",
                      "FVD heat":"Estimated Maxwell heat per unit in the first 56 windows. Each floor pair has equal weight. Y relative to X. Sign approval remains open.",
                      "FVD units":"Separate peaks. Piston speed follows from recorded force. The rigid limit assumes all terminal speed reaches the piston.",
                      "FVD level pairs":"Read each floor within a single run. A higher group total can reflect more devices. The peaks need not coincide."})
        tip = ("Negative = lower demand. Equal event weights average within each earthquake first. Pair-only rows are excluded from common means."
               if by_metric else "Short intervals. Limits are action-specific. Blank hardware is absent. Separate checks remain open.")
        note.set(f"{len(rows)} rows   ·   "+hints.get(name,tip))
    table.bind("<<ComboboxSelected>>",refresh)
    metric.bind("<<ComboboxSelected>>",refresh)
    refresh()
    return table,metric,tree


def show(parent, initial=None):
    """Open a read-only comparison of published responses and ranked project actions. [REF docs/source/components/ui/matched62.py.md]"""
    import tkinter as tk
    from tkinter import ttk
    dialog = tk.Toplevel(parent)
    dialog.title("46  ·  M0 baseline and outrigger comparisons")
    dialog.geometry(f"{min(1150,parent.winfo_screenwidth()-40)}x{min(575,parent.winfo_screenheight()-100)}")
    ttk.Label(dialog,text="M0 baseline     /     Conventional M1 · M3 · M5     /     Damped M2 · M4 · M6",
              padding=10,font=("Segoe UI",12,"bold"),foreground="#07576b").pack(fill="x")
    try:
        table,metric,tree = _show_table(dialog,compare())
        if initial:
            table.set(initial)
            table.event_generate("<<ComboboxSelected>>")
        return table,metric,tree
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as exc:
        ttk.Label(dialog,text=f"Published evidence is incomplete or changing. Reopen after publication.  {exc}",
                  padding=12,wraplength=900,foreground="#865600").pack(fill="x")
