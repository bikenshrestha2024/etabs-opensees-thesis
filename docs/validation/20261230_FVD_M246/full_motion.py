"""Reconcile the saved P36 sizing tables, then refine the critical full motions.

[REF docs/source/components/sections/fvd_building_sizing.py.md]
"""
import sys
from pathlib import Path
from itertools import product

import numpy as np
from openpyxl import load_workbook

from replay import ROOT, REPORTS, _check, _read, _csv, _save
from review import OUT, LAYOUTS

sys.path.insert(0,str(ROOT))
from components.sections import fvd_building_sizing as sizing
from components.nbc105.constants import GRAVITY_M_S2

BASE=OUT/"Depth650_4000/Cases"


def _records():
    files = [BASE/"REPORTS/ALL_LAYOUTS/FVD_SIZING"/("Dampers_20261229_"+stamp)/"FVD_Sizing.xlsx"
             for stamp in ("195631","195640")]
    _check({_read(p) for p in files}=={"52c65446eecae178cf957d3f0503f6fdd5cfcd2085cec65210f60f09f3268b2b"},
           "Source workbook changed")
    book=load_workbook(files[0],read_only=True,data_only=True)
    try:
        fields="layout cd factor event orientation force_kN speed_m_s stroke_mm energy_kJ drift_X_percent storey_X drift_Y_percent storey_Y roof_X_mm roof_Y_mm base_X_MN base_Y_MN".split()
        r=[dict(zip(fields,values,strict=True)) for values in book["Every run"].iter_rows(min_row=5, values_only=True)
           if values[0] in LAYOUTS and values[1]]
    finally:
        book.close()
    pairs=sizing._pairs(BASE)
    keys={(a["layout"],a["cd"],a["factor"],a["event"],a["orientation"]) for a in r}
    _check(len(keys)==len(r)==864 and keys==set(product(LAYOUTS,sizing.SIZES,sizing.FACTORS,pairs,("XY","YX"))),
           "Missing or duplicate trial")
    for a in r:
        a["legs"]=40 if a["layout"]=="M6" else 20
    table=sizing.demands(r)
    expected=_csv(files[0].with_suffix(".csv"))
    _check(len(table)==len(expected)==18,"Unexpected sweep")
    for a in table:
        b,=[q for q in expected if q["layout"]==a["layout"] and float(q["cd"])==a["cd"]]
        for k,v in a.items():
            if isinstance(v,(int,float)) and not isinstance(v,bool):
                np.testing.assert_allclose(v,float(b[k]),rtol=1e-9)
            else:
                _check(str(v)==b[k],"Bad summary field "+k)
    return pairs,r,table


def _main(folder):
    pairs,all_rows,table=_records()
    print("Drift-only selection",sizing.choose(table),flush=True)
    results=[]
    for m in LAYOUTS:
        ref={a["model_sha256"] for a in _csv(REPORTS/"REVIEW_45/Windows.csv") if a["layout"]==m}
        model,=ref
        directory=BASE/"FVD_Sizing/Modes"/m
        basis=sizing.load_basis(directory,model_sha256=model)
        _check(basis["layout"]==m and basis["modes"]==96 and min(basis["mass_percent"])>=90
               and len(basis["links"])==basis["braces_left_out"]==(40 if m=="M6" else 20)
               and all(link["parameters"]==sizing.damper_card() for link in basis["links"]), "Modal identity")
        group=[a for a in all_rows if a["layout"]==m and a["cd"]==5200]
        picks={}
        for field in ("force_kN","speed_m_s","stroke_mm","energy_kJ"):
            item=max(group,key=lambda a:a[field])
            picks.setdefault((item["event"],item["orientation"],item["factor"]),[]).append(field)
        for axis in ("XY","YX"):
            picks.setdefault(("Kocaeli",axis,1.),[]).append("common comparison")
        for (event,axis,factor),reasons in picks.items():
            old,=[a for a in group if (a["event"],a["orientation"],a["factor"])==(event,axis,factor)]
            records=pairs[event][::1 if axis=="XY" else -1]
            paths=[Path(a["samples_path"]) for a in records]
            hashes=[_read(path) for path in paths]
            _check(hashes==[p.stem for p in paths] and records[0]["dt"]==records[1]["dt"], "Record mismatch")
            waves=[np.loadtxt(p) for p in paths]
            n=min(map(len,waves))
            _check(max(map(len,waves))-n<=1,"Time alignment")
            dt=records[0]["dt"]
            new=sizing.respond(basis,np.column_stack([w[:n] for w in waves])*GRAVITY_M_S2,dt,
                               sizing.damper_card(),factor=factor,step=.00125)
            _check(abs(new["energy_error"])<.001, "Energy balance")
            f=new["force"].max()
            u=1000*new["stroke"].max()
            results.append(dict(layout=m,event=event,axis=axis,factor=factor,reason=", ".join(reasons),
                duration_s=(n-1)*dt,step_s=dt/max(1,round(dt/.00125)),peak_force_kN=f,
                previous_kN=old["force_kN"],force_delta_pct=100*(f/old["force_kN"]-1),
                speed_m_s=new["speed"].max(),dashpot_mm=u,previous_mm=old["stroke_mm"],
                travel_delta_pct=100*(u/old["stroke_mm"]-1),energy_error=new["energy_error"],
                work_kJ=new["energy"].sum(),model_sha256=model,basis_sha256=_read(directory/"Modes.npz"),
                x_sha256=hashes[0],y_sha256=hashes[1]))
            print(m,event,axis,factor,round(f,3),round(u,3),flush=True)
    _save(folder/"Reduced.csv",table)
    _save(folder/"Refined.csv",results)
    _save(folder/"Selected.csv",[r for r in all_rows if r["cd"]==5200])


if __name__=="__main__":
    _main(Path(sys.argv[1]))
