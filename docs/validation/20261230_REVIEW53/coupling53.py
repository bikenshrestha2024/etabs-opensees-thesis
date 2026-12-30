"""Review 53. Read completed snapshots only. Run from repo root with --write once."""
import csv
import hashlib
import io
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import psutil
import numpy as np

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

repo = Path(__file__).resolve().parents[3]
out = repo.parent / "outputs"
rev = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
dest = out / "Study53/Review"
base = out / "OutriggerBeams"
common = base / "T1/Nonlinear_M0_M6"
ranges = [(1, 10), (11, 17), (18, 24), (25, 25)]
# (depth, bars per diagonal, bar diameter, degrees). Alternatives are Fe500.
cases = {
    "As modelled": [(1500, 10, 36, 27.1), (1500, 8, 36, math.degrees(math.atan(.5))),
                    (1500, 6, 36, 29.), (1500, 10, 32, 9.6)],
    "Same depth": [(1500, 16, 36, 20.8), (1500, 12, 36, 24.5),
                   (1500, 8, 36, 28.), (1500, 12, 36, 9.1)],
    "Deeper": [(1800, 20, 36, 23.2), (1700, 16, 36, 24.8),
               (1500, 12, 36, 24.5), (1600, 12, 36, 10.)],
}
options = list(cases)


def check(test, where):
    if not test:
        raise ValueError(where)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def band(storey):
    return next(i for i, (a, b) in enumerate(ranges) if a <= storey <= b)


def limits(spec, fy, delta=0.):
    _, n, d, angle = spec
    r = math.radians(angle + delta)
    kN = 1.74 * fy * n * math.pi * d**2 / 4000
    return np.array([kN * math.sin(r), kN * math.cos(r)])


def strengths(option, group):
    if option == options[0]:
        return [limits(cases[option][group], 550)]
    return [limits(cases[option][group], 500, a) for a in (-.1, 0., .1)]


def interaction(option, group, v, n):
    return np.maximum.reduce([v / vr + n / nr for vr, nr in strengths(option, group)])


def fit(option, i, spec, old=None):
    depth, bars, dia, angle = spec
    fy = 550 if old else 500
    area = bars * dia**2 * math.pi / 4
    if old:
        t, pitch, sets = old["diagonal_hoops_mm"]
        width, height = old["diagonal_cage_mm"]
        leg = max(width, old["diagonal_bar_pitch_mm"] + dia + 2*t)
        hoop_yield = 500  # assumption for comparison
    else:
        t, pitch, sets = 12, 32, bars // 4
        width = leg = 3 * dia + 2*t + 4
        height = sets * width + (sets - 1)*22
        hoop_yield = 500
    # Applying the column equation to one confined diagonal is a geometric idealisation.
    local = height if old else width
    gross = (width+80)*(local+80)
    ash = pitch*leg*45/hoop_yield * max(.18*(gross/(width*local)-1), .05)
    pitch_max = min(100., 8*dia, width/4)
    bond = 54*dia*fy/500  # Fe550 extrapolation only
    angles = [math.radians(angle+a) for a in (-.1, 0, .1)]
    end = min(2000-40-bond*math.cos(a)-height*math.sin(a)/2 for a in angles)
    face = min(depth/2-1000*math.tan(a)-height/(2*math.cos(a))-40 for a in angles)
    roof = min(depth/2-1000*math.tan(a)-height/(2*math.cos(a))-bond*math.sin(a)-40
               for a in angles) if i == 3 else None
    gap = ((600-(55 if i==0 else 36))/2-92-width)/2
    shear = limits(spec, fy)[0]
    return dict(option=option, levels="%d-%d" % ranges[i], depth_mm=depth, fy_MPa=fy,
                each_diagonal=bars, dia_mm=dia, angle_deg=angle, area_mm2=area,
                shear_design_kN=shear, nominal_kN=shear/.87,
                ties_mm=t, sets=sets, pitch_mm=pitch, pitch_clear_mm=pitch-t,
                pitch_conservative_max_mm=pitch_max, link_leg_mm=leg, Ash_mm2=ash,
                Ash_provided_mm2=math.pi*t*t/4, Ash_use=ash/(math.pi*t*t/4),
                cage_width_mm=width, cage_height_mm=height, lateral_clear_mm=gap,
                face_margin_mm=face, anchorage_mm=bond, end_margin_mm=end,
                roof_margin_mm=roof, straight_length_basis="Extrapolated" if old else "NBC Table 4.3",
                status="Projected gap" if min(end, face, gap-20, roof if roof is not None else 0,
                    pitch_max-pitch, 300-leg, math.pi*t*t/4-ash)<0 else "Projected fit only")


