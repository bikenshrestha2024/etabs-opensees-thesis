"""M5 L5R40 short-window member screens, run after the independent channel inventory.
Only completed diagnostics are eligible. No new analysis or dispatch.
"""
import csv, gzip, hashlib, io, json, math, os, shutil, sys
from pathlib import Path
from collections import Counter
from unittest.mock import patch
import psutil

if not __debug__:
    raise RuntimeError("Enable Python checks")
sys.dont_write_bytecode = True
for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here = Path(__file__).resolve().parent
repo = Path.cwd()
out = repo.parent / "outputs"
trials = out / "Study42/Trials"
assert here == out / "Study45/Members"
sys.path.insert(0, str(repo))

import numpy as np
from components.nbc105 import rc_section_design as rc
from components.nonlinear_time_history import record_demands as rd, result_book, report_tables as rt

FIELDS = ("layout earthquake direction part member check status ratio demand capacity unit "
          "storey object time_s remark source model_sha256 key role basis time_source run method state").split()
NAMES = dict(Columns="Column", Beams="Beam", Walls="Shear wall", Braces="Brace", Storeys="Storey")
NAMES.update({"Coupling beams":"Coupling beam", "Steel plates":"Steel plate", "Dampers":"FVD"})

def sha(f):
    with f.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()

def read(f):
    return json.loads(f.read_bytes())

def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))

def save(f, data, fields=None):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=fields or list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    payload = buf.getvalue().encode()
    with f.open("xb") as dst:
        dst.write(gzip.compress(payload, mtime=0) if f.suffix == ".gz" else payload)

def sections(schedule):
    # Only bars of diameter 32, 36 or 40 occupy the two main layers.
    # Side bars of 16 or 20 do not contribute to the tension area.
    dims, limits = {}, {}
    for group in schedule["frame_map"]:
        row = schedule["sections"][group["matched_id"]]
        b, h, fc, link, pitch, legs = (float(row[k]) for k in
            ("width_mm","depth_mm","fck_MPa","link_mm","pitch_mm","legs_y"))
        assert fc == 45 and group["kind"] == row["kind"]
        fibres = json.loads(row["fibres_y_z_mm_area_mm2"])
        rate = legs * rc.bar_area(link) / pitch
        if group["kind"] == "BEAM":
            bars = [(z,a) for y,z,a in fibres if a > rc.bar_area(25)]
            assert all(round((a*4/math.pi)**.5) in (16,20,32,36,40) for y,z,a in fibres)
            bottom, top = sorted(set(z for z,a in bars))
            assert bottom < 0 < top
            faces = [(h/2 + abs(v), sum(a for z,a in bars if z == v)) for v in (bottom,top)]
        else:
            assert group["kind"] == "COLUMN" and b == h == 1300 and legs == float(row["legs_z"])
            largest = max((a*4/math.pi)**.5 for y,z,a in fibres)
            # Match the project column depth rule. No axial enhancement.
            faces = [(h - 56 - largest/2, sum(a for y,z,a in fibres)/2)]
        def capacity(d, area):
            tc = rc.table_19(100*area/(b*d),fc)
            return min(4., tc + rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT*rate/b)*b*d/1000
        cap = min(capacity(*face) for face in faces)
        for index in group["indices"]:
            tag = rd.FRAME_TAG + index
            assert tag not in dims
            dims[tag] = (group["kind"],str(group["member"]),b,h,fc,group["zone"])
            limits[tag] = cap
    assert Counter(t[0] for t in dims.values()) == {"BEAM":3300, "COLUMN":450}
    return dims,limits

