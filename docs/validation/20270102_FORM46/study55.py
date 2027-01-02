"""Closed-window forces at fixed dimensions. [REF docs/source/docs/validation/20270102_FORM46/study55.py.md]"""
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


def _require(ok, name):
    if not ok:
        raise ValueError(name)


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def _read(p):
    return json.loads(p.read_bytes())


def _plate(job, d, w, index, end, design, cache):
    from components.nonlinear_time_history import record_demands as rd
    from components.nonlinear_time_history.wall_steel_plates import TAG_BASE
    from components.nonlinear_time_history.full_recorders import read_peaks
    layer = {a["pier"]:a for a in design["walls"]}
    _require(len(layer)==len(w)==225 and set(layer)==set(w),"wall IDs")
    name = "Wall_Plate_Peak_Force_Per_Metre.out"
    meta, a = read_peaks(d, name)
    _require(a.shape==(3,3200,32) and len(set(meta["tags"]))==3200
             and np.isfinite(a).all() and meta["channels"]==[f"{s}_{j}" for j in range(1,5)
               for s in ("n11_kN_m","n22_kN_m","n12_kN_m","m11_kNm_m","m22_kNm_m","m12_kNm_m","q13_kN_m","q23_kN_m")],
             "plate channels")
    # Locate the plate over each wall by its source shell index.
    key = design["model_sha256"]
    if key not in cache:
        cache[key] = rd.wall_shells(dict(folder=job, data=d,index=index))
    positions = cache[key]
    pts = a[:2].reshape(2,3200,4,8)[:,:,:,:3]
    extreme = np.abs(pts).max(axis=(0,2))
    result = {}
    for i,tag in enumerate(meta["tags"]):
        pier,storey,_,_ = positions[int(tag)-TAG_BASE]
        wall, row = layer[pier], w[pier]
        thick = wall["plate_mm"]
        _require(storey==row["Storey"] and wall["fck_MPa"]==45 and thick==row["Installed (mm)"]
                 and wall["length_mm"]==row["L (mm)"] and wall["net_mm"]==600-thick
                 and wall["horizontal_bars"][0]==20. and wall["horizontal_bars"][1] in (100.,125.)
                 and math.isclose(wall["horizontal_ratio"],math.pi/(3*wall["horizontal_bars"][1])),"wall schedule")
        res = result.setdefault(pier,[0,0.,0.,0.,wall["horizontal_bars"][1]])
        res[0]+=4
        for j,val in enumerate(extreme[i]):
            res[j+1] = max(res[j+1], float(val/thick))
    _require(set(result)==set(w),"unmapped plate")
    # Nodal cut resultants are not point stresses. Reconcile the exact governing times.
    selected = {k:v for k,v in w.items() if v["Plate ratio"]>1}
    events = {}
    if selected:
        receipt = _read(job/"SignedCuts/Receipt.json")
        cuts = [tuple(x) for x in receipt["cuts"]]
        _require(len(set(cuts))==375 and receipt["channels"][6:9]==["V_PLATE_kN","N_PLATE_kN","M_PLATE_kNm"]
                 and receipt["identity"]["job"]==job.parent.name,"signed cut identity")
        width = 1+375*24
        sig = hashlib.sha256()
        targets = {k:cuts.index((k,v["Plate z (m)"])) for k,v in selected.items()}
        count = 0
        with (job/"SignedCuts/Actions.f64").open("rb") as f:
            while raw := f.read(128*8*width):
                sig.update(raw)
                lines = np.frombuffer(raw,dtype="<f8").reshape(-1,width)
                count+=len(lines)
                for k,i in targets.items():
                    matches = np.flatnonzero(lines[:,0]==selected[k]["Plate time (s)"])
                    for j in matches:
                        vec = lines[j,1+24*i:1+24*i+24]
                        _require(k not in events and np.isfinite(vec).all() and
                                 abs(vec[0]-vec[6]-vec[12]-vec[18])<1.e-5,"cut equilibrium")
                        events[k] = [float(vec[n]) for n in (0,6,7,8,12,18)]
        _require(count==end["cuts"]["states"] and sig.hexdigest()==end["cuts"]["data_sha256"]
                 and set(events)==set(selected),"signed file digest or times")
    return result, events, _sha(d/name)


