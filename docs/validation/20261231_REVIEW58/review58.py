"""Recover the completed M4 T3 report from saved data, with no solver access.

[REF docs/source/docs/validation/20261231_REVIEW58/review58.py.md]
"""

import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

from docx import Document

repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(repo))
from components.nonlinear_time_history import bar_pack, record_demands, result_book
from components.ui import trial_t3_reports as local

base = repo.parent / "outputs"
study = base / "Study58"
critical = base / "OutriggerBeams/T3/Critical"
job = "OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1"
target = critical / "Runs" / job
folder = target / job.removeprefix("OutriggerBeamsT3_")
data = folder / "NONLINEAR_RC/XY"
native = critical / "Reports" / job
series = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
title = "Depth650_Review_58"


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


def _corrected_word(dest, nominal, close, total, flags, count):
    # Preserve the official report, but do not propagate state-label counts.
    doc = Document(local.office(folder, "docx"))
    head = doc.paragraphs[2]
    old = next(
        p
        for p in doc.paragraphs
        if "reached at least 95% of the buckling load" in p.text
    )
    assert old.text.startswith("0 of 36 braces")
    old.text = (
        f"Of {total} braces, {close[0]} reached 95% of nominal compression resistance "
        f"and {close[1]} reached 95% of nominal tension resistance. "
        f"{nominal[0]} and {nominal[1]} reached the respective full references."
    )
    doc.paragraphs[6].text = (
        "Eight braces reached a nominal force reference. The time-based yield indicators first "
        "triggered for braces and beams at about 0.7 s, coupling beams at 3.1 s and columns at 5.3 s."
    )
    doc.paragraphs[14].text = (
        "Damper 710013 reached 1,705.54 kN at record time 9.170 s and 22.82 mm terminal "
        "travel at 9.685 s. Recorded terminal work represents 3.91% of final input energy."
    )
    head.paragraph_format.page_break_before = True

    def insert(text, style="Normal"):
        head.insert_paragraph_before(text, style)

    insert("Review 58   /   Trial 3 member checks", "Heading 1")
    insert(
        f"The 5.500 s window converged. All {count} numerical screens stayed within their limits. "
        f"{flags} of the ten reference checks exceeded unity before rounding. The evidence is insufficient for an all-member pass."
    )
    insert("What governs the review", "Heading 2")
    insert(
        "Wall and plate. At the governing storey 6 pier, the plate carried 28.17% of the signed shear at 7.675 s. "
        "The net concrete stress ratio reached 1.58112 on storey 2. Concurrent plate axial force, bending and shear reached "
        "1.16410 on storey 1. These peaks occur at different times. All 375 cuts balance at 2,262 states under the perfect-bond assumption."
    )
    insert(
        "Coupling beams. Hinge rotation reached 6.02 mrad, or 0.17196 of the plateau limit. Shear in beam 594 reached "
        "1.000017 of nominal yield and 1.14944 of the reduced diagonal resistance. The sampled combined reference reached 1.43926 in beam 715."
    )
    insert(
        "Columns and beams. Six column ends on storey 25 exceeded the interaction reference. Column 193 at end J governed "
        "at 1.22619. The largest beam shear and torsion ratio was 0.76357 on beam 471 and 0.68451 on receiver 321. "
        "These comparisons cover 276 simultaneous frame samples. Dynamic joint demand remains unavailable."
    )
    insert(
        "Braces and dampers. The largest nominal compression and tension ratios were 1.07719 and 1.02114. "
        "The 20 damper force and travel checks reached 0.72613 and 0.31734 with margins. "
        "The force sign convention and internal piston travel remain unverified."
    )
    insert("How to use the evidence", "Heading 2")
    insert(
        "The brief progress display stopped one step early. Final records confirm 2,261 accepted steps and 61 successful subdivisions "
        "at 10⁻⁷ m tolerance. The initial state brings the total to 2,262. Only the selected XY interval was evaluated."
    )
    insert(
        "The original automatic report counted braces from obsolete labels. This copy uses the recorded ratios. "
        "The Excel workbook retains the original member data. Review 58 tables give the additional interaction checks and signed force splits."
    )
    with (dest / (title + ".docx")).open("xb") as f:
        doc.save(f)


def _build(dest):
    assert __debug__ and not dest.exists()
    result = local.read(folder)
    assert result["states"] == 2262 and result["screens"] == 22 and result["over"] == 0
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
    assert case["completion_gate"] == end["gate"] and case["record_start_s"] == 4.355
    assert _load(data / "NLTHA_Active_Foundation_Supports.json")["active_count"] == 32
    diag = case["diagnostics"]
    assert (
        diag["accepted_steps"] == 2261
        and diag["failed_attempts"] == diag["bisections"] == 61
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
    assert "t=5.500/5.500s" in last and "relaxed_steps=0" in last
    assert energy["status"] == "PASS" and energy["final"]["time_s"] == 5.5
    for f, h in case["response_artifacts_sha256"].items():
        assert _sha(data / f) == h
    for axis, source in zip(
        "xy", _load(folder / "Inputs.json")["records"], strict=True
    ):
        assert source["source_sha256"] == jobinfo[f"source_{axis}_sha256"]
    links = [
        i for i in _rows(series / "REVIEW_57/Exchange57.csv") if i["layout"] == "M4"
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
    assert len(members) == 29495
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
    assert len(peaks) == 32 and len(refs) == 10 and flags == 8
    assert max(p["use"] for p in peaks if p["role"] == "Screen") < 1
    braces = _rows(study / "Members/M4Brace58.csv")

    def counts(cutoff):
        return tuple(
            sum(float(x[k]) >= cutoff for x in braces)
            for k in ("nominal_compression", "nominal_tension")
        )

    assert len(braces) == 36 and counts(0.95) == (8, 4) and counts(1) == (6, 2)
    dest.mkdir(parents=True)
    _save(dest / "M4Checks58.csv", full)
    _save(dest / "M4Peaks58.csv", peaks)
    _save(dest / "M4Exchange58.csv", links)
    _save(
        dest / "M4Window58.csv",
        [
            dict(
                job=job,
                start_s=4.355,
                end_s=9.855,
                achieved_s=5.5,
                steps=2261,
                states=2262,
                bisected=61,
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
    for p in (study / "Cuts/M4").glob("*.csv"):
        shutil.copyfile(p, dest / ("M4Wall" + p.stem + "58.csv"))
    for p in (study / "Members").glob("M4*58.csv"):
        if p.name == "M4Receiver58.csv":
            _save(
                dest / p.name,
                [{k: v for k, v in x.items() if k != "node"} for x in _rows(p)],
            )
        else:
            shutil.copyfile(p, dest / p.name)
    shutil.copyfile(local.office(folder, "xlsx"), dest / (title + ".xlsx"))
    _corrected_word(
        dest, counts(1), counts(0.95), len(braces), flags, len(peaks) - len(refs)
    )
    print("Verified", job, len(full), "records,", flags, "references above unity")


if __name__ == "__main__":
    _build(Path(sys.argv[1]))
