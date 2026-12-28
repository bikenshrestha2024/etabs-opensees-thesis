"""Read completed Loma Prieta histories only. No solver, queue or current results are opened.

python fvd_work.py PATH_TO_Depth650_4000/Cases PATH_TO_LP17 NEW_OUTPUT_DIRECTORY
Inputs include Loma_manifest.csv and Loma_energy.csv from verify_loma.py.
For the series spring and dashpot see https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html
For the force sign and gravity reference see components/nonlinear_time_history/device_recording.py.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
from collections import defaultdict

for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
import numpy as np


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(out, filename, rows):
    with (out / filename).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def trace(path, keys):
    with path.open(encoding="utf-8-sig") as f:
        columns = next(f).strip().split(",")
        a = np.loadtxt(f, delimiter=",", usecols=[columns.index(k) for k in keys], ndmin=2)
    assert np.isfinite(a).all()
    return dict(zip(keys, a.T))


def integrate(y, x):
    return float(np.sum((y[1:] + y[:-1]) * 0.5 * np.diff(x)))


def peak(y):
    return float(np.max(np.abs(y)))


def leg(d, model, floors, h, traces, start, ref):
    """Resolve original-axis, gravity-subtracted terminal motion into three components."""
    tag, axis, level = d["tag"], d["axis"], d["storey"]
    k = "XY".index(axis)
    foot, apex = d["node_i"], d["node_j"]
    a, b = [np.asarray(model["nodes"][str(n)]) for n in (foot, apex)]
    L = np.linalg.norm(b - a)
    c, s = (b - a)[[k, 2]] / L
    assert foot in floors[level-1]["slave_node_tags"] and apex in floors[level]["slave_node_tags"]
    assert np.allclose((abs(c)*L, (b-a)[1-k], s*L), (3, 0, 3.8))
    assert ref["nodes"] == [foot, apex] and abs(ref["length"] - L) < 1e-8
    mat = ref["properties"]
    assert np.allclose(mat["round_m"], [0.4064, 0.020])
    assert np.isclose(mat["A"], np.pi * 0.02 * (0.4064 - 0.02))
    assert np.isclose(mat["E"], 210e6)

    sel = traces["element_tag"] == tag
    t = traces["time_s"][sel]
    assert len(t) == len(h["time_s"]) and peak(t - h["time_s"]) < 1e-7
    f = traces["signed_force_kN"][sel]
    u = traces["relative_displacement_m"][sel]

    def rotation(i, node):
        arm = node[1-k] - floors[i]["master_xyz"][1-k]
        return (-1 if k == 0 else 1) * arm * h[f"Storey_{i}_RZ_rad"]

    trans = c * (h[f"Storey_{level}_U{axis}_m"] - h[f"Storey_{level-1}_U{axis}_m"])
    rot = c * (rotation(level, b) - rotation(level-1, a))
    horizontal = trans + rot
    z = u - horizontal  # Projection of relative vertical movement inferred from axial measurement.
    params = d["parameters"]
    K, cd, alpha = [params[x] for x in ("K", "Cd", "alpha")]
    assert np.allclose([K, cd, alpha], [362478.461044, 5200, 0.4])
    vd = np.sign(f) * (np.abs(f) / cd)**(1/alpha)
    w, wt, wr, wz = [integrate(f, v) for v in (u, trans, rot, z)]
    spring = (f[-1]**2 - f[0]**2)/(2*K)
    dashpot = integrate(f*vd, t)
    assert w > 0 and abs(w-wt-wr-wz) < 1e-8
    j = np.argmax(np.abs(u))
    row = dict(level=level, axis=axis, tag=tag, bay=d["bay"], foot=foot, apex=apex,
               replaced_frame=ref["object"], L_m=L, signed_cos=c, sin_z=s,
               ref_E_kN_m2=mat["E"], ref_A_m2=mat["A"], ref_axial_kN_m=mat["E"]*mat["A"]/L,
               ref_projected_kN_m=mat["E"]*mat["A"]/L*c*c, spring_projected_kN_m=K*c*c,
               force_peak_kN=peak(f), force_record_s=start+t[np.argmax(abs(f))],
               terminal_peak_mm=1000*peak(u), travel_record_s=start+t[j],
               horiz_projected_peak_mm=1000*peak(horizontal), z_projected_inferred_peak_mm=1000*peak(z),
               horiz_gap_peak_mm=1000*peak(horizontal/c), z_gap_inferred_peak_mm=1000*peak(z/s),
               signed_terminal_at_peak_mm=1000*u[j], signed_horiz_proj_at_peak_mm=1000*horizontal[j],
               signed_z_proj_inferred_at_peak_mm=1000*z[j], terminal_kJ=w, translation_kJ=wt,
               rotation_kJ=wr, z_inferred_kJ=wz, spring_change_kJ=spring,
               dashpot_implied_kJ=dashpot, work_residual_kJ=w-spring-dashpot)
    return row, f, u, horizontal


def group_metrics(legs, total, input_kJ):
    pairs = defaultdict(list)
    for row, f, u, h in legs:
        pairs[row["apex"]].append((f, u, h))
    common = opposed = 0.
    for (f1, u1, h1), (f2, u2, h2) in pairs.values():
        assert peak(h1 + h2) < 1e-9
        common += integrate(f1+f2, (u1+u2)/2)
        opposed += integrate(f1-f2, (u1-u2)/2)
    def add(key):
        return sum(r[key] for r, *_ in legs)
    peak_f = max((r for r, *_ in legs), key=lambda r:r["force_peak_kN"])
    peak_u = max((r for r, *_ in legs), key=lambda r:r["terminal_peak_mm"])
    work = add("terminal_kJ")
    assert abs(work-common-opposed) < 1e-8
    return dict(devices=len(legs), pairs=len(pairs), terminal_kJ=work,
                work_per_leg_kJ=work/len(legs), share_of_terminal_pct=100*work/total,
                translation_kJ=add("translation_kJ"), rotation_kJ=add("rotation_kJ"),
                z_inferred_kJ=add("z_inferred_kJ"), z_inferred_pct=100*add("z_inferred_kJ")/work,
                common_kJ=common, opposing_kJ=opposed, common_pct=100*common/work,
                dashpot_implied_kJ=add("dashpot_implied_kJ"), dashpot_pct_input=100*add("dashpot_implied_kJ")/input_kJ,
                spring_change_kJ=add("spring_change_kJ"), work_residual_kJ=add("work_residual_kJ"),
                force_peak_kN=peak_f["force_peak_kN"], force_tag=peak_f["tag"], force_record_s=peak_f["force_record_s"],
                travel_peak_mm=peak_u["terminal_peak_mm"], travel_tag=peak_u["tag"], travel_record_s=peak_u["travel_record_s"],
                horiz_projected_peak_mm=max(r["horiz_projected_peak_mm"] for r,*_ in legs),
                z_projected_inferred_peak_mm=max(r["z_projected_inferred_peak_mm"] for r,*_ in legs),
                removed_CHS_gross_projected_kN_m=add("ref_projected_kN_m"),
                FVD_projected_spring_only_kN_m=add("spring_projected_kN_m"))


def run(cases, lp, out):
    if not __debug__ or out.is_relative_to(cases) or out == lp:
        raise ValueError("Enable assertions and use a separate output directory")
    def indexed(name):
        rows = read(lp / name)
        a = {(r["direction"], r["layout"]):r for r in rows}
        assert len(a) == len(rows) == 14
        return a
    manifest, energy = indexed("Loma_manifest.csv"), indexed("Loma_energy.csv")
    summary, details, groups = [], [], []
    ref_frames, ref_legs = {}, {}
    for i in range(7):
        case = f"M{i}"
        model_file = cases / case / "OpenSees_Complete_Model_Data_V118.json"
        model_sha = digest(model_file)
        model = json.loads(model_file.read_bytes())
        floors = {x["storey_number"]:x for x in model["diaphragms"]}
        if i % 2:
            ref_frames = {x["object"]:x for x in model["frames"] if x["category"] == "BRACE"}
        for direction in ["XY", "YX"]:
            m = manifest[direction, case]
            e = energy[direction, case]
            assert m["earthquake"] == e["earthquake"] == "Loma Prieta"
            assert model_sha == m["model_sha256"]
            parent = cases / case / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER"
            folder, = (p for p in parent.glob(f"{case}_Loma-Prieta_{direction}_ULS_*/NONLINEAR_RC/{direction}")
                       if (p.parent.parent / "Completed.json").is_file()
                       and digest(p / "Building_Nonlinear_history.csv") == m["history_sha256"]
                       and (not m["device_sha256"] or digest(p / "Device_Accepted_Step_History.csv") == m["device_sha256"]))
            src = json.loads((folder.parent.parent / "Completed.json").read_bytes())["summary"]["cases"][0]
            assert src["model_sha256"] == model_sha and src["record_sha256"] == m["record_sha256"]
            braces = folder / "Buckling_Braces.json"
            legs = {tuple(b["ends"]) for b in json.loads(braces.read_bytes())["braces"]} if braces.exists() else set()
            if i % 2:
                ref_legs[direction] = legs
            meta = dict(earthquake=m["earthquake"], direction=direction, layout=case,
                        start_s=float(m["start_s"]), end_s=float(m["end_s"]))
            install = folder / "Supplemental_FVD_Installation.json"
            devices = json.loads(install.read_bytes())["devices"] if install.exists() else []
            assert len(legs) == int(e["brace_count"])
            assert len(devices) == int(e["FVD_count"]) == {2:20,4:20,6:40}.get(i,0)
            t1 = float(e["first_mode_s"])
            summary.append(meta | dict(states=int(m["states"]), braces=len(legs), devices=len(devices),
                          reference="", removed_legs=0, first_mode_s=t1, omega1_sq_s_minus2=(2*np.pi/t1)**2,
                          relative_omega1_sq_change_pct="", signed_input_kJ=float(e["input_kJ"]),
                          terminal_kJ=0., dashpot_implied_kJ=0., dashpot_pct_input=0.,
                          level13_pct="", level25_pct="", z_inferred_pct="", common_pct="",
                          X_work_per_leg_kJ="", Y_work_per_leg_kJ="", model_sha256=model_sha,
                          history_sha256=m["history_sha256"], device_sha256=m["device_sha256"]))
            if not devices:
                continue
            reference = f"M{i-1}"
            removed = {(d["node_i"], d["node_j"]) for d in devices}
            assert len(removed) == len(devices) and not legs & removed and legs | removed == ref_legs[direction]
            keys = ["time_s"] + [f"Storey_{n}_{q}" for n in (12,13,24,25) for q in ("UX_m","UY_m","RZ_rad")]
            h = trace(folder / "Building_Nonlinear_history.csv", keys)
            assert len(h["time_s"]) == int(m["states"]) and np.all(np.diff(h["time_s"]) > 0)
            assert h["time_s"][0] == 0 and abs(h["time_s"][-1]+meta["start_s"]-meta["end_s"]) < 1e-7
            tr = trace(folder / "Device_Accepted_Step_History.csv",
                       ["time_s","element_tag","signed_force_kN","relative_displacement_m"])
            assert set(tr["element_tag"]) == {d["tag"] for d in devices}
            by_level = defaultdict(list)
            for d in devices:
                item = leg(d, model, floors, h, tr, meta["start_s"], ref_frames[d["source_frame"]])
                details.append(meta | item[0])
                by_level[d["storey"],d["axis"]].append(item)
            total = float(e["force_stroke_work_kJ"])
            here = []
            for (level, axis), items in sorted(by_level.items()):
                metrics = group_metrics(items, total, float(e["input_kJ"]))
                here.append(meta | dict(level=level, axis=axis, reference=reference) | metrics)
            groups.extend(here)
            assert abs(sum(r["terminal_kJ"] for r in here) - total) < 1e-6
            assert abs(sum(r["dashpot_implied_kJ"] for r in here) - float(e["dashpot_kJ"])) < 1e-6
            def per_leg(axis):
                rows = [r for r in here if r["axis"] == axis]
                return sum(r["terminal_kJ"] for r in rows)/sum(r["devices"] for r in rows)
            def portion(key, level=None):
                return 100*sum(r[key] for r in here if level is None or r["level"] == level)/total
            ref_t1 = float(energy[direction, reference]["first_mode_s"])
            summary[-1].update(reference=reference, removed_legs=len(removed),
                               relative_omega1_sq_change_pct=100*((ref_t1/t1)**2-1),
                               terminal_kJ=total, dashpot_implied_kJ=float(e["dashpot_kJ"]),
                               dashpot_pct_input=float(e["dashpot_pct_input"]),
                               level13_pct=portion("terminal_kJ",13), level25_pct=portion("terminal_kJ",25),
                               z_inferred_pct=portion("z_inferred_kJ"), common_pct=portion("common_kJ"),
                               X_work_per_leg_kJ=per_leg("X"), Y_work_per_leg_kJ=per_leg("Y"))
    assert (len(details),len(summary),len(groups)) == (160,14,16)
    out.mkdir(parents=True,exist_ok=True)
    for filename, rows in (("FVD_windows.csv",summary),("FVD_levels.csv",groups),("FVD_legs.csv",details)):
        write(out, filename, sorted(rows, key=lambda r:(r["direction"],r["layout"])))
    print("Verified 14 windows, 16 level-axis groups and 160 device histories")


if __name__ == "__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
