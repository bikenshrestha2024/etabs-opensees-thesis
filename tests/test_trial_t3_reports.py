"""Local report checks without a running solver. [REF docs/source/tests/test_trial_t3_reports.py.md]"""

import csv
import hashlib
import json
from zipfile import ZipFile

import pytest

from components.nonlinear_time_history.record_demands import CHECKS
from components.ui import damper_review, trial_review
from components.ui import trial_t3_reports as t3


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def closed(tmp_path):
    root = tmp_path / "OutriggerBeams/T3/Critical"
    run = "M2_Kocaeli_XY_ULS_1"
    study = "OutriggerBeamsT3"
    job = study + "_" + run
    f = root / "Runs" / job / run
    f.mkdir(parents=True)
    plan = {
        "event": "Kocaeli",
        "orientation": "XY",
        "duration_s": 7.5,
        "start_s": 2.125,
        "limit_state": "ULS",
        "level": "NONLINEAR_RC",
        "peak_part": 1,
    }
    setup = _write(
        root / "Setup.json",
        {"study": study, "cases": {"M2": {"model_sha256": "model"}}},
    )
    card = {"layout": "M2", "plan": plan, "model_sha256": "model"}
    inputs = _write(f / "Inputs.json", card)
    identity = _write(
        f.parent / "Identity.json",
        {
            "job": dict(card, id=job, study=study),
            "inputs_sha256": inputs,
            "setup_sha256": setup,
        },
    )
    gate = {
        "accepted_states": 3001,
        "time_monotonic": True,
        "accepted_channels_finite": True,
        "achieved_time_s": 7.5,
    }
    case = {
        "completion_gate": gate,
        "status": "COMPLETED_TRUNCATED_TRIAL",
        "orientation": "XY",
        "pair_id": "Kocaeli",
        "max_story_drift_X": 0.006,
        "max_story_drift_Y": 0.007,
        "max_floor_edge_drift_X": 0.009,
        "max_floor_edge_drift_Y": 0.01,
    }
    done = _write(
        f / "Completed.json",
        {
            "summary": {"cases": [case]},
            "status": "NONLINEAR_RC_PROCESS_FINISHED",
            "model_sha256": "model",
        },
    )
    _write(
        f.parent / "Finished.json",
        {
            "run": run,
            "identity_sha256": identity,
            "completed_sha256": done,
            "gate": gate,
            "cuts": {"states": 3001, "peak_matches": 375},
        },
    )
    card, checks, excel, word = t3.report_files(f)
    card.parent.mkdir(parents=True)
    title = "Kocaeli XY, ULS, nonlinear RC model, trial, 2.125 to 9.625 s of the record"
    findings = ["Drift 0.90% and 1.00%", "Base shear"]
    _write(
        card,
        {
            "run": title,
            "layout": "M2",
            "status": case["status"],
            "files": [excel.name, word.name],
            "missing": ["Section strengths"],
            "findings": findings,
            "design_acceptance": "NOT_VERIFIED",
        },
    )
    with checks.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "check",
                "decides",
                "storey",
                "member",
                "demand",
                "limit",
                "unit",
                "use",
                "basis",
            ]
        )
        for key, member, demand, limit in [
            ("drift", "Y", 0.01, 0.025),
            ("plate_use", "P", 1.349, 1),
            ("coupling_shear", "8", 5100.67, 5100.57),
            ("wall_core", "7", 1.05, 1),
        ]:
            spec = CHECKS[key]
            writer.writerow(
                (
                    f"{spec.member}: {spec.title}",
                    "no" if spec.side else "yes",
                    2,
                    member,
                    demand,
                    limit,
                    spec.unit,
                    f"{demand / limit:.3f}",
                    spec.basis,
                )
            )
    with ZipFile(excel, "w") as book:
        book.writestr(
            "xl/sharedStrings.xml",
            f"<sst><si>M2 nonlinear time history</si><si>{title}. Research only.</si></sst>",
        )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            '<sheet><c r="A1"><v>0</v></c><c r="A2"><v>1</v></c>'
            '<c r="A5"><v>0.009</v></c><c r="D5"><v>0.01</v></c></sheet>',
        )
    with ZipFile(word, "w") as book:
        book.writestr(
            "word/document.xml",
            f"<doc><t>M2 nonlinear time history report</t><t>{title}.</t>"
            f"<t>Main results</t><t>{findings[0]}</t><t>{findings[1]}</t></doc>",
        )
    return f


def _save_rows(file, rows):
    with file.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_runs_of_the_queue_have_reviews_too(closed, tmp_path):
    """The 126 runs with the final sizes stand beside the first seven runs and are read in the same way."""
    first = closed.parents[2]
    place = first.with_name("Nonlinear_M0_M6")
    first.rename(place)
    folder = place / closed.relative_to(first)
    assert t3.applies(folder) and t3.report_files(folder)[0].is_file()
    report = t3.read(folder)
    assert report["layout"] == "M2" and report["screens"]
    assert next(damper_review._review_rows(tmp_path, {folder: "Interval done"}))[0] == "M2 Final sizes"        # the published reviews follow after it
    assert not t3.applies(tmp_path / "OutriggerBeams/T3/Linear/Runs/a/b") and not t3.applies(tmp_path / "OutriggerBeams/T1/Nonlinear_M0_M6/Runs/a/b")


