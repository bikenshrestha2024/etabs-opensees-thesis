"""Recover the completed M1 and M3 T3 reports from saved data, with no solver access.

[REF docs/source/docs/validation/20261231_REVIEW63/review63.py.md]
"""

import csv
import hashlib
import json
import math
from pathlib import Path

import sys

repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(repo))
from components.nonlinear_time_history import bar_pack, record_demands, result_book
from components.ui import trial_t3_reports as local

base = repo.parent / "outputs"
study = base / "Study63"
critical = base / "OutriggerBeams/T3/Critical"


sys.path.insert(0, str(repo / "docs/validation/20261231_REVIEW60"))
import confinement60 as cf

RECEIPTS = {
    "M1": (
        "Gorkha",
        3124,
        "ed173e5539f6d6e3404b074a6087f768bb0bebb75a963a106ade56f1f89b4914",
    ),
    "M3": (
        "Gorkha",
        3122,
        "4c16ab0e4a8dd7e12e7a90d00b04c02cdf67745569be779ed6dc2f5a3ae23d5f",
    ),
}


series = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"


def _load(p):
    return json.loads(p.read_bytes())


def _sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _save(dest, records):
    with dest.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(records[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def _build(layout, dest):
    assert __debug__ and not dest.exists()
    event, states, pin = RECEIPTS[layout]
    job = f"OutriggerBeamsT3_{layout}_{event}_XY_ULS_1"
    target = critical / "Runs" / job
    assert _sha(target / "Finished.json") == pin
    folder = target / job.removeprefix("OutriggerBeamsT3_")
    data = folder / "NONLINEAR_RC/XY"
    native = critical / "Reports" / job
    title = f"Depth650_Review_63_{layout}_{event}_XY"
    result = local.read(folder)
    assert (
        result["layout"] == layout
        and result["states"] == states
        and result["over"] == 0
    )
    end = _load(target / "Finished.json")
    src = _load(target / "Identity.json")
    case = _load(data / "Case_Summary.json")
    energy = _load(data / "Energy_Balance.json")
    jobinfo = src["job"]
    (row,) = [i for i in _rows(series / "REVIEW_57/T3_Inputs57.csv") if i["job"] == job]
    assert row["identity_sha256"] == end["identity_sha256"]
    assert _sha(data / "Member_History.f32") == end["member_sha256"]
    assert _sha(folder / "SignedCuts/Actions.f64") == end["cuts"]["data_sha256"]
    assert (
        _sha(folder / "SignedCuts/Receipt.json")
        == _load(target / "Capture.json")["receipt_sha256"]
    )
    assert case["completion_gate"] == end["gate"] and case["record_start_s"] == float(
        row["start_s"]
    )
    assert _load(data / "NLTHA_Active_Foundation_Supports.json")["active_count"] == 32
    diag = case["diagnostics"]
    assert (
        diag["accepted_steps"] == states - 1
        and diag["failed_attempts"] == diag["bisections"] == states - 3001
    )
    assert (
        diag["accepted_test_tolerance"] == 1e-7
        and diag["final_relaxed_tolerance"] is None
    )
    last = [
        line
        for line in (critical / "Logs" / (job + ".log"))
        .read_text(encoding="utf-8", errors="replace")
        .splitlines()
        if "EXPLORATORY PROGRESS" in line
    ][-1]
    assert "/7.500s" in last and "relaxed_steps=0" in last
    assert energy["status"] == "PASS" and energy["final"]["time_s"] == 7.5
    for f, h in case["response_artifacts_sha256"].items():
        assert _sha(data / f) == h
    for axis, source in zip(
        "xy", _load(folder / "Inputs.json")["records"], strict=True
    ):
        assert source["source_sha256"] == jobinfo[f"source_{axis}_sha256"]
    links = [
        i for i in _rows(series / "REVIEW_57/Exchange57.csv") if i["layout"] == layout
    ]
    assert len(links) == 3
    for i in links:
        assert (
            i["model_sha256"] == jobinfo["model_sha256"]
            and i["config_sha256"] == jobinfo["config_sha256"]
        )
        assert _sha(critical.parent / i["file"]) == i["sha256"]
    run = result_book.load_run(folder)
    design = bar_pack.design_rows(
        _load(folder / "Reinforcement_Design.json"), bar_pack.linear_results(folder)
    )
    members = record_demands.member_rows(run, design)
    assert members
    full, peaks = [], []
    for k in sorted({x["check"] for x in members}):
        spec = record_demands.CHECKS[k]
        checks = [x for x in members if x["check"] == k]
        for x in checks:
            assert math.isfinite(x["use"]) and math.isclose(
                x["demand"] / x["limit"], x["use"]
            )
        v = max(checks, key=lambda x: x["use"])
        role = "Reference" if spec.side else "Screen"
        full.extend(dict(**x, role=role, unit=spec.unit) for x in checks)
        peaks.append(
            dict(
                **v,
                role=role,
                unit=spec.unit,
                family=spec.member,
                title=spec.title,
                rows=len(checks),
                over=sum(x["use"] > 1 for x in checks),
                basis=spec.basis,
            )
        )
    refs = [p for p in peaks if p["role"] == "Reference"]
    flags = sum(p["use"] > 1 for p in refs)

    start = case["record_start_s"]
    assert len(peaks) == len(_rows(native / "Member_Checks.csv"))
    assert len(peaks) - len(refs) == result["screens"] and flags == result["refs"] + 1
    assert 1 < next(p["use"] for p in refs if p["check"] == "coupling_shear") < 1.0001
    assert max(p["use"] for p in peaks if p["role"] == "Screen") < 1
    assert _sha(folder / "Completed.json") == end["completed_sha256"]
    assert _sha(target / "Identity.json") == row["identity_sha256"]
    assert src == _load(critical / "Prepared" / job / "Identity.json")
    bar = critical / "Bars" / layout
    assert _sha(bar / "Verified.json") == row["bars_sha256"] == src["bars_sha256"]
    assert all(
        _sha(bar / name) == digest
        for name, digest in _load(bar / "Verified.json")["sha256"].items()
    )
    conf = _load(bar / cf.LEDGER)
    pack = _load(folder / cf.PACK)
    assert _sha(folder / cf.PACK) == conf["design_sha256"] == _sha(bar / cf.PACK)
    assert (
        pack["steel_fy_MPa"] == 550
        and pack["plate_schedule_mm"] == [55] * 5 + [36] * 20
        and pack["confine_all_ends"]
    )
    assert len(pack["coupling_beams"]) == 100 and all(
        x["fck_MPa"] == 45 for x in pack["coupling_beams"]
    )
    cf.check_config(folder, src)
    cf.verify_frames(
        pack, conf, {c["section"]: c for c in _load(critical / "FrameCores.json")}
    )
    _, ends = cf.verify_walls(pack, conf, _load(bar / cf.ZONES))
    strains = cf.actual(layout, folder, conf, ends, row)
    inventory = {
        r["category"]: r
        for r in _load(data / "Nonlinear_Member_Inventory.json")["members"]
    }
    assert inventory["DAMPER"]["elements"] == 0 and energy["final"]["device_kJ"] == 0
    assert (
        inventory["STEEL BRACE"]["elements"]
        == inventory["STEEL BRACE"]["nonlinear"]
        == int(row["braces"])
    )

    def counts(cutoff):
        return [
            sum(x["use"] >= cutoff for x in full if x["check"] == key)
            for key in ("brace_compression", "brace_tension")
        ]

    assert all(
        sum(x["check"] == k for x in full) == int(row["braces"])
        for k in ("brace_compression", "brace_tension")
    )
    dest.mkdir(parents=True)
    _save(dest / f"{layout}Strains63.csv", strains)
    _save(dest / f"{layout}Checks63.csv", full)
    _save(dest / f"{layout}Peaks63.csv", peaks)
    _save(dest / f"{layout}Exchange63.csv", links)
    _save(
        dest / f"{layout}Window63.csv",
        [
            dict(
                job=job,
                start_s=start,
                end_s=start + 7.5,
                achieved_s=7.5,
                steps=states - 1,
                states=states,
                bisected=states - 3001,
                relaxed=0,
                tolerance=1e-7,
                drift_X=result["drift"]["X"],
                drift_Y=result["drift"]["Y"],
                base_X_kN=case["peak_base_shear_X_kN"],
                base_Y_kN=case["peak_base_shear_Y_kN"],
                input_kJ=energy["final"]["input_kJ"],
                device_kJ=energy["final"]["device_kJ"],
                balance_error_max=energy["max_relative_error"],
                model=row["model_sha256"],
                identity=row["identity_sha256"],
                source_A=jobinfo["source_x_sha256"],
                source_B=jobinfo["source_y_sha256"],
                record=case["record_sha256"],
                finished_sha256=_sha(target / "Finished.json"),
                original_docx=_sha(native / "Run_Report.docx"),
                original_xlsx=_sha(native / "Run_Report.xlsx"),
                automatic_checks=_sha(native / "Member_Checks.csv"),
            )
        ],
    )

    print("Verified", job, len(full), flags, len(refs), counts(0.95), counts(1))


if __name__ == "__main__":
    _build(sys.argv[1], Path(sys.argv[2]))
