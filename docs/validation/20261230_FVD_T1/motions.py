"""Full paired records on T1 gravity modes with Maxwell links, separate from NLTHA.

[REF docs/source/docs/validation/20261230_FVD_T1/motions.py.md]
"""
from pathlib import Path
import sys
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT.parent / "outputs"
sys.path[:0] = [str(ROOT),str(Path(__file__).parent.parent/"20261230_FVD_M246")]
from replay import _read, _save, _csv
from components.sections import fvd_building_sizing as sizing
from components.nbc105.constants import GRAVITY_M_S2
import ifc_check


def _waves():
    f = OUT / "Study42/Trials/Matrix.json"
    assert _read(f) == "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
    jobs = json.loads(f.read_bytes())
    pairs = sizing._pairs(OUT/"Depth650_4000/Cases")
    assert len(pairs)==8 and len(jobs)==133
    waves = {}
    for event in sorted(pairs, key=lambda e:e!="Kocaeli"):
        a,b = pairs[event]
        assert a["dt"]==b["dt"]
        for axis in ("XY","YX"):
            paths = [Path(z["samples_path"]) for z in ((a,b) if axis=="XY" else (b,a))]
            digests = tuple(map(_read,paths))
            match = [r for r in jobs if (r["plan"]["event"],r["plan"]["orientation"])==(event,axis)]
            assert {r["layout"] for r in match}=={f"M{i}" for i in range(7)}
            assert all((r["motion_x_sha256"],r["motion_y_sha256"])==digests and r["plan"]["scale"]==1 for r in match)
            xy = [np.loadtxt(p) for p in paths]
            n = min(map(len,xy))
            assert max(map(len,xy))-n<=1
            waves[event,axis] = (np.column_stack([v[:n] for v in xy])*GRAVITY_M_S2,a["dt"],digests)
    return waves


def _response(basis, waves, event, axis, factor, step, cd=5200):
    g,dt,digests = waves[event,axis]
    card = sizing.damper_card()
    assert card == ifc_check.LAW
    assert cd in (4800,5200,5800)
    card = dict(card,Cd=cd)
    r = sizing.respond(basis,g,dt,card,factor=factor,step=step)
    assert abs(r["energy_error"]) < .001
    np.testing.assert_allclose(r["force"],cd*factor*r["speed"]**.4,rtol=1e-10)
    links = basis["links"]
    for storey in sorted({leg["storey"] for leg in links}):
        ix = [i for i,leg in enumerate(links) if leg["storey"]==storey]
        assert len(ix)==20
        row = dict(layout=basis["layout"],level=storey,event=event,axis=axis,factor=factor,
                   seconds=(len(g)-1)*dt,step_s=dt/max(1,round(dt/step)),Cd=card["Cd"],devices=len(ix))
        for k,name in (("force","force_kN"),("speed","speed_m_s"),("stroke","piston_mm"),("energy","work_kJ")):
            i = max(ix,key=lambda idx:r[k][idx])
            row[name] = float(r[k][i])*(1000 if k=="stroke" else 1)
            row[k+"_leg"] = links[i]["tag"]
        row.update(level_kJ=float(r["energy"][ix].sum()),drift_x_pct=float(100*r["drift"][0].max()),
                   drift_y_pct=float(100*r["drift"][1].max()),energy_error=float(r["energy_error"]),
                   x_sha256=digests[0],y_sha256=digests[1],model_sha256=basis["model_sha256"])
        yield row


def _run(work, name, alternatives=False):
    assert __debug__ and name in sizing.DAMPED
    common = OUT/"OutriggerBeams/T1/Nonlinear_M0_M6"
    ids = json.loads((common/"Setup.json").read_bytes())["cases"][name]
    devices,_ = ifc_check._prepared(common,name,ids)
    folder = work/"Modes"/name
    basis = sizing.load_basis(folder,model_sha256=ids["model_sha256"])
    assert basis["layout"]==name and basis["config_sha256"]==ids["config_sha256"]
    assert len(devices)==len(basis["links"])==basis["braces_left_out"]
    assert devices=={leg["source_frame"]:leg for leg in basis["links"]}
    assert basis["modes"]==96 and min(basis["mass_percent"])>=90 and np.all(basis["periods"]>0)
    waves = _waves()
    target = work/"Sweeps"/name
    target.mkdir(parents=True,exist_ok=True)
    if alternatives:
        for cd in (4800,5800):
            dest = target/f"Alternative_{cd}.csv"
            if dest.exists():
                raise FileExistsError(dest)
            group = [r for factor in (1.,.85,1.15) for event,axis in waves
                     for r in _response(basis,waves,event,axis,factor,.0025,cd)]
            _save(dest,group)
            print(name,cd,len(group),flush=True)
        return
    for factor in (1.,.85,1.15):
        dest = target/f"Scale_{factor}.csv"
        if dest.exists():
            raise FileExistsError(dest)
        group = []
        for event,axis in waves:
            group.extend(_response(basis,waves,event,axis,factor,.0025))
        _save(dest,group)
        print(name,factor,len(group),max(q["force_kN"] for q in group),flush=True)
    coarse = [v for file in sorted(target.glob("Scale_*.csv")) for v in _csv(file)]
    selected = {("Kocaeli",a,1.) for a in ("XY","YX")}
    for level in {r["level"]for r in coarse}:
        for k in ("force_kN","speed_m_s","piston_mm","work_kJ"):
            x=max((q for q in coarse if q["level"]==level),key=lambda q:float(q[k]))
            selected.add((x["event"],x["axis"],float(x["factor"])))
    fine = []
    for event,axis,factor in sorted(selected):
        fine.extend(_response(basis,waves,event,axis,factor,.00125))
    _save(target/"Refined.csv",fine)
    print(name,"refined",len(selected),flush=True)


if __name__=="__main__":
    _run(Path(sys.argv[2]).resolve(),sys.argv[1],"--alternatives" in sys.argv[3:])
