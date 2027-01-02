"""T3 publication selection. [REF docs/source/tests/test_studio_results.py.md]"""

import csv
import hashlib
import json
from zipfile import ZipFile

import pytest

from components.ui import studio_results as tab


def _table(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def _office(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as package:
        package.writestr("[Content_Types].xml", "<Types/>")
        package.writestr("xl/workbook.xml" if path.suffix == ".xlsx" else "word/document.xml", "<test/>")


@pytest.fixture
def saved(tmp_path, monkeypatch):
    public = tmp_path / "public"
    monkeypatch.setattr(tab, "_PUBLIC", public)
    study = tmp_path / "OutriggerBeams/T3/Cases"
    case = study / "M0"
    case.mkdir(parents=True)
    local = study / "REPORTS"
    files = public / tab._STUDY
    job = "OutriggerBeamsT3_M0_Loma-Prieta_XY_ULS_1"
    model = dict(layout="M0", model_sha256="a" * 64, config_sha256="b" * 64)
    (study.parent / "Built_M0.json").write_text(json.dumps(dict(model, study="OutriggerBeamsT3")))
    _table(files / "REVIEW_57/T3_Inputs57.csv", [dict(model, job=job, event="Loma Prieta", identity_sha256="c" * 64)])
    _table(files / "REVIEW_60/M0Window60.csv", [dict(job=job, model=model["model_sha256"], identity="c" * 64)])
    stem = "Depth650_Review_60_M0_Loma-Prieta_XY"
    for ext in ("xlsx", "docx"):
        for relative, _, _ in tab._SHARED:
            _office(files / f"{relative}.{ext}")
        _office(files / f"REVIEW_60/{stem}.{ext}")
    original = files / f"REVIEW_60/{stem}.xlsx"
    copy = local / "M0/Review_60" / original.name
    copy.parent.mkdir(parents=True)
    copy.write_bytes(original.read_bytes())
    for root, state in [(public, "public copy"), (local, "written here")]:
        rows = [
            dict(file=p.relative_to(root).as_posix(), report=p.stem, basis="Test", state=state,
                 layout="M0" if p.parent.name.endswith("_60") else "M0-M6",
                 sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            for p in root.rglob("*") if p.is_file()
        ]
        _table(root / "INDEX.csv", rows)
    return case, original, copy


def test_verified_review_and_schedule_are_distinct_and_not_duplicated(saved):
    case, original, copy = saved
    found = tab.saved_results({"M0": case})
    assert len(found) == len({r["path"] for r in found}) == 28
    assert len([r for r in found if "NBC 105 Calculation Book" in r["title"]]) == 2
    for title in ("Trial 3 · Combined results", "Trial 3 · Chi-Chi"):
        assert {r["path"].suffix for r in found if title in r["title"]} == {".xlsx", ".docx"}
    assert len([r for r in found if "Review 63" in r["title"]]) == 2
    assert len([r for r in found if "Review 62" in r["title"]]) == 2
    assert len([r for r in found if "Review 61" in r["title"]]) == 2
    assert copy in {r["path"] for r in found} and original not in {r["path"] for r in found}
    assert len([r for r in found if "six-leg schedule" in r["title"]]) == 2
    assert len([r for r in found if "references separate" in r["basis"]]) == 2
    assert len([r for r in found if "Four-leg T3" in r["basis"]]) == 2


@pytest.mark.parametrize("stem, title, basis", [
    ("FINAL_RUNS/EARTHQUAKE_SETS/Northridge_M0-M6", "Northridge", "Earlier YX M0–M4 · all others revised"),
    ("FINAL_RUNS/EARTHQUAKE_SETS/Hector_Mine_M0-M6", "Hector Mine", "Revised bars · available intervals only"),
    ("MEMBER_DETAILS/Member_Details_M0-M6", "Member details", "Current bars · recorded schedule per run"),
])
def test_shared_report_pairs_use_the_indexed_files_and_name_their_schedule(saved, stem, title, basis):
    case, _, _ = saved
    base = tab._PUBLIC / tab._STUDY / stem
    found = [r for r in tab.saved_results({"M0": case}) if f"Trial 3 · {title} · " in r["title"]]
    assert {(r["path"], r["basis"]) for r in found} == {(base.with_suffix(ext), basis) for ext in (".xlsx", ".docx")}
    base.with_suffix(".xlsx").write_bytes(b"stale")
    paths = {r["path"] for r in tab.saved_results({"M0": case})}
    assert base.with_suffix(".docx") in paths and base.with_suffix(".xlsx") not in paths


def test_corrupt_local_copy_falls_back_and_changed_public_copy_is_omitted(saved):
    case, original, copy = saved
    copy.write_bytes(b"stale")
    paths = {r["path"] for r in tab.saved_results({"M0": case})}
    assert original in paths and copy not in paths
    original.write_bytes(b"replaced")
    paths = {r["path"] for r in tab.saved_results({"M0": case})}
    assert original not in paths and copy not in paths


def test_no_cross_study_or_stale_model_links(saved, tmp_path):
    case, _, _ = saved
    other = tmp_path / "Other/Cases/M0"
    other.mkdir(parents=True)
    assert tab.saved_results({"M0": other}) == []
    (case.parents[1] / "Built_M0.json").write_text("{}")
    assert tab.saved_results({"M0": case}) == []


def test_broken_window_binding_hides_both_review_formats_only(saved):
    case, original, _ = saved
    (original.parent / "M0Window60.csv").write_text("invalid")
    rows = tab.saved_results({"M0": case})
    assert len(rows) == 26 and all(r["layout"] == tab.EVERY for r in rows)


def test_matching_digest_alone_does_not_make_a_valid_workbook(tmp_path):
    path = tmp_path / "invalid.xlsx"
    path.write_bytes(b"not a workbook")
    assert not tab._verified(path, hashlib.sha256(path.read_bytes()).hexdigest())
