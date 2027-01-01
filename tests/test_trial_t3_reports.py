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


def test_a_run_with_the_second_set_of_bars_has_its_own_setup(closed):
    """New runs from 1 January 2027 name the setup file in ``Line_Bars``. A setup file with another content is still refused."""
    place = closed.parents[2]
    (place / "Line_Bars").mkdir()
    (place / "Setup.json").rename(place / "Line_Bars/Setup.json")
    (place / "Setup.json").write_text("{}")
    assert t3.read(closed)["layout"] == "M2"
    (place / "Line_Bars/Setup.json").write_text("{}")
    with pytest.raises(ValueError, match="Setup.json"):
        t3.read(closed)


def test_columns_in_both_directions_and_joints_come_from_the_results_of_the_queue(closed):
    place = closed.parents[2].with_name("Nonlinear_M0_M6") / "Results"
    place.mkdir(parents=True)
    line = dict(run=closed.parent.name, layout="M2", event="Kocaeli", direction="XY", part="1", member="Columns", compared="Bending", check="both_axes_use", use="0.61", storey="1", place="77")
    _save_rows(place / "Checks.csv", [line, dict(line, member="Joints", check="joint_shear", use="1.2", storey="13", place="89 Y"), dict(line, run="another", use="9")])
    data = t3.read(closed)
    found = {r["member"]: r for r in data["rows"] if r.get("key") in ("both_axes_use", "joint_shear")}
    assert (found["Columns"]["status"], found["Columns"]["ratio"], found["Columns"]["location"]) == ("WITHIN", "0.610", "S1 / 77")
    assert found["Joints"]["status"] == "OVER" and "Annex A" in found["Joints"]["basis"] and data["over"] == 2
    assert not {r["check"] for r in data["rows"] if r["status"] == "GAP"} & {"Axial and biaxial interaction", "Joint demand"}


def test_the_window_says_pass_or_fail_and_calls_a_comparison_a_comparison():
    """A comparison value above 1 is no failure. The words of the window must say so."""
    row = lambda status, key="a", basis="Screen": dict(status=status, key=key, basis=basis, ratio="0.5", member="Beams", check=key)
    good = [row("WITHIN"), row("REVIEW", "ref", "Reference"), row("ROUND", "ref2", "Reference")]
    assert trial_review.verdict(good) == ("PASS", "All 1 deciding checks are inside their limits. 2 comparison values are at or above 1. They are no failure.")
    assert trial_review.verdict(good + [row("OVER")])[0] == "FAIL" and "1 of 2 deciding checks" in trial_review.verdict(good + [row("OVER")])[1]
    assert trial_review.verdict(good + [row("GAP")]) == ("OPEN", "All 1 deciding checks with a value are inside their limits. 1 has no value yet. 2 comparison values are at or above 1. They are no failure.")
    assert trial_review.verdict([row("ROUND")])[0] == "OPEN"                                       # a deciding value that is rounded to the limit
    assert trial_review.result_of(good[1]) == "Comparison, no failure" == trial_review.result_of(good[2]) and trial_review.result_of(good[0]) == "Pass"
    order = [r["key"] for r in trial_review.in_order([row("REVIEW", "ref"), row("WITHIN", "ok"), row("GAP", "gap"), row("OVER", "bad"), row("NA", "none")])]
    assert order == ["bad", "gap", "ok", "ref", "none"]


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
    assert archived["gaps"] == current["gaps"]                 # a deciding check that the report does not have stays open until the results have it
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


def test_reports_from_before_the_real_strength_rule_follow_it_in_the_form(closed):
    """The first Trial 3 reports let the design shear strength decide. The files stay as they are, and the form judges every run by the same rule."""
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
    assert status["beam_shear"] == "REVIEW" and status["beam_shear_expected"] == "OVER"
    _save_rows(path, rows + [dict(old[0], basis=CHECKS["column_shear"].basis)])
    with pytest.raises(ValueError, match="check basis"):
        t3.read(closed)


def test_the_form_and_the_results_judge_a_run_by_the_same_checks(closed):
    """M1 Gorkha XY had 0.98 as its highest value in one tab and 0.77 in another."""
    place = closed.parents[2].with_name("Nonlinear_M0_M6") / "Results"
    place.mkdir(parents=True)
    fields = "run", "layout", "event", "direction", "part", "member", "compared", "check", "use", "storey", "place"
    line = dict(run=closed.parent.name, layout="M2", event="Kocaeli", direction="XY", part="1", compared="")
    with (place / "Checks.csv").open("w", encoding="utf-8", newline="") as target:
        table = csv.DictWriter(target, fields)
        table.writeheader()
        table.writerows(dict(line, member=m, check=c, use=u, storey="6", place="287") for m, c, u in (
            ("Beams", "beam_shear_expected", "0.66"), ("Columns", "axial_use", "0.70"), ("Shear walls", "wall_concrete_share", "1.20")))
    rows = {r["key"]: r for r in t3.read(closed)["rows"] if r.get("key")}
    assert {k: rows[k]["status"] for k in ("beam_shear_expected", "axial_use", "wall_concrete_share")} == dict(beam_shear_expected="WITHIN", axial_use="WITHIN", wall_concrete_share="OVER")
    assert rows["beam_shear_expected"]["ratio"] == "0.660" and CHECKS["beam_shear_expected"].basis in rows["beam_shear_expected"]["basis"]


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
    assert label.startswith("FAIL · 1 over, highest 1.") and "refs" not in label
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


def test_the_list_says_pass_and_the_highest_value_only():
    """The user read "0 over · 6 refs · 1 ≈1 · 2 gaps" as failing members. A comparison never enters the short text."""
    row = lambda status, ratio, **k: dict(status=status, ratio=ratio, role="screen", **k)
    rows = [row("WITHIN", "0.776"), row("WITHIN", "0.650"), row("REVIEW", "1.790")]
    assert trial_review.short(rows) == "PASS · highest 0.776"
    assert trial_review.short([*rows, row("GAP", "")]) == "OPEN · highest 0.776, 1 without a value"
    assert trial_review.short([*rows, row("OVER", "1.120")]) == "FAIL · 1 over, highest 1.120"


def test_the_window_of_one_run_names_the_clause_of_every_check(closed):
    """The user asked for the code, the clause and the literature of all checks."""
    import tkinter as tk
    from tkinter import ttk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    try:
        card = json.loads((closed / "Inputs.json").read_text(encoding="utf-8"))
        card.setdefault("plan", dict(event="Gorkha", orientation="XY"))
        child = trial_review.show(root, "M5 Trial 3", dict(folder=closed, card=card))
        def widgets(frame):
            for w in frame.winfo_children():
                yield w
                yield from widgets(w)
        grid, = (w for w in widgets(child) if isinstance(w, ttk.Treeview))
        assert "Code or source" in grid["columns"]
        sources = {grid.set(k, "Check"): grid.set(k, "Code or source") for k in grid.get_children() if grid.set(k, "Ratio") != "—"}
        assert sources and all(sources.values()), sources
        child.filters.choose(Member="Dampers")
        assert {grid.set(k, "Member") for k in grid.get_children()} == {"Dampers"}
        assert "ASCE/SEI 7-22" in " ".join(str(w.cget("text")) for w in widgets(child) if isinstance(w, ttk.Label))
    finally:
        root.destroy()
