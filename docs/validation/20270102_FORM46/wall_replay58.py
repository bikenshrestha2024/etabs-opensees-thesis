"""Recompute sampled pier envelopes without writing to the run. [REF docs/source/docs/validation/20270102_FORM46/wall_replay58.py.md]"""
import gzip
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE), str(HERE.parent/"20261231_FINAL_RUNS")]
from study55 import _read, _sha, _require
import real_sections
from components.ui import section58, size_results
from components.nonlinear_time_history import designed_reinforcement as model
from components.sections.column_confinement_option import resolve_ecu_coefficient

BASES = {"Expected":379.5, "Model":345., "Reduced":310.5}


def _scan(root, run, old, cache):
    top, = [root/s/"Runs"/run for s in ("Critical","Nonlinear_M0_M6") if (root/s/"Runs"/run/"Finished.json").is_file()]
    end = _read(top/"Finished.json")
    plan = _read(top/"Identity.json")["job"]
    _require(top.name==plan["id"] and end["identity_sha256"]==_sha(top/"Identity.json")
             and end["run"]==run.removeprefix("OutriggerBeamsT3_"), "identity")
    f = top/end["run"]
    design = _read(f/"Reinforcement_Design.json")
    d = f/"NONLINEAR_RC"/plan["plan"]["orientation"]
    _require(_sha(f/"Completed.json")==end["completed_sha256"] and design["model_sha256"]==plan["model_sha256"]
             and design["steel_fy_MPa"]==550 and _sha(f/"Reinforcement_Design.json")
             ==_read(d/"Designed_Reinforcement_In_Model.json")["design_sha256"], "design")
    idx = _read(d/"Member_History_Index.json")
    file = d/"Member_History.f32"
    _require(idx["data"]==file.name and idx["first_column"]=="time_s" and _sha(file)==end["member_sha256"], "history")
    raw = np.memmap(file,mode="r",dtype="<f4").reshape(-1,idx["columns"])
    clock = np.array(raw[:,0],dtype=float)
    _require(clock[0]==0 and np.all(np.diff(clock)>0) and abs(clock[-1]-end["gate"]["achieved_time_s"])<1e-5,"time")
    g, = [g for g in idx["groups"] if g["category"]=="PIER"]
    start = g["first"]+1
    count = len(g["channels"])
    _require(g["channels"][:3]==["V_kN","N_kN","M_kNm"] and len(set(g["members"]))==len(g["members"])==375,"pier")
    samples = np.array(raw[:, start:start+count*375].reshape(len(clock),375,count)[:,:,:3],dtype=float)
    _require(np.all(np.isfinite(samples)), "nonfinite force")
    walls = {w["pier"]:w for w in design["walls"]}
    peaks = {b:[] for b in BASES}
    for j,name in enumerate(g["members"]):
        w = walls[name.split("@")[0]]
        key = tuple(w[k] for k in ("length_mm","thickness_mm","plate_mm","end_zone_mm","vertical_steel_mm2","fck_MPa")),tuple(w["end_bars"] or ()),json.dumps(w["end_hoops"],sort_keys=True)
        if key not in cache:
            grade = model.DesignedModel._grade(w["fck_MPa"])
            core = model.wall_end_core(w,w["end_bars"][1],w["end_hoops"],grade["fc_cylinder_mpa"],
                                      abs(grade["eps_c0"]),550.,resolve_ecu_coefficient()) if w["end_bars"] else None
            fcc = core["fcc"] if core else grade["fc_cylinder_mpa"]
            cache[key] = {b:section58.wall_curve(w,fcc,550.,fy) for b,fy in BASES.items()}
        for basis,curve in cache[key].items():
            u = real_sections.wall_use(curve,samples[:,j,1],samples[:,j,2])
            _require(np.isfinite(u).all(), "nonfinite interaction")
            peaks[basis].append((float(u.max()),int(u.argmax()),j))
    result = {"Run":run,"Original D/C":old["use"],"Samples":len(clock),"Pier cuts":375,
              "Member SHA256":end["member_sha256"],"Index SHA256":_sha(d/"Member_History_Index.json")}
    for basis,values in peaks.items():
        u,k,j = max(values)
        v,n,m = map(float,samples[k,j])
        result.update({basis+(" D/C" if basis=="Expected" else " Fy D/C"):u, basis+" pier":g["members"][j],
                       basis+" time (s)":float(clock[k]),basis+" N (kN)":n,basis+" M (kNm)":m,basis+" V (kN)":v,
                       basis+" cuts over":sum(x[0]>1 for x in values)})
    return result


def _build(outputs, sizes, directory, dest):
    data = size_results.read(sizes)
    cache, results = {}, []
    directory.mkdir(exist_ok=True)
    for run,pair in sorted(section58.verified(data).items()):
        _require(Path(run).name==run and run.startswith("OutriggerBeamsT3_"),"run key")
        old = pair["wall_section"]
        file = directory/(run+".json")
        if not file.exists():
            row = _scan(outputs/"OutriggerBeams/T3",run,old,cache)
            with file.open("x",encoding="utf-8") as f:
                json.dump(row,f,allow_nan=False)
        row = _read(file)
        _require(row["Run"]==run and row["Original D/C"]==old["use"],"cache identity")
        results.append(row)
    _require(len(data["Response"])==len(results)>0, "pending section pair")
    with dest.open("xb") as f:
        f.write(gzip.compress(json.dumps(results,separators=(",",":"),allow_nan=False).encode(),mtime=0))
    print(len(results),_sha(dest))


if __name__=="__main__":
    _build(*map(Path,sys.argv[1:]))
