"""Independent native recorder verification for closed windows. [REF docs/source/docs/validation/20270102_FORM46/native54.py.md]"""
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sys

import numpy as np


def require(test, label):
    if not test:
        raise ValueError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def envelope(raw, count, channels):
    """Read native minimum, maximum and absolute envelope rows independently."""
    arr = np.loadtxt(io.BytesIO(raw), ndmin=2)
    require(arr.shape == (3, count * channels) and np.isfinite(arr).all(), "Invalid envelope")
    require(np.all(arr[0] <= arr[1]) and np.allclose(arr[2], np.maximum(-arr[0], arr[1]),
                                                   rtol=2e-5, atol=1e-12), "Inconsistent extrema")
    return arr.reshape(3, count, channels)


def panel_tags(shell, count, design, mapping):
    """Resolve each actual local panel before comparing any strain."""
    entry = mapping["mapped_panels"].get(shell)
    require(mapping["unlisted_policy"] == "UNCONFINED_WEB", "Unknown web policy")
    regions = entry["regions"] if entry is not None else ["WEB"] * count
    require(len(regions) == count and set(regions) <= {"WEB", "BOUNDARY"}, "Unknown panel region")
    web, end = design["wall_panels_by_shell"][shell]
    tags = [end if name == "BOUNDARY" else web for name in regions]
    require([tags[0],tags[-1]] == design["wall_edge_panels_by_shell"][shell], "Panel edge conflict")
    return tags


