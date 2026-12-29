"""Prepare and check the isolated Preview50 XY trial. No solver or Studio writes.

[REF tools/preview50_queue/README.md]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO.parent / "outputs"
TRIAL = OUT / "Study28/Preview50"
BASE = OUT / "Depth650_4000/Cases"
QUEUE = OUT / "Study32/Queue"
FILE = QUEUE / "HeldManifest.json"
RUNS = Path("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER")
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
BUILD_PIN = "4731685fc975aba2b121472cb12dd3ba821801d83bc1e1c94158ef55c3eb7c3a"
P36_RUNNER = "77ac9631bde03ce45d7939febddf57de34339097c417debca4f150b6c2e2f5fc"
ORDER = [
    (f"M{i}", event)
    for event, order in (("Gorkha", "5012346"), ("Loma Prieta", "0123456"))
    for i in order
]
STAGES = {"GRAVITY", "LOAD_PATH", "IS_INITIAL"} | {
    f"{method}_{state}"
    for method in ("COMBINATIONS", "RAYLEIGH", "DRIFT", "MODAL", "MRSM")
    for state in ("ULS", "SLS")
}
SETTINGS = {
    "beam_axial": 1e-5,
    "beam_core": "CONFINED",
    "braces": "BUCKLING",
    "cd": None,
    "cd_factor": 1.0,
    "column_core": "CONFINED",
    "coupling_beams": "HINGE",
    "damping_percent": 2.5,
    "dt_s": 0.0025,
    "hinge_pinching": "TESTED",
    "hinge_stiffness": 20.0,
    "host_policy": "REPLACE",
    "level": "NONLINEAR_RC",
    "limit_state": "ULS",
    "method": "AUTO",
    "modes": 40,
    "orientation": "XY",
    "peak_part": 1,
    "peak_window": True,
    "recovery": "KRYLOV_ONLY",
    "reinforcement": "DESIGNED",
    "tolerance": 1e-7,
    "wall_boundaries": "ALL_ENDS",
}
PLATES = [55, 55, 50, 45, 40] + [36] * 20
HEIGHTS = [3800 if i in (13, 25) else 4000 for i in range(1, 26)]
CHANNELS = ["V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm"]
CHANNELS += [name.replace("_kN", "_PLATE_kN") for name in CHANNELS]


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read(path):
    return json.loads(path.read_bytes())


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _check_plan(plan, event, start, duration):
    expected = dict(SETTINGS, event=event, start_s=start, duration_s=duration)
    _check(
        _encoded(plan) == _encoded(expected),
        f"{event} does not match the published XY test",
    )


def _baseline_history(folder, duration):
    gate = _read(folder / "Accepted_History_Completion_Gate.json")
    summary = _read(folder / "Case_Summary.json")
    _check(
        gate["status"] == "TRUNCATED_DIAGNOSTIC"
        and gate["time_monotonic"]
        and gate["accepted_channels_finite"]
        and gate["first_time_s"] == 0
        and gate["requested_duration_s"] == gate["achieved_time_s"] == duration
        and 0
        < gate["min_accepted_step_s"]
        <= gate["max_accepted_step_s"]
        <= SETTINGS["dt_s"] + 1e-12
        and summary["convergence_tolerance"] == SETTINGS["tolerance"]
        and summary["status"] == "COMPLETED_TRUNCATED_TRIAL"
        and summary["energy_balance_status"] == "PASS",
        "Incomplete or inconsistent P36 diagnostic",
    )


def _layout(name):
    case, orig = TRIAL / "Cases" / name, BASE / name
    b = _read(TRIAL / "Build" / f"Built{name}.json")
    model, config = _sha(case / MODEL), _sha(case / CONFIG)
    cfg = _read(case / CONFIG)
    t, scope = cfg["core_trial"], cfg["member_scope"]
    _check(
        model == b["model_sha256"] != b["parent"]
        and config == b["config"]
        and scope["parent"] == b["parent"] == _sha(orig / MODEL)
        and b["layout"] == scope["layout"] == cfg["outrigger_layout"]["variant"] == name
        and scope["study"] == "Preview50",
        f"{name} build identity",
    )
    _check(
        cfg["storey_heights_mm"] == HEIGHTS
        and t["plate_schedule_mm"] == PLATES
        and cfg["roof_trial"]["reinforcement_trial_MPa"] == 550
        and b["plated_piers"] == 225
        and t["steel_round_mm"] == [406.4, 20]
        and t["chs_basis"] == "CHS_IS800_PIN_V1",
        f"{name} geometry or steel basis",
    )
    pairs = TRIAL / "Build" / f"Pairs{name}.csv"
    legs = _rows(pairs) if name != "M0" else []
    _check(
        len(legs) == b["pairs"]
        and Counter(x["kind"] for x in legs)
        == Counter({k: b[k] // 2 for k in ("CHS", "FVD")}),
        f"{name} inverted V counts",
    )
    _check(
        all(
            x["layout"] == name
            and float(x["bay_m"]) == 6
            and float(x["rise_m"]) == 3.8
            and math.isclose(float(x["leg_m"]), math.hypot(3, 3.8))
            for x in legs
        ),
        f"{name} leg geometry",
    )
    devices, receipt = [], None
    if b["FVD"]:
        f = (
            case
            / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
            / model
            / "Inverted_V_Review.json"
        )
        r = _read(f)
        devices, receipt = r["proposed"], _sha(f)
        _check(
            r["identity"]["model_sha256"] == model
            and r["identity"]["config_sha256"] == config
            and r["layout"] == name
            and len({d["source_frame"] for d in devices}) == len(devices) == b["FVD"]
            and all(
                d["parameters"]["Cd"] == 5200 and d["parameters"]["alpha"] == 0.4
                for d in devices
            ),
            f"{name} FVD nomination",
        )
    return {
        "layout": name,
        "model_sha256": model,
        "config_sha256": config,
        "parent_sha256": b["parent"],
        "parent_config_sha256": _sha(orig / CONFIG),
        "chs": b["CHS"],
        "fvd": b["FVD"],
        "pairs_sha256": _sha(pairs) if legs else None,
        "fvd_nomination_sha256": receipt,
    }, devices


def _job(layout, devices, event, window, row):
    name = layout["layout"]
    prefix = f"{name}_{event.replace(' ', '-')}_XY_ULS_"
    folder = BASE / name / RUNS
    (old,) = [p for p in folder.glob(prefix + "*") if (p / "Completed.json").is_file()]
    _check(
        re.fullmatch(prefix + r"[0-9]+_[0-9]+", old.name)
        and old.name == row["run"]
        and _sha(old / "Inputs.json") == row["inputs_sha256"]
        and re.fullmatch("[0-9a-f]{64}", row["archive_sha256"])
        and not (old / "Failed.json").exists()
        and _read(old / "Completed.json")["status"] == "NONLINEAR_RC_PROCESS_FINISHED",
        f"{name} {event} completion or archive mismatch",
    )
    card = _read(old / "Inputs.json")
    rc = _read(old / "Nonlinear_RC_Config.json")
    _check(
        card["layout"] == name
        and card["model_sha256"]
        == row["model_sha256"]
        == layout["parent_sha256"]
        == rc["expected_model_sha256"]
        and card["config_sha256"] == layout["parent_config_sha256"],
        f"{name} baseline",
    )
    _check_plan(card["plan"], event, window["start_s"], window["duration_s"])
    _baseline_history(old / "NONLINEAR_RC/XY", window["duration_s"])
    _check(
        _sha(old / "Reinforcement_Design.json") == rc["expected_reinforcement_sha256"]
        and _sha(old / "Wall_Boundary_Zones.json") == rc["expected_boundary_sha256"],
        f"{name} baseline cage or boundaries",
    )
    _check(
        rc["dt_s"] == SETTINGS["dt_s"]
        and rc["convergence_tolerance"] == SETTINGS["tolerance"]
        and rc["beam_axial_stiffness_ratio"] == SETTINGS["beam_axial"]
        and rc["scale"] == 1
        and rc["pair_id"] == event
        and rc["orientations"] == ["XY"]
        and rc["limit_state"] == "ULS"
        and rc["brace_model"] == SETTINGS["braces"]
        and rc["recovery_strategy"] == SETTINGS["recovery"]
        and rc["supplemental_fvd"]
        == {"host_policy": "REPLACE", "devices": card["devices"]}
        and rc["inherent_damping_ratio"] == 0.025
        and rc["all_members_nonlinear"]
        and rc["final_relaxed_tolerance"] is None
        and rc["full_recorders"]
        and rc["member_histories"]
        and rc["wall_coupling_checks"]
        and rc["energy_balance"]
        and rc["nonlinear_walls"]
        and rc["record_start_s"] == window["start_s"]
        and rc["duration_s"] == window["duration_s"],
        f"{name} transient settings",
    )
    for d, reference in zip(devices, card["devices"], strict=True):
        _check(
            all(reference[k] == v for k, v in d.items()), f"{name} FVD host or setting"
        )
    for a, path, rec in zip("AB", ("x_path", "y_path"), card["records"], strict=True):
        _check(
            set(rec) == {"event", "component", "dt", "duration", "source_sha256"}
            and math.isfinite(rec["dt"])
            and 0 < rec["dt"] <= 1
            and math.isfinite(rec["duration"])
            and rec["duration"] >= window["end_s"]
            and rec["event"] == event
            and rec["component"] == a
            and _sha(Path(rc[path]))
            == rec["source_sha256"]
            == window["record_sha256"][a],
            f"{event} {a} waveform",
        )
    idx = _read(old / "NONLINEAR_RC/XY/Member_History_Index.json")
    (group,) = [g for g in idx["groups"] if len(g["members"]) == 375]
    ch = group["channels"]
    _check(
        ch == (CHANNELS[:7] if event == "Loma Prieta" and name != "M6" else CHANNELS)
        and idx["step_s"] == 0.02,
        f"{name} {event} recorder signature",
    )
    return dict(
        **layout,
        id=prefix + "1",
        state="HELD",
        plan=card["plan"],
        records=card["records"],
        baseline_run=old.name,
        baseline_inputs_sha256=row["inputs_sha256"],
        baseline_zip_sha256=row["archive_sha256"],
        baseline_plate_channels=len(ch) - 6,
        check=[
            "python",
            "-B",
            "tools/preview50_queue/stage.py",
            "check",
            "--job",
            prefix + "1",
        ],
    )


def _manifest():
    raw = b"".join(
        (TRIAL / "Build" / f"BuiltM{i}.json").read_bytes().replace(b"\r\n", b"\n")
        for i in range(7)
    )
    _check(
        hashlib.sha256(raw).hexdigest() == BUILD_PIN, "Preview50 build receipts changed"
    )
    windows = _read(REPO / "REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json")[
        "intervals"
    ]
    archive = _rows(OUT / "Study22/P36/Windows.csv")
    layouts = {f"M{i}": _layout(f"M{i}") for i in range(7)}
    jobs = []
    for name, event in ORDER:
        (window,) = [
            w
            for w in windows
            if (w["event"], w["order"], w["part"]) == (event, "XY", 1)
        ]
        (row,) = [
            r
            for r in archive
            if (r["layout"], r["earthquake"], r["direction"], r["part"])
            == (name, event, "XY", "1")
        ]
        jobs.append(_job(*layouts[name], event, window, row))
    return {
        "schema": "Preview50-held-XY-v1",
        "study": "Preview50",
        "state": "HELD",
        "jobs": jobs,
        "build_pin": BUILD_PIN,
        "plate_mm": PLATES,
        "heights_mm": HEIGHTS,
        "force_recorders": {
            "cuts": 375,
            "channels": CHANNELS,
            "simultaneous_every_accepted_step": True,
            "member_histories": True,
            "energy_balance": True,
            "wall_coupling_checks": True,
        },
        "acceptance": "NOT_VERIFIED",
    }


def _encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _publish(path, data):
    payload = _encoded(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)


def _verify(path, expected):
    _check(
        path.read_bytes().replace(b"\r\n", b"\n") == _encoded(expected),
        "Manifest changed",
    )


def _solved(path, job):
    if not path.is_file():
        return False
    info = _read(path)
    return (
        info["status"] == "FINISHED"
        and info["model_sha256"] == job["model_sha256"]
        and info["config_sha256"] == job["config_sha256"]
        and len(info["jobs"]) == len(STAGES)
        and {s["key"] for s in info["jobs"] if s["status"] == "DONE"} == STAGES
    )


def _attempted(case, queue, job):
    stem = job["layout"] + "_" + job["plan"]["event"].replace(" ", "-") + "_XY_ULS_"
    return (queue / "Attempts" / job["id"]).exists() or any(
        (case / RUNS).glob(stem + "*")
    )


def _resource_holds(workers, available_gib, disk_gib):
    reasons = []
    if workers != 0:
        reasons.append("P36 queue active or pending")
    if not available_gib >= 4.25 or not disk_gib >= 18:
        reasons.append("insufficient memory or disk")
    return reasons


def _runtime_hold(engine, case):
    # A new implementation must be reviewed against these contracts before any dispatch is added.
    path = "components/nonlinear_time_history/damped_outrigger.py"
    runners = [engine / path, case / "OpenSees_Runtime_V118" / path]
    if not all(p.is_file() for p in runners):
        return "missing nonlinear runtime"
    if any(_sha(p) == P36_RUNNER for p in runners):
        return "P36 runner lacks Preview50 cage, boundary, transfer and recorder validation"
    return "unreviewed nonlinear runtime change"


def _check_job(job):
    import psutil

    name = job["layout"]
    case = TRIAL / "Cases" / name
    live = _read(BASE / "Nonlinear_Queue/20261227_215741/Status.json")
    pending = sum(j["status"] != "DONE" for j in live["jobs"])
    holds = _resource_holds(
        pending,
        psutil.virtual_memory().available / 2**30,
        shutil.disk_usage(QUEUE).free / 2**30,
    )
    if len(live["jobs"]) != 131:
        holds.append("unrecognized P36 queue")
    if not _solved(TRIAL / "Build" / f"Solved{name}.json", job):
        holds.append("elastic completion missing or inconsistent")
    if _attempted(case, QUEUE, job):
        holds.append("existing attempt")
    studio = case / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio" / job["model_sha256"]
    if not (studio / "Motions/Linked_Motions.json").is_file():
        holds.append("unlinked Preview50 motions")
    if not (case / RUNS / "Coupling_Beam_Demand").exists():
        holds.append("no Preview50 coupling demand")
    if job["fvd"]:
        holds.append("numerical FVD nomination requires Preview50 handling")
    holds.append(_runtime_hold(TRIAL / "Engine", case))
    print(job["id"], "HELD", " | ".join(holds))
    return 2


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify", "check"))
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.job and args.action != "check":
        parser.error("--job applies to check only")
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    data = _manifest()
    if args.action == "build":
        _publish(FILE, data)
    _verify(FILE, data)
    print(len(data["jobs"]), "held jobs", _sha(FILE))
    if args.action == "check":
        jobs = [
            job for job in data["jobs"] if args.job is None or job["id"] == args.job
        ]
        if not jobs:
            parser.error("Unknown job")
        return max(_check_job(job) for job in jobs)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