def root(w):
    run, v = w["run"], w["variant"]
    if v == "EA1":
        return out/"Study21/Held"/w["axis"]/run
    if w["job"] == "window_05_M5":
        return out/"Study42/Kocaeli/M5_XY"/run
    if v == "P36":
        return out/"Depth650_4000/Cases"/w["layout"]/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/run
    return {"Common": common, "Original": base/"T1/Nonlinear", "B21": base/"B21/Nonlinear",
            "L5R40": out/"Study42/Trials"}[v]/"Runs"/w["job"]/run


def member_hash(w, path):
    if w["variant"]=="P36":
        return next(i["member_sha256"] for i in rows(rev/"REVIEW_45/Sources.csv") if i["run"]==w["run"])
    if w["variant"]=="EA1":
        source = (rev/"TAPER17_REVIEW_26/AxialSources.csv" if w["axis"]=="XY" else
                  repo/"docs/validation/20261230_REVIEW44/Axial/AxialSourcesYX.csv")
        return next(i["sha256"] for i in rows(source) if i["run"]==w["run"] and i["file"]=="Member_History.f32")
    receipt = path.parent/"Finished.json"
    check(sha(receipt)==w["finished_sha256"], receipt)
    return read(receipt)["member_sha256"]


def dyn(w, mapping):
    job = w["job"]
    path = root(w)
    d = path/"NONLINEAR_RC"/w["axis"]
    cfg = read(path/"Nonlinear_RC_Config.json")
    finished = read(path/"Completed.json")
    gate = finished["summary"]["cases"][0]["completion_gate"]
    check(sha(path/"Inputs.json")==w["inputs_sha256"] and finished["model_sha256"]==w["model_sha256"]
          and gate["status"]=="TRUNCATED_DIAGNOSTIC" and gate["accepted_states"]==
          (int(w["states"]) if w["states"] else int(w["accepted_steps"])+1), job)
    check(cfg["coupling_beam_hinge_pinching"]=="TESTED" and
          cfg["coupling_beam_hinge_stiffness_factor"]==20 and
          cfg["coupling_beam_demand_sha256"]==sha(path/"Coupling_Beam_Strength.json"), job)
    design = path/"Reinforcement_Design.json"
    check(sha(design)==read(d/"Designed_Reinforcement_In_Model.json")["design_sha256"], design)
    bars = read(design)
    installed = {i["beam"]:i for i in bars["coupling_beams"]}
    check(len(installed)==100 and bars["steel_fy_MPa"]==550, job)
    ix = read(d/"Member_History_Index.json")
    g, = [i for i in ix["groups"] if i["category"]=="COUPLING BEAM"]
    checks = {i["beam"]:i for i in rows(d/"Coupling_Beam_Checks.csv")}
    check(g["channels"]==["V_kN","N_kN","V_OUT_kN","T_kNm","M_kNm","M_OUT_kNm","slip_m"]
          and g["length_m"]==[2.]*100 and set(g["members"])==set(checks)==set(mapping)
          and read(d/"Wall_Coupling_Targets.json")["hinges"]==g["members"], job)
    history = d/"Member_History.f32"
    digest = sha(history)
    check(digest==member_hash(w,path), history)
    data = np.memmap(history,mode="r",dtype="<f4").reshape(-1,ix["columns"])
    times = data[:,0].astype(float)
    start = 1 + g["first"]
    values = data[:,start:start+700].astype(float).reshape(-1,100,7)
    check(np.isfinite(values).all() and np.all(np.diff(times)>0) and times[0]==0 and
          times[-1]<=float(w["length_s"])+1e-5, job)
    force = np.loadtxt(d/"Coupling_Beam_Peak_Force.out").reshape(3,100,12)
    check(np.allclose(np.maximum(-force[0],force[1]),force[2],rtol=1e-5),job)
    records = []
    for j, tag in enumerate(g["members"]):
        c = checks[tag]
        floor = int(c["storey"].removeprefix("Story"))
        i = band(floor)
        s = installed[mapping[tag]]
        spec = cases[options[0]][i]
        vr,nr = strengths(options[0],i)[0]
        peak, turn, limit = map(float,(c["shear_kN"],c["hinge_rotation_rad"],c["plateau_rad"]))
        check(tuple(s["diagonal_bars"])==spec[1:3] and abs(s["diagonal_angle_deg"]-spec[3])<1e-7
              and math.isclose(float(c["capacity_kN"]),vr/.87,rel_tol=1e-6)
              and math.isclose(peak,force[2,j,2],rel_tol=1e-6), (job,tag))
        signed = values[:,j,:]
        v,n,vo,t,m,mo,u = np.abs(signed.T)
        check(np.all(np.abs(signed).max(axis=0)<=(np.r_[force[2,j,[2,0,1,3,4,5]],2*turn]*1.00002+.00002)), (job,tag))
        # Simultaneous absolute larger end action from Mmid +/- VL/2, clear span 2m.
        ratio = (v+m)/vr+n/nr
        k = int(ratio.argmax())
        row = dict(job=job, variant=w["variant"],layout=w["layout"], event=w["event"],axis=w["axis"],
                   part=w["part"], object=tag,storey=floor,opening=mapping[tag],levels="%d-%d"%ranges[i],
                   peak_V_kN=peak,nominal_kN=vr/.87,design_kN=vr,nominal_ratio=peak*.87/vr,
                   design_ratio=peak/vr,turn_rad=turn,plateau_rad=limit,turn_ratio=turn/limit,
                   loss_rad=float(c["strength_loss_rad"]),hinge=c["screen"],sampled_NVM=float(ratio[k]),
                   record_s=times[k]+float(w["start_s"]),signed_V_kN=signed[k,0],signed_N_kN=signed[k,1],
                   signed_Mmid_kNm=signed[k,4],same_depth_fixed=float(interaction(options[1],i,v+m,n).max()),
                   deeper_fixed=float(interaction(options[2],i,v+m,n).max()))
        records.append(row)
    summary = {k: w[k] for k in ("job","variant","layout","event","axis","part")}
    summary.update(states=gate["accepted_states"],sampled=len(times),largest_gap_s=max(np.diff(times)),
                   yielded=sum(i["hinge"]=="YIELDED" for i in records),
                   shear_above=sum(i["design_ratio"]>1 for i in records),
                   sampled_above=sum(i["sampled_NVM"]>1 for i in records),
                   turn_above=sum(i["turn_ratio"]>1 for i in records))
    for label in ("peak_V_kN","design_ratio","turn_rad","turn_ratio","sampled_NVM","same_depth_fixed","deeper_fixed"):
        peak = max(records,key=lambda i:i[label])
        summary[label] = peak[label]
        summary[label+"_id"] = peak["object"]
    summary.update(member_sha256=digest, checks_sha256=sha(d/"Coupling_Beam_Checks.csv"))
    return summary, records