def _history(d, end, opening, design):
    idx = _read(d/"Member_History_Index.json")
    p = d/"Member_History.f32"
    _require(idx["data"]==p.name and idx["first_column"]=="time_s" and _sha(p)==end["member_sha256"],"history hash")
    src = np.memmap(p,mode="r",dtype="<f4").reshape(-1,idx["columns"])
    times = np.array(src[:,0],dtype=float)
    _require(times[0]==0 and np.all(np.diff(times)>0)
             and abs(times[-1]-end["gate"]["achieved_time_s"])<1e-5,"time")
    def group(category,channels):
        g, = (g for g in idx["groups"] if g["category"]==category)
        start = g["first"]+1
        members = g["members"]
        _require(g["channels"]==channels,"history channels")
        v = np.array(src[:, start:start+len(channels)*len(members)],dtype=float).reshape(len(times),len(members),-1)
        _require(np.isfinite(v).all(),"history values")
        return members,v
    names,records = group("COUPLING BEAM",["V_kN","N_kN","V_OUT_kN","T_kNm","M_kNm","M_OUT_kNm","slip_m"])
    _require(len(names)==len(set(names))==len(opening)==100,"opening IDs")
    actions = {}
    cages = {x["beam"]:x for x in design["coupling_beams"]}
    for j,beam in enumerate(names):
        r = opening[beam]
        c = cages[r["Opening"]]
        angle = math.radians(c["diagonal_angle_deg"])
        cap = c["diagonal_provided_mm2"]*550/1000
        vn = 2*cap*math.sin(angle)
        _require(math.isclose(vn,r["Vn (kN)"]) and len(times)==r["Samples"],"beam strength")
        # Two opposing groups. Evaluate every time pair, never envelope N and V separately.
        v,n,m = records[:,j,[0,1,4]].T
        combined = (abs(v)+abs(m)+abs(n)*math.tan(angle))/vn
        _require(math.isclose(float(combined.max()),r["Ratio"],rel_tol=1e-7),"beam envelope")
        pair = (abs(v)+abs(n)*math.tan(angle))/vn
        i = int(pair.argmax())
        inc = (abs(v-v[0])+abs(n-n[0])*math.tan(angle))/vn
        # Impossible ideal point cages with zero cover serve only as an optimistic geometric bound.
        opt = np.minimum(np.arctan(np.cbrt(abs(v)/np.maximum(abs(n),1.e-20))),math.atan(.75))
        ideal = (np.divide(abs(v),np.sin(opt),out=np.zeros_like(v),where=opt>0)+abs(n)/np.cos(opt))/(2*cap)
        actions[beam]=[float(x) for x in (times[i],v[i],n[i],m[i],pair[i],inc.max(),ideal.max(),abs(v).max()/vn,
                                            n[0],v[0],times[ideal.argmax()])]
    cycles = []
    if any(x["category"]=="BRACE" for x in idx["groups"]):
        members,v = group("BRACE",["N","VY","VZ","T","MY_I","MZ_I","MY_J","MZ_J","EPS_MID","KZ_MID","KY_MID"])
        props = {r["source"]:r for r in _read(d/"Buckling_Braces.json")["braces"]}
        _require(len(props)==len(set(members)) and set(props)==set(members),"brace IDs")
        tags, = (g["tags"] for g in idx["groups"] if g["category"]=="BRACE")
        for j,name in enumerate(members):
            b = props[name]
            _require(tags[j] in b["elements"] and b["round"] and b["width_m"]==.4064 and b["wall_m"]==.02,"brace geometry")
            eps,kz,ky = v[:,j,8:].T
            # Geometric outer surface, 32 fixed circumferential positions at section 3 of each recorded segment.
            a = np.arange(32)*math.pi/16
            strains = eps[:,None] + .2032*(ky[:,None]*np.sin(a)-kz[:,None]*np.cos(a))
            k = int(np.ptp(strains,axis=0).argmax())
            series = strains[:,k]
            increments = np.diff(series)
            cycles.append([name,tags[j],k*11.25,float(series.min()),float(series.max()),
                           float(np.abs(increments).sum()),int(np.count_nonzero(np.diff(np.sign(increments[increments!=0]))))])
    return actions, cycles


def _one(root, run, expected, w, h, cache):
    top, = [root/s/"Runs"/run for s in ("Critical","Nonlinear_M0_M6") if (root/s/"Runs"/run/"Finished.json").is_file()]
    job = top/run.removeprefix("OutriggerBeamsT3_")
    end = _read(top/"Finished.json")
    _require(end["identity_sha256"]==expected["Identity SHA256"]==_sha(top/"Identity.json")
             and _sha(job/"Completed.json")==end["completed_sha256"]
             and _sha(job/"Reinforcement_Design.json")==expected["Design SHA256"],"closed job")
    design = _read(job/"Reinforcement_Design.json")
    _require(design["steel_fy_MPa"]==550 and design["model_sha256"]==expected["Model SHA256"],"schedule")
    d = job/"NONLINEAR_RC"/_read(job/"Completed.json")["orientation"]
    plate,events,checksum = _plate(job,d,w,_read(d/"Full_Recorder_Index.json"),end,design,cache)
    actions,cycles = _history(d,end,h,design)
    return dict(run=run,identity=end["identity_sha256"],member=end["member_sha256"],cuts=end["cuts"]["data_sha256"],
                stress=checksum,plate=plate,events=events,actions=actions,cycles=cycles)


