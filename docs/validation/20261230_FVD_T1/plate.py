"""Reconcile the sampled and accepted-step T1 plate references without running OpenSees.

[REF docs/source/docs/validation/20261230_FVD_T1/plate.py.md]
[REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
"""
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from components.nonlinear_time_history import wall_steel_plates as steel
from tools.preview50_wall import coverage

# These receipts bind the identity, signed cuts, member stream and completion together.
_FINISHED = {
    "M0": "fdb2078f0e0b6e0cb99b788cd21ec60ef1e6f4302a20702ce6e0f8a20eb5f829",
    "M1": "b819d23cc809c28640fb03529b3302d310e23b1ea6da866b0943870ec40a2df2",
    "M2": "2ffb5ab7aa95c56c79e3650a0efa0acb9c7b49819f08c7876a180951bcc0821a",
    "M3": "de581eefbd010ccafee5fbc68f687b9783892e80fa5e72482640966c411f47a9",
}
_PLAN = [55] * 5 + [36] * 20


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _read(path):
    return json.loads(path.read_bytes())


def _aligned(folder, data, info, done):
    """Check all accepted forces and timestamps against the independent saved outputs."""
    cuts = folder / "SignedCuts"
    fields = list(coverage.CHANNELS)
    channels = fields + [f"{kind}_{c}" for kind in ("RC", "LINK") for c in fields[:6]]
    sections = _read(data / "Wall_Pier_Section_Forces.json")
    index = _read(data / "Member_History_Index.json")
    group, ordered = coverage._group(index, sections["cuts"], 375, 225)
    _check(info["schema"] == "OutriggerBeamsT1-pier-v1" and info["channels"] == channels
           and group["channels"] == fields and ordered == sections["cuts"]
           and info["cuts"] == [[r["pier"], r["z_m"]] for r in ordered], "Channel or location mismatch")
    binary = cuts / "Actions.f64"
    member = data / index["data"]
    _check(_sha(binary) == info["data_sha256"] == done["cuts"]["data_sha256"]
           and _sha(member) == done["member_sha256"], "Recorder digest mismatch")
    raw = np.memmap(binary, mode="r", dtype="<f8").reshape(-1, 9001)
    t = raw[:, 0]
    a = raw[:, 1:].reshape(-1, 375, 24)
    gate = done["gate"]
    with (data / "Energy_Balance.csv").open(encoding="utf-8-sig", newline="") as stream:
        clock = [float(r["time_s"]) for r in csv.DictReader(stream)]
    _check(len(t) == info["states"] == sections["samples"] == done["cuts"]["states"]
           == gate["accepted_states"] and done["cuts"]["peak_matches"] == 375
           and t[0] == 0 and t[-1] == gate["achieved_time_s"] == sections["through_s"] == 5.5
           and gate["accepted_channels_finite"] and gate["time_monotonic"]
           and np.array_equal(t, clock) and np.all(np.diff(t) > 0), "Accepted clock mismatch")
    for chunk in np.array_split(a, 16):
        _check(np.isfinite(chunk).all() and np.allclose(
            chunk[:, :, :6], chunk[:, :, 6:12] + chunk[:, :, 12:18] + chunk[:, :, 18:],
            rtol=1e-10, atol=1e-6), "Signed section imbalance")
    peak = np.abs(a[:, :, 0]).argmax(axis=0)
    split = [[r["at_peak_shear_kN"][k] for k in ("total", "plate", "rc", "link")] for r in ordered]
    _check(np.array_equal(t[peak], [r["peak_shear_time_s"] for r in ordered])
           and np.allclose(a[peak, np.arange(375), ::6], split, rtol=1e-10, atol=1e-6), "Peak split mismatch")
    history = np.memmap(member, mode="r", dtype="<f4").reshape(-1, index["columns"])
    col = 1 + group["first"]
    samples = history[:, col:col + 4500].reshape(-1, 375, 12)
    ti = t.astype("<f4")
    ids = np.searchsorted(ti, history[:, 0])
    _check(np.all(np.diff(ti) > 0) and ids[0] == 0 and ids[-1] == len(t) - 1
           and np.all(np.diff(ids) > 0) and np.array_equal(ti[ids], history[:, 0])
           and np.array_equal(a[ids, :, :12].astype("<f4"), samples), "Sample or clock mismatch")
    return a, t, samples, ids