def scan(top, response):
    """Use individual closed receipts only. No solver calls, replay, or writes under a job."""
    name = response["run"]
    short = name.removeprefix("OutriggerBeamsT3_")
    require(top.name == name and Path(name).name == name and response["direction"] in ("XY","YX"), "Run ID")
    folder = top / short
    place = folder / "NONLINEAR_RC" / response["direction"]
    sha = hashlib.sha256()

    def blob(path, expected=None):
        raw = path.read_bytes()
        code = digest(raw)
        require(not expected or code == expected, path.name + " mismatch")
        sha.update(path.name.encode() + b"\0" + bytes.fromhex(code))
        return raw

    def read(file):
        return json.loads(blob(place / file))

    def rows(file):
        return list(csv.DictReader(io.StringIO(blob(place / file).decode("utf-8-sig"))))

    finished = json.loads(blob(top / "Finished.json"))
    identity = json.loads(blob(top / "Identity.json", finished["identity_sha256"]))
    complete = json.loads(blob(folder / "Completed.json", finished["completed_sha256"]))
    inputs = json.loads(blob(folder / "Inputs.json", identity["binding"]["inputs_sha256"]))
    gate, job = finished["gate"], identity["job"]
    plan = job["plan"]
    require(finished["run"] == short and job["id"] == name == identity["binding"]["job"]
            and job["layout"] == response["layout"] and plan["orientation"] == response["direction"]
            and plan["event"] == response["event"] and plan["start_s"] == float(response["start_s"])
            and gate["time_monotonic"] and gate["accepted_channels_finite"]
            and abs(gate["achieved_time_s"] - plan["duration_s"]) < 1e-8
            and plan["duration_s"] == float(response["length_s"])
            and not gate["full_record_completed"] and finished["cuts"]["peak_matches"] == 375, "Closed window identity")
    idx = read("Full_Recorder_Index.json")
    design = read("Designed_Reinforcement_In_Model.json")
    bars = json.loads(blob(folder / "Reinforcement_Design.json", design["design_sha256"]))
    binding = read("Material_Model_Binding.json")
    mapping = json.loads(blob(place / "Research_Material_Assignment_V161.json",
                              binding["assignment_sha256"]))["wall_boundary_mapping"]
    summary = read("Case_Summary.json")
    require(job["model_sha256"] == complete["model_sha256"] == inputs["model_sha256"]
            == mapping["model_sha256"] == binding["source_model_sha256"] == bars["model_sha256"]
            == summary["model_sha256"] and idx["samples"] == gate["accepted_states"] == finished["cuts"]["states"]
            and abs(idx["through_s"]-gate["achieved_time_s"]) < 1e-7 and idx["status"]=="COMPLETE"
            and summary["convergence_tolerance"] == 1.e-7, "Model or clock mismatch")
    require(idx["frame_tag_base"] == 100001 and design["steel_fy_MPa"] == 550
            and bars["plate_schedule_mm"] == [55]*5+[36]*20 and plan["beam_core"] == plan["column_core"] == "CONFINED"
            and plan["wall_boundaries"] == "ALL_ENDS", "Incompatible layout")
    laws = {s.get("section_tag",s.get("panel_tag")): s for s in design["layouts"]}
    frames = {int(i)+idx["frame_tag_base"]: laws[v] for i,v in design["frame_section"].items()}
    sources = {i+idx["frame_tag_base"]: (r["member"], r["zone"], r["kind"])
               for r in bars["frame_map"] for i in r["indices"]}
    shells = {tag:k for k,tag in idx["wall_shell_tags"].items()}
    require(len(laws)==len(design["layouts"]) and len(frames)==3750 and sources.keys()==frames.keys()
            and len(shells)==3200 and set(shells.values())==set(design["wall_panels_by_shell"]), "Coverage")
    panel_map = {tag:panel_tags(k,5,design,mapping) for tag,k in shells.items()}
    mismatch = sum(v != group[-1 if n==4 else 0] for group in panel_map.values() for n,v in enumerate(group))
    peaks, counts, crossing = {}, defaultdict(int), defaultdict(set)
    frame = defaultdict(lambda: [0.,0.,0.,0.])
    seen = set()

    def record(label, demand, limit, member, tag, position, strength=None):
        require(math.isfinite(demand) and demand>=0 and limit>0, label)
        ratio = demand / limit
        counts[label] += 1
        if ratio>=1:
            crossing[label].add(str(member))
        if label not in peaks or ratio > peaks[label][0]:
            peaks[label] = [ratio, demand, limit, str(member), idx["storey_of"][str(tag)]+1, position, strength]
        return ratio

    for item in idx["native"]:
        file, req, tags = item["file"], item["request"], item["tags"]
        family = file.split("_")[0]
        is_frame = family in ("Beam","Column")
        fibre = is_frame and file.startswith((family+"_Peak_Core_",family+"_Peak_Cover_"))
        turn = is_frame and file == family+"_Peak_Plastic_Rotation.out"
        wall = file.startswith("Wall_Peak_") and "_Panel_Strain_" in file
        if not (fibre or turn or wall):
            continue
        require(Path(file).name == file and len(tags)==len(set(tags)), "Native metadata")
        a = envelope(blob(place / file), len(tags), 3 if wall else 6 if turn else 2)
        if wall:
            require(req[0]=="RCPanel" and req[2]=="panel_strain" and 1<=req[1]<=5
                    and item["channels"][1]=="strain_vertical" and set(tags)==set(shells), file)
            pos = req[1]-1
            require(("wall",pos) not in seen, "Duplicate panel")
            seen.add(("wall",pos))
            for tag, low in zip(tags,a[0,:,1],strict=True):
                law = laws[panel_map[tag][pos]]
                end = law["kind"]=="WALL_END_ZONE"
                require(law["kind"] in ("WALL_WEB","WALL_END_ZONE"), "Wrong law")
                label = "Boundary" if end else "Web"
                record(label, max(0.,-float(low)), law["eps_cu" if end else "eps_cover_lost"],
                       shells[tag],tag,f"Panel {pos+1}",law.get("fcc_MPa",36.))
            continue
        if fibre:
            kind, end, corner = file.split("_")[2:5]
            require(end in ("I","J") and req[:3]==["section",1 if end=="I" else 5,"fiber"]
                    and req[-1]=="stressStrain" and req[3:5]==[10*s for s in idx["fibre_corner_yz"][corner]]
                    and item["channels"][1]==kind.lower()+"_strain",file)
        else:
            require(req==["plasticRotation"] and item["channels"][1:5]==["theta_z_I","theta_z_J","theta_y_I","theta_y_J"],file)
        for j,(tag,source) in enumerate(zip(tags,item["source"],strict=True)):
            law = frames[tag]
            member,zone,category = sources[tag]
            require(source==member and category==family.upper()==law["kind"], "Source mismatch")
            key = (tag,kind,end,corner) if fibre else (tag,"turn")
            require(key not in seen, "Duplicate native frame")
            seen.add(key)
            result = frame[(family,member)]
            if fibre:
                core = kind=="Core"
                limit = law["eps_cu" if core else "eps_cover_lost"]
                require(req[-2]==law[kind.lower()+"_material_tag"] and law["core_confined"]
                        and law["fck_MPa"]==45 and law["fco_MPa"]==36 and law["eps_cc"] < law["eps_cu"]
                        and law["core_law"][0]=="Concrete04" and law["cover_law"][0]=="Concrete01"
                        and math.isclose(limit,-law["core_law"][3] if core else -law["cover_law"][4]),file)
                ratio = record(family+" "+kind.lower(),max(0.,-float(a[0,j,1])),limit,member,tag,
                               f"{zone} / {end} / {corner}",law["fcc_MPa"] if core else 36.)
                result[int(not core)] = max(result[int(not core)],ratio)
            else:
                zi,zj,yi,yj = map(float,a[2,j,1:5])
                lower = max(yi,yj) if family=="Beam" else max(yi,yj,zi,zj)
                upper = lower if family=="Beam" else max(math.hypot(zi,yi), math.hypot(zj,yj))
                result[2],result[3] = max(result[2],lower*1000),max(result[3],upper*1000)
    require(len(seen)==3750*17+5 and len(frame)==1200 and counts["Beam core"]==26400
            and counts["Column core"]==3600 and counts["Boundary"]+counts["Web"]==16000, "Missing recorder")
    for (family,member),values in frame.items():
        require(all(math.isfinite(x) for x in values), "Frame value")
    return dict(run=name, design=design["design_sha256"], table=bars["table_digest_sha256"],
                states=idx["samples"], identity=finished["identity_sha256"], model=job["model_sha256"],
                mismatches=mismatch, peaks=peaks, counts=dict(counts), crossed={k:sorted(v) for k,v in crossing.items()},
                frames=[[f,m,*v] for (f,m),v in sorted(frame.items())],
                other=additional(place, rows, read, idx, plan, inputs), sha=sha.hexdigest())


