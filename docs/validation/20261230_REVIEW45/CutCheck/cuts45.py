"""M5 L5R40 postprocessor. Use one Matrix job ID from the application root.

Reads only a completed diagnostic. The net RC shell contribution includes
reinforcement. Signed links are the in-plane jamb link contributions at the
cut, not coupling beam midspan forces. Shared nodes idealize perfect bond.
No strength credit is added for the RC. Ratios are research comparisons.

References in this repository:
  tools/preview50_wall/step_cuts.py (binary layout and bound inputs)
  components/nonlinear_time_history/aci_wall_shear.py (pier and storey)
  components/nonlinear_time_history/wall_steel_plates.py (in-plane reference)
  components/nonlinear_time_history/composite_shear.py (net RC reference)
"""
from collections import Counter
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys

if not __debug__:
    raise ValueError("Use Python with assertions enabled")
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
import numpy as np

sys.path.insert(0, str(Path.cwd()))
from tools.preview50_wall import step_cuts
from components.nonlinear_time_history.composite_shear import rc_reference

BASE = Path.cwd().parent / "outputs" / "Study42"
TRIAL = BASE / "Trials"
MATRIX = "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
PROFILE = "fa9557f833bfbf54d0ac06b75c59e36c3de092bb47340c3a9d3c7e1ebc035a23"
PARTS = ("total", "plate", "rc", "link")
DIM = ("V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm")
SOURCES = {}


def source(f, expected=None):
    name = f.relative_to(BASE).as_posix()
    if name not in SOURCES:
        with f.open("rb") as fp:
            digest = hashlib.file_digest(fp, "sha256").hexdigest()
        SOURCES[name] = dict(path=name, bytes=f.stat().st_size, sha256=digest)
    if expected is not None:
        assert SOURCES[name]["sha256"] == expected, name
    return f


def doc(f, expected=None):
    return json.loads(source(f, expected).read_bytes())


def rows(f):
    with source(f).open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def check(x, y):
    np.testing.assert_allclose(np.asarray(x, float), np.asarray(y, float), atol=1e-6, rtol=1e-10)