def _extract(root, layout):
    run = f"{layout}_Loma-Prieta_XY_ULS_1"
    target = root / "Runs" / f"OutriggerBeamsT1_{run}"
    folder = target / run
    data = folder / "NONLINEAR_RC/XY"
    _check(_sha(target / "Finished.json") == _FINISHED[layout] and not (folder / "Failed.json").exists(),
           "Unrecognized or failed diagnostic")
    done = _read(target / "Finished.json")
    identity = _read(target / "Identity.json")
    job = identity["job"]
    binding = identity["binding"]
    capture = _read(target / "Capture.json")
    info = _read(folder / "SignedCuts/Receipt.json")
    design = _read(folder / "Reinforcement_Design.json")
    _check(done["run"] == run and _sha(target / "Identity.json") == done["identity_sha256"]
           and _sha(folder / "Completed.json") == done["completed_sha256"]
           and _sha(folder / "Inputs.json") == binding["inputs_sha256"]
           and _sha(folder / "SignedCuts/Receipt.json") == capture["receipt_sha256"]
           and _sha(root / "Bars" / layout / "Verified.json") == identity["bars_sha256"]
           and capture["states"] == info["states"] and info["identity"] == binding == capture["binding"]
           and job["id"] == binding["job"] == target.name and binding["start_s"] == 4.355
           and job["plate_schedule_mm"] == design["plate_schedule_mm"] == _PLAN
           and design["table_digest_sha256"] == job["design_table_sha256"]
           and all(job[k] == design[k] == binding[k] for k in ("model_sha256", "config_sha256")),
           "Wrong common T1 run, assignment or inputs")
    a, t, samples, ids = _aligned(folder, data, info, done)
    walls = {w["pier"]: w for w in design["walls"]}
    names, z = zip(*info["cuts"])
    _check(len(design["walls"]) == len(walls) == 225 and set(walls) == set(names), "Missing wall")
    levels = sorted({w["z_m"] for w in walls.values()})
    floor = np.array([levels.index(walls[name]["z_m"]) + 1 for name in names])
    length, plate, net = np.array([(walls[p]["length_mm"], walls[p]["plate_mm"], walls[p]["net_mm"])
                                   for p in names]).T
    _check(len(levels) == 25 and np.all(np.bincount(floor)[1:] == 15)
           and np.all(plate == np.array(_PLAN)[floor - 1]) and np.all(net + plate == 600)
           and (steel.FY, steel.STRENGTH_FACTOR, steel.SHEAR_YIELD) == (345., .9, .6),
           "Unexpected section or reference constants")
    sampled = np.stack([steel.elastic_use(walls[p], *[samples[:, k, c].astype(float) for c in (7, 8)],
                                         np.abs(samples[:, k, 6]).astype(float))[1]
                        for k, p in enumerate(names)], axis=1)
    # N/mm, with V converted to force per unit width. M in kN m -> N mm.
    v = 1e3 * np.abs(a[:, :, 6]) / length
    n = 1e3 * a[:, :, 7] / length
    m = 4e6 * np.abs(a[:, :, 8]) / length**2

    def evaluate(thickness, fy=345., phi=.9):
        available = (phi * fy * thickness)**2 - 3 * v**2
        _check(np.all(available > 0), "Shear exhausted the interaction surface")
        shear = v / (.6 * phi * fy * thickness)
        return np.maximum(shear, n**2 / available + m / np.sqrt(available))

    ref = evaluate(plate)
    _check(np.allclose(ref[ids], sampled, atol=1e-6, rtol=1e-6), "Interaction reproduction mismatch")
    shear = v / (.6 * .9 * 345 * plate)
    reduced = np.sqrt((.9 * 345 * plate)**2 - 3 * v**2)
    # Invert x^2 - m*x - n^2 = 0 for x = thickness times reduced normal stress.
    required = .5 * (m + np.sqrt(m**2 + 4 * n**2))
    minimum = np.maximum(np.sqrt(required**2 + 3 * v**2), v / .6) / (.9 * 345)
    _check(np.isclose(evaluate(minimum.max(axis=0)).max(axis=0), 1.).all(), "Inverse check failed")
    start = binding["start_s"]

    def point(k):
        i = int(ref[:, k].argmax())
        q = int(sampled[:, k].argmax())
        total, vp, rc, link = a[i, k, ::6]
        return dict(layout=layout, storey=int(floor[k]), pier=names[k], z_m=z[k], plate_mm=plate[k],
                    sampled_ref=sampled[q, k], sampled_record_s=round(t[ids[q]] + start, 9),
                    peak_ref=ref[i, k], peak_record_s=round(t[i] + start, 9), state_index=i,
                    N_plate_kN=a[i, k, 7], M_plate_kNm=a[i, k, 8], V_plate_kN=vp, V_total_kN=total,
                    V_RC_kN=rc, V_link_kN=link, plate_pct=100 * vp / total if abs(total) > 1e-6 else "",
                    axial_term=(n[i, k] / reduced[i, k])**2, bending_term=m[i, k] / reduced[i, k],
                    shear_at_peak=shear[i, k], cut_min_mm=minimum[:, k].max())

    over = ref > 1
    flagged = np.flatnonzero(over.any(axis=0))
    top = point(int(ref.max(axis=0).argmax()))
    q, k = np.unravel_index(sampled.argmax(), sampled.shape)
    schedule = np.where(floor == 1, 70, np.where(floor == 2, 60, plate))
    summary = dict(top, states=len(t), samples=len(ids), cuts_over=len(flagged),
                   piers_over=len({names[k] for k in flagged}), states_over=int(over.any(axis=1).sum()),
                   sampled_ref=sampled[q, k], sampled_record_s=round(t[ids[q]] + start, 9),
                   sampled_pier=names[k], sampled_z_m=z[k], max_shear_ref=shear.max(),
                   ref_335=evaluate(plate, 335).max(), ref_phi1=evaluate(plate, phi=1.).max(),
                   S1_min_mm=minimum[:, floor == 1].max(), S2_min_mm=minimum[:, floor == 2].max(),
                   S1_65=evaluate(np.where(floor == 1, 65, plate)).max(),
                   S1_70=evaluate(np.where(floor == 1, 70, plate)).max(),
                   S1_70_S2_60=evaluate(schedule).max(), S1_70_S2_60_335=evaluate(schedule, 335).max())
    floors = []
    for level in range(1, 26):
        loc = np.flatnonzero(floor == level)
        k = loc[ref[:, loc].max(axis=0).argmax()]
        floors.append(dict(layout=layout, storey=level, plate_mm=plate[k], pier=names[k], z_m=z[k],
                           peak_ref=ref[:, k].max(), max_shear_ref=shear[:, loc].max(),
                           cuts_over=int(over[:, loc].any(axis=0).sum()), fixed_min_mm=minimum[:, loc].max()))
    source = dict(layout=layout, run=run, start_s=start, duration_s=t[-1], finished_sha256=_FINISHED[layout],
                  receipt_sha256=capture["receipt_sha256"], cuts_sha256=info["data_sha256"],
                  member_sha256=done["member_sha256"], design_sha256=_sha(folder / "Reinforcement_Design.json"),
                  index_sha256=_sha(data / "Member_History_Index.json"), bars_sha256=identity["bars_sha256"],
                  inputs_sha256=binding["inputs_sha256"], model_sha256=binding["model_sha256"],
                  x_sha256=job["motion_x_sha256"], y_sha256=job["motion_y_sha256"])
    return [summary], [point(k) for k in flagged], floors, [source]


def _main(outputs, target):
    root = outputs / "OutriggerBeams/T1/Nonlinear_M0_M6"
    tables = [sum(group, []) for group in zip(*(_extract(root, name) for name in _FINISHED))]
    _check(len({(r["x_sha256"], r["y_sha256"]) for r in tables[3]}) == 1, "Unmatched motions")
    target.mkdir(parents=True, exist_ok=False)
    for name, rows in zip(("PlateSummary", "PlateFlags", "PlateFloors", "PlateSource"), tables, strict=True):
        with (target / (name + ".csv")).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    _main(*map(Path, sys.argv[1:]))
