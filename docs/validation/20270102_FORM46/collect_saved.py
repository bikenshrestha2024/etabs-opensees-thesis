"""Collect closed Trial 3 histories only. [REF docs/validation/20270102_FORM46/README.md]"""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FIN = HERE.parent / "20261231_FINAL_RUNS"
sys.path[:0] = [str(HERE.parents[2]), str(FIN)]
import numpy as np
import saved_evidence as saved
from components.ui import size_results as sizes


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def earlier(root, target):
    """Extend the 33 published pages with the original seven signed streams."""
    data = sizes.read(sizes.FOLDER)
    check = {r["run"]:r for r in data["Response"]}
    output = {}
    for folder in sorted((root / "Critical/Runs").glob("OutriggerBeamsT3_M*")):
        name = folder.name
        require(name in check and name not in output, name)
        run = folder / name.removeprefix("OutriggerBeamsT3_")
        end = read(folder / "Finished.json")
        member = run / "NONLINEAR_RC/XY/Member_History.f32"
        require(saved._digest(member) == end["member_sha256"], "history")
        walls, beams = [], []
        saved._wall_evidence(run, [], walls)
        saved._other_evidence(run, [], beams)
        require(len(walls) == 225 and len(beams) == 100, "initial members")
        output[name] = {"walls": [dict(run=name, **row) for row in walls], "beams": beams,
                        "cuts":end["cuts"]["data_sha256"], "members":end["member_sha256"],
                        "identity":end["identity_sha256"]}
        print(name, len(walls), len(beams), flush=True)
    require(len(output) == 7, "initial set")
    write(target, output)


