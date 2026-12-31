"""Restore missing Office results for a finished Trial 3 worker without starting a solver.
[REF docs/source/docs/validation/20261231_REVIEW60/recover60.py.md]
"""

import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from zipfile import ZipFile
import psutil

repo = Path.cwd().resolve()
sys.path[:0] = [str(repo), str(repo / "docs/validation/20261230_OUTRIGGER_BEAMS")]
from components.ui import trial_t3_reports as ui
from components.nonlinear_time_history import bar_pack
import nonlinear_report

study = repo.parent / "outputs/OutriggerBeams/T3/Critical"
register = (
    repo
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv"
)


def _read(p):
    return json.loads(p.read_bytes())


def _sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _recover(layout, stage):
    if not __debug__ or os.name != "nt" or layout not in ("M0", "M1", "M3"):
        raise ValueError("Use Windows with assertions and a remaining Trial 3 layout")
    with register.open(encoding="utf-8-sig", newline="") as stream:
        (row,) = [x for x in csv.DictReader(stream) if x["layout"] == layout]
    job = row["job"]
    target = study / "Runs" / job
    folder = target / job.removeprefix("OutriggerBeamsT3_")
    destination = study / "Reports" / job
    data = folder / "NONLINEAR_RC/XY"
    marker = target / "Finished.json"
    assert marker.is_file() and time.time() - marker.stat().st_mtime > 60
    assert not (study / "Queue.lock").exists()
    assert not any((d / "Failed.json").exists() for d in (target, folder))
    assert all(
        p.absolute() == p.resolve() for p in (target, folder, destination, stage)
    )
    assert not destination.exists() and not stage.exists()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        if proc.pid == os.getpid() or not (proc.info["name"] or "").lower().startswith(
            "python"
        ):
            continue
        cmd = " ".join(proc.info["cmdline"] or []).lower()
        assert not (
            "nonlinear_queue.py" in cmd
            or ("nonlinear_run.py" in cmd and "--layout " + layout.lower() in cmd)
            or ("nonlinear_report.py" in cmd and job.lower() in cmd)
        )
    actual, subtitle, case = ui._finished(folder)
    assert actual == layout and case["record_start_s"] == float(row["start_s"])
    assert _read(data / "Case_Summary.json") == case
    end = _read(marker)
    assert end["identity_sha256"] == row["identity_sha256"]
    assert end["gate"] == _read(data / "Accepted_History_Completion_Gate.json")
    identity = _read(target / "Identity.json")
    assert identity == _read(study / "Prepared" / job / "Identity.json")
    assert identity["job"]["model_sha256"] == row["model_sha256"]
    assert end["member_sha256"] == _sha(data / "Member_History.f32")
    actions = folder / "SignedCuts"
    capture = _read(target / "Capture.json")
    assert _sha(actions / "Receipt.json") == capture["receipt_sha256"]
    signed = _read(actions / "Receipt.json")
    assert identity["binding"] == capture["binding"] == signed["identity"]
    assert (
        _sha(actions / "Actions.f64")
        == signed["data_sha256"]
        == end["cuts"]["data_sha256"]
    )
    assert len(signed["cuts"]) == 375 and len(signed["channels"]) == 24
    index = _read(data / "Full_Recorder_Index.json")
    assert (
        index["status"] == "COMPLETE"
        and not index["unread_elements"]
        and not index["unavailable_responses"]
    )
    diag = case["diagnostics"]
    assert (
        signed["states"]
        == capture["states"]
        == end["gate"]["accepted_states"]
        == index["samples"]
        == diag["accepted_steps"] + 1
    )
    assert (
        index["through_s"] == diag["last_accepted_time_s"] == float(row["duration_s"])
    )
    assert (
        diag["accepted_test_tolerance"] == 1e-7
        and diag["final_relaxed_tolerance"] is None
        and not diag.get("relaxed_tolerance_steps")
    )
    assert _read(data / "Energy_Balance.json")["status"] == "PASS"
    for name, digest in case["response_artifacts_sha256"].items():
        assert _sha(data / name) == digest
    design = study / "Linear" / f"T3_{layout}_AISC.json"
    assert _sha(design) == _read(study / "Setup.json")["design_sha256"][layout]
    print("Verified", job, subtitle, signed["states"], "states", flush=True)
    stage.mkdir(parents=True)
    compact = bar_pack.keep_linear(_read(design), stage)
    # Only the missing, derived table goes beside the completed worker.
    keep = target / bar_pack.LINEAR
    if keep.exists():
        assert _sha(keep) == _sha(compact)
    else:
        os.rename(compact, keep)
    assert bar_pack.linear_results(folder) == _read(keep)
    made = nonlinear_report.report(folder, stage / "Office")
    info = _read(made / "Run_Report.json")
    assert info["layout"] == layout and info["run"] == subtitle and not info["missing"]
    assert info["design_acceptance"] == "NOT_VERIFIED"
    for ext in ("xlsx", "docx"):
        with ZipFile(made / ("Run_Report." + ext)) as office:
            assert office.testzip() is None
    assert (made / "Member_Checks.csv").stat().st_size > 0
    assert not destination.exists() and not (study / "Queue.lock").exists()
    os.rename(made, destination)
    summary = ui.read(folder)
    for ext in ("xlsx", "docx"):
        assert ui.office(folder, ext).is_file()
    print(
        "Studio verified",
        summary["layout"],
        summary["states"],
        summary["screens"],
        summary["over"],
        summary["refs"],
        summary["near"],
        summary["gaps"],
    )


if __name__ == "__main__":
    _recover(sys.argv[1], Path(sys.argv[2]).resolve())
