"""Read-only RC frame audit of hash-matched Form 46 short windows.

[REF docs/source/docs/validation/20270102_FORM46/frame_audit61.py.md]
"""
import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_var] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import bar_pack, report_tables
from components.ui import acceptance46, size_results, strain46


def _verify(ok, msg):
    if not ok:
        raise ValueError(msg)


def _json(path, digest=None):
    raw = path.read_bytes()
    if digest:
        _verify(hashlib.sha256(raw).hexdigest() == digest, path)
    return json.loads(raw)


def _geometry(folder, digest):
    # The complete model is large. Decode only the frame list in the signed snapshot.
    path = folder / "NONLINEAR_RC" / "isolated_model" / report_tables.MODEL
    raw = path.read_bytes()
    _verify(hashlib.sha256(raw).hexdigest() == digest, path)
    i = raw.index(b"[", raw.index(b'"frames"'))
    j = raw.index(b"\n  ]", i) + 4
    return [(f["nodes"], np.asarray(f["basis"]), f["category"]) for f in json.loads(raw[i:j])]


def _section(s):
    b, h, fy, link, pitch = (float(s[k]) for k in ("width_mm", "depth_mm", "fy_MPa", "link_mm", "pitch_mm"))
    bars = json.loads(s["fibres_y_z_mm_area_mm2"])
    beam = s["kind"] == "BEAM"
    _verify(float(s["fck_MPa"]) == 45 and fy == 550, "Unexpected cube or yield")
    depths, arms = [], []
    for sign in (-1, 1):
        half = [(sign*z, a) for _, z, a in bars if sign*z > 0]
        def depth(face):
            return h/2 + sum(z*a for z, a in face)/sum(a for z, a in face)
        edge = max(z for z, _ in half)
        depths.append(depth([(z, a) for z, a in half if not beam or edge-z <= 100]))
        if beam:
            arms.append(depth([(z, a) for z, a in half if z > .3*h]))
    steel = sum(a for _, _, a in bars)
    axial = .8 * (.85*36*(b*h-steel) + fy*steel) / 1000
    psi = 4.4482216152605 / 25.4**2
    force = int(s["legs_y"])*math.pi*link**2*fy/(4*pitch)
    shear = min(force, 10*math.sqrt(1.3*36*psi)*b)*min(depths)/1000
    crack = 2*math.sqrt(36*psi)*(b*h)**2/(b+h)/1e6
    return axial, shear, crack, b/1000, min(arms, default=0)*.0009