def elastic(layout, mapping):
    pair = base / "T1/Cases" / layout
    bars = common / "Bars" / layout
    verified = read(bars/"Verified.json")
    linear = read(common/"Linear"/f"T1_{layout}_AISC.json")
    check(linear["model_sha256"]==verified["model_sha256"], layout)
    check(sha(bars/"HeaderMap.csv")==verified["sha256"]["HeaderMap.csv"], layout)
    headers = rows(bars/"HeaderMap.csv")
    check({x["object"]:x["opening"] for x in headers}==mapping, layout)
    schedule = {x["opening"]:x for x in headers}
    info = {i["beam"]:i for i in linear["coupling_beams"]}
    snapshot = {i["beam"]:i for i in linear["coupling_beams_present_bars"]}
    unique = {}
    for f in sorted(pair.glob("0*/RUNS/LINEAR_FOUNDATION_*/*/*/02_RESULTS/Native_Wall_Section_Actions.csv")):
        src = read(f.with_name("Linear_Combination_Source.json"))
        check(src["model_sha256"]==verified["model_sha256"] and src["coupling_beam_basis"]=="TBI", f)
        case = f.parents[2].name
        if case in unique:
            check(sha(unique[case])==sha(f), case)
            continue
        unique[case] = f
    check(len(unique)==49, layout)
    forces = defaultdict(list)
    for name,path in unique.items():
        active = [r for r in rows(path) if r["kind"]=="COUPLING_BEAM"]
        check(len({(a["member"],a["cut"]) for a in active})==len(active)==200, path)
        for x in active:
            check(x["combination"]==name and float(x["length_m"])==2 and
                  float(x["thickness_m"])==.6 and x["member"] in schedule, name)
            v,m,n = [abs(float(x[k])) for k in ("V_in_kN","M_in_kNm","P_kN")]
            forces[x["member"]].append((max(v,m),n,name,x["cut"],v,m))
    results = []
    for name,head in schedule.items():
        i = band(int(head["story"].removeprefix("Story")))
        s = info[name]
        check(s["span_m"]==2 and s["thickness_m"]==.6 and s["depth_m"]==1.5 and
              min(s["seat_lengths_mm"])>=2000-1e-6 and s["wall_bar_face_mm"]<=92, name)
        records = forces[name]
        v,n = np.array([r[:2] for r in records]).T
        uses = [interaction(o,i,v,n) for o in options]
        k = int(uses[0].argmax())
        p = records[k]
        check(math.isclose(max(x[4] for x in records),s["V_kN"],rel_tol=1e-6), (layout,name,s["V_kN"]))
        results.append(dict(layout=layout,object=head["object"],opening=name,storey=head["story"][5:],
            levels="%d-%d"%ranges[i],cases=49,ends=98,trigger_MPa=.1*math.sqrt(45)*2/1.5,
            earthquake_MPa=s["earthquake_stress_MPa"],diagonals_required=s["diagonals_required"],
            V_kN=s["V_kN"],V_case=s["shear_case"],V_face=s["shear_face"],
            IS16700_gross_min=s["is_shear_use"],saved_present_bars=snapshot[name]["use"],
            saved_case=snapshot[name]["case"],native_NVM=max(uses[0]),native_case=p[2],end=p[3],
            paired_V_kN=p[4],paired_M_kNm=p[5],paired_N_kN=p[1],same_depth_fixed=max(uses[1]),
            deeper_fixed=max(uses[2]),deeper_IS16700_gross_min=s["V_kN"]*1000/(600*cases["Deeper"][i][0]*2.0),
            model_sha256=verified["model_sha256"]))
    return results


