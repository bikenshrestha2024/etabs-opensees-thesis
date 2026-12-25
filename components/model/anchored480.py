"""Build isolated Common480 beam-stub trials using the registered source reinforcement.

[REF docs/source/components/model/anchored480.py.md]
"""
import argparse
import csv
import json
import math
from pathlib import Path
import shutil

from components.inputs.output_contract import atomic_json
from components.model import outrigger_layout as layout
from components.model import damper_hosts
from components.shared.file_hashing import sha256_file

REPORT = Path(__file__).resolve().parents[2]/"REPORTS/STUDIES/Size480_Clearance"


def require(ok, message):
    """Stop with a clear message when a condition does not hold. [REF docs/source/components/model/anchored480.py.md]"""
    if not ok:
        raise ValueError(message)


def table(name, variant):
    """Rows of one saved table for one layout. [REF docs/source/components/model/anchored480.py.md]"""
    with (REPORT/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
        return [r for r in csv.DictReader(f) if r["layout"]==variant]


def stub_loads(rows, nodes):
    """Unfactored global forces and moments at the existing joint. All lengths given in mm.

    [REF NBC105-2025 Annex A Fig. 4-12, printed p.73. docs/source/components/model/anchored480.py.md]
    """
    seen = set()
    loads = []
    for r in rows:
        key = r["beam"],r["end"]
        require(key not in seen and key[1] in ("I","J"),"Duplicated or invalid beam end")
        seen.add(key)
        tag = int(r["node"])
        x,y,z = nodes[tag]
        require(math.dist((x,y,z),(float(r["x_m"]),float(r["y_m"]),3.8*int(r["storey"])))<1e-6,
                f"Wrong joint for {key}")
        dx,dy = float(r["dx"]),float(r["dy"])
        width,length = float(r["width_mm"]),float(r["common_extension_mm"])
        require((abs(dx),abs(dy)) in ((1,0),(0,1)) and width in (1100,1250)
                and length in (225,250,275,300,325) and length>=float(r["extension_mm"])
                and r["projection_ok"]=="True","Unsupported stub schedule")
        w = .48*1.*25*length/1000
        arm = (width+length)/2000
        values = [0.,0.,-w,-w*dy*arm,w*dx*arm,0.]
        require(all(math.isclose(a,float(r[k]),abs_tol=1e-9) for a,k in
                    zip(values[2:5],("Fz_kN","Mx_kNm","My_kNm"),strict=True)), "Unbalanced stub load")
        loads.append((tag,":".join(key),values))
    require(len(loads)==550 and math.isclose(sum(-v[2] for _,_,v in loads),1817.4), "Incomplete stub load")
    return loads


def build(source, destination, name):
    """Reassemble the same sections with a new dead-load schedule, without copying analyses.

    [REF docs/source/components/model/anchored480.py.md]
    """
    from components.model.assembly import prepare_complete_export
    from components.nbc105.reinforcement_design import latest_design, beam_zones
    from components.nbc105.constants import GRAVITY_M_S2
    src, dest = source/name,destination/name
    ref, = table("Sections",name)
    cfg = json.loads((src/layout.CONFIG).read_bytes())
    require(sha256_file(src/layout.MODEL)==ref["model"] and sha256_file(src/layout.CONFIG)==ref["config"]
            and cfg["outrigger_layout"]["variant"]==name,"Changed reference model or configuration")
    steel = latest_design(src,ref["model"])
    require(steel and sha256_file(steel)==ref["source_design"],"Changed reinforcement baseline")
    old = json.loads((src/layout.MODEL).read_bytes())
    ends = table("SourceAnchorage",name)
    zones = {str(s["beam"]):s["segments"] for s in beam_zones(old)}
    for row in ends:
        i = 0 if row["end"]=="I" else -1
        row["node"] = int(old["frames"][zones[row["beam"]][i]]["nodes"][i])
    stub_loads(ends,{int(k):v for k,v in old["nodes"].items()})
    trial = table("TransferTrial",name)
    require(all(r["proposed"]!="OPEN" for r in trial),"Unresolved transfer schedule")
    cfg["anchored480"] = dict(source=ref,ends=ends,columns=trial,scope="Linear sensitivity only. Gross stub weight, joint moments and joint-lumped mass. Fixed reinforcement replay.")
    dest.mkdir(parents=True)
    for f in (layout.TOPOLOGY,layout.ASSIGNMENTS,layout.METADATA,layout.LOADS,layout.MATERIALS):
        if (src/f).is_file():
            shutil.copyfile(src/f,dest/f)
    shutil.copyfile(steel,dest/"SourceBars480.json")
    atomic_json(dest/layout.CONFIG,cfg)
    _, report = prepare_complete_export(dest)
    require(report.get("elastic_assembled"),str(report.get("assembly_errors"))[:900])
    new = json.loads((dest/layout.MODEL).read_bytes())
    for key in ("frames","nodes","supports","shells","diaphragms"):
        require(new[key]==old[key],f"Unexpected geometry or section change in {key}")
    delta = new["total_downward_load_kN"]-old["total_downward_load_kN"]
    mass = sum(v-old["nodal_mass"][k] for k,v in new["nodal_mass"].items())*GRAVITY_M_S2
    require(math.isclose(delta,1817.4) and math.isclose(mass,1817.4),"Stub load or mass mismatch")
    model = sha256_file(dest/layout.MODEL)
    config = sha256_file(dest/layout.CONFIG)
    receipt = json.loads((src/layout.RECEIPT).read_bytes())
    receipt.update(model_sha256=model,anchorage_source=ref["model"],added_dead_kN=delta)
    atomic_json(dest/layout.RECEIPT,receipt)
    if cfg["outrigger_layout"]["damped"]:
        review = json.loads(damper_hosts.review_path(src,ref["model"]).read_bytes())
        require(review["identity"]["model_sha256"]==ref["model"] and
                review["identity"]["config_sha256"]==ref["config"] and not review["active"],
                "Stale device layout")
        review["identity"].update(model_sha256=model,config_sha256=config)
        review["scope"]="Unchanged host geometry, linear omission only. Recheck sizing for revised loads."
        path=damper_hosts.review_path(dest,model)
        path.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(path,review)
    damper_hosts.trial_hosts(dest,model,config,cfg)
    print(name,model[:12],f"added D {delta:.3f} kN, added W {mass:.3f} kN, transfer trials {len(trial)}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--only",nargs="+",choices=list(layout.PRESETS))
    args=parser.parse_args()
    for variant in args.only or layout.PRESETS:
        build(args.reference.resolve(),args.destination.resolve(),variant)
