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
    ("Table 4-E, p. 125", [{"Table": "4-E", "Page": "125"}]),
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


def test_checked_pages_fill_the_places_of_their_document():
    checked, found = rows(build.CODE_PAGES), rows(build.LOCATORS)
    index = {r["ID"]: r for r in rows("LITERATURE/MASTER_LITERATURE_INDEX.csv")}
    assert len({(r["ID"], r["Place"]) for r in checked}) == len(checked)
    held = Counter((r["ID"], r["Page"], r["PDF_page"]) for r in found if "DOCUMENT_CHECK" in r["Evidence"])
    for row in checked:
        assert row["ID"] in index and row["Use"] and re.fullmatch(r"\d{4}-\d\d-\d\d", row["Checked_on"]), row
        assert held[row["ID"], row["Page"], row["PDF_page"]], row
    # AISC 341-22 and 360-22 have no place without a page. The PDF page of the web edition is 54 and 68 more than the printed one.
    for source, name, more in (("L344", "9.1-", 54), ("L346", "16.1-", 68)):
        places = [r for r in found if r["ID"] == source]
        open_places = [r["Recorded_as"] for r in places if not (r["Page"] and r["PDF_page"])]
        assert places and not open_places, f"Look the page up in the document and add it to {build.CODE_PAGES}: {open_places}"
        for row in places:
            assert [int(n) + more for n in re.findall(r"\d+", row["Page"].replace(name, ""))] == [int(n) for n in re.findall(r"\d+", row["PDF_page"])], row
    assert next(r for r in found if r["ID"] == "L344" and r["Clause"] == "H6.6d")["Page"] == "9.1-127"
    assert not any(r["Clause"] == "D2.8" for r in found if r["ID"] == "L346")        # the steel anchor clause belongs to 341-22


def test_pdf_page_of_a_printed_page():
    offsets = {("X", "9.1-"): 54, ("X", "I-"): 296, ("Y", ""): 10}
    pdf = lambda source, page: build._with_pdf_page(source, {"Page": page, "PDF_page": ""}, offsets)["PDF_page"]
    assert pdf("X", "9.1-126–127") == "180–181" and pdf("X", "I-83") == "379" and pdf("Y", "7") == "17"
    assert pdf("X", "9.1-75 and 76") == "129 and 130" and pdf("X", "9.1-69–9.1-70") == "123–124"
    assert pdf("X", "12") == pdf("Z", "9.1-5") == pdf("X", "") == ""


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