def write(target, data):
    raw = json.dumps(data, separators=(",", ":"), sort_keys=False, allow_nan=False).encode()
    with target.open("wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as w:
        w.write(raw)


def modal_and_sections(place, model_sha):
    """Recover assigned core laws and the dominant translational mass increments."""
    modal = read(place/"Nonlinear_Initial_Modal_Audit.json")
    summary = read(place/"Case_Summary.json")
    assigned = read(place/"Designed_Reinforcement_In_Model.json")
    region = read(place/"Rayleigh_Damping_Assignment.json")
    require(summary["model_sha256"] == model_sha == modal["model_sha256"] and summary["limit_state"]=="ULS", "model")
    modes = []
    for a in "XY":
        mass = np.array(modal[f"cumulative_{a}_percent"])
        i = int(np.diff(mass, prepend=0).argmax())
        dm = mass[i] - (mass[i-1] if i else 0.)
        require(np.all(np.diff(mass)>=-1.e-6) and dm > 0 and mass[-1]>=90, "mass progression")
        modes.append([a,i+1,modal["periods_s"][i],float(dm),modal[f"Tn90_{a}_mode"],modal[f"Tn90_{a}_mass_percent"]])
    sections = []
    require(assigned["steel_fy_MPa"] == 550 and assigned["wall_shells"] == assigned["wall_shells_with_steel_plate"], "steel")
    for d in assigned["layouts"]:
        k = d["kind"]
        if k in ("BEAM","COLUMN"):
            require(d["core_confined"] and d["core_law"][0]=="Concrete04" and d["cover_law"][0]=="Concrete01"
                    and d["fck_MPa"]==45 and d["fco_MPa"]==36 and d["cover_law"][1]==-36000
                    and math.isclose(d["fcc_MPa"],-d["core_law"][1]/1000)
                    and math.isclose(d["eps_cc"],-d["core_law"][2]) and math.isclose(d["eps_cu"],-d["core_law"][3]),"frame law")
        else:
            require(k in ("WALL_WEB","WALL_END_ZONE"),"wall assignment")
        sections.append([k,d.get("section_tag",d.get("panel_tag")),d.get("fcc_MPa"),d.get("eps_cc"),
                         d.get("eps_cu"),d.get("eps_c0"),d.get("eps_cover_lost"),d.get("spacing_mm")])
    return dict(modes=modes, sections=sections, alpha=region["alphaM_per_s"],beta=region["betaKcomm_s"],
                excluded=region["excluded_element_count"], damping_method=region["method"],
                min_damping=min(summary["initial_damping_ratios"]),max_damping=max(summary["initial_damping_ratios"]),
                axial_ratio=read(place/"Nonlinear_Member_Inventory.json")["beam_axial"]["ratio"])



def installed(root, folder, bar_label):
    """Verify the distinguishing four-leg, six-leg, line and paired schedules against installed files."""
    from components.nbc105 import member_details as md
    latest = bar_label in ("new", "paired")
    place, name = {"new": ("Line_Bars", "latest"), "paired": ("Pair_Bars", "paired")}.get(bar_label, ("", "earlier"))
    queue = root/"Nonlinear_M0_M6"
    setup = queue/place
    tables = md.SCHEDULES[name]
    layout = read(folder/"Inputs.json")["layout"]
    candidate = setup/"Bars"/layout/"Reinforcement_Design.json"
    control = read(candidate)
    actual = read(folder/"Reinforcement_Design.json")
    fields = ("kind","member","zone","matched_id")
    frame = [dict(indices=json.loads(r["indices"]), **{k:r[k] for k in fields}) for r in rows(tables/"Map.csv")]
    sections = {r["id"]:r for r in rows(tables/"Sections.csv")}
    walls = read(tables/"WallAndHeader.json")
    require(frame==control["frame_map"] and sections==control["sections"],"prepared frame tables")
    require(actual["walls"]==control["walls"] and
            actual["coupling_beams"]==control["coupling_beams"]==walls["coupling_beams"] and
            all((a|b)==a and a["net_mm"]+a["plate_mm"]==600 and a["plate_mm"]==(55 if b["z_m"]<20 else 36)
                for a,b in zip(control["walls"],walls["walls"],strict=True)), "prepared wall and opening tables")
    actual_sha = saved._digest(folder/"Reinforcement_Design.json")
    prior = []
    if actual_sha != saved._digest(candidate):
        require(not latest and folder.parents[2]==root/"Critical","unrecognized schedule")
        for a,b in zip(actual["frame_map"],frame,strict=True):
            if a==b:
                require(actual["sections"][a["matched_id"]]==sections[b["matched_id"]],"changed section")
                continue
            x,y=actual["sections"][a["matched_id"]],sections[b["matched_id"]]
            require(dict(a,matched_id=b["matched_id"])==b and a["kind"]=="BEAM" and
                    float(x["link_mm"])==16 and int(x["legs_y"])==4 and int(y["legs_y"])==6 and
                    dict(x,id=y["id"],legs_y=y["legs_y"])==y, "unexpected earlier change")
            prior.append([a["member"],a["zone"],a["matched_id"]])
        require(len(prior)==84, "unrecognized critical layout")
    return dict(version="Original · four legs" if prior else {"new":"Latest · line bars","paired":"Paired · door bars"}.get(bar_label,"Earlier · six legs"),
                original_zones=prior, installed_sha=actual_sha, table_sha=actual["table_digest_sha256"])


def checks(root, response, manifest):
    """Recover independently recorded values. Reject incomplete or cross-run joins."""
    name = response["run"]
    path = root / "Runs" / name
    folder = path / name.removeprefix("OutriggerBeamsT3_")
    place = folder / "NONLINEAR_RC" / response["direction"]
    end = read(path / "Finished.json")
    identity = read(path / "Identity.json")
    job = identity["job"]
    plan = job["plan"]
    gate = end["gate"]
    received = read(folder / "Inputs.json")
    cfg = identity["config"]
    def get(file):
        return read(place / (file + ".json"))
    summary = get("Case_Summary")
    require(job["id"] == name == identity["binding"]["job"] and job["layout"] == response["layout"]
            and job["model_sha256"] == summary["model_sha256"] == received["model_sha256"]
            and saved._digest(path / "Identity.json") == end["identity_sha256"] == manifest["identity"]
            and saved._digest(folder / "Inputs.json") == identity["binding"]["inputs_sha256"]
            and saved._digest(folder / "Completed.json") == end["completed_sha256"]
            and manifest["cuts"] == end["cuts"]["data_sha256"] and manifest["members"] == end["member_sha256"]
            and plan["event"] == response["event"] and plan["orientation"] == response["direction"]
            and str(plan["peak_part"]) == response["part"] and plan["peak_window"] and not gate["full_record_completed"]
            and plan["start_s"] == float(response["start_s"]) and plan["duration_s"] == float(response["length_s"])
            and math.isclose(plan["duration_s"], gate["achieved_time_s"]), name + " identity")
    design = read(folder / "Reinforcement_Design.json")
    require(saved._digest(folder / "Reinforcement_Design.json") == cfg["expected_reinforcement_sha256"]
            and design["steel_fy_MPa"] == 550 and all(w["fck_MPa"] == 45 for w in design["walls"]), "bars")
    hoops = {c["beam"]: c["diagonal_hoops_mm"] for c in design["coupling_beams"]}
    modal = get("Nonlinear_Initial_Modal_Audit")
    step = get("NLTHA_Resolved_Integration_Step")
    motion = get("OpenSees_Bidirectional_Input_Commands")
    support = get("NLTHA_Active_Foundation_Supports")
    inventory = get("Nonlinear_Member_Inventory")
    pairs = "AB" if plan["orientation"] == "XY" else "BA"
    records = received["records"]
    commands = motion["commands"]
    axis_ok = (motion["simultaneous_two_horizontal_inputs"] and len(commands) == len(records) == 2
               and all(c["global_axis"] == a and c["dof"] == i+1 and c["source_component"] == pairs[i] == h["component"]
                       and c["path_dt_s"] == h["dt"] and h["source_sha256"] == job["source_"+a.lower()+"_sha256"]
                       and math.isclose(c["path_factor_m_s2"], 9.81 * plan["scale"])
                       for i,(a,c,h) in enumerate(zip("XY", commands, records))))
    require(modal["model_sha256"] == job["model_sha256"] and modal["ninety_percent_both_axes"], "modal")
    bound = min(.01, *(r["dt"] for r in records), modal["model_period_T1_s"]/100, modal["Tn90_X_s"], modal["Tn90_Y_s"])
    require(math.isclose(bound, step["modal_bound_s"]), "step bound")
    states = gate["accepted_states"]
    require(states == end["cuts"]["states"] and gate["accepted_channels_finite"] and gate["time_monotonic"], "clock")
    energy = get("Energy_Balance")
    final = energy["final"]
    balance = final["input_kJ"] + final["gravity_work_kJ"] - sum(final[k+"_kJ"] for k in
                                                               ("kinetic","rayleigh","strain_hysteretic","device"))
    require(math.isclose(final["time_s"],plan["duration_s"]) and math.isclose(balance,final["error_kJ"],abs_tol=.001),
            "energy sum")
    conf = (plan["beam_core"] == plan["column_core"] == "CONFINED" and plan["wall_boundaries"] == "ALL_ENDS"
            and get("Material_Model_Binding")["source_model_sha256"] == job["model_sha256"]
            and inventory["status"] == "ALL_NONLINEAR_AND_CONFINED" and not inventory["problems"])
    result = dict(steps=states-1, max_dt=gate["max_accepted_step_s"], bound=bound, axis=axis_ok, ratio=plan["scale"],
                  record_dt=min(r["dt"] for r in records), record_s=gate["full_record_duration_s"],
                  directional=step["directional_T1_verified"], T1=modal["model_period_T1_s"],
                  X90=modal["Tn90_X_s"], Y90=modal["Tn90_Y_s"], support=support["active_count"],
                  core=conf, damping=summary["inherent_damping_ratio"], region=summary["rayleigh_scope"],
                  tolerance=summary["convergence_tolerance"], relaxed=cfg["final_relaxed_tolerance"],
                  retries=len(rows(place / "Rejected_Steps.csv")), error=energy["max_relative_error"],
                  energy_limit=energy["tolerance"], energy=final, hoops=hoops)
    result.update(modal_and_sections(place, job["model_sha256"]))
    result.update(installed(root.parent,folder,response["bars"]))
    members = rows(place / "Member_States.csv")
    materials = rows(place / "Material_States.csv")
    result["frames"] = []
    for kind in ("BEAM","COLUMN","WALL"):
        part = [r for r in members if r["category"] == kind]
        require(len(part)==len({r["element"] for r in part}) and part, "unique member states")
        def high(k):
            it = [r for r in part if r[k]]
            if not it:
                return None, None
            top = max(it,key=lambda r: abs(float(r[k])))
            return abs(float(top[k])), top["member"] + " / S" + top["storey"]
        cover = [m for m in materials if m["category"] == kind and m["cover_compression_strain"]]
        if kind != "WALL":
            require(len(cover) == len(part), "cover count")
        peak = min(cover,key=lambda r:float(r["cover_compression_strain"])) if cover and kind != "WALL" else None
        result["frames"].append(dict(kind=kind, count=len(part), rotation=high("plastic_rotation_rad"),
                core=high("core_ratio"), bars=high("yield_ratio"), yielded=sum(float(r["yield_ratio"] or 0)>1 for r in part),
                lost=sum(bool(m["COVER_LOST_s"]) for m in cover) if peak else None,
                strain=-float(peak["cover_compression_strain"]) if peak else None, member=peak["member"] if peak else None))
    drifts = rows(place / f'Floor_Edge_Drift_EXPLORATORY_{plan["orientation"]}_V132.csv')
    for a in "XY":
        peak = max(float(r["design_drift_ratio"]) for r in drifts if r["axis"]==a)
        require(abs(100*peak-float(response[f"drift_{a}_percent"])) < .00006, "drift")
        result[a] = peak
    with (place/"Building_Nonlinear_history.csv").open(encoding="utf-8-sig") as stream:
        labels = next(csv.reader(stream))
        acc = [labels.index(f"Storey_{i}_U{a}_absolute_accel_m_s2") for a in "XY" for i in range(1,26)]
        twist = [labels.index(f"Storey_{i}_RZ_rad") for i in range(1,26)]
        history = np.loadtxt(stream,delimiter=",",usecols=[0,*acc,*twist])
    require(len(history)==states and np.isfinite(history).all() and np.all(np.diff(history[:,0])>0)
            and math.isclose(history[-1,0], plan["duration_s"]), "building clock")
    for j,k in enumerate(("ax","ay","twist")):
        series = np.abs(history[:,1+25*j:26+25*j])
        ti,si = np.unravel_index(series.argmax(),series.shape)
        result[k] = [float(series[ti,si]) * (1000 if j==2 else 1/9.81),int(si)+1,float(history[ti,0])]
    result["devices"] = []
    if (place/"Device_Demand_Summary.csv").is_file():
        for device in rows(place/"Device_Demand_Summary.csv"):
            require(device["device_kind"]=="FVD" and int(device["samples"])==states and plan["cd"]==5200 and
                    plan["alpha"]==.4 and plan["cd_factor"]==1., "FVD history")
            result["devices"].append([device["source_frame"],*[float(device[f]) for f in
                ("peak_force_kN","peak_velocity_m_s","peak_displacement_m","maxwell_dashpot_energy_estimate_kNm",
                 "maxwell_spring_energy_change_kNm","maxwell_energy_residual_kNm")]])
    brace_path = place/"Brace_History.csv"
    result["braces"] = []
    if brace_path.is_file() and brace_path.stat().st_size:
        items = get("Buckling_Braces")["braces"]
        with brace_path.open(encoding="utf-8-sig") as stream:
            fields = next(csv.reader(stream))
            values = np.loadtxt(stream,delimiter=",")
        require(len(values) == states and np.allclose(values[:,0],history[:,0]) and np.isfinite(values).all(), "brace clock")
        for br in items:
            member = str(br["source"])
            f = values[:,fields.index(f"B{member}_N_kN")]
            ext = values[:,fields.index(f"B{member}_extension_m")] * 1000
            lim = saved.deformation_limits(br)
            result["braces"].append([member,float(f.max()),float(-f.min()),float(ext.max()),float(-ext.min()),
                                      *[lim[k] for k in ("yield_mm","extension_mm","buckling_mm","shortening_mm")]])
    return result


def collect(root, prior, target):
    original = json.loads(gzip.decompress((target/"Original.json.gz").read_bytes()))
    all_runs = read(prior / "Manifest.json")["runs"]
    require(not set(original) & set(all_runs), "duplicate")
    data = sizes.read(sizes.FOLDER)
    out = {}
    for r in data["Response"]:
        n = r["run"]
        print(n,flush=True)
        old = n in original
        out[n] = checks(root/("Critical" if old else "Nonlinear_M0_M6"), r, original[n] if old else all_runs[n])
    require(len(out) == len(original)+len(all_runs) == len(data["Response"]), "run set")
    write(target/"Saved.json.gz", out)
    from components.ui.acceptance46 import _hash
    from components.ui.run_checks import _verified
    info = {"files":{name:saved._digest(target/name) for name in ("Original.json.gz","Saved.json.gz")},
            "summary":_hash({k:data[k] for k in ("Response","Checks","Dampers")}),
            **{name:_hash(_verified(name+".csv", prior)) for name in ("Coupling","Piers")}}
    (target/"Manifest.json").write_text(json.dumps(info,indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--prior",type=Path,default=FIN/"Evidence")
    args=parser.parse_args()
    args.target.mkdir(exist_ok=True,parents=True)
    earlier(args.root,args.target/"Original.json.gz")
    collect(args.root,args.prior,args.target)