def additional(place, rows, read, idx, plan, inputs):
    """Supplement the strain evidence with component envelopes for the same interval."""
    hinges = rows("Coupling_Beam_Checks.csv")
    require(len(hinges)==100 and {x["beam"] for x in hinges}==set(idx["coupling_hinges"]), "Hinge IDs")
    rotations = []
    for r in hinges:
        turn, onset, tail = [float(r[k]) for k in ("hinge_rotation_rad","plateau_rad","strength_loss_rad")]
        require(0 < onset < tail and math.isfinite(turn) and turn>=0, "Hinge rotation")
        rotations.append([turn/onset, r["beam"],r["storey"],turn*1000,onset*1000,tail*1000])
    braces = []
    if (place/"Buckling_Braces.json").is_file():
        props = {str(p["source"]):p for p in read("Buckling_Braces.json")["braces"]}
        for row in rows("Brace_Envelopes.csv") if props else []:
            p = props.pop(row["member"])
            require(p["round"] and math.isclose(p["width_m"],.4064) and math.isclose(p["wall_m"],.020), "Tube")
            # Kumar and Sahoo, DOI 10.1016/j.tws.2018.06.005. Extrapolation for this KL/r.
            ref = p["length_m"] * 1000 * .0871 * math.exp(-.05*p["width_m"]/p["wall_m"])
            travel = 1000*(max(0.,float(row["extension_max_m"]))+max(0.,-float(row["extension_min_m"])))
            braces.append([travel/ref, row["member"], travel, ref, p["slenderness"],
                           max(0.,float(row["N_max_kN"])),max(0.,-float(row["N_min_kN"]))])
        require(not props, "Missing brace")
    devices = []
    expected = {x["source_frame"]:x for x in inputs["devices"]}
    require(len(expected)==len(idx["devices"]), "Device count")
    for row in rows("Device_Demand_Summary.csv") if expected else []:
        f = row["source_frame"]
        d = expected.pop(f)
        p = d["parameters"]
        require(d["tag"] in idx["devices"] and int(row["samples"])==idx["samples"]
                and d["kind"]=="FVD" and p["Cd"]==5200 and p["alpha"]==.4 and p["K"]>0, "Device properties")
        force, terminal, velocity, work, error = (float(row[k]) for k in
            ("peak_force_kN","peak_displacement_m","peak_velocity_m_s","maxwell_dashpot_energy_estimate_kNm",
             "maxwell_energy_residual_kNm"))
        devices.append([f, force, terminal*1000, velocity, (force/p["Cd"])**(1/p["alpha"]),
                        (terminal+force/p["K"])*1000, work, abs(error)])
    require(not expected, "Missing device")
    energy = read("Energy_Balance.json")
    require(abs(energy["final"]["time_s"]-idx["through_s"])<1e-7, "Energy duration")
    return dict(hinge=max(rotations), loss=sum(x[0]>=1 for x in rotations),
                ranges=sorted({x[4] for x in rotations}), braces=braces, devices=devices,
                kinetic=energy["final"]["kinetic_kJ"], gravity=energy["final"]["gravity_work_kJ"],
                closure=energy["max_relative_error"]/energy["tolerance"])


def collect(root, output, responses):
    """Only read authorized finished windows. Keep the private cache outside the repository."""
    output.mkdir(exist_ok=True, parents=True)
    for r in responses:
        name = r["run"]
        require(name.startswith("OutriggerBeamsT3_M") and Path(name).name==name, "Unexpected run")
        top, = [root/d/"Runs"/name for d in ("Critical","Nonlinear_M0_M6") if (root/d/"Runs"/name/"Finished.json").is_file()]
        dest = output/(name+".json.gz")
        if dest.exists():
            previous = json.loads(gzip.decompress(dest.read_bytes()))
            require(previous["run"]==name and previous["identity"]==digest((top/"Identity.json").read_bytes()), "Stale cache")
            continue
        print(name,flush=True)
        record = scan(top,r)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(record,allow_nan=False,separators=(",",":")).encode(),mtime=0))
        tmp.replace(dest)