def collect():
    windows = rows(rev/"REVIEW_52/Windows.csv")
    closed = [w for w in windows if w["variant"]!="Critical"]
    check(len(closed)==len({w["inputs_sha256"] for w in closed})==59, "Review 52")
    mapping = {r["object"]:r["opening"] for r in rows(common/"Bars/M2/HeaderMap.csv")}
    old = read(root(closed[0])/"Reinforcement_Design.json")["coupling_beams"]
    ref = [next(x for x in old if band(int(x["floor"]))==i) for i in range(4)]
    geometry = [fit(option,i,spec,ref[i] if option==options[0] else None)
                for option in options for i,spec in enumerate(cases[option])]
    geometry.append(fit("D40 width check",0,(1500,16,40,19.5)))
    statics = []
    for layout in ("M%d"%i for i in range(7)):
        e = elastic(layout,mapping)
        print(layout, max(r["native_NVM"] for r in e), max(r["saved_present_bars"] for r in e))
        statics.extend(e)
    summaries, detailed = [], []
    for w in closed:
        item, chunk = dyn(w,mapping)
        summaries.append(item)
        detailed.extend(chunk)
    check(len(statics)==700 and len(detailed)==5900, "coverage")
    bands = []
    for group in (["P36"],["Common"],["Original","L5R40","B21"],["EA1"]):
        for lo,hi in ranges:
            items = [i for i in detailed if i["variant"] in group and lo<=i["storey"]<=hi]
            row = dict(scope=" / ".join(group),levels=f"{lo}-{hi}",members=len(items))
            for k in ("peak_V_kN","design_ratio","turn_ratio","sampled_NVM","same_depth_fixed","deeper_fixed"):
                p = max(items,key=lambda i:i[k])
                row[k], row[k+"_job"], row[k+"_id"] = p[k],p["job"],p["object"]
            bands.append(row)
    return {"CouplingGeometry":geometry,"CouplingElastic":statics,"CouplingWindows":summaries,
            "CouplingBands":bands,"CouplingMembers":detailed}