def test_frozen_plate_catalogue_and_mixed_versions(closed):
    current = t3.read(closed)
    assert current["plate_basis"] == "1.1 Fy"
    path = t3.report_files(closed)[1]
    with path.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    plate = rows[1]
    plate["unit"], plate["basis"] = t3._ORIGINAL_PLATE
    _save_rows(path, rows)
    archived = t3.read(closed)
    assert archived["plate_basis"] == "0.9 Fy"
    assert archived["gaps"] == current["gaps"] - 4
    assert archived["refs"] == current["refs"] == 1
    assert t3.office(closed, "xlsx").is_file()
    for extra in (plate, dict(plate, check=": ".join(CHECKS["plate_strain"][:2]))):
        _save_rows(path, rows + [extra])
        with pytest.raises(ValueError, match="duplicate|incompatible"):
            t3.read(closed)
    plate["basis"] = CHECKS["plate_use"].basis
    _save_rows(path, rows)
    with pytest.raises(ValueError, match="plate check basis"):
        t3.read(closed)


def test_reports_from_before_the_real_strength_rule_keep_their_roles(closed):
    """The first Trial 3 reports let the design shear strength decide. They stay readable as they were written."""
    path = t3.report_files(closed)[1]
    with path.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    old = []
    for key, (side, basis) in t3._EARLIER_SHEAR.items():
        spec = CHECKS[key]
        assert side != spec.side and basis != spec.basis
        old.append(dict(rows[1], check=f"{spec.member}: {spec.title}", decides="no" if side else "yes", basis=basis, unit=spec.unit))
    _save_rows(path, rows + old)
    status = {r.get("key"): r["status"] for r in t3.read(closed)["rows"]}
    assert status["beam_shear"] == "OVER" and status["beam_shear_expected"] == "REVIEW"
    _save_rows(path, rows + [dict(old[0], basis=CHECKS["column_shear"].basis)])
    with pytest.raises(ValueError, match="check basis"):
        t3.read(closed)


def test_old_wall_label_does_not_claim_concrete_only(closed):
    path = t3.report_files(closed)[1]
    with path.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    spec = CHECKS["wall_concrete_share"]
    title, basis = t3._EARLIER_RESIDUAL
    old = dict(rows[1], check=title, basis=basis, unit=spec.unit)
    _save_rows(path, rows + [old])
    assert any("jamb links" in row["check"] for row in t3.read(closed)["rows"])
    _save_rows(path, rows + [old, dict(old, check=f"{spec.member}: {spec.title}", basis=spec.basis)])
    with pytest.raises(ValueError, match="duplicate"):
        t3.read(closed)


def test_local_checks_office_and_open_limits(closed, monkeypatch):
    data = t3.read(closed)
    assert (data["over"], data["refs"], data["near"], data["screens"]) == (1, 1, 1, 2)
    assert data["gaps"] > 3
    checks = {r["check"]: r["status"] for r in data["rows"]}
    assert checks["Section strengths"] == checks["Joint demand"] == "GAP"
    assert (
        next(r["status"] for r in data["rows"] if r.get("key") == "coupling_shear")
        == "ROUND"
    )
    assert t3.office(closed, "docx") == t3.report_files(closed)[3]
    assert t3.office(closed, "xlsx") == t3.report_files(closed)[2]
    monkeypatch.setattr(trial_review, "_current_sources", lambda root: {})
    label = trial_review.Catalogue().label({"folder": closed})
    assert "1 over" in label and "1 refs" in label and "≈1" in label
    states = {closed: "Interval done"}
    (row,) = list(damper_review._review_rows(None, states, current=True))
    assert row[0:2] == ("M2 T3 critical", "Kocaeli XY") and row[-2:] == ("1.349", "—")
    assert "0 of 1 completed intervals reviewed" in damper_review._review_status(
        [row], states
    )


@pytest.mark.parametrize(
    "name",
    ["Identity.json", "Inputs.json", "Completed.json", "Setup.json", "Failed.json"],
)
def test_changed_evidence_cannot_open_t3(closed, name):
    base = {"Identity.json": closed.parent, "Setup.json": closed.parents[2]}.get(
        name, closed
    )
    (base / name).write_text("{}")
    with pytest.raises(ValueError):
        t3.office(closed, "xlsx")


def test_absent_local_files_leave_visible_gaps(closed):
    card, checks, excel, word = t3.report_files(closed)
    word.unlink()
    checks.unlink()
    data = t3.read(closed)
    assert data["summary"] == "No checks CSV" and data["files"] == {"xlsx": excel}
    assert {r["check"] for r in data["rows"]} >= {"Member checks pending", word.name}
    card.unlink()
    assert "report not available" in trial_review.Catalogue().label({"folder": closed})
    (closed.parent / "Finished.json").unlink()
    assert "Awaiting final receipt" in trial_review.Catalogue().label(
        {"folder": closed}
    )


@pytest.mark.parametrize("ext", ["docx", "xlsx"])
def test_unrelated_local_office_file_rejected(closed, ext):
    file = t3.office(closed, ext)
    with ZipFile(file) as book:
        content = [(n, book.read(n).replace(b"M2", b"M4")) for n in book.namelist()]
    with ZipFile(file, "w") as book:
        for name, data in content:
            book.writestr(name, data)
    with pytest.raises(ValueError):
        t3.office(closed, ext)


def test_unrelated_csv_and_wrong_direction_rejected(closed):
    card, checks, *_ = t3.report_files(closed)
    checks.write_text(
        checks.read_text(encoding="utf-8").replace(",Y,", ",X,"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="drift"):
        t3.read(closed)
    _write(card, dict(json.loads(card.read_bytes()), layout="M1"))
    with pytest.raises(ValueError, match="report card"):
        t3.read(closed)
