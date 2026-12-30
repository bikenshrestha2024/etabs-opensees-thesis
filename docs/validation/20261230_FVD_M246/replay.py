"""Check each accepted P36 end-motion history against a fresh OpenSees Maxwell material.

No building solve or change to any run. [REF Review 46 Devices and OpenSees ViscousDamper Material]
"""
import csv
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs/validation/20261230_REVIEW46/Devices"
REPORTS = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
K, CD, ALPHA = 362478.46104403114, 5200., 0.4


def _read(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _save(path, data):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def _check(test, message):
    if not test:
        raise ValueError(message)


def _native(t, u, v, cd=CD):
    """Prescribe accepted displacements and velocities to uniaxial material testers.

    The unforced, uncoupled oscillator advances only the OpenSees time step.
    Each tester commits its own history. The oscillator supplies no device motion.
    """
    import openseespy.opensees as ops
    _check(np.isfinite(t).all() and t[0] == 0 and np.all(np.diff(t) > 0), "Bad clock")
    _check(np.isfinite(u).all() and np.isfinite(v).all() and u.shape == v.shape
           and u.shape[0] == len(t) and np.allclose(u[0], 0) and np.allclose(v[0], 0), "Bad initial state")
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 1, "-ndf", 1)
        ops.node(1, 0.)
        ops.node(2, 1.)
        ops.fix(1, 1)
        ops.mass(2, 1.)
        ops.uniaxialMaterial("Elastic", 1, 1.)
        ops.element("truss", 1, 1, 2, 1., 1)
        ops.constraints("Plain")
        ops.numberer("Plain")
        ops.system("BandGeneral")
        ops.algorithm("Linear")
        ops.integrator("Newmark", .5, .25)
        ops.analysis("Transient")
        result = np.zeros_like(v, dtype=float)
        legs = range(v.shape[1])
        for j in legs:
            ops.uniaxialMaterial("ViscousDamper", j + 2, K, cd, ALPHA)
        for i, dt in enumerate(np.diff(t), 1):
            _check(ops.analyze(1, float(dt)) == 0, "Material clock failed")
            for j in legs:
                ops.testUniaxialMaterial(j + 2)
                ops.setStrain(float(u[i,j]), float(v[i,j]))
                result[i,j] = ops.getStress()
        _check(np.isfinite(result).all(), "Non-finite force")
        return result
    finally:
        ops.wipe()


