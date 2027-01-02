"""Page, Excel and Word of the layout comparison. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
import csv
import importlib.util
from pathlib import Path
import shutil
import sys

import pytest

from components.nonlinear_time_history import layout_effects as effects
from components.ui import layout_comparison as compare
from components.ui import size_results as sizes

FINAL = Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"


@pytest.fixture(scope="module")
def script():
    sys.path.insert(0, str(FINAL))
    spec = importlib.util.spec_from_file_location("layout_report", FINAL / "layout_report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.path.remove(str(FINAL))


@pytest.fixture(scope="module")
def made(script, tmp_path_factory):
    """All files of the comparison from a copy of the published tables."""
    place = tmp_path_factory.mktemp("layouts")
    for path in sizes.FOLDER.glob("*.csv"):
        shutil.copyfile(path, place / path.name)
    script.write(place, place)
    return place


def test_sparse_site_uses_its_own_case_pages(script, tmp_path, monkeypatch):
    quick = tmp_path / "QuickResults"
    at = quick / "Sizes"
    at.mkdir(parents=True)
    for name in ("Response","Checks","Sections","Layouts","Dampers"):
        shutil.copyfile(sizes.FOLDER / f"{name}.csv", at / f"{name}.csv")
    for page in (sizes.FOLDER.parent / "Runs").glob("*/Values.json"):
        dest = quick / "Runs" / page.parent.name
        dest.mkdir(parents=True)
        for name in ("Values.json","Checks.csv","Storeys.csv","Dampers.csv"):
            if (page.parent / name).is_file():
                shutil.copyfile(page.parent / name, dest / name)
    data = sizes.read(at)
    expected, _ = script._validation(data)
    assert expected
    monkeypatch.setattr(script.shown,"FOLDER",tmp_path / "older-installation")
    assert script._validation(data, at)[0] == expected
    # A partial upload must never borrow pages or damper rows from a different edition.
    receipt = quick / "Runs/035_M6_Hector_Mine_YX/Values.json"
    receipt.rename(receipt.with_suffix(".pending"))
    assert not script._validation(data, at)[0]
    assert not script._validation(dict(data,Dampers=[]), at)[0]


def test_only_new_runs_are_read(script, monkeypatch):
    read = []
    monkeypatch.setattr(script.shown, "case_folder", lambda outputs, run: run)
    monkeypatch.setattr(script.effects, "measures", lambda folder: read.append(folder) or dict(twist_mrad=1.23456789))
    found = script.measured("outputs", [dict(run="old"), dict(run="new")], {"old": dict(run="old", twist_mrad="2")})
    assert read == ["new"] and found == [dict(run="old", twist_mrad="2"), dict(run="new", twist_mrad=1.234568)]


def test_effects_table_holds_systems_and_layouts(made):
    with (made / "Effects.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert {r["system"] for r in rows} == {*effects.SYSTEMS, *effects.LAYOUTS[1:]}
    assert all(float(r["lowest_percent"]) <= float(r["mean_percent"]) <= float(r["highest_percent"]) for r in rows)


def test_page_gives_the_answer_the_reasons_and_the_limits(script, made):
    text = (made / script.PAGE).read_text(encoding="utf-8")
    data = sizes.read(made)
    for line in compare.sentences(sizes.layout_rows(data)):
        assert line in text
    for part in ("Preliminary", "Weight sensitivity", "10.3390/buildings15193563", "§D.11", "§9.3.3", "Largest value", "M0 passes", "ESM and MRSM"):
        assert part in text, part
    assert "not needed to pass" not in text and "Same direction, smaller effect" not in text
    assert "Beam cover" in text and "M6 Hector Mine YX part 1" in text
    assert not any(bad in text for bad in ("nan", "None", "{", "C:/", "C:\\"))
    assert all((made / name).is_file() and name in text for name, _, _ in script.PICTURES)


def test_every_source_has_a_page_and_a_link(script):
    data = sizes.read(sizes.FOLDER)
    rows = script.literature(data, sizes.layout_rows(data))
    assert len(rows) >= 7 and all(len(r) == len(script.LITERATURE_HEADS) and all(r) for r in rows)
    assert all("p. " in r[2] or "pp. " in r[2] for r in rows) and all(s[-1].startswith("https://") for s in script.DOCUMENTS)


def test_workbook_calculates_the_means_from_the_pairs(script, made):
    import openpyxl

    book = openpyxl.load_workbook(made / f"{script.NAME}.xlsx")
    assert {"Overview", "Systems", "Against M0", "Goals", "Largest values", "Pairs", "Runs", "Literature"} <= set(book.sheetnames)
    assert {"Governing","Audit 56","Common changes","Weight sensitivity","Evidence","Eligibility"} <= set(book.sheetnames)
    assert book["Paired changes"]["J5"].data_type=="f"
    assert book["Audit 56"]["A5"].value == "Beam core"
    sheet = book["Systems"]
    assert "AVERAGEIFS" in sheet["C5"].value and book["Pairs"]["J5"].value.startswith("=")
    values = openpyxl.load_workbook(made / f"{script.NAME}.xlsx", data_only=True)
    pairs = [r for r in values["Pairs"].iter_rows(min_row=5, values_only=True) if r[0] == values["Systems"]["A5"].value and r[1] == values["Systems"]["B5"].value]
    assert abs(sum(100 * (r[7] / r[8] - 1) for r in pairs) / len(pairs) - values["Systems"]["C5"].value) < 1e-6


def test_word_report_has_the_answer_first(script, made):
    from docx import Document

    text = [p.text for p in Document(str(made / f"{script.NAME}.docx")).paragraphs if p.text]
    assert text[0].startswith("M0 to M6") and any(t.startswith("Proposed optimum (preliminary)") and "Weight sensitivity" in t for t in text[:12])
    assert len(Document(str(made / f"{script.NAME}.docx")).inline_shapes) == len(script.PICTURES)
