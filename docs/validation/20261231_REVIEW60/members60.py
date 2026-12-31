"""[REF docs/source/docs/validation/20261231_REVIEW60/members60.py.md]
Offline, read-only T3 member audit. From repository root, pass a fresh output directory.

Use the archived Review 49 section methods and T1 interaction routines. No solver.
The M0 manifest deliberately excludes partial runs. The archive of run files
must be available under ../outputs/OutriggerBeams/T3/Critical/Runs.
"""

import argparse
from collections import defaultdict
import csv
import io
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Keep assertions enabled")
sys.dont_write_bytecode = True
for k in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

repo = Path.cwd()
out = repo.parent / "outputs"
sys.path.insert(0, str(repo / "docs/validation/20261230_FVD_T1"))
import members as m
from members import r
from components.nonlinear_time_history import bar_pack

FINISHED = "0b776d29461c185f6c2560813f3fe0c8ecf2168acc96732e5d0523978022d82c"
PINS = {
    "Column_Axial_History.csv": "b3e59fc9e5f5fbbb40ac6f2246f70fbe44a7688755815fb674f50beb6b0cd306",
    "Member_States.csv": "4d8afcdc21e6fbadd7b4ddd8cd1234b1104cfe0bc70debb3d6c1ff582def3145",
    "Member_History_Index.json": "b1ab4be978f8c9cd75b7e4bd7d3e331ae1f0cadc2bead69d69e19515725732f0",
    "Full_Recorder_Index.json": "8d80cadd0cd631575e19487dd28568a251a310fc6bf45a2d18430f7567bcf027",
    "Concurrent_Final_Frame_Actions.csv": "bfcebe31caf22db436759e7798bad59c8a35d011d528d0e641622f871cb0aacc",
    "Buckling_Braces.json": "03d4823a01ccd3e99ed8f39b8e375e064d116bea3665a308a9c1b5308db4f542",
    "Energy_Balance.json": "b0742067f81285d5f365b35f50e4335154aea300e6351dd31a47f91b438a232e",
}