def binding(job_id):
    job, = [j for j in doc(TRIAL / "Matrix.json", MATRIX) if j["id"] == job_id]
    assert job["study"] == "L5R40" and job["layout"] == "M5" and job["enable"] is False
    target = TRIAL / "Runs" / job_id
    assert target.resolve() == target
    if not (target / "Finished.json").is_file():
        raise SystemExit("No completed receipt. No trial histories read.")
    finish = doc(target / "Finished.json")
    identity = doc(target / "Identity.json", finish["identity_sha256"])
    assert identity["script_sha256"] == "37fce75f2f2dc746a4660cfeb6fbb8c444749a97b05cc091c3fc51d513434f05"
    assert identity["hook_sha256"] == "78594946fdb483b34c8126cccc46cce2399d4fc1022ee6625c230cc4b46e2f61"
    profile = doc(BASE / "Adapter/L5R40/Verified.json", PROFILE)
    assert identity["job"] == job and identity["matrix_sha256"] == MATRIX
    assert identity["profile_sha256"] == PROFILE
    assert identity["cuts"] == 375 and identity["actions_per_cut"] == 24
    assert finish["run"] == job_id.removeprefix("L5R40_")
    run = target / finish["run"]
    p = job["plan"]
    data = run / "NONLINEAR_RC" / p["orientation"]
    item = doc(run / "Completed.json", finish["completed_sha256"])
    summary = doc(data / "Case_Summary.json")
    gate = finish["gate"]
    assert item["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
    assert summary["completion_gate"] == gate == item["summary"]["cases"][0]["completion_gate"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["time_monotonic"] and gate["accepted_channels_finite"]
    assert summary["model_sha256"] == job["model_sha256"]
    assert (summary["pair_id"], summary["orientation"]) == (p["event"], p["orientation"])
    diag = summary["diagnostics"]
    assert diag["accepted_test_tolerance"] <= 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None
    inputs_hash = identity["binding"]["inputs_sha256"]
    card = doc(run / "Inputs.json", inputs_hash)
    assert card["plan"] == p and card["records"] == identity["records"]
    assert [r["source_sha256"] for r in card["records"]] == [job[f"source_{k}_sha256"] for k in "xy"]
    design = doc(run / "Reinforcement_Design.json", profile["sha256"]["Reinforcement_Design.json"])
    assert identity["config"]["expected_reinforcement_sha256"] == profile["sha256"]["Reinforcement_Design.json"]
    assert design["plate_schedule_mm"] == job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    assert design["mechanical_frame_sha256"] == job["frame_sha256"] == profile["mechanical_frame_sha256"]
    for k in ("model_sha256", "config_sha256"):
        assert design[k] == card[k] == job[k] == profile[k]
    assert design["steel_fy_MPa"] == 550
    clock = np.array([float(r["time_s"]) for r in rows(data / f"BaseShear_RoofDisplacement_{p['orientation']}.csv")])
    assert clock[0] == 0 and np.all(np.diff(clock) > 0) and np.max(np.diff(clock)) <= .0025 + 1e-9
    assert abs(clock[-1] - p["duration_s"]) <= 1e-8
    signed = run / "SignedCuts"
    capture = doc(target / "Capture.json")
    receipt = doc(signed / "Receipt.json", capture["receipt_sha256"])
    assert receipt["identity"] == identity["binding"] == capture["binding"] == step_cuts._identity(job, inputs_hash)
    assert receipt["schema"] == "L5R40-pier-v1"
    assert len(clock) == finish["signed"]["states"] == gate["accepted_states"] == capture["states"] == receipt["states"]
    assert finish["signed"]["peak_matches"] == 375
    assert receipt["data_sha256"] == finish["signed"]["data_sha256"]
    expected = [*DIM, *(k.replace("_", "_PLATE_", 1) if "OUT" not in k else k.replace("OUT_", "OUT_PLATE_") for k in DIM),
                *(prefix + k for prefix in ("RC_", "LINK_") for k in DIM)]
    assert receipt["channels"] == expected
    raw = source(signed / "Actions.f64", receipt["data_sha256"])
    assert raw.stat().st_size == len(clock) * 72008
    matrix = np.memmap(raw, mode="r", dtype="<f8", shape=(len(clock), 9001))
    assert np.array_equal(matrix[:, 0], clock)
    series = matrix[:, 1:].reshape(-1, 375, 4, 6)
    sections = doc(data / "Wall_Pier_Section_Forces.json")
    assert sections["samples"] == len(clock) and sections["through_s"] == clock[-1]
    assert receipt["cuts"] == step_cuts._keys(sections["cuts"])
    names = [f"{key}@{z:g}" for key, z in receipt["cuts"]]
    idx = doc(data / "Member_History_Index.json")
    assert idx["units"] == "kN, m, rad, s" and idx["first_column"] == "time_s"
    group, = [g for g in idx["groups"] if g["category"] == "PIER"]
    assert group["members"] == names and group["channels"] == expected[:12]
    sampled = np.memmap(source(data / "Member_History.f32", finish["member_sha256"]), mode="r", dtype="<f4")
    sampled = sampled.reshape(-1, idx["columns"])
    positions = np.searchsorted(clock.astype("<f4"), sampled[:, 0])
    assert positions[0] == 0 and np.all(np.diff(positions) > 0) and positions[-1] < len(clock)
    assert np.array_equal(clock[positions].astype("<f4"), sampled[:, 0])
    start = group["first"] + 1
    for i in range(0, len(positions), 16):
        block = series[positions[i:i+16], :, :2].reshape(-1, 4500).astype("<f4")
        assert np.array_equal(block, sampled[i:i+16, start:start+4500])
    return job, data, clock, series, sections, design, len(positions)


def snapshot(values):
    total = values[0, 0]
    result = {f"{part}_{channel}": values[i, k] for i, part in enumerate(PARTS) for k, channel in enumerate(DIM)}
    # Signed fractions can exceed unity or be negative during counteraction.
    for i, part in enumerate(PARTS[1:], 1):
        result[part + "_fraction"] = values[i, 0] / total if abs(total) >= 1e-6 else None
    return result


def member(cut, wall, floor, clock, start, history):
    tag = f"{cut['pier']}@{cut['z_m']:g}"
    T, L = wall["plate_mm"], wall["length_mm"]
    assert T == (55 if floor <= 5 else 36) and L in (2000, 4000, 6000)
    assert wall["thickness_mm"] == 600 and wall["net_mm"] == 600 - T
    assert wall["fck_MPa"] == 45
    assert np.isfinite(history).all()
    residual = history[:, 0] - history[:, 1:].sum(axis=1)
    check(history[:, 0], history[:, 1:].sum(axis=1))
    for col, key in step_cuts._LIMITS.items():
        vals = history[:, col // 6, col % 6]
        check([vals.min(), vals.max()], cut[key])
    V, N, M = history[:, 1, :3].T
    area = T * L
    cap = .9 * .6 * 345 * area / 1000
    shear = abs(V) / cap
    # Project yield-surface comparison at the same state, no plastic reserve inferred.
    left = 1 - 3 * (V * 1e3 / (.9 * 345 * area))**2
    stress = .9 * 345 * np.sqrt(np.maximum(left, 1e-9))
    nmv = np.maximum(shear, (N * 1e3 / (stress * area))**2 + abs(M) * 4e6 / (stress * area * L))
    assert np.isfinite(nmv).all()
    steps = {f"{part}_{DIM[k][0]}": int(np.argmax(abs(history[:, i, k])))
             for i, part in enumerate(PARTS) for k in range(3)}
    steps["NMV"] = int(np.argmax(nmv))
    it, ir, ip, im = (steps[k] for k in ("total_V", "rc_V", "plate_V", "NMV"))
    assert clock[it] == cut["peak_shear_time_s"]
    check(history[it, :, 0], [cut["at_peak_shear_kN"][k] for k in PARTS])
    rcpeak = abs(float(history[ir, 2, 0]))
    rc = rc_reference(wall, 550., rcpeak)
    check(rc["rc_peak_stress_MPa"], rcpeak * 1000 / (.8 * L * (600 - T)))
    meta = dict(cut=tag, storey=floor, pier=cut["pier"], z_m=cut["z_m"], plate_mm=T,
                net_mm=600-T, gross_mm=600, length_mm=L, gross_area_mm2=600*L, plate_area_mm2=area,
                rc_area_mm2=(600-T)*L, capacity_kN=cap)
    instants = [dict(cut=tag, storey=floor, criterion=key, step=j, time_s=clock[j], record_s=start+clock[j],
                     **snapshot(history[j]), NMV_reference=nmv[j], plate_screen=shear[j],
                     V_balance_kN=residual[j, 0]) for key, j in steps.items()]
    summary = dict(**meta, total_record_s=start+clock[it], **snapshot(history[it]),
                   pier_screen=1.3*abs(history[it, 0, 0])/cap, plate_screen=shear[ip],
                   plate_record_s=start+clock[ip], plate_peak_abs_kN=abs(V[ip]),
                   NMV_reference=nmv[im], NMV_record_s=start+clock[im], exhausted_states=int(sum(left <= 0)),
                   rc_record_s=start+clock[ir], rc_peak_abs_kN=rcpeak,
                   RC_stress_reference=rc["rc_peak_stress_MPa"]/rc["rc_reference_MPa"], **rc,
                   varying_link_shear=bool(np.ptp(history[:, 3, 0]) > 0))
    return summary, instants, abs(residual).max(axis=0)


def floor_rows(data, storey, piers, walls, clock, start):
    table = source(data / "Storey_Forces_History.csv")
    with table.open(encoding="utf-8-sig", newline="") as fp:
        names = next(csv.reader(fp))
    req = [f"S{level}_walls_V{direction}_kN" for level, direction in storey]
    assert len(req) == len(set(req)) == 50
    fs = np.loadtxt(table, delimiter=",", skiprows=1, usecols=[0]+[names.index(k) for k in req])
    assert np.isfinite(fs).all()
    check(fs[:, 0], clock)
    for j, (level, direction) in enumerate(storey, 1):
        v = fs[:, j]
        ix = np.argmax(abs(v))
        keys = [name for name, p in piers.items() if name[0] == direction and int(p["storey"]) == level]
        assert len(keys) == (6 if direction == "X" else 3)
        cap = sum(.9 * .6 * 345 * walls[k]["plate_mm"] * walls[k]["length_mm"] / 1e3 for k in keys)
        ratio = 1.3 * abs(v[ix]) / cap
        check(ratio, storey[level, direction]["use"])
        yield dict(storey=level, axis=direction, pier_count=len(keys), capacity_kN=cap, step=ix,
                   record_s=clock[ix]+start, V_kN=v[ix], storey_screen=ratio)


def main(job_id):
    SOURCES.clear()
    job, data, clock, series, sections, design, samples = binding(job_id)
    start = job["plan"]["start_s"]
    checks = rows(data / "Wall_Shear_ACI_Checks.csv")
    piers = {r["member"]: r for r in checks if r["scope"] == "PIER"}
    storey = {(int(r["storey"]), r["member"].split()[1]): r for r in checks if r["scope"] == "STOREY"}
    walls = {w["pier"]: w for w in design["walls"]}
    assert set(piers) == set(walls) and len(piers) == len(design["walls"]) == 225
    assert len(checks) == 275 and all(r["decides"] == "plate" for r in checks)
    cuts, peaks, worst, errors, planes = [], [], {}, np.zeros(6), {}
    for i, cut in enumerate(sections["cuts"]):
        name = cut["pier"]
        level = int(piers[name]["storey"])
        result, points, balance = member(cut, walls[name], level, clock, start, series[:, i].copy())
        errors = np.maximum(errors, balance)
        cuts.append(result)
        peaks.extend(points)
        worst[name] = max(worst.get(name, 0.), result["pier_screen"])
        planes.setdefault((name.rsplit("_", 1)[0], cut["z_m"]), []).append(i)
    assert len(cuts) == 375 and len(peaks) == 375 * 13 and set(worst) == set(walls)
    for name in piers:
        check(worst[name], piers[name]["use"])
    native = rows(data / "Wall_Pier_Checks.csv")
    assert len(native) == len(piers) and {r["pier"] for r in native} == set(piers)
    for r in native:
        group = [c for c in cuts if c["pier"] == r["pier"]]
        total = max(group, key=lambda c: abs(c["total_V_kN"]))
        concrete = max(group, key=lambda c: c["rc_peak_abs_kN"])
        assert r["shear_basis"] == "TOTAL_ON_GROSS_RC_REFERENCE"
        check(total["z_m"], r["peak_cut_m"])
        check(total["total_record_s"], float(r["peak_s"]) + start)
        for part in PARTS:
            check(total[part + "_V_kN"], r["signed_" + part + "_kN"])
        assert concrete["rc_reference_status"] == r["rc_reference_status"]
        for k in ("rc_peak_abs_kN", "rc_peak_stress_MPa", "rc_reference_MPa", "provided_mm2_per_spacing"):
            check(concrete[k], r[k])
        if concrete["rc_bars_mm2_per_spacing"] is None:
            assert r["rc_bars_mm2_per_spacing"] == ""
        else:
            check(concrete["rc_bars_mm2_per_spacing"], r["rc_bars_mm2_per_spacing"])
    assert len(planes) == len(sections["planes"])
    for r in sections["planes"]:
        ids = planes.pop((r["line"], r["z_m"]))
        # Coincident line sum independent of the shear envelope of each pier.
        v = sum(series[:, i, 0, 0] for i in ids)
        peak = np.argmax(abs(v))
        check(abs(v[peak]), r["shear_kN"])
        assert clock[peak] == r["peak_shear_time_s"]
    assert not planes
    floors = list(floor_rows(data, storey, piers, walls, clock, start))
    high = max(floors, key=lambda r: r["storey_screen"])
    counts = Counter(r["rc_reference_status"] for r in cuts)
    summary = dict(job=job_id, model_sha256=job["model_sha256"], states=len(clock), samples=samples,
                   cuts=len(cuts), planes=len(sections["planes"]), state_cut_pairs=len(clock)*len(cuts),
                   varying_links=sum(r["varying_link_shear"] for r in cuts), plate_Fy_MPa=345,
                   storey_screen=high["storey_screen"], storey_axis=high["axis"], storey=high["storey"],
                   storeys_above=sum(r["storey_screen"]>1 for r in floors),
                   piers_above=sum(val>1 for val in worst.values()), plate_above=sum(r["plate_screen"]>1 for r in cuts),
                   NMV_above=sum(r["NMV_reference"]>1 for r in cuts),
                   RC_at_or_above=counts["AT_OR_ABOVE_STRESS_REFERENCE"],
                   RC_bars_above=counts["ABOVE_BAR_REFERENCE"], RC_within=counts["WITHIN_RC_REFERENCE"])
    assert summary["RC_at_or_above"] + summary["RC_bars_above"] + summary["RC_within"] == len(cuts)
    for key, value in zip(DIM, errors, strict=True):
        summary["max_" + key.rsplit("_", 1)[0] + "_residual_" + key.rsplit("_", 1)[1]] = value
    for key, col in zip(("pier", "plate", "NMV", "RC"),
                        ("pier_screen", "plate_screen", "NMV_reference", "RC_stress_reference"), strict=True):
        row = max(cuts, key=lambda r: r[col])
        summary[col] = row[col]
        summary[key + "_cut"] = row["cut"]
    dest = Path.cwd().parent / "outputs" / "Study45" / "CutCheck" / job_id
    assert dest.resolve() == dest
    if not dest.exists():
        dest.mkdir(parents=True)
    for name, table in (("Sources", list(SOURCES.values())), ("Cuts", cuts), ("Peaks", peaks),
                        ("Floors", floors), ("Summary", [summary])):
        path = dest / (name + ".csv")
        if path.exists():
            with path.open(encoding="utf8", newline="") as fp:
                actual = list(csv.DictReader(fp))
            assert actual == [{k: "" if v is None else str(v) for k, v in r.items()} for r in table], path
        else:
            with path.open("x", encoding="utf8", newline="") as fp:
                writer = csv.DictWriter(fp, fieldnames=list(table[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(table)
    print(summary)


if __name__ == "__main__":
    main(*sys.argv[1:])
