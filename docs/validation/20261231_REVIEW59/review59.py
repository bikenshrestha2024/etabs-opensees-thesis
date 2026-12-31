"""Recover the completed M2, M5 and M6 T3 reports from saved data, with no solver access.

[REF docs/source/docs/validation/20261231_REVIEW59/review59.py.md]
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
study = base / "Study59"
critical = base / "OutriggerBeams/T3/Critical"

from cuts59 import RECEIPTS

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


def _review_word(
    folder,
    dest,
    title,
    layout,
    nominal,
    close,
    total,
    flags,
    refs,
    screens,
    states,
    peaks,
    energy,
):
    doc = Document(local.office(folder, "docx"))
    head = doc.paragraphs[2]
    assert head.text == "Main results"
    head.paragraph_format.page_break_before = True

    def insert(t, style="Normal"):
        head.insert_paragraph_before(t, style)

    def table(name):
        return _rows(dest / f"{layout}{name}59.csv")

    def peak(rows, key):
        return max(rows, key=lambda x: float(x[key]))

    def use(k):
        return next(x["use"] for x in peaks if x["check"] == k)

    (summary,) = table("WallSummary")
    (cov,) = table("Coverage")
    (pier,) = [
        x
        for x in table("WallPeaks")
        if x["criterion"] == "total_V" and x["cut"] == summary["pier_cut"]
    ]
    c = peak(table("Column"), "ratio")
    b = peak(table("Beam"), "sampled_equivalent_use")
    receiver = peak(table("Receiver"), "sampled_equivalent_use")
    insert(f"Review 59   /   {layout} member checks", "Heading 1")
    insert(
        f"The 7.5 s interval converged. All {screens} numerical screens stayed within their limits. "
        f"{flags} of {refs} separate references exceeded unity before rounding. An all-member pass remains open."
    )
    insert("Where demand is highest", "Heading 2")
    insert(
        f"Wall and plate. The peak whole-pier shear ratio was {float(summary['pier_screen']):.5f} at storey {pier['storey']}. "
        f"At that instant the plate carried {float(pier['plate_fraction']):.2%} of the signed shear. "
        f"The plate interaction reference peaked at {float(summary['NMV_reference']):.5f} on storey 1. "
        f"The net RC shear reference reached {float(summary['RC_stress_reference']):.5f} on storey 6. "
        f"All 375 cuts balanced under the assumed perfect bond."
    )
    insert(
        f"Coupling beams. Hinge rotation reached {1000*float(summary['peak_rotation_rad']):.2f} mrad against a 35 mrad plateau. "
        f"The yield ratio rounds to 1.000 from {use('coupling_shear'):.6f}. "
        f"{summary['header_design_over']} of 100 beams exceeded the reduced diagonal shear reference. "
        f"The sampled combined ratio reached {float(summary['sampled_combined_ref']):.5f} on beam {summary['sampled_combined_ref_beam']}."
    )
    insert(
        f"Columns and beams. Axial force with biaxial bending reached {float(c['ratio']):.5f} at column {c['column']}, end {c['end']}, storey {c['storey']}. "
        f"{cov['pmm_ends']} of 900 ends exceeded unity across 376 frame samples. "
        f"Beam {b['beam']} governed shear with torsion at {float(b['sampled_equivalent_use']):.5f}. "
        f"Receiver {receiver['beam']} reached {float(receiver['sampled_equivalent_use']):.5f}."
    )
    insert("Braces and dampers", "Heading 2")
    if total:
        old = next(
            p
            for p in doc.paragraphs
            if "reached at least 95% of the buckling load" in p.text
        )
        old.text = (
            f"Of {total} braces, {close[0]} reached 95% of nominal compression resistance and {close[1]} reached 95% of nominal tension resistance. "
            f"{nominal[0]} and {nominal[1]} reached the respective full references."
        )
        insert(
            f"Of {total} braces, {nominal[0]} reached nominal compression resistance and {nominal[1]} reached nominal tension resistance. "
            f"Peak ratios were {use('brace_compression'):.5f} and {use('brace_tension'):.5f}. This copy corrects the automatic count using numerical ratios."
        )
    else:
        insert("M2 has 20 dampers at storey 13 and no steel braces.")
    if layout != "M5":
        devices = table("Device")
        df = peak(devices, "peak_kN")
        dt = peak(devices, "terminal_mm")
        old = next(p for p in doc.paragraphs if "The largest damper force is" in p.text)
        old.text = (
            f"Damper {df['tag']} reached {float(df['peak_kN']):,.2f} kN at record time {float(df['force_record_s']):.4f} s. "
            f"Damper {dt['tag']} reached {float(dt['terminal_mm']):.2f} mm at {float(dt['travel_record_s']):.4f} s."
        )
        insert(
            f"Force and terminal travel with margins reached {use('damper_force'):.5f} and {use('damper_stroke'):.5f} of assumed ratings. "
            f"Signed terminal work totalled {energy['final']['device_kJ']:,.2f} kJ. Internal piston travel and independent force sign verification remain open."
        )
    else:
        insert("M5 has no dampers. The reported brace actions cover storeys 13 and 25.")
    insert(
        f"The {states:,} states include the initial equilibrium and {states-1:,} steps with {states-3001} bisections. "
        "Tolerance stayed at 10⁻⁷ m. Dynamic joint histories and full-record response remain unavailable."
    )

    with (dest / (title + ".docx")).open("xb") as stream:
        doc.save(stream)


def _build(layout, dest):
    assert __debug__ and not dest.exists()
    event, states, pin = RECEIPTS[layout]
    job = f"OutriggerBeamsT3_{layout}_{event}_XY_ULS_1"
    target = critical / "Runs" / job
    assert _sha(target / "Finished.json") == pin
    folder = target / job.removeprefix("OutriggerBeamsT3_")
    data = folder / "NONLINEAR_RC/XY"
    native = critical / "Reports" / job
    title = f"Depth650_Review_59_{layout}_{event}_XY"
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
    root = study / "Members" / layout
    braces = _rows(root / f"{layout}Brace59.csv") if layout != "M2" else []
    assert len(braces) == int(row["braces"])

    def counts(cutoff):
        return tuple(
            sum(float(x[k]) >= cutoff for x in braces)
            for k in ("nominal_compression", "nominal_tension")
        )

    dest.mkdir(parents=True)
    _save(dest / f"{layout}Checks59.csv", full)
    _save(dest / f"{layout}Peaks59.csv", peaks)
    _save(dest / f"{layout}Exchange59.csv", links)
    _save(
        dest / f"{layout}Window59.csv",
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

    for p in (study / "Cuts" / layout).glob("*.csv"):
        shutil.copyfile(p, dest / f"{layout}Wall{p.stem}59.csv")
    for p in root.glob(f"{layout}*59.csv"):
        if "Receiver" in p.name:
            _save(
                dest / p.name,
                [{k: v for k, v in x.items() if k != "node"} for x in _rows(p)],
            )
        else:
            shutil.copyfile(p, dest / p.name)
    shutil.copyfile(local.office(folder, "xlsx"), dest / (title + ".xlsx"))
    _review_word(
        folder,
        dest,
        title,
        layout,
        counts(1),
        counts(0.95),
        len(braces),
        flags,
        len(refs),
        result["screens"],
        states,
        peaks,
        energy,
    )
    print(
        "Verified",
        job,
        len(full),
        "records,",
        flags,
        "references above unity of",
        len(refs),
    )


if __name__ == "__main__":
    _build(sys.argv[1], Path(sys.argv[2]))
