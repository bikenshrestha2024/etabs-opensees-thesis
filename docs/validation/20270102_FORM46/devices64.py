"""Compact FVD energy audit for the 24 damped cases in the 56-window edition.

[REF docs/source/components/ui/matched62.py.md]
"""
import csv
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "20261231_FINAL_RUNS/QuickResults/Sizes"


def _rows(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def _hash(path):
    return sha256(path.read_bytes()).hexdigest()


def _require(condition, name):
    if not condition:
        raise ValueError(name)


def _collect(base, run=None):
    # Read existing compact summaries after signed closure. No native histories.
    groups = _rows(SOURCE/"Dampers.csv")
    if run is not None:
        groups=[g for g in groups if g["run"]==run]
        _require(bool(groups), "Missing closed FVD groups")
    else:
        _require(len(groups)==64, "Run at the 56-window edition")
    result = []
    for name in dict.fromkeys(g["run"] for g in groups):
        cases = [g for g in groups if g["run"]==name]
        top, = (base/k/"Runs"/name for k in ("Critical","Nonlinear_M0_M6")
                if (base/k/"Runs"/name/"Finished.json").is_file())
        done = json.loads((top/"Finished.json").read_bytes())
        _require(_hash(top/"Identity.json")==done["identity_sha256"] and done["run"]==name.removeprefix("OutriggerBeamsT3_"), name)
        folder = top/done["run"]/"NONLINEAR_RC"/cases[0]["direction"]
        manifest = folder/"Supplemental_FVD_Installation.json"
        summary = folder/"Device_Demand_Summary.csv"
        devices = json.loads(manifest.read_bytes())["devices"]
        rows = _rows(summary)
        demands = {r["source_frame"]:r for r in rows}
        _require(len(devices)==len(rows)==len(demands)==len({x["source_frame"] for x in devices}),name)
        grouped = defaultdict(list)
        for item in devices:
            r = demands[item["source_frame"]]
            _require(item["parameters"]==dict(Cd=5200,alpha=.4,K=362478.46104403114) and item["cd_factor"]==1
                     and item["tag"]==int(r["element_tag"]) and r["device_kind"]=="FVD"
                     and int(r["samples"])==done["gate"]["accepted_states"],name)
            grouped[str(item["storey"]),item["axis"]].append(r)
        _require(set(grouped)=={(g["storey"],g["along"]) for g in cases},name)
        for g in cases:
            legs = grouped[g["storey"],g["along"]]
            _require(len(legs)==int(g["dampers"]),name)
            def values(field):
                vals = [float(x[field]) for x in legs]
                _require(all(math.isfinite(v) for v in vals),field)
                return vals
            force = values("peak_force_kN")
            travel = [v*1000 for v in values("peak_displacement_m")]
            speed = values("peak_velocity_m_s")
            work = values("signed_force_displacement_work_kNm")
            heat = values("maxwell_dashpot_energy_estimate_kNm")
            spring = values("maxwell_spring_energy_change_kNm")
            residual = values("maxwell_energy_residual_kNm")
            for field,calc,tol in (("force_kN",max(force),.05001),("stroke_mm",max(travel),.00501),
                                   ("speed_m_s",max(speed),.000051),("energy_kJ",sum(work),.05001)):
                _require(abs(float(g[field])-calc)<tol,(name,field))
            active = sum(min(f,t,v,h,w)>0 for f,t,v,h,w in zip(force,travel,speed,heat,work,strict=True))
            result.append(dict(run=name,level=g["storey"],axis=g["along"],units=len(legs),responding=active,
                min_force_kN=min(force),min_travel_mm=min(travel),min_speed_m_s=min(speed),min_heat_kJ=min(heat),
                work_kJ=sum(work),heat_kJ=sum(heat),spring_kJ=sum(spring),residual_kJ=sum(residual),
                sign_approved=sum(x["energy_sign_approved"]=="True" for x in legs),
                installation_sha256=_hash(manifest),summary_sha256=_hash(summary)))
    return result


if __name__=="__main__":
    import sys
    records = _collect(Path(sys.argv[1]), *sys.argv[3:])
    with Path(sys.argv[2]).open("x",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,records[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