def transfers(root, cache, responses):
    """Extend the previous independent transfer review only for three new closed jobs."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"20261231_FINAL_RUNS"))
    import saved_evidence
    for row in responses:
        key = row["run"]
        if key.removeprefix("OutriggerBeamsT3_") not in (
                "M1_Hector-Mine_YX_ULS_2","M2_Hector-Mine_YX_ULS_2","M4_Hector-Mine_YX_ULS_1"):
            continue
        path = cache/(key+".transfer")
        if path.exists():
            continue
        folder = root/"Nonlinear_M0_M6"/"Runs"/key/key.removeprefix("OutriggerBeamsT3_")
        end = json.loads((folder.parent/"Finished.json").read_bytes())
        require(digest((folder.parent/"Identity.json").read_bytes())==end["identity_sha256"], "Transfer identity")
        with (folder/"NONLINEAR_RC"/row["direction"]/"Member_History.f32").open("rb") as f:
            require(hashlib.file_digest(f,"sha256").hexdigest()==end["member_sha256"], "Member file")
        walls, beams = [], []
        saved_evidence._wall_evidence(folder, [], walls)
        saved_evidence._other_evidence(folder, [], beams)
        require(len(walls)==225 and len(beams)==100,"Transfer coverage")
        path.write_text(json.dumps(dict(run=key,walls=walls,beams=beams,identity=end["identity_sha256"],
                                       members=end["member_sha256"],cuts=end["cuts"]["data_sha256"]),
                                   allow_nan=False),encoding="utf-8")
        print(key, len(walls), len(beams), flush=True)


def publish(cache, output, data):
    """Pack only compact numerical outputs for the reviewed run IDs."""
    from components.nbc105 import brace_end as be
    from components.ui.acceptance46 import _hash
    records = []
    for path in sorted(cache.glob("OutriggerBeamsT3_*.json.gz")):
        r = json.loads(gzip.decompress(path.read_bytes()))
        require(path.name == r["run"]+".json.gz", "Cache identity")
        records.append(r)
    ids = {r["run"] for r in records}
    require(len(records)==len(ids)==44, "Edition size")
    summary = {k:[r for r in data[k] if r["run"] in ids] for k in ("Response","Checks","Dampers")}
    require(len(summary["Response"])==44 and len(summary["Checks"])==1064, "Edition coverage")
    tube = (406.4,20.)
    connections = []

    def study(group, check, demand, capacity, unit, note):
        connections.append([group,check,demand,capacity,unit,note])

    for row in be.tube_end(tube)+be.wall_plates():
        plate = "pier" in row["check"] or "edge" in row["check"]
        study("Plate steel" if plate else "Tube steel",row["check"],row["demand"],row["strength"],row["unit"],
              row["rule"])
    pull, push = be.connection_force(tube), be.expected_compression(tube,3060.)
    for pitch in (125,120):
        for fraction in (1.,.3,0.):
            along, up = (v / math.hypot(3.,3.8) for v in (3.,3.8))
            force = ((pull+fraction*push)*along,(pull-fraction*push)*up)
            _, _, x, y = be.stud_forces(4000,800,pitch,force,force[0]*.575)
            study("Receiver study",f"{pitch} mm pitch, {len(x)*2} studs, {fraction:.0%} compression",
                  float(np.hypot(x,y).max()),be.stud.V,"kN",
                  f"Assumed 575 mm arm. Pull {pull:.1f} kN and push {push:.1f} kN before residual factor.")
    for thickness in (36,55):
        width = thickness*math.sqrt(5.34*math.pi**2*200000/(12*(1-.3**2)*.6*345))
        for pier in (2000,4000,6000):
            study("Buckling study",f"{thickness} mm plate, {pier} mm pier",pier,width,"mm",
                  "Ideal long strip with two simple support lines at outer edges. No intermediate restraint credited.")
    extra = [json.loads(p.read_bytes()) for p in sorted(cache.glob("*.transfer"))]
    require(len(extra)==len({r["run"] for r in extra})==3,"Additional transfer windows")
    obj = dict(summary=_hash(summary), records=records, connections=connections, transfers=extra)
    payload = json.dumps(obj, allow_nan=False, separators=(",",":")).encode()
    # No machine filenames or timestamps in the published gzip header.
    with io.BytesIO() as buffer:
        with gzip.GzipFile(filename="",mode="wb",mtime=0,fileobj=buffer) as f:
            f.write(payload)
        raw = buffer.getvalue()
        output.write_bytes(raw)
        print(len(raw), digest(raw))


if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from components.ui import size_results
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("cache",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    results = size_results.read(size_results.FOLDER)
    collect(args.root,args.cache,results["Response"])
    transfers(args.root,args.cache,results["Response"])
    publish(args.cache,args.output,results)
