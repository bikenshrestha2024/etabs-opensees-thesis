"""Measured motion sensitivity and two separate M6 EA controls. [REF Review 44, Review 46 Devices]"""
import json
import sys
from pathlib import Path

import numpy as np

from replay import ALPHA, CD, ROOT, SOURCE, _check, _csv, _native, _read, _save
from review import OUT


def _run(root, reference, full, extra=False):
    setup = json.loads((root/"Inputs.json").read_bytes())
    plan = setup["plan"]
    orient = plan["orientation"]
    d = root/"NONLINEAR_RC"/orient
    _check(plan["beam_axial"] == (1. if full else 1e-5) and
           json.loads((root/"Completed.json").read_bytes())["status"]=="NONLINEAR_RC_PROCESS_FINISHED",
           "Unmatched or incomplete history")
    tags = reference.inventory(setup["devices"],setup["layout"])
    history = d/"Device_Accepted_Step_History.csv"
    t=np.array([float(r["time_s"]) for r in _csv(d/f"BaseShear_RoofDisplacement_{orient}.csv")])
    _check(abs(t[-1]-plan["duration_s"])<1e-8,"Bad endpoint")
    force,u,v=reference.capture(reference.rows(history),t,tags)
    for cd in ([5800.] if extra else [CD] if full else [CD*.85,CD,CD*1.15]):
        f=_native(t,u,v,cd)
        if cd==CD:
            np.testing.assert_allclose(f,force,atol=1e-6,rtol=0)
        power=np.abs(f)*(np.abs(f)/cd)**(1/ALPHA)
        work=(.5*(power[1:]+power[:-1])*np.diff(t)[:,None]).sum(axis=0)
        for level in sorted({r["storey"] for r in tags.values()}):
            cols=[i for i,tag in enumerate(sorted(tags)) if tags[tag]["storey"]==level]
            peak=abs(f[:,cols]).max()
            yield dict(series="Separate EA=1" if full else "P36 fixed motion",
                       layout=setup["layout"],event=plan["event"]+" "+orient,level=level,
                       cd=round(cd),alpha=ALPHA,states=len(t),devices=len(cols),
                       peak_force_kN=peak,terminal_mm=1000*abs(u[:,cols]).max(),
                       dashpot_work_kJ=work[cols].sum(),max_leg_work_kJ=work[cols].max(),
                       model_sha256=setup["model_sha256"],history_sha256=_read(history))


def _main(folder, extra=False):
    sys.path.insert(0,str(SOURCE))
    import audit46
    seen=set()
    rows=[]
    for row in _csv(folder/"Native/Replay.csv"):
        name=row["run"]
        if name in seen:
            continue
        seen.add(name)
        root=OUT/"Depth650_4000/Cases"/row["layout"]/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/name
        _check(_read(root/"NONLINEAR_RC"/row["event"][-2:]/"Device_Accepted_Step_History.csv")
               ==row["history_sha256"],"History changed")
        rows.extend(_run(root,audit46,False,extra))
    if extra:
        _check(len(seen)==20, "Interval coverage")
        _save(folder/"DriftChoice.csv",rows)
        return
    controls=sorted((OUT/"Study21/Held").glob("*/M6_Loma-Prieta_*/Completed.json"))
    _check(len(seen)==20 and len(controls)==2, "Interval coverage")
    for receipt in controls:
        rows.extend(_run(receipt.parent,audit46,True))
    _save(folder/"Sensitivity.csv",rows)
    for layout in ("M2","M4","M6"):
        for cd in (4420,5200,5980):
            group=[r for r in rows if r["layout"]==layout and r["cd"]==cd and r["series"]=="P36 fixed motion"]
            r=max(group,key=lambda r:r["peak_force_kN"])
            print(layout,cd,r["event"],r["peak_force_kN"],sum(g["dashpot_work_kJ"] for g in group))


if __name__=="__main__":
    _main(Path(sys.argv[1]),"--drift-choice" in sys.argv[2:])