def _compute(run, listed, sources, ref):
    slot = (run["layout"], run["earthquake"], run["direction"], run["part"])
    path = ROOT.parent/"outputs/Depth650_4000/Cases"/slot[0]/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/run["run"]
    data = path/"NONLINEAR_RC"/slot[2]
    history = data/"Device_Accepted_Step_History.csv"
    clock = data/f"BaseShear_RoofDisplacement_{slot[2]}.csv"
    for file in (path/"Completed.json", path/"Inputs.json", data/"Accepted_History_Completion_Gate.json", clock, history):
        _check(_read(file) == sources[file.relative_to(ROOT.parent).as_posix()], str(file))
    setup = json.loads((path/"Inputs.json").read_bytes())
    plan = setup["plan"]
    _check((_read(path/"Inputs.json"), setup["model_sha256"], setup["layout"], plan["event"],
            plan["orientation"], str(plan["peak_part"])) == (run["inputs_sha256"], run["model_sha256"], *slot), "Identity")
    devices = sorted(setup["devices"], key=lambda d:d["tag"])
    _check(len(devices) == len(listed) == (40 if slot[0]=="M6" else 20) and
           all(d["parameters"]==dict(Cd=CD,K=K,alpha=ALPHA) for d in devices), "Assignment")
    t = np.array([float(r["time_s"]) for r in _csv(clock)])
    _check(len(t)>1 and abs(t[-1]-plan["duration_s"])<1e-8 and np.diff(t).max() <= .00250001,
           "Short or skipped clock")
    force, u, v = ref.capture(ref.rows(history), t, {d["tag"]:d for d in devices})
    predicted = _native(t,u,v)
    vdash = np.sign(force)*np.power(abs(force)/CD, 1/ALPHA)
    piston = (u-u[0])-(force-force[0])/K
    dt = np.diff(t)[:,None]
    integrated = np.cumsum(.5*(vdash[1:]+vdash[:-1])*dt,axis=0)
    power = force*vdash
    work = (.5*(power[1:]+power[:-1])*dt).sum(axis=0)
    work_end = (.5*(force[1:]+force[:-1])*np.diff(u,axis=0)).sum(axis=0)
    closure = work_end-work-(force[-1]**2-force[0]**2)/(2*K)
    err = abs(predicted-force).max(axis=0)
    common = dict(layout=slot[0],event=slot[1]+" "+slot[2],part=slot[3],run=run["run"])
    result, apex = [], []
    pairs = {}
    for j,d in enumerate(devices):
        tag = d["tag"]
        old = listed[tag]
        _check(d["source_frame"]==old["host"] and int(old["states"])==len(t), "Coverage")
        peaks = [abs(a[:,j]).max() for a in (force,u*1000,v)]
        np.testing.assert_allclose(peaks+[work[j]], [abs(float(old[key])) for key in
            ("signed_force_kN","signed_terminal_mm","signed_speed_m_s","dashpot_est_kJ")],rtol=1e-8)
        k = abs(piston[:,j]).argmax()
        result.append(dict(**common,level=d["storey"],device=tag,axis=d["axis"],host=d["source_frame"],
            states=len(t),force_kN=peaks[0],travel_mm=peaks[1],speed_m_s=peaks[2],
            work_kJ=work[j],terminal_work_kJ=work_end[j],closure_kJ=closure[j],
            force_clock_s=old["force_record_s"],travel_clock_s=old["terminal_record_s"],
            replay_peak_kN=abs(predicted[:,j]).max(),max_error_kN=err[j],
            dashpot_mm=1000*abs(piston[k,j]),dashpot_record_s=plan["start_s"]+t[k],
            dashpot_speed_m_s=abs(vdash[:,j]).max(),power_kW=power[:,j].max(),
            reconstruction_error_mm=1000*abs(integrated[:,j]-piston[1:,j]).max(),
            model_sha256=run["model_sha256"],history_sha256=sources[history.relative_to(ROOT.parent).as_posix()]))
        pairs.setdefault(d["node_j"],[]).append(j)
    for joint,idx in pairs.items():
        a,b = idx
        x,y = devices[a],devices[b]
        _check((x["storey"],x["axis"])==(y["storey"],y["axis"]), "Apex mismatch")
        # Review 46 confirms opposite horizontal projections and 3.8 m rise.
        h = abs(force[:,a]-force[:,b])*3/math.hypot(3,3.8)
        z = abs(force[:,a]+force[:,b])*3.8/math.hypot(3,3.8)
        apex.append(dict(**common,level=x["storey"],axis=x["axis"],joint=joint,leg1=x["tag"],leg2=y["tag"],
            horizontal_kN=h.max(),H_record_s=plan["start_s"]+t[h.argmax()],vertical_at_H_kN=z[h.argmax()],
            vertical_kN=z.max(),V_record_s=plan["start_s"]+t[z.argmax()],horizontal_at_V_kN=h[z.argmax()]))
    return result,apex


def _main(dest):
    sys.path.insert(0,str(SOURCE))
    import audit46
    import openseespy.opensees as ops
    dest.mkdir(parents=True, exist_ok=False)
    sources = {r["path"]:r["sha256"] for r in _csv(SOURCE/"Sources.csv")}
    with gzip.open(SOURCE/"Devices.csv.gz","rt") as stream:
        prior = {}
        for r in csv.DictReader(stream):
            legs = prior.setdefault(r["run"],{})
            _check(int(r["tag"]) not in legs,"Duplicate leg")
            legs[int(r["tag"])] = r
    output, pairs = [], []
    for run in _csv(REPORTS/"REVIEW_45/Windows.csv"):
        if run["layout"] not in {"M2","M4","M6"}:
            continue
        rr,pp = _compute(run,prior.pop(run["run"]),sources,audit46)
        print(rr[0]["layout"],rr[0]["event"],"error kN",max(r["max_error_kN"] for r in rr),flush=True)
        output.extend(rr)
        pairs.extend(pp)
    _check(not prior and len(output)==520 and len(pairs)==260 and
           sum(r["states"] for r in output)==1282460, "Incomplete replay")
    _save(dest/"Replay.csv",output)
    _save(dest/"Apex.csv",pairs)
    print("OpenSees",ops.version())


if __name__ == "__main__":
    _main(Path(sys.argv[1]))