# Supplemental pitch study. Ordered by storey groups. All trial bars are Fe500.
# Row syntax: tie diameter, pitch, hoop outer side, bars per hoop, trial width,
# followed by four (depth, count PER diagonal, longitudinal diameter, angle).
details = [
    ("Original 32 mm pitch",12,32,136,4,600,cases["Deeper"]),
    ("Same Ø36 at 50",16,50,149,4,600,cases["Deeper"]),
    ("Same Ø36 at 60",16,60,149,4,600,cases["Deeper"]),
    ("Same Ø36 at 75",16,75,149,4,600,cases["Deeper"]),
    ("Thicker ties at 75",20,75,161,4,600,cases["Deeper"]),
    ("600 mm Ø32 at 50",16,50,138,4,600,
     [(1800,20,32,22.),(1700,16,32,24.),(1500,12,32,24.),(1600,16,32,9.)]),
    ("750 mm Ø32 at 50",16,50,204,8,750,
     [(1800,24,32,25.),(1700,16,32,29.),(1500,16,32,24.),(1600,16,32,10.)]),
    ("950 mm Ø32 and Ø28 at 75",20,75,300,12,950,
     [(1800,24,32,25.),(1700,24,28,24.6),(1500,24,28,19.),(1600,12,32,12.5)]),
]
# Carry the same packet stack into wider seats. No changes to saved demand.
for breadth in (1100, 1150):
    details.append((f"{breadth} mm Ø32 and Ø28 at 75",20,75,300,12,breadth,details[7][-1]))

