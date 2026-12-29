"""Tests of the register of papers and building codes. [REF docs/source/tests/test_source_locators.py.md]"""
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path

import pytest

from components.validation import source_locators as lookup
from tools import build_source_locators as build

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = "REPORTS/STUDIES/SOURCES/Papers_And_Codes.xlsx"


def rows(path):
    with open(ROOT / path, encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def split(text):
    return [{k: v for k, v in place.items() if v} for place in build.places(text)]


@pytest.mark.parametrize("text, expected", [
    ("Table 1 p. 7, Fig. 5 p. 9", [{"Table": "1", "Page": "7"}, {"Figure": "5", "Page": "9"}]),
    ("§5.2, Table 5-1, printed p. 30 / PDF p. 53", [{"Clause": "5.2", "Table": "5-1", "Page": "30", "PDF_page": "53"}]),
    ("p. 308, Table 2", [{"Table": "2", "Page": "308"}]),
    ("p. 20 text vs Table 8", [{"Page": "20"}, {"Table": "8"}]),
    ("Eqs. (2), (3), (5), pp. 389–391", [{"Equation": "2; 3; 5", "Page": "389–391"}]),
    ("§5.2, p. 77, Eqs. 5.2.1 and 5.2.3", [{"Clause": "5.2", "Equation": "5.2.1; 5.2.3", "Page": "77"}]),
    ("Annex B §6.1.1, p. 93", [{"Clause": "Annex B §6.1.1", "Page": "93"}]),
    ("§F2.5b(c)(2), p. 9.1-73", [{"Clause": "F2.5b(c)(2)", "Page": "9.1-73"}]),
    ("L034 full paper", []),
])
def test_places(text, expected):
    assert split(text) == expected


def test_page_names_and_page_ranges():
    page = lambda source, text: build._tidy(source, build.places(text)[0])["Page"]
    assert page("L105", "§3.4, p. 18-19") == "18–19"
    assert page("L353", "Table 5-7, p. 5-44") == "5-44"
    assert page("L344", "§F2.3, p. 9.1-69") == "9.1-69"
    assert page("L344", "§H6.5c, p. 9.1–126") == "9.1-126"


def test_places_without_a_page_stay_apart():
    place = build.places("§5.2, Table 5-1")[0]
    assert [(p["Clause"], p["Table"]) for p in build._single(place)] == [("5.2", ""), ("", "5-1")]


def test_every_source_has_one_row_with_the_index_metadata():
    index = {r["ID"]: r for r in rows("LITERATURE/MASTER_LITERATURE_INDEX.csv") if r["ID"] not in build.SAME_SOURCE}
    references = rows(build.REFERENCES)
    assert [r["ID"] for r in references] == list(index)
    for row in references:
        source = index[row["ID"]]
        assert (row["Title"], row["Authors"], row["DOI"]) == (source["Title"], source["Authors"], source["DOI"]), row["ID"]
    dois = Counter(r["DOI"].lower() for r in references if r["DOI"])
    assert max(dois.values()) == 1
    assert all(re.fullmatch(r"10\.\d{4,9}/\S+", doi) for doi in dois)


def test_places_belong_to_their_source():
    references = {r["ID"]: r for r in rows(build.REFERENCES)}
    found = rows(build.LOCATORS)
    count = Counter(r["ID"] for r in found)
    assert {i: int(r["Places"]) for i, r in references.items() if int(r["Places"])} == dict(count)
    for row in found:
        source = references[row["ID"]]
        assert (row["Title"], row["Authors"], row["Year"], row["DOI"]) == (source["Title"], source["Authors"], source["Year"], source["DOI"])
        assert any(row[k] for k in (*build.PLACE, "Page", "PDF_page")), row
        assert row["Recorded_as"] and row["Evidence"]
        assert (row["Page_basis"] == "MISSING") == (not (row["Page"] or row["PDF_page"])), row
    assert not build.METADATA_ONLY & set(count)


def test_nbc_places_agree_with_the_normative_register():
    _, pages, pdf = build._nbc_register()
    found = [r for r in rows(build.LOCATORS) if r["ID"] == "L105"]
    taken = [r for r in found if r["Page_basis"] == "NBC_REGISTER"]
    assert taken
    for row in found:
        if row["Page"].isdigit() and row["PDF_page"].isdigit():
            assert int(row["PDF_page"]) == int(pdf(int(row["Page"]))), row
        for kind in ("Table", "Figure"):
            # Table C-1 runs over 15 pages.
            if row[kind] and row[kind] != "C-1" and ";" not in row[kind] and row["Page"].isdigit() and not any(row[k] for k in build.PLACE if k != kind) and (kind, row[kind]) in pages:
                assert abs(int(row["Page"]) - int(pages[kind, row[kind]][0])) <= 1, row
    assert any(r["Clause"] == "5.2" and r["Page"] == "30" for r in found)


def test_lookup():
    assert [r["ID"] for r in lookup.find("NBC 105:2025")] == ["L105"]
    assert [r["ID"] for r in lookup.find("https://doi.org/10.1016/j.engstruct.2021.112868")] == ["L034"]
    assert lookup.find("R10")[0]["ID"] == "L105"
    assert lookup.find("") == [] == lookup.find("no such source")
    assert {"L342", "L343"} <= {r["ID"] for r in lookup.find("ACI 318")}
    table = lookup.places("L034", table="3")
    assert len(table) == 1
    assert lookup.citation(table[0]).endswith("Engineering Structures 245, 112868. Table 3, p. 7. DOI 10.1016/j.engstruct.2021.112868")
    assert any(r["Clause"].startswith("5.4.1.") for r in lookup.places("L105", clause="5.4"))
    assert not any(r["Clause"].startswith("5.41") for r in lookup.places("L105", clause="5.4"))
    with pytest.raises(ValueError):
        lookup.places("L105", chapter="5")
    assert lookup.main(["L034", "--figure", "5a"]) == 0
    assert lookup.main(["no such source"]) == 1


def test_excel_copy():
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.load_workbook(ROOT / WORKBOOK, read_only=True)
    size = {name: book[name].max_row - 1 for name in book.sheetnames if name != "Read me"}
    book.close()
    references, found = rows(build.REFERENCES), rows(build.LOCATORS)
    codes = {r["ID"] for r in references if r["Type"] in build.CODE_TYPES}
    assert size == {"Codes": len(codes), "Papers": len(references) - len(codes), "Places in codes": sum(r["ID"] in codes for r in found),
                    "Places in papers": sum(r["ID"] not in codes for r in found), "Open items": sum(bool(r["Open_items"]) for r in references)}
    listed = next(r for r in rows("REPORTS/INDEX.csv") if r["file"] == WORKBOOK.removeprefix("REPORTS/"))
    assert listed["sha256"] == hashlib.sha256((ROOT / WORKBOOK).read_bytes()).hexdigest()
