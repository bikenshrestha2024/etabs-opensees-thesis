"""Cross-check the closed-window reporting chain. No preflight or solver invocation.

[REF docs/source/docs/validation/20270102_FORM46/audit61.py.md]
[REF NBC105-2025 §§5.5.3 and 9.3.3]
"""
from collections import Counter
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SIZES = HERE.parent/"20261231_FINAL_RUNS/QuickResults/Sizes"


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _data(path, keys):
    # Read selected fields only. An acceleration channel can never be substituted for its relative counterpart.
    with path.open(encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
        if len(set(header)) != len(header):
            raise ValueError(f"Duplicate channels in {path.name}")
        arr = np.loadtxt(f, delimiter=",", usecols=[header.index(k) for k in keys])
    if not np.isfinite(arr).all() or arr[0,0] != 0 or np.any(np.diff(arr[:,0]) <= 0):
        raise ValueError(f"Invalid series {path.name}")
    return dict(zip(keys, arr.T, strict=True))


def _building(root, item, decision):
    name = item["run"]
    tag = name.removeprefix("OutriggerBeamsT3_")
    folder = root/"Runs"/name
    end = json.loads((folder/"Finished.json").read_bytes())
    if end["run"] != tag or end["identity_sha256"] != hashlib.sha256((folder/"Identity.json").read_bytes()).hexdigest():
        raise ValueError("Unverified building identity " + name)
    base = folder/tag/"NONLINEAR_RC"/item["direction"]
    summary = json.loads((base/"Case_Summary.json").read_bytes())
    energies = json.loads((base/"Energy_Balance.json").read_bytes())
    roof = _data(base/f"BaseShear_RoofDisplacement_{item['direction']}.csv",
                 ["time_s","roof_UX_m","roof_UY_m","base_shear_X_kN","base_shear_Y_kN"])
    energy = _data(base/"Energy_Balance.csv", ["time_s","input_kJ","gravity_work_kJ","kinetic_kJ",
                  "rayleigh_kJ","strain_hysteretic_kJ","device_kJ","sum_kJ","error_kJ","relative_error"])
    history = _data(base/"Building_Nonlinear_history.csv",
                    ["time_s","ground_AccelX_m_s2","ground_AccelY_m_s2","Storey_25_UX_m","Storey_25_UY_m",
                     "base_shear_X_kN","base_shear_Y_kN","Storey_25_RZ_rad"] +
                    [f"Storey_{i}_U{a}_{kind}_accel_m_s2" for i in range(1,26)
                     for a in "XY" for kind in ("absolute","relative")])
    times = roof["time_s"]
    n = len(times)
    if (n != end["gate"]["accepted_states"] or not math.isclose(times[-1], float(item["length_s"]))
            or not math.isclose(summary["record_start_s"], float(item["start_s"]), abs_tol=1e-8)
            or any(not np.allclose(s["time_s"], times, rtol=0, atol=1e-8) for s in (history,energy))):
        raise ValueError("Clock mismatch " + name)
    drifts = _csv(base/f"Floor_Edge_Drift_EXPLORATORY_{item['direction']}_V132.csv")
    positions = {(int(x["story_number"]), x["axis"], int(x["edge"])) for x in drifts}
    if (len(positions) != len(drifts) or len(drifts) != 100 or
            any(x["limit_state"] != "ULS" or float(x["limit_ratio"]) != .025 for x in drifts)):
        raise ValueError("Drift scope " + name)
    rows = []

    def result(key, count, value, actual, unit, basis, tol=1.e-7, note="", valid=True):
        match = valid and math.isclose(float(value),float(actual),abs_tol=tol,rel_tol=1.e-8)
        rows.append(dict(Run=name, Family="Building", Check=key, Count=count, Published=float(value),
                         Recomputed=float(actual), Unit=unit, Basis=basis, Status="Matches" if match else "Review",
                         Finding=note if match else f"Inspect {key} values, section or clock. " + note))

    for a in "XY":
        z = np.abs(roof[f"roof_U{a}_m"])
        shear = roof[f"base_shear_{a}_kN"]
        result("roof_"+a, n, item[f"top_{a}_mm"], 1000*max(z), "mm","Absolute peak roof displacement", .05001,
               valid=np.allclose(z,np.abs(history[f"Storey_25_U{a}_m"]),atol=1.e-8))
        result("time_"+a, n, item[f"top_{a}_at_s"], times[z.argmax()], "s","Time from start of window",.00051)
        result("base_"+a,n,item[f"base_shear_{a}_kN"],max(abs(shear)),"kN","Peak absolute base shear",.50001,
               valid=np.allclose(shear, history[f"base_shear_{a}_kN"],atol=1.e-6))
        absolute = np.array([history[f"Storey_{i}_U{a}_absolute_accel_m_s2"] for i in range(1,26)])
        relative = np.array([history[f"Storey_{i}_U{a}_relative_accel_m_s2"] for i in range(1,26)])
        result("relative_accel_"+a,25*n,summary[f"peak_floor_relative_accel_{a}_m_s2"],np.max(abs(relative)),
               "m/s²","Relative peak across 25 levels")
        result("absolute_accel_"+a,25*n,np.max(abs(absolute)),np.max(abs(relative+history[f"ground_Accel{a}_m_s2"])),
               "m/s²","Relative floor acceleration plus simultaneous ground acceleration",
               valid=np.allclose(absolute,relative+history[f"ground_Accel{a}_m_s2"],atol=1.e-8,rtol=0))
        drift = max((x for x in drifts if x["axis"]==a),key=lambda x:float(x["design_drift_ratio"]))
        result("edge_drift_"+a,50,item[f"drift_{a}_percent"],float(drift["design_drift_ratio"])*100,
               "%","Edge drift peak, both edges per level",.000051,valid=drift["story_number"]==item[f"drift_{a}_storey"])
    result("drift",100,decision["use"],max(float(x["design_drift_ratio"]) for x in drifts)/.025,"D/C",
           "Peak edge drift / 0.025",.0000051,"A short-window end state cannot establish residual drift.")
    result("torsion",n,summary["peak_roof_torsion_rad"],max(abs(history["Storey_25_RZ_rad"])),"rad","Roof RZ only")
    total = sum(energy[k+"_kJ"] for k in ("kinetic","rayleigh","strain_hysteretic","device"))
    error = energy["input_kJ"]+energy["gravity_work_kJ"]-total
    # The CSV fraction uses a running denominator. The completion gate uses the entire window.
    result("energy",n,energies["max_relative_error"],max(abs(error))/max(abs(energy["input_kJ"])),"ratio",
           "Max |input + gravity work − sum| / max |input| across the window. Verified on all accepted steps.",
           valid=np.allclose(error,energy["error_kJ"],atol=1.e-7,rtol=0) and np.allclose(total,energy["sum_kJ"],atol=1.e-7,rtol=0))
    return rows


def audit(outputs):
    """Audit building quantities in the same 55 receipts as the plate audit."""
    root = Path(outputs)/"OutriggerBeams/T3"
    selected = json.loads(gzip.decompress((HERE/"Plate61.json.gz").read_bytes()))
    checks = {r["run"]:r for r in _csv(SIZES/"Checks.csv") if r["check"]=="drift"}
    answer = []
    for item in _csv(SIZES/"Response.csv"):
        run = item["run"]
        if run in selected:
            place, = [f for f in (root/"Critical",root/"Nonlinear_M0_M6") if (f/"Runs"/run/"Finished.json").is_file()]
            if selected[run]["identity"] != hashlib.sha256((place/"Runs"/run/"Identity.json").read_bytes()).hexdigest():
                raise ValueError("Changed run " + run)
            answer.extend(_building(place,item,checks[run]))
    if Counter(r["Run"] for r in answer) != Counter({k:15 for k in selected}):
        raise ValueError("Incomplete response coverage")
    return answer


COUNTS = {"Frame":825, "Device":611, "Building":825, "Wall":935, "WallDetail":385}


def combine(groups, destination):
    """Require unique rows and full coverage of every published project action in this edition."""
    selected = json.loads(gzip.decompress((HERE/"Plate61.json.gz").read_bytes()))
    checks = [r for r in _csv(SIZES/"Checks.csv") if r["run"] in selected]
    project = {(r["run"],r["check"]):float(r["use"]) for r in checks}
    if len(selected)!=55 or len(project)!=len(checks) or len(project)!=1334 or set(groups)!=set(COUNTS):
        raise ValueError("Changed signed scope or duplicate action")
    packed = {run:dict(identity=x["identity"], rows=[]) for run,x in selected.items()}
    seen = set()
    for name, count in COUNTS.items():
        if len(groups[name])!=count:
            raise ValueError("Incomplete audit of "+name)
        for row in groups[name]:
            key = run, check = row["Run"],row["Check"]
            if key in seen or run not in packed:
                raise ValueError("Unexpected or duplicate action "+str(key))
            seen.add(key)
            ref = project.get(key)
            value = row["Recomputed"]
            if ref is not None and row["Unit"]!="D/C":
                raise ValueError("Check units for "+str(key))
            if ref is not None and value is not None and abs(ref-value)>1e-5:
                raise ValueError("Project discrepancy "+str((key,value,ref)))
            packed[run]["rows"].append(dict(row, project=ref))
    if not set(project)<=seen:
        raise ValueError("Missing project actions")
    for record in packed.values():
        record["rows"].sort(key=lambda r:(r["Family"],r["Check"]))
    raw = json.dumps(packed, sort_keys=True, allow_nan=False, separators=(",",":")).encode()
    with Path(destination).open("xb") as target:
        target.write(gzip.compress(raw,mtime=0))


def build(outputs, destination):
    """Reproduce from the closed recorder folders. Use a fresh staging destination."""
    import device_audit61
    import frame_audit61
    import wall_audit61
    import wall_detail61
    combine(dict(Building=audit(outputs), Frame=frame_audit61.audit(outputs),
                 Device=device_audit61.audit(outputs), Wall=wall_audit61.audit(outputs),
                 WallDetail=wall_detail61.audit(outputs)), destination)