def main(name):
    assert psutil.virtual_memory().available > 4.25*2**30 and shutil.disk_usage(out).free > 18*2**30
    matrix = trials / "Matrix.json"
    assert sha(matrix) == "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
    job, = [j for j in read(matrix) if j["id"] == name and j["layout"] == "M5" and j["study"] == "L5R40"]
    dest = here / name
    assert not dest.exists(), "Do not overwrite an earlier review"
    root = trials / "Runs" / name
    end = read(root/"Finished.json")
    folder = root / end["run"]
    assert folder.resolve().parent == root.resolve()
    gate = end["gate"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["accepted_channels_finite"] and gate["time_monotonic"] and end["signed"]["peak_matches"] == 375
    assert sha(root/"Identity.json") == end["identity_sha256"] and read(root/"Identity.json")["job"] == job
    assert sha(folder/"Completed.json") == end["completed_sha256"]
    plan = job["plan"]
    axis = plan["orientation"]
    data = folder/"NONLINEAR_RC"/axis
    assert sha(data/"Member_History.f32") == end["member_sha256"]
    audit = trials/"CompletedAudits"/name/"Summary.csv"
    a, = rows(audit)
    assert a["run"] == folder.name and a["model_sha256"] == job["model_sha256"]
    assert a["status"] == "INVENTORY CHECKED" and int(a["accepted_states"]) == gate["accepted_states"]
    assert int(a["sampled_plate_channels"]) == 6 and int(a["fvd"]) == 0 and int(a["brace"]) == 112
    assert float(a["tolerance"]) == 1e-7 and float(a["max_dt_s"]) <= .0025+1e-8
    design = folder / "Reinforcement_Design.json"
    model = data.parent/"isolated_model"/rt.MODEL
    assert sha(model) == job["model_sha256"]
    assert sha(design) == read(data/"Designed_Reinforcement_In_Model.json")["design_sha256"]
    d = read(design)
    assert d["model_sha256"] == job["model_sha256"] and d["mechanical_frame_sha256"] == job["frame_sha256"]
    assert d["plate_schedule_mm"] == job["plate_schedule_mm"] == [55]*5+[36]*20
    assert len(d["walls"]) == 225 and all(w["thickness_mm"] == 600 and
        w["net_mm"] == 600-w["plate_mm"] and w["plate_mm"] == (55 if w["z_m"] < 20 else 36)
        for w in d["walls"])
    dims,limits = sections(d)
    with patch.object(rt, "payload", return_value=read(model)):
        run = result_book.load_run(folder)
        angles = rd.wall_shear_angles(run,rd.wall_shells(run))
    common = dict(layout="M5",earthquake=plan["event"],direction=axis,part=plan["peak_part"],
                  source=name,model_sha256=job["model_sha256"],run=folder.name,method="NLTHA",state="ULS")
    values = {}
    def add(key, storey, obj, demand, limit, note="", when="", spec=None, clock="Member_History.f32"):
        s = spec or rd.CHECKS[key]
        x, cap = float(demand), float(limit)
        assert x >= 0 and cap > 0 and math.isfinite(x) and math.isfinite(cap)
        ratio = x/cap
        values.setdefault(key,[]).append(dict(common,key=key,member=NAMES[s.member],check=s.title,
            role="Comparison" if s.side else "Screen",status=("REVIEW" if s.side else "OVER") if ratio>1 else "WITHIN",
            ratio=ratio,demand=x,capacity=cap,unit=s.unit,storey=storey,object=obj,remark=note,
            time_s=when,time_source=clock if when!="" else "",basis=s.basis))
    for direction, vec in run["drift"].items():
        for i,v in enumerate(vec,1):
            add("drift",i,direction,v,.025)
    frame = {}
    for r in run["states"]:
        tag = int(r["element"])
        kind = r["category"].lower()
        ident = f"{r['member']} / {tag}"
        level = r["storey"]
        if r["core_ratio"] and kind == "wall":
            add("wall_core",level,ident,r["core_ratio"],1., "Confined boundary panels")
        if tag in dims:
            assert tag not in frame and (kind.upper(),str(r["member"])) == dims[tag][:2]
            frame[tag] = r
            add(kind+"_shear",level,ident,r["shear_kN"],limits[tag],
                "Envelope. Matched cage shear with weaker face, 4 MPa ceiling and no axial enhancement.")
            if r["yield_ratio"]:
                add(kind+"_yield",level,ident,r["yield_ratio"],1.,spec=rd.Check(
                    kind.capitalize()+"s","Bar yield reference","ratio","Peak strain divided by yield strain",True))
    assert frame.keys() == dims.keys()
    # The frame's saved core_ratio is a bar compression proxy. Read confined
    # concrete directly, matching all ends, section limits and material states.
    from components.nonlinear_time_history.full_recorders import read_peaks
    model_sections = read(data/"Designed_Reinforcement_In_Model.json")
    layouts = {r["section_tag"]: r for r in model_sections["layouts"] if "section_tag" in r}
    states = {int(r["element"]):r for r in rows(data/"Material_States.csv")}
    core = {}
    for group in run["index"]["native"]:
        filename = group["file"]
        if not filename.startswith(("Beam_Peak_Core_", "Column_Peak_Core_")):
            continue
        record, bound = read_peaks(data,filename)
        assert record["channels"][1] == "core_strain"
        for tag,v in zip(record["tags"],bound[0,:,1],strict=True):
            assert math.isfinite(v)
            core[tag] = max(core.get(tag,0.),-float(v))
    assert core.keys() == dims.keys()
    for tag,v in core.items():
        r = frame[tag]
        kind = r["category"].lower()
        section = layouts[model_sections["frame_section"][str(tag-run["index"]["frame_tag_base"])]]
        assert math.isclose(float(r["core_strain_limit"]),section["eps_cu"],rel_tol=1e-5)
        assert (v>=section["eps_cu"]) == (states[tag]["state"]=="CORE_CRUSHED")
        uid = f"{r['member']} / {tag}"
        add(kind+"_core",r["storey"],uid,v,section["eps_cu"],states[tag]["state"],
            spec=rd.Check(kind.capitalize()+"s","Confined core strain","strain",
                          "Native concrete compression envelope divided by the matched section strain limit"))
        cover = states[tag]["cover_compression_strain"]
        if cover:
            add(kind+"_cover",r["storey"],uid,abs(float(cover)),abs(section["eps_cover_lost"]),
                states[tag]["state"],spec=rd.Check(kind.capitalize()+"s","Cover loss reference","strain",
                    "Material-state envelope divided by the unconfined cover strain limit",True))
    for r in rt._frames(run,"COLUMN").rows:
        kind,member,b,h,fc,_ = dims[r["element"]]
        add("column_axial",r["storey"],member,r["compression_kN"],.40*fc*b*h/1000,"Biaxial interaction remains separate.")
    names,ch,series = run["members"].group("BEAM")
    tags, = [g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM"]
    assert len(set(tags)) == len(tags) == 3300 and len(set(names)) == 750
    for i,(tag,member) in enumerate(zip(tags,names,strict=True)):
        kind,uid,b,h,fc,zone = dims[tag]
        assert kind == "BEAM" and uid == str(member)
        vy,vz,torque = (np.asarray(series[:,i,ch.index(k)],float) for k in ("VY","VZ","T"))
        shear = np.hypot(vy,vz)
        cap = rd.cracking_torque(b,h,fc)
        for raw in (False,True):
            equiv = shear + 1600*(abs(torque) if raw else np.minimum(abs(torque),cap))/b
            j = int(np.argmax(equiv))
            note = f"{zone} {b:g} × {h:g} mm. Simultaneous sampled V {shear[j]:.3f} kN, T {torque[j]:.3f} kNm. Cracking torque {cap:.3f} kNm."
            add("beam_uncapped" if raw else "beam_shear_torsion",frame[tag]["storey"],f"{uid} / {tag}",
                equiv[j],limits[tag],note,plan["start_s"]+float(run["members"].time[j]),
                rd.Check("Beams","Uncapped torque sensitivity","kN","Full sampled torque in equivalent shear",True) if raw else None)

    for storey,pier,angle in angles:
        add("wall_shear_angle",storey,pier,angle,rd.SHEAR_ANGLE,"Area-weighted element envelope")
    bars,struts = rd.wall_shear_strains(run)
    for key,rows0,limit in (("wall_shear_bars",bars,rd.yield_strain(d)),
                            ("wall_shear_struts",struts,rd.CRUSHING_STRAIN)):
        for level,member,v in rows0:
            add(key,level,member,v,limit)
    walls = rt._walls(run)
    for entry in rd.aci_strains(walls.rows):
        add(*entry)
    coupling = rt._coupling(run).rows
    assert len(coupling) == len({r["beam"] for r in coupling}) == 100
    header_map = out/"Study42/Adapter/L5R40/HeaderMap.csv"
    assert sha(header_map) == read(header_map.with_name("Verified.json"))["sha256"]["HeaderMap.csv"]
    headers = {r["object"]:r for r in rows(header_map)}
    for r in coupling:
        ref = headers[str(r["beam"])]
        assert math.isclose(float(ref["hinge_nominal_kN"]),r["capacity_kN"],rel_tol=2e-5)
        add("coupling_design_ref",r["storey"],r["beam"],r["shear_kN"],ref["design_strength_kN"],
            ref["opening"],spec=rd.Check("Coupling beams","Diagonal shear reference","kN",
            "Hinge shear divided by matched diagonal design strength. Check hinge rotation independently.",True))
        add("coupling_shear",r["storey"],r["beam"],r["shear_kN"],r["capacity_kN"],
            "Hinge yield reference. Rotation governs strength loss.")
        add("coupling_turn",r["storey"],r["beam"],r["rotation_mrad"],r["plateau_mrad"],r["state"])
    braces = rt._braces(run).rows
    assert len(braces) == len({b["brace"] for b in braces}) == 112
    legs = {str(b["source"]):b for b in read(data/rt.BRACES)["braces"]}
    envelopes = {b["member"]:b for b in rows(data/"Brace_Envelopes.csv")}
    for b in legs.values():
        assert b["chs_basis"] == "CHS_IS800_PIN_V1" and b["E_MPa"] == 200000
        assert math.isclose(b["effective_length_m"],4.841487374764079,rel_tol=1e-6)
    for entry in rd.brace_deformations(run,braces):
        add(*entry)
    for r in braces:
        name0 = r["brace"]
        for side,cap,peak in [("tension","yield_kN","N_max_time_s"),("compression","buckling_kN","N_min_time_s")]:
            v = r[side+"_kN"]
            ref = legs[name0]["design_"+side+"_kN"]
            t = plan["start_s"]+float(envelopes[name0][peak]) if v>0 else ""
            add("brace_"+side,r["storey"],name0,v,r[cap],"Nominal model reference",t,clock="Brace_Envelopes.csv")
            add("brace_design_"+side,r["storey"],name0,v,ref,"CHS 406.4 × 20 mm, 200 GPa, pinned",t,
                rd.Check("Braces","Design "+side+" reference","kN",
                "Recorded axial demand versus IS 800 design reference. Inelastic deformation is screened separately.",True),
                clock="Brace_Envelopes.csv")
    assert not read(folder/"Inputs.json")["devices"]
    expected = dict(drift=50,column_shear=450,column_core=450,column_axial=450,column_yield=450,
        beam_cover=3300,column_cover=450,
        beam_shear=3300,beam_shear_torsion=3300,beam_core=3300,beam_yield=3300,beam_uncapped=3300,
        coupling_shear=100,coupling_turn=100,coupling_design_ref=100,brace_shortening=112,brace_extension=112,
        brace_design_tension=112,brace_design_compression=112,
        brace_fracture=112,brace_tension=112,brace_compression=112,wall_shear_angle=225,
        wall_shear_bars=3200,wall_shear_struts=3200,wall_aci_concrete=3200,wall_aci_bars=3200)
    inventory, summary = [], []
    missing = {}
    for key,count in expected.items():
        if len(values.get(key,[])) != count:
            missing[key] = f"{len(values.get(key,[]))} of {count} expected rows."
    for key,batch in values.items():
        peak = max(batch,key=lambda r:r["ratio"])
        summary.append(peak)
        over = [v for v in batch if v["ratio"]>1]
        inventory.append(dict(key=key,member=peak["member"],role=peak["role"],entries=len(batch),
            expected=expected.get(key,""),above_one=len(over),distinct_above=len({(r["storey"],str(r["object"]).split(" / ")[0]) for r in over}),
            peak=peak["ratio"],storey=peak["storey"],object=peak["object"],status=peak["status"]))
    for key,note in missing.items():
        s = rd.CHECKS.get(key)
        summary.append(dict(common,member=NAMES[s.member] if s else key.split("_")[0].title(),
            key=key+"_coverage",check=key,role="Coverage",status="NO DATA",remark=note))
    for key,member,note in [
            ("damper_absent","FVD","No FVD in M5."),
            ("plate_stream","Steel plate","Separate signed cut analysis at all accepted states."),
            ("wall_stream","Shear wall","Net concrete and total shear assessed separately with signed cuts.")]:
        summary.append(dict(common,member=member,key=key,check=note,role="Coverage",
                            status="N/A" if key=="damper_absent" else "SEPARATE",remark=note))
    checks = [r for batch in values.values() for r in batch]
    sources = [matrix,header_map,root/"Finished.json",root/"Identity.json",folder/"Inputs.json",folder/"Completed.json",
               audit,audit.with_name("Coverage.csv"),model,design,Path(__file__),Path(rd.__file__),
               Path(rt.__file__),Path(rc.__file__),Path(result_book.__file__)]
    sources += sorted(f for f in data.iterdir() if f.is_file() and (f.name.endswith((".csv",".json",".f32",".out"))))
    evidence = [dict(path=f.relative_to(repo.parent).as_posix(),bytes=f.stat().st_size,sha256=sha(f)) for f in sources]
    assert not dest.exists()
    dest.mkdir()
    save(dest/"Governing.csv",summary,FIELDS)
    save(dest/"Inventory.csv",inventory)
    save(dest/"Details.csv.gz",checks,FIELDS)
    save(dest/"Sources.csv",evidence)
    print(name,len(checks),Counter(r["status"] for r in summary),missing)
    for r in summary:
        if r["status"] in ("OVER","REVIEW"):
            print(r["key"],r["ratio"],r["storey"],r["object"])

if __name__ == "__main__":
    main(sys.argv[1])