def practical(elastic_rows):
    """Independent feasibility sweep. Use only the signed states of verified closed jobs."""
    windows = rows(rev/"REVIEW_52/Windows.csv")
    jobs = [w for w in windows if w["variant"]!="Critical"]
    summary = {x["job"]:x for x in rows(dest/"CouplingWindows.csv")}
    check(len(jobs)==len(summary)==59, "closed jobs")
    by = defaultdict(list)
    for w in jobs:
        path = root(w)
        data = path/"NONLINEAR_RC"/w["axis"]
        check(summary[w["job"]]["member_sha256"]==member_hash(w,path),w["job"])
        file = data/"Member_History.f32"
        check(sha(file)==summary[w["job"]]["member_sha256"],file)
        idx = read(data/"Member_History_Index.json")
        group, = [x for x in idx["groups"] if x["category"]=="COUPLING BEAM"]
        matrix = np.memmap(file,mode="r",dtype="<f4").reshape(-1,idx["columns"])
        at = 1+group["first"]
        records = matrix[:,at:at+700].astype(float).reshape(-1,100,7)
        check(len(matrix)==int(summary[w["job"]]["sampled"]),file)
        floor = {x["beam"]:int(x["storey"].removeprefix("Story"))
                 for x in rows(data/"Coupling_Beam_Checks.csv")}
        for i in range(4):
            ids = [j for j,k in enumerate(group["members"]) if band(floor[k])==i]
            x = np.abs(records[:,ids,:]).reshape(-1,7)
            # Only the top convex boundary is needed, but storing all avoids any fit.
            by[i].append((w["job"],x[:,0]+x[:,4],x[:,1]))
    members = rows(dest/"CouplingMembers.csv")
    result = []
    for label,t,pitch,width,per,b,specs in details:
        for i,spec in enumerate(specs):
            depth,n,dia,angle = spec
            count = n//per
            check(n%per==0 and dia<=40, label)
            packet_gap = 22 if per==4 and dia==36 else 25
            stack = width*count+packet_gap*(count-1)
            tie_area = math.pi*t*t/4
            ash = max(.05,.18*(((width+80)/width)**2-1))*pitch*width*45/500
            max_pitch = min(100,8*dia,width/4)
            extra = max(4,math.ceil(2*(2*t-dia/2)*(1-math.sqrt(.5))))
            main_clear = (width-2*t-dia-extra)/(per//4)-dia
            length = 54*dia
            setting = 55 if i==0 else 36
            side = ((b-setting)/2-92-width)/2
            a = [math.radians(angle+d) for d in (-.1,0,.1)]
            face = min(depth/2-1000*math.tan(x)-stack/(2*math.cos(x))-40 for x in a)
            end = min(2000-40-length*math.cos(x)-stack/2*math.sin(x) for x in a)
            roof = min(depth/2-1000*math.tan(x)-stack/(2*math.cos(x))-40-length*math.sin(x)
                       for x in a) if i==3 else None
            margins = dict(main_clear=main_clear-dia, tie_clear=pitch-t-20, side_clear=side-20,
                           pitch=max_pitch-pitch, link=300-width, Ash=tie_area-ash,
                           end=end, face=face, roof=roof if roof is not None else 1)
            flags = [k for k,v in margins.items() if v < -1e-6]
            name = "%d-%d"%ranges[i]
            elastic_set = [z for z in elastic_rows if z["levels"]==name]
            peak_el = max(elastic_set,key=lambda z:float(z["V_kN"]))
            peak_recorded = max((x for x in members if x["levels"]==name),key=lambda z:float(z["peak_V_kN"]))
            recorded = float(peak_recorded["peak_V_kN"])
            elastic_v = float(peak_el["V_kN"])
            vr,nr = limits(spec,500)
            caps = [limits(spec,500,x) for x in (-.1,0,.1)]
            # Capacity ratio bound for every elastic end. Native scalar is the peak at the old angle.
            v0,n0 = strengths(options[0],i)[0]
            upper = max(float(x["saved_present_bars"]) for x in elastic_set)*max(
                max(v0/v,n0/n) for v,n in caps)
            peak = [(max(float(np.max(v/vd+n/nd)) for vd,nd in caps),j) for j,v,n in by[i]]
            ordinary = max(x for x in peak if not x[1].startswith("trial_M6_P36_"))
            ea1 = max(x for x in peak if x[1].startswith("trial_M6_P36_"))
            result.append(dict(study=label,levels=name,width_mm=b,depth_mm=depth,count=n,
                diameter_mm=dia,degrees=angle,tie_mm=t,pitch_mm=pitch,tie_clear_mm=pitch-t,
                per_hoop=per,packets=count,packet_gap_mm=packet_gap,packet_side_mm=width,
                packet_stack_mm=stack,main_clear_mm=main_clear,minimum_lateral_mm=side,
                width_needed_for_fit_mm=setting+2*(92+width+40),pitch_max_mm=max_pitch,
                Ash_required_mm2=ash,Ash_provided_mm2=tie_area,Ash_ratio=ash/tie_area,
                anchorage_mm=length,seat_margin_mm=end,face_margin_mm=face,roof_margin_mm=roof,
                geometry=" / ".join(flags) if flags else "Projected fit only",
                design_kN=vr,nominal_kN=vr/.87,elastic_bound=upper,
                recorded_NVM=ordinary[0],recorded_job=ordinary[1],EA1_NVM=ea1[0],EA1_job=ea1[1],
                elastic_V_kN=elastic_v,layout=peak_el["layout"],object=peak_el["object"],
                IS_gross_min=elastic_v*1000/(2*b*depth),IS_required_width_mm=elastic_v*1000/(2*depth),
                recorded_V_kN=recorded,recorded_V_job=peak_recorded["job"],
                recorded_at_2MPa_width_mm=recorded*1000/(2*depth),
                ACI_fc36_nominal_limit_kN=.83*6*b*depth/1000,
                ACI_width_for_nominal_mm=(vr/.87)*1000/(.83*6*depth),
                ACI_width_for_recorded_mm=recorded*1000/(.83*6*depth)))
    return result

if __name__=="__main__":
    check(psutil.virtual_memory().available>5*2**30 and psutil.disk_usage(str(out)).free>18*2**30,"Resources")
    check(sys.argv[1:] in ([],["--write"],["--pitch"],["--pitch","--write"]), "Use --write once")
    tables = {} if "--pitch" in sys.argv else collect()
    if "--pitch" in sys.argv:
        tables["CouplingPitch"] = practical(rows(dest/"CouplingElastic.csv"))
    for name,table in tables.items():
        block = io.StringIO()
        writer = csv.DictWriter(block,fieldnames=table[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
        payload = block.getvalue().encode("utf-8-sig")
        file = dest / (name+".csv")
        print(name,len(table),hashlib.sha256(payload).hexdigest())
        if file.exists():
            check(file.read_bytes()==payload, file)
        elif "--write" in sys.argv:
            with file.open("xb") as f:
                f.write(payload)
