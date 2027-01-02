"""Read-only M2, M4 and M6 review. [REF docs/source/tests/test_damper_review.py.md]"""
import csv
import hashlib
import json

import pytest

from components.ui import damper_review as review


def test_revit_member_data_is_layout_specific_and_never_falls_back_to_geometry(tmp_path, monkeypatch):
    from types import SimpleNamespace

    revit = tmp_path / "OutriggerBeams/T3/Revit"
    supplemental = revit / "Member_data"
    supplemental.mkdir(parents=True)
    opened, messages = [], []
    monkeypatch.setattr(review.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(review.subprocess, "Popen", lambda *a, **k: pytest.fail("IFC must not start a Studio"))
    panel = SimpleNamespace(outputs=tmp_path)
    notice = SimpleNamespace(configure=lambda **k: messages.append(k["text"]))
    for i in range(7):
        layout = f"M{i}"
        geometry = revit / f"T3_{layout}.ifc"
        geometry.touch()
        target = supplemental / f"T3_{layout}_data.ifc"
        review.ReviewPanel._open_model(panel, layout, "Revit · member data", notice)
        assert len(opened) == 2 * i and target.name in messages[-1] and "unavailable" in messages[-1]
        target.touch()
        review.ReviewPanel._open_model(panel, layout, "Revit · member data", notice)
        assert opened[-1] == str(supplemental) and target.name in messages[-1] and "unavailable" not in messages[-1]
        review.ReviewPanel._open_model(panel, layout, "Revit", notice)
        assert opened[-1] == str(revit) and geometry.name in messages[-1]


def test_full_record_drivers_are_separate_and_indexed(tmp_path):
    """The elastic model ranks whole layouts and must not overwrite NLTHA peaks."""
    folder = _files(tmp_path, lambda s, m: None)
    f = folder / "Reduced.csv"
    f.write_text("layout,cd,records,runs,event,orientation\n"
                 "M2,5200,8,48,Kobe,YX\nM4,5200,8,48,Kocaeli,YX\n"
                 "M6,5200,8,48,Kocaeli,YX\n", encoding="utf8")
    reports = folder.parents[1]
    with (reports / "INDEX.csv").open("a", encoding="utf8", newline="") as fp:
        csv.writer(fp).writerow((f.relative_to(reports).as_posix(), hashlib.sha256(f.read_bytes()).hexdigest()))
    summary, _ = review._read(folder)
    assert summary[0]["force_event"] == "Kocaeli XY"
    assert list(review._demand_rows(summary))[-1][1:] == ("Kobe YX", "Kocaeli YX", "Kocaeli YX", "Kocaeli YX")
    f.write_text("changed", encoding="utf8")
    with pytest.raises(ValueError):
        review._read(folder)


def _files(tmp_path, change=None):
    reports = tmp_path / "REPORTS"
    folder = reports / "STUDIES/FVD_M246"
    folder.mkdir(parents=True)
    summary = [dict(layout=m, level=z, devices=20, braces=b, cd=5200, alpha=.4, K_kN_m=500000,
                    windows=7, force_event="Kocaeli XY", force_kN=2200, force_check_kN=2900,
                    travel_event="Gorkha YX", travel_mm=42, travel_check_mm=60,
                    speed_m_s=.2, work_kJ=300, work_event="Loma Prieta YX", trial_status="Pending")
               for m, z, b in (("M6", 25, 36), ("M6", 13, 36), ("M4", 13, 36), ("M2", 13, 0))]
    members = [dict(layout=m, family=f, assignment="Different for " + m, elastic="0.78",
                    nonlinear="Pending", governing="Storey 13")
               for f in ("Beam", "Column", "Joint", "Brace", "FVD", "Coupling beam", "Steel plate", "Shear wall")
               for m in ("M4", "M6", "M2")]
    if change:
        change(summary, members)
    with (reports / "INDEX.csv").open("w", newline="") as index:
        writer = csv.writer(index)
        writer.writerow(("file", "sha256"))
        for name, data in (("Summary.csv", summary), ("Members.csv", members)):
            path = folder / name
            with path.open("w", newline="") as stream:
                table = csv.DictWriter(stream, fieldnames=list(data[0]))
                table.writeheader()
                table.writerows(data)
            writer.writerow((path.relative_to(reports).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    return folder


def test_side_by_side_preserves_governing_events_and_floor_order(tmp_path):
    def change(summary, members):
        summary[0]["force_check_kN"] = 3000.001
        summary[1]["travel_check_mm"] = 125
        summary[2]["speed_m_s"] = ""
    summary, members = review._read(_files(tmp_path, change))
    assert [r["layout"] for r in summary] == ["M2", "M4", "M6", "M6"]
    assert [r["level"] for r in summary] == ["13", "13", "13", "25"]
    rows = list(review._demand_rows(summary))
    assert any("Kocaeli XY" in row[1] for row in rows)
    assert any("Gorkha YX" in row[1] for row in rows)
    assert any("Loma Prieta YX" in row[3] for row in rows)
    assert sum("OVER" in v for row in rows for v in row) == 1
    assert any("OVER" in row[4] for row in rows)
    assert any("Missing" in row[2] for row in rows)
    bars = list(review._member_rows(members, "assignment"))
    assert bars[0] == ("Beam", "Different for M2", "Different for M4", "Different for M6")
    assert all(r[1:] == ("Pending",) * 3 for r in review._member_rows(members, "nonlinear"))


def test_missing_member_family_remains_visible(tmp_path):
    def change(summary, members):
        members[:] = [row for row in members if row["family"] != "FVD"]
    _, members = review._read(_files(tmp_path, change))
    assert ("FVD", "Missing", "Missing", "Missing") in review._member_rows(members, "elastic")


@pytest.mark.parametrize("change", [
    lambda s, m: s.pop(), lambda s, m: m.append(m[0]), lambda s, m: s.append(s[0]),
    lambda s, m: s[0].update(alpha=.3), lambda s, m: s[0].update(cd=5370),
    lambda s, m: s[0].update(force_kN="nan"), lambda s, m: s[0].update(travel_check_mm=-2),
])
def test_invalid_indexed_data_cannot_populate_the_view(tmp_path, change):
    with pytest.raises(ValueError):
        review._read(_files(tmp_path, change))


def test_changed_or_duplicate_catalogue_entries_are_refused(tmp_path):
    folder = _files(tmp_path)
    source = folder / "Members.csv"
    raw = source.read_bytes()
    source.write_bytes(raw + b"\n")
    with pytest.raises(ValueError):
        review._read(folder)
    source.write_bytes(raw)
    index = tmp_path / "REPORTS/INDEX.csv"
    with index.open("a") as stream:
        stream.write(index.read_text().splitlines()[1] + "\n")
    with pytest.raises(ValueError):
        review._read(folder)


def test_held_starts_do_not_hide_a_live_worker_or_turn_into_a_pass(tmp_path):
    queue = tmp_path / "Queue.json"
    queue.write_text(json.dumps(dict(runs=[dict(layout=m, state="WAITING") for m in ("M2", "M4", "M6")])))
    marker = tmp_path / "PAUSE_STARTS"
    marker.touch()
    rows = [("M2", {"Pair": "Loma Prieta", "Dir": "XY", "Status": "RUNNING",
                    "Time s": "1.23 / 5.50", "FVD kN": "1,250", "Stroke mm": "14.72"}),
            ("M5", {"Pair": "Gorkha", "Dir": "YX", "Status": "RUNNING"})]
    info = review._activity(tmp_path, rows)
    assert "M2" in info and "Loma Prieta XY" in info and "M4" in info and "M6" in info
    assert "partial peaks 1,250 kN / 14.72 mm" in info and "1.23 / 5.50 s" in info
    assert "held" in info and "Gorkha" not in info and marker.is_file()
    queue.write_text("{")
    assert "unavailable" in review._activity(tmp_path, rows)


def test_cli_opens_only_the_requested_view(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from components.ui import trial_runs

    def monitor(parent, outputs, **kwargs):
        assert parent is None and outputs == tmp_path.resolve()
        return SimpleNamespace(mainloop=lambda: kwargs)

    monkeypatch.setattr(trial_runs, "monitor", monitor)
    args = [str(tmp_path), "--dampers"]
    assert trial_runs.main(args + ["--gui"]) == dict(show_gorkha=False, show_dampers=True)
    for extra in ([], ["--gui", "--gorkha"]):
        with pytest.raises(SystemExit) as error:
            trial_runs.main(args + extra)
        assert error.value.code == 2


def test_document_button_rejects_an_unindexed_replacement(tmp_path, monkeypatch):
    from types import SimpleNamespace
    folder = _files(tmp_path)
    path = folder / "FVD_M246.docx"
    path.write_bytes(b"sample")
    with (tmp_path / "REPORTS/INDEX.csv").open("a", newline="") as stream:
        csv.writer(stream).writerow((path.relative_to(tmp_path / "REPORTS").as_posix(),
                                    hashlib.sha256(path.read_bytes()).hexdigest()))
    calls, errors = [], {}
    monkeypatch.setattr(review.os, "startfile", calls.append, raising=False)
    panel = SimpleNamespace(folder=folder, warning=SimpleNamespace(configure=errors.update))
    review.Dampers._open(panel, "docx")
    path.write_bytes(b"changed")
    review.Dampers._open(panel, "docx")
    assert calls == [str(path)] and "unavailable" in errors["text"]


def test_new_t1_results_preserve_stage_and_level():
    from pathlib import Path
    directory = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1"
    evidence = review._trial_evidence(directory)
    rows = list(review._t1_rows(evidence, "5200"))
    assert len(rows) == 10
    assert rows[4][1:] == ("2,643.65", "2,494.22", "2,487.17", "2,248.70")
    assert "Kobe XY" in rows[2][4] and "Northridge XY" in rows[3][4]
    assert float(evidence[0]["M6", "25", "5200"]["force_kN"]) == pytest.approx(1978.727584, abs=1e-5)
    assert rows[-1][2:] == ("Pending",) * 3
    for cd in ("4800", "5800"):
        assert list(review._t1_rows(evidence, cd))[-1][1:] == ("No NLTHA",) * 4
    members = dict((row[0],row[1]) for row in review._trial_members(evidence[2]))
    assert "1.3434" in members["Steel plate"] and "1.0300" in members["Column"]
    assert members["Brace"] == "Absent" and members["Joint"] == "Missing"


@pytest.mark.parametrize("source", ["Sizing.csv", "DamperEnvelope.csv"])
def test_new_t1_reader_rejects_inconsistent_margins(monkeypatch, source):
    from pathlib import Path
    directory = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1"
    verified = review.plate_comparison._verified

    def conflicting(path, digest):
        rows = list(verified(path, digest))
        if path.name == source:
            rows[0]["force_check_kN"] = "99"
        return rows

    monkeypatch.setattr(review.plate_comparison, "_verified", conflicting)
    with pytest.raises(ValueError, match="margins"):
        review._trial_evidence(directory)