def write(path, job, rows):
    """[REF docs/source/docs/validation/20261231_REVIEW60/members60.py.md]"""
    b = io.StringIO(newline="")
    w = csv.DictWriter(b, fieldnames=["job", *rows[0].keys()], lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({"job": job, **row})
    data = b.getvalue().encode()
    if path.exists():
        assert data == path.read_bytes(), path
    else:
        with path.open("xb") as f:
            f.write(data)


def beams(run, aligned, start):
    """[REF docs/source/docs/validation/20261231_REVIEW60/members60.py.md]"""
    names, labels, values = run["members"].group("BEAM")
    (tags,) = [
        x["tags"] for x in run["members"].index["groups"] if x["category"] == "BEAM"
    ]
    states = {int(x["element"]): x for x in run["states"] if x["category"] == "BEAM"}
    sizes = {r.rd.FRAME_TAG + i: b for b in aligned["beams"] for i in b["segments"]}
    concurrent = r.rd.beam_shear_torsion(run, aligned)
    assert len(concurrent) == len(tags) == 3300 and set(tags) == set(states)
    result = defaultdict(list)
    for i, (tag, name, line) in enumerate(zip(tags, names, concurrent, strict=True)):
        _, floor, obj, demand, cap = line
        s, size = states[tag], sizes[tag]
        assert name == obj == s["member"]
        w, d = size["width_mm"], size["depth_mm"]
        v1, v2, torque = (
            values[:, i, labels.index(key)].astype(float) for key in ("VY", "VZ", "T")
        )
        limit = r.rd.cracking_torque(w, d, size["fck_MPa"])
        equiv = np.hypot(v1, v2) + 1.6 * np.minimum(abs(torque), limit) / (w / 1000)
        k = int(equiv.argmax())
        np.testing.assert_allclose(equiv[k], demand, rtol=1e-9)
        result[name].append(
            dict(
                beam=name,
                storey=int(floor),
                receiver="None",
                critical_segment=tag,
                width_mm=w,
                depth_mm=d,
                shear_torsion_record_s=start + float(run["members"].time[k]),
                sampled_equivalent_kN=demand,
                limit_kN=cap,
                sampled_equivalent_use=demand / cap,
                shear_use=float(s["shear_kN"]) / cap,
                core_use=float(s["core_ratio"]),
                yield_ref=float(s["yield_ratio"]),
                yielded=int(s["state"] == "YIELDED"),
            )
        )
    rows = []
    for name, segments in result.items():
        peak = max(segments, key=lambda x: x["sampled_equivalent_use"])
        row = dict(
            peak, segments=len(segments), yielded=sum(x["yielded"] for x in segments)
        )
        for key in ("shear_use", "core_use", "yield_ref"):
            row[key] = max(x[key] for x in segments)
        rows.append(row)
    assert len(result) == 750
    return rows


def audit(destination):
    """[REF docs/source/docs/validation/20261231_REVIEW60/members60.py.md]"""
    event, start, count = "Loma Prieta", 4.355, 2258
    run_name = "M0_Loma-Prieta_XY_ULS_1"
    job = "OutriggerBeamsT3_" + run_name
    target = out / "OutriggerBeams/T3/Critical/Runs" / job
    end = r.read(target / "Finished.json", FINISHED)
    identity = r.read(target / "Identity.json", end["identity_sha256"])
    assert identity["job"]["id"] == job and end["run"] == run_name
    assert end["cuts"]["states"] == count and end["cuts"]["peak_matches"] == 375
    assert end["gate"]["accepted_channels_finite"] and end["gate"]["time_monotonic"]
    assert end["gate"]["status"] == "TRUNCATED_DIAGNOSTIC"
    folder = target / end["run"]
    assert not any(
        (p / f).exists()
        for p in (folder, target)
        for f in ("Failed.json", "Error.json")
    )
    r.sha(folder / "Completed.json", end["completed_sha256"])
    card = r.read(folder / "Inputs.json", identity["binding"]["inputs_sha256"])
    assert card["plan"] == identity["job"]["plan"]
    plan = card["plan"]
    assert [
        plan[k]
        for k in (
            "event",
            "orientation",
            "limit_state",
            "peak_part",
            "duration_s",
            "start_s",
            "tolerance",
        )
    ] == [event, "XY", "ULS", 1, 5.5, start, 1.0e-7]
    print(job)
    data = folder / "NONLINEAR_RC/XY"
    for name, digest in PINS.items():
        r.sha(data / name, digest)
    r.sha(data / "Member_History.f32", end["member_sha256"])
    design = r.read(
        folder / "Reinforcement_Design.json",
        identity["config"]["expected_reinforcement_sha256"],
    )
    model = r.read(
        data.parent / "isolated_model" / r.rt.MODEL, identity["job"]["model_sha256"]
    )
    run = r.result_book.load_run(folder)
    clock = np.loadtxt(
        data / "Column_Axial_History.csv", delimiter=",", skiprows=1, usecols=[0]
    )
    samples = len(run["members"].time)
    assert len(clock) == end["gate"]["accepted_states"] == count and samples == 276
    assert clock[0] == 0 and clock[-1] == 5.5 and np.all(np.diff(clock) > 0)
    assert not run["index"]["unread_elements"] and run["index"]["samples"] == len(clock)
    ends, flags, _ = m._pmm(
        run, data, design, clock, start=start, samples=samples, alternatives=False
    )
    states = {x["member"]: x for x in run["states"] if x["category"] == "COLUMN"}
    assert len(states) == 450
    for x in ends:
        state = states[x["column"]]
        x.update(
            member_yield_reference=state["yield_ratio"],
            member_core_use=state["core_ratio"],
        )
    # Verify the baseline has no braces, devices or corresponding apex receivers.
    assert not any(f["category"] == "BRACE" for f in model["frames"])
    assert not r.read(data / "Buckling_Braces.json")["braces"]
    assert not (data / "Brace_History.csv").exists()
    assert not any(g["category"] == "BRACE" for g in run["members"].index["groups"])
    assert not card["devices"] and not run["index"]["devices"]
    assert not (data / "Device_Accepted_Step_History.csv").exists()
    assert not (data / "Device_Demand_Summary.csv").exists()
    # Beam shear strength is available from the installed bar pack alone.
    aligned = bar_pack.design_rows(design)
    assert len(r.rd.shear_strengths(aligned)) == 3750
    beam_out = beams(run, aligned, start)
    assert not any("joint" in x.lower() for x in run["index"]["histories"])
    print(
        "Number of PMM flags, affected ends, affected columns",
        len(flags),
        sum(x["above"] > 0 for x in ends),
        len({x["column"] for x in flags}),
    )
    energy = r.read(data / "Energy_Balance.json")
    assert energy["max_relative_error"] <= energy["tolerance"]
    assert energy["final"]["time_s"] == 5.5
    assert energy["final"]["device_kJ"] == 0
    coverage = dict(
        states=count,
        matched_samples=samples,
        unsampled=count - samples,
        beam_segments=sum(x["segments"] for x in beam_out),
        beams=len(beam_out),
        beam_yield_flags=sum(x["yielded"] > 0 for x in beam_out),
        receiver_count=0,
        columns=len(states),
        pmm_points=len(ends) * samples,
        pmm_flags=len(flags),
        pmm_ends=sum(x["above"] > 0 for x in ends),
        pmm_columns=len({x["column"] for x in flags}),
        dynamic_joint_history="UNAVAILABLE",
        braces=0,
        devices=0,
        work_sign="ABSENT",
        closure_error=energy["max_relative_error"],
    )
    destination.mkdir(parents=True, exist_ok=True)
    for name, rows, keys in [
        ("Coverage", [coverage], []),
        ("Beam", beam_out, ["sampled_equivalent_use", "core_use", "yield_ref"]),
        ("Column", ends, ["ratio"]),
        ("ColumnFlags", flags, []),
    ]:
        if not rows:
            continue
        for k in keys:
            obj = max(rows, key=lambda x: x[k])
            print(name, k, next(iter(obj.values())), obj[k])
        write(destination / f"M0{name}60.csv", job, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    dest.mkdir(parents=True, exist_ok=True)
    r.prepare(out)
    audit(dest / "M0")