def collect(root, stage, tables):
    """Extract additional evidence from closed folders. [REF docs/source/docs/validation/20270102_FORM46/study55.py.md]"""
    stage.mkdir(exist_ok=True)
    windows = {r["Run"]:r for r in tables["Window verification"]}
    _require(len(windows)==44,"edition")
    walls = tables["Wall and plate"]+tables["New pier checks"]
    beams = tables["Coupling actions"]+tables["New coupling checks"]
    cache = {}
    for run,r in sorted(windows.items(),key=lambda x:x[0].startswith("OutriggerBeamsT3_M5_Northridge_XY"),reverse=True):
        path = stage/(run+".json.gz")
        if path.exists():
            continue
        print(run,flush=True)
        record = _one(root,run,r,{a["Pier"]:a for a in walls if a["Run"]==run},
                      {a["Beam"]:a for a in beams if a["Run"]==run},cache)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(record,allow_nan=False,separators=(",",":")).encode(),mtime=0))
        tmp.replace(path)


def publish(stage, output, tables):
    """Package this review only. [REF docs/source/docs/validation/20270102_FORM46/study55.py.md]"""
    values = []
    for w in sorted(tables["Window verification"],key=lambda r:r["Run"]):
        r = json.loads(gzip.decompress((stage/(w["Run"]+".json.gz")).read_bytes()))
        _require(r["run"]==w["Run"] and r["identity"]==w["Identity SHA256"],"cache identity")
        values.append(r)
    _require(len(values)==44,"study coverage")
    output.write_bytes(gzip.compress(json.dumps(values,allow_nan=False,separators=(",",":")).encode(),mtime=0))
    print(len(values),_sha(output))


def _more(root, stage, w, tables):
    # Form 47 seismic weights are explicitly a sensitivity, never the actual simultaneous column load.
    import csv
    run = w["Run"]
    dest = stage/(run+".motion")
    if dest.exists():
        return _read(dest)
    top, = [root/s/"Runs"/run for s in ("Critical","Nonlinear_M0_M6") if (root/s/"Runs"/run/"Finished.json").is_file()]
    folder = top/run.removeprefix("OutriggerBeamsT3_")
    _require(_sha(top/"Identity.json")==w["Identity SHA256"]==_read(top/"Finished.json")["identity_sha256"],"identity")
    d = folder/"NONLINEAR_RC"/_read(folder/"Completed.json")["orientation"]
    def rows(p):
        with p.open(encoding="utf-8-sig",newline="") as f:
            yield from csv.DictReader(f)
    book = Path(__file__).resolve().parents[1]/"20270102_NBC_BOOK"/(w["Layout"]+".json.gz")
    weights = json.loads(gzip.decompress(book.read_bytes()))["tables"]["Seismic weights"]
    floor = sorted(weights,key=lambda x:x["Storey"])
    _require([r["Storey"] for r in floor]==list(range(1,26)),"floors")
    weight = np.cumsum([x["W (kN)"] for x in floor][::-1])[::-1]
    def load(path,channels):
        with path.open(encoding="utf-8-sig") as f:
            fields = next(f).strip().split(",")
            values = np.loadtxt(f,delimiter=",",usecols=[fields.index(k) for k in ["time_s"]+channels])
        _require(len(values)==w["States"] and np.isfinite(values).all() and np.all(np.diff(values[:,0])>0),"clock")
        return values
    axes = ("X","Y")
    levels = range(1,26)
    history = d/"Building_Nonlinear_history.csv"
    forces = d/"Storey_Forces_History.csv"
    a = load(history,[f"Storey_{k}_drift_{axis}" for k in levels for axis in axes]+[f"Storey_{k}_RZ_rad" for k in levels])
    b = load(forces,[f"S{k}_total_V{axis}_kN" for k in levels for axis in axes])
    _require(np.allclose(a[:,0],b[:,0],atol=1e-7,rtol=0),"unaligned storey histories")
    edges, = d.glob("Floor_Edge_Drift_EXPLORATORY_*_V132.csv")
    peaks = list(rows(edges))
    _require(len(peaks)==100,"edge count")
    stories = []
    for j in range(50):
        level, axis = j//2+1,axes[j%2]
        v, drift = abs(b[:,j+1]),abs(a[:,j+1])
        k = v.argmax()
        edge = max(abs(float(x["design_drift_ratio"])) for x in peaks if int(x["story_number"])==level and x["axis"]==axis)
        twist = abs(a[:,50+level]-(a[:,49+level] if level>1 else 0))
        stories.append([level,axis,*map(float,(weight[level-1],v[k],a[k,0],drift[k],drift.max(),edge,drift[-1],twist.max()))])
    observed = {x["Device"]:x for x in tables["FVD verification"] if x["Run"]==run}
    devices = {}
    fingerprints = [_sha(f) for f in (book,history,forces,edges)]
    if observed:
        params = {r["source_frame"]:r["parameters"] for r in _read(folder/"Inputs.json")["devices"]}
        source = d/"Device_Accepted_Step_History.csv"
        fingerprints.append(_sha(source))
        sets = {name:[] for name in observed}
        for row in rows(source):
            sets[row["source_frame"]].append([float(row[x]) for x in ("time_s","signed_force_kN","relative_displacement_m")])
        for name,part in sets.items():
            t,f,u = np.array(part).T
            K = params[name]["K"]
            _require(len(t)==len(a) and np.allclose(t,a[:,0]) and np.isfinite(part).all() and
                     math.isclose(K,362478.46104403114) and math.isclose(abs(f).max(),observed[name]["Force (kN)"]),"device")
            # Check sign consistency by reconstructing incremental motion in both senses.
            vel = np.sign(f)*(abs(f)/5200)**2.5
            integrated = np.cumsum(.5*(vel[1:]+vel[:-1])*np.diff(t))
            spring = (f-f[0])/K
            slip = u-u[0]-spring
            opposite = u-u[0]+spring
            devices[name] = list(map(float,(f[0],abs(slip).max()*1000,abs(opposite).max()*1000,
                                abs(slip[1:]-integrated).max()*1000,abs(opposite[1:]+integrated).max()*1000)))
    result = dict(run=run,identity=w["Identity SHA256"],stories=stories,devices=devices,files=fingerprints)
    dest.write_text(json.dumps(result,allow_nan=False),encoding="utf-8")
    return result