def _window(base, native, response, checks, geo, strengths):
    name = native["run"]
    top, = (p for place in ("Critical", "Nonlinear_M0_M6")
            if ((p := base / place / "Runs" / name) / "Finished.json").is_file())
    done = _json(top / "Finished.json")
    _verify(done["identity_sha256"] == native["identity"] and
            done["run"] == name.removeprefix("OutriggerBeamsT3_"), name)
    identity = _json(top / "Identity.json", native["identity"])
    folder = top / done["run"]
    _json(folder / "Completed.json", done["completed_sha256"])
    design = _json(folder / "Reinforcement_Design.json", native["design"])
    layout, model = response["layout"], design["model_sha256"]
    _verify(model == native["model"] == identity["job"]["model_sha256"] and layout == design["layout"], name)
    axis = folder / "NONLINEAR_RC" / response["direction"]
    if model not in geo:
        geo[model] = _geometry(folder, model)
    geometry = geo[model]
    key = (identity["setup_sha256"], layout)
    if key not in strengths:
        place = bar_pack.setup_folder(base / "Nonlinear_M0_M6", key[0])
        linear = _json(place / "Linear" / f"T3_{layout}_AISC.json")
        _verify(linear["model_sha256"] == model, name)
        strengths[key] = linear["joints_present_bars"]
        del linear
    joints = strengths[key]
    sec = {k: _section(v) for k, v in design["sections"].items()}
    tags = {i+100001: (part, sec[part["matched_id"]]) for part in design["frame_map"] for i in part["indices"]}
    with (axis/"Member_States.csv").open(encoding="utf-8-sig", newline="") as stream:
        states = {int(r["element"]): r for r in csv.DictReader(stream) if r["category"] in ("COLUMN", "BEAM")}
    _verify(set(states) == set(tags) and len(tags) == 3750, name)
    index = _json(axis / "Member_History_Index.json")
    _verify("Frame N is positive in tension" in index["sign"] and index["data"] == "Member_History.f32", name)
    data = np.memmap(axis / index["data"], mode="r", dtype="<f4").reshape(-1, index["columns"])
    time = data[:, 0]
    _verify(len(time) > 1 and np.all(np.diff(time)>0) and time[-1] <= float(response["length_s"])+1e-4, name)
    rows = []
    def add(fam, check, count, pub, calc, basis, note, *, unit="D/C", place=None, status=None, tol=5.1e-6):
        if check in checks:
            item = checks[check]
            pub = float(item["use"])
            if place is not None and place != item["place"]:
                note += f" Published location {item['place']}."
                status = "Review"
        _verify(all(x is None or math.isfinite(x) for x in (pub, calc)), check)
        if status is None:
            status = "Matches" if abs(pub-calc) <= tol else "Review"
        rows.append(dict(Run=name, Family=fam, Check=check, Count=int(count),
                         Published=None if pub is None else float(pub), Recomputed=None if calc is None else float(calc),
                         Unit=unit, Basis=basis, Status=status, Finding=note))

    # Assemble both horizontal components of every joint from concurrent signed end actions.
    joint = {r["node"]: np.zeros((len(time), 2)) for r in joints}
    _verify(len(joint)==450 and len({(r["node"], r["direction"]) for r in joints})==900, name)
    for fam in ("Beam", "Column"):
        beam, prefix = fam == "Beam", fam.lower()
        group, = (g for g in index["groups"] if g["category"] == fam.upper())
        ids, members = group["tags"], group["members"]
        width, at = len(group["channels"]), group["channels"].index
        start = 1 + group["first"]
        _verify(len(ids) == len(set(ids)) == (3300 if beam else 450), name)
        _verify(all(tags[tag][0]["member"] == member == states[tag]["member"] and
                    states[tag]["category"] == fam.upper() for tag, member in zip(ids, members, strict=True)), name)
        held = data[:, start:start+len(ids)*width].reshape(len(time), len(ids), width)
        # Only copy the force channels. Read the remaining matrix through the memory map.
        force = held[:, :, :8].astype(float)
        _verify(np.isfinite(force).all(), name)
        axial, cap, crack, breadth, arm = np.asarray([tags[t][1] for t in ids]).T
        shear = np.hypot(force[:,:,at("VY")], force[:,:,at("VZ")])
        for pos, tag in enumerate(ids):
            nodes, (x, y, z), category = geometry[tag-100001]
            _verify(category == fam.upper(), tag)
            f = force[:,pos]
            if beam:
                for side, end, node in zip((-1,1), "IJ", nodes, strict=True):
                    if node in joint:
                        mx, my = (side*f[:,at("T")]*x[d] + f[:,at("MY_"+end)]*y[d] +
                                  f[:,at("MZ_"+end)]*z[d] for d in (0,1))
                        for d, m in enumerate((-my, mx)):
                            joint[node][:,d] += m*abs(x[d])/arm[pos] + side*f[:,at("N")]*x[d]/2
            else:
                for d in (0,1):
                    joint[nodes[1]][:,d] -= f[:,at("VY")]*y[d] + f[:,at("VZ")]*z[d]
        shear_status = None
        if beam:
            torque = np.abs(force[:,:,at("T")])
            demand = shear + 1.6*np.minimum(torque, crack)/breadth
            i, j = np.unravel_index(np.argmax(demand/cap), demand.shape)
            basis = "Concurrent resultant V + 1.6 min(|T|,Tcr)/b over hoop/strut limit"
            note = (f"{members[j]} at {time[i]:.3f} s. {demand[i,j]:.3f}/{cap[j]:.3f} kN. "
                    f"|T| {torque[i,j]:.3f}, Tcr {crack[j]:.3f} kN m.")
            ratio = demand[i,j]/cap[j]
            raw = shear + 1.6*torque/breadth
            a,b = np.unravel_index(np.argmax(raw/cap), raw.shape)
            add(fam, "uncapped_torque_sensitivity", len(ids), None, raw[a,b]/cap[b],
                "Uncapped elastic torque sensitivity", f"{members[b]} at {time[a]:.3f} s. "
                f"{np.count_nonzero(torque.max(0)>crack)} segments cross Tcr. Verify redistribution.",
                status="Review" if raw[a,b]>cap[b] else "Reference")
            del torque, raw, demand
        else:
            peaks = np.loadtxt(axis/"Column_Peak_Local_Force.out").reshape(3,len(ids),12)
            _verify(np.allclose(peaks[2], np.abs(peaks[:2]).max(0)), name)
            demand = np.hypot(peaks[2,:,1],peaks[2,:,2])
            stored = np.array([float(states[t]["shear_kN"]) for t in ids])
            _verify(np.allclose(stored,demand, rtol=5.1e-6), name)
            j = int(np.argmax(demand/cap))
            basis = "Component envelope bound over hoop/strut limit"
            note = (f"{members[j]}. {demand[j]:.3f}/{cap[j]:.3f} kN. Vy,Vz extrema can differ in time. "
                    f"Sampled resultant {shear[:,j].max():.3f} kN.")
            ratio = demand[j]/cap[j]
            published = float(checks["column_shear_expected"]["use"])
            if abs(ratio-published)>5.1e-6 and abs((stored/cap).max()-published)<=5.1e-6:
                shear_status = "Rounding"
                note += f" Member_States.csv uses {stored[j]:.6g} kN and gives {(stored/cap).max():.8f}."
        add(fam, prefix+"_shear_expected", len(ids), None, ratio, basis, note, place=members[j],status=shear_status)
        if not beam:
            compression = -force[:,:,at("N")]
            i,j = np.unravel_index(np.argmax(compression/axial), compression.shape)
            _verify(np.allclose(peaks[1,:,0],-peaks[0,:,6]),name)
            p = int(np.argmax(peaks[1,:,0]/axial))
            add(fam, "axial_use", len(ids), None, compression[i,j]/axial[j],
                "Sampled compression over 0.80 P0 with 36 MPa plain cylinder",
                f"{members[j]} at {time[i]:.3f} s. {-force[i,j,at('N')]:.3f}/{axial[j]:.3f} kN. "
                f"All-step compression envelope {peaks[1,p,0]/axial[p]:.7f} at {members[p]}.",
                place=members[j])
            place = checks["both_axes_use"]["place"]
            j = members.index(place)
            moment, end = max(((np.hypot(force[:,j,at("MY_"+e)],force[:,j,at("MZ_"+e)]),e) for e in "IJ"),
                              key=lambda pair: pair[0].max())
            i = int(moment.argmax())
            add(fam,"both_axes_use",2*len(ids),None,None,"Confined P–M2–M3 surface unavailable for independent replay",
                f"{place} end {end}. At its largest resultant M, P {compression[i,j]:.2f} kN, "
                f"My {force[i,j,at('MY_'+end)]:.2f}, Mz {force[i,j,at('MZ_'+end)]:.2f} kN m at {time[i]:.3f} s. "
                "Peak moment need not govern interaction.",status="Summary only")
            del compression
        del force,shear
        proxy, t = max((max(0.,-float(states[t]["compression_strain"]))/float(states[t]["core_strain_limit"]),t) for t in ids)
        add(fam,prefix+"_core",len(ids),None,proxy,"Corner bar compression over confined strain limit",
            f"{states[t]['member']} segment {t}. Proxy only. Compare the separate native fibre row.",
            place=states[t]["member"],tol=8e-6)
        for kind in ("core","cover"):
            label = fam+" "+kind
            dc, eps, limit, member, level, where, fc = native["peaks"][label]
            native_max = max(row[2 if kind=="core" else 3] for row in native["frames"] if row[0]==fam)
            _verify(dc == native_max and eps>=0 and limit>0, label)
            add(fam,prefix+"_native_"+kind,native["counts"][label],dc,eps/limit,
                "Confined Concrete04" if kind=="core" else "Plain cover Concrete01",
                f"{member} L{level} {where}. {fc:.3f} MPa. Compression {eps:.8g}/{limit:.8g}. "
                + ("Cover loss reference crossed." if eps>limit and kind=="cover" else "Native envelope."),
                status="Review" if eps>limit else None,tol=1e-10)
        rot = np.loadtxt(axis/(fam+"_Peak_Plastic_Rotation.out")).reshape(3,len(ids),6)
        _verify(np.allclose(rot[2], np.abs(rot[:2]).max(0)), name)
        z,y = rot[2,:,1:3], rot[2,:,3:5]
        low = y.max() if beam else max(y.max(),z.max())
        high = low if beam else np.hypot(y,z).max()
        for c, how, val in ((4,"lower",low),(5,"upper",high)):
            if beam and c==5:
                continue
            add(fam,prefix+"_plastic_rotation_"+how,len(ids),
                max(r[c] for r in native["frames"] if r[0]==fam),val*1000,
                "Native end rotation envelope","Beam local y only." if beam else
                "Largest component." if c==4 else "Bound from same-end components at potentially different times.",
                unit="mrad",tol=1e-8)
    def demand_at(r):
        history = joint[r["node"]][:,"XY".index(r["direction"])]
        i = int(np.argmax(abs(history)))
        limit = float(r["joint_strength_kN"]) + .55*float(r["joint_steel_provided_mm2"])
        return abs(history[i])/limit, r, i, history[i], limit
    use,r,i,v,lim = max(map(demand_at,joints),key=lambda a:a[0])
    place = f"{r['column']} {r['direction']}"
    add("Joint","joint_shear",len(joints),None,use,"Concurrent lower half joint equilibrium over concrete + Fe550 hoops",
        f"{place} node {r['node']}. Signed shear {v:.3f} kN at {time[i]:.3f} s. Limit {lim:.3f} kN.",place=place)
    return rows


def audit(outputs):
    """Audit only closed windows matched to Native54. [REF docs/source/docs/validation/20270102_FORM46/frame_audit61.py.md]"""
    base = Path(outputs)/"OutriggerBeams"/"T3"
    data = {k:size_results._rows(size_results.FOLDER/(k+".csv")) for k in ("Response","Checks","Dampers")}
    runs = size_results._unique_responses(data)
    native = strain46._read(acceptance46.STORE/"Native54.json.gz",data,acceptance46._hash)["records"]
    _verify(len({n["run"] for n in native})==len(native)==55,"Expected Board 61 measured set")
    rows,geo,strengths = [],{},{}
    for n in native:
        key = n["run"]
        checks = {r["check"]:r for r in data["Checks"] if r["run"]==key}
        rows.extend(_window(base,n,runs[key],checks,geo,strengths))
    return rows


if __name__=="__main__":
    output = ROOT.parent/"Form46_Review52"/"Frame61.json"
    results = audit(ROOT.parent/"outputs")
    output.write_text(json.dumps(results, ensure_ascii=False, allow_nan=False, indent=1), encoding="utf-8")
    print(output, len(results))
