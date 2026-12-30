"""Combine checked T1 sweeps and matching completed device histories without running workers.

[REF docs/source/docs/validation/20261230_FVD_T1/review_t1.py.md]
"""
import itertools
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent.parent/"20261230_FVD_M246")]
from replay import _read, _save, _csv, REPORTS
import review
import trial_devices
import ifc_check

OUT = ROOT.parent/"outputs"
LEVELS = review.LEVELS


def _key(r):
    return (r["layout"], int(r["level"]), int(r["Cd"]), float(r["factor"]),r["event"],r["axis"])


def _envelope(rows, layout, level, cd):
    data = [r for r in rows if _key(r)[:3]==(layout,level,cd)]
    assert len(data)==48
    row = dict(layout=layout,level=level,Cd=cd)
    for k in ("force_kN","speed_m_s","piston_mm","work_kJ"):
        best = max(data,key=lambda r:float(r[k]))
        row[k] = float(best[k])
        row[k+"_motion"] = best["event"]+" "+best["axis"]
        row[k+"_factor"] = best["factor"]
    nominal = [r for r in data if float(r["factor"])==1]
    row["drift_pct"] = max(float(r[k]) for r in nominal for k in ("drift_x_pct","drift_y_pct"))
    row["force_check_kN"] = max(row["force_kN"],1.15*cd*(1.30*row["speed_m_s"])**.4)
    row["travel_check_mm"] = 1.30*row["piston_mm"]+10
    row["force_ratio"] = row["force_check_kN"]/3000
    row["travel_ratio"] = row["travel_check_mm"]/125
    row["status"] = "WITHIN" if max(row["force_ratio"],row["travel_ratio"])<=1 else "OVER"
    return row


def _main(work):
    assert __debug__
    dest=work/"Results"
    dest.mkdir()
    samples=trial_devices.sample(OUT)
    assert len(samples)==20 and all(r["stage"]=="INTERVAL DONE" and r["states"]==2249 for r in samples)
    assert {r["level"] for r in samples}=={13}
    _save(dest/"Legs.csv",samples)
    _save(dest/"Matched.csv",list(review._compare(samples)))
    actual=review._screen(max(r["force_kN"] for r in samples),max(r["travel_mm"] for r in samples))
    check={r["key"]:r for r in _csv(work/"MembersFinal/MemberChecks.csv")}
    for k, v in zip(("damper_force","damper_stroke"),actual):
        assert math.isclose(v,float(check[k]["demand"]),rel_tol=1e-8)
    plate=next(r for r in _csv(work/"Plate/PlateSummary.csv") if r["layout"]=="M2")
    assert math.isclose(float(plate["peak_ref"]),float(check["signed_plate_NMV"]["ratio"]),rel_tol=1e-8)
    sources, rows, fine = [],[],[]
    events={r["event"]for r in _csv(REPORTS/"FVD_M246/Tests.csv")}
    assert len(events)==8
    for m in ("M2","M4","M6"):
        folder=work/"Modes"/m
        basis=json.loads((folder/"Basis.json").read_bytes())
        ids=json.loads((review.COMMON/"Setup.json").read_bytes())["cases"][m]
        legs,count=ifc_check._prepared(review.COMMON,m,ids)
        assert all(basis[k]==v for k,v in ids.items())
        assert {r["source_frame"]:r for r in basis["links"]}==legs and basis["modes"]==96
        assert min(basis["mass_percent"])>=90 and basis["braces_left_out"]==len(legs)
        sources.append(dict(layout=m,prepared=count,legs=len(legs),modes=96,T1_s=basis["first_periods_s"][0],
             X_pct=basis["mass_percent"][0],Y_pct=basis["mass_percent"][1],**ids,
             modes_sha256=_read(folder/"Modes.npz"),basis_sha256=_read(folder/"Basis.json"),
             map_sha256=_read(folder/"Element_Map.json")))
        root=work/"Sweeps"/m
        for file in sorted(root.glob("*.csv")):
            for item in _csv(file):
                assert item["layout"]==m and item["model_sha256"]==ids["model_sha256"]
                assert abs(float(item["energy_error"]))<.001 and int(item["devices"])==20
                (fine if file.name=="Refined.csv" else rows).append(item)
    pool={_key(q):q for q in rows}
    assert len(pool)==len(rows)==576 and set(pool)=={(m,s,*tail)for m,s in LEVELS for tail in
          itertools.product((4800,5200,5800),(.85,1.,1.15),events,("XY","YX"))}
    summary=[_envelope(rows,m,s,cd)for cd in (5200,4800,5800) for m,s in LEVELS]
    assert len(set(map(_key,fine)))==len(fine)
    for m,s in LEVELS:
        for axis in ("XY","YX"):
            assert (m,s,5200,1.,"Kocaeli",axis) in set(map(_key,fine))
    for item in fine:
        old=pool[_key(item)]
        assert all(item[k]==old[k]for k in ("x_sha256","y_sha256","model_sha256"))
        assert math.isclose(float(item["step_s"])*2,float(old["step_s"]))
        for k in ("force_kN","piston_mm"):
            item[k+"_change_pct"]=100*(float(item[k])/float(old[k])-1)
    _save(dest/"Modes.csv",sources)
    _save(dest/"Motions.csv",sorted(rows,key=_key))
    _save(dest/"Refined.csv",sorted(fine,key=_key))
    _save(dest/"Sizing.csv",summary)
    _save(dest/"Actual.csv",[dict(layout="M2",level=13,event="Loma Prieta",axis="XY",
          force_check_kN=actual[0],travel_check_mm=actual[1],states=samples[0]["states"],
          seconds=samples[0]["time"],legs=len(samples),work_ledger_error_kJ=max(r["max_ledger_error_kJ"] for r in samples))])
    print("Matched M2",actual,"Motions",len(rows),"refined",len(fine))
    for r in summary:
        print(r["layout"],r["level"],r["Cd"],r["speed_m_s_motion"],round(r["force_check_kN"],1),
              round(r["travel_check_mm"],2),round(r["drift_pct"],5))


if __name__=="__main__":
    _main(Path(sys.argv[1]).resolve())