def _chords(root, run, source):
    # Evaluate every recorded N,M pair, independently of the V+N+M envelope.
    from components.nbc105.member_details import coupling_bars
    bars = [(z/1000,math.pi*d*d*550/4000) for _,z,d,_ in coupling_bars()]
    _require(len(bars)==26 and math.isclose(max(z for z,_ in bars),.688),"chord detail")
    top, = [root/s/"Runs"/run for s in ("Critical","Nonlinear_M0_M6") if (root/s/"Runs"/run/"Finished.json").is_file()]
    job = top/run.removeprefix("OutriggerBeamsT3_")
    d = job/"NONLINEAR_RC"/_read(job/"Completed.json")["orientation"]
    idx = _read(d/"Member_History_Index.json")
    g, = [g for g in idx["groups"] if g["category"]=="COUPLING BEAM"]
    names,start = g["members"],g["first"]+1
    path = d/"Member_History.f32"
    _require(_sha(path)==source["member"] and set(names)==set(source["actions"])
             and g["channels"]==["V_kN","N_kN","V_OUT_kN","T_kNm","M_kNm","M_OUT_kNm","slip_m"],"chord history")
    hist = np.memmap(path,mode="r",dtype="<f4").reshape(-1,idx["columns"])
    v,n,m = [np.array(hist[:,start+i:start+700:7],dtype=float) for i in (0,1,4)]
    # Support lines of the symmetric bar force polygon, plus the pure axial bound.
    use = abs(n)/sum(f for _,f in bars)
    for c in sorted(set(z for z,_ in bars)):
        use = np.maximum(use,abs(m-c*n)/sum(f*abs(z-c) for z,f in bars))
    _require(np.isfinite(use).all(),"chord capacity")
    return {name:list(map(float,(hist[i,0],n[i,j],m[i,j],v[i,j],use[i,j])))
            for j,(name,i) in enumerate(zip(names,use.argmax(axis=0),strict=True))}


def supplement(root, stage, tables, output):
    """Add motion, device and cage comparisons. [REF docs/source/docs/validation/20270102_FORM46/study55.py.md]"""
    from importlib import import_module
    route = import_module("docs.validation.20270102_FORM46.route55")
    extra = []
    for w in sorted(tables["Window verification"],key=lambda w:w["Run"]):
        item = _more(root,stage,w,tables)
        _require(item["run"]==w["Run"] and item["identity"]==w["Identity SHA256"],"motion identity")
        src = json.loads(gzip.decompress((stage/(w["Run"]+".json.gz")).read_bytes()))
        _require(src["identity"]==item["identity"],"chord identity")
        item["chords"] = _chords(root,w["Run"],src)
        extra.append(item)
    val = dict(motion=extra,routes=route.build())
    output.write_bytes(gzip.compress(json.dumps(val,allow_nan=False,separators=(",",":")).encode(),mtime=0))
    print(len(extra),_sha(output))


if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from components.ui import acceptance46
    t = acceptance46.tables()
    collect(Path(sys.argv[1]),Path(sys.argv[2]),t)
    publish(Path(sys.argv[2]),Path(sys.argv[3]),t)
    supplement(Path(sys.argv[1]),Path(sys.argv[2]),t,Path(sys.argv[4]))
