"""Check published evidence without opening a model.
[REF docs/source/docs/validation/20261230_REVIEW55/verify55.py.md]
"""

import csv
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

here = Path(__file__).resolve().parent
repo = here.parents[2]
rev = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_55"


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    sys.path.insert(0, str(repo))
    from components.ui import damper_review as ui

    files = rows(here / "Evidence.csv")
    assert len(files) == len({x["path"] for x in files})
    for line in files:
        p = repo / line["path"]
        assert p.stat().st_size == int(line["bytes"]) and sha(p) == line["sha256"], p
    idx = ui._index(rev)
    assert len(idx) == 29 and set(idx) == {p.name for p in rev.iterdir()}
    assert all(sha(rev / f) == digest for f, digest in idx.items())
    decisions = ui._limits55(rev)
    assert len(decisions) == 13 and decisions[-1][-1] == "HOLD"
    assert len(ui._limits54(rev.parent / "REVIEW_54")) == 12
    assert len(ui._limits53(rev.parent / "REVIEW_53")) == 14

    def data(name):
        return rows(rev / (name + "55.csv"))

    def peak(table, field):
        return max(float(x[field]) for x in table if x[field])

    b, c = data("FrameBeams"), data("FrameColumns")
    wall = data("WallChecks")
    h = data("HeaderLevels")
    w = data("WallLevels")
    assert len(b) == len({x["beam"] for x in b}) == 750
    assert len(c) == len({x["column"] for x in c}) == 450
    assert all(int(x["width_mm"]) < int(x["depth_mm"]) <= 1200 for x in b)
    assert all(int(x["size_mm"]) <= 1400 for x in c)
    assert all(
        int(x["bar_mm"]) <= 40 and int(x["fy_MPa"]) == 550 and int(x["cover_mm"]) >= 40
        for x in c + b
    )
    assert all(int(x["side_each"]) == 4 and int(x["side_mm"]) == 16 for x in b)
    regular = [x for x in b if x["receiver"] == "0"]
    assert len(regular) == 694 and peak(regular, "peak") < 1
    assert sum(int(x["initial_mm"]) != int(x["width_mm"]) for x in regular) == 7
    assert sum(float(x["zero_peak"] or 0) > 1 for x in b) == 56
    assert len(wall) == len({(x["job"], x["cut"]) for x in wall}) == 3375
    assert sum(int(x["states"]) for x in wall) == 8989500
    assert sum(int(x["rc_shear_flags"]) for x in w) == 181
    assert len(w) == len(h) == 25
    assert all(
        int(x["tie_mm"]) == 20
        and int(x["tie_pitch_mm"]) == 50
        and float(x["Ash_use"]) < 1
        and int(x["shear_credit_MPa"]) == 415
        for x in data("WallCages")
    )
    assert all(float(x["corner_min_use"]) > 1 for x in data("Corner"))
    assert len(data("HeaderForces")) == 5900 and len(data("HeaderGrid")) == 150
    assert len(data("DiagonalLevels")) == 450 and len(data("DiagonalOptions")) == 7200
    assert all(
        x["geometry"] != "Core pitch"
        for x in data("DiagonalLevels")
        if x["plan"] == "Revised"
    )
    assert all(float(x["seat_mm"]) == 1920 for x in rows(rev / "CompositeBearing.csv"))
    assert len({(x["model"], x["guid"]) for x in data("Exchange")}) == 14488
    assert (
        sum(
            x["diagonals_required"] == "True"
            for x in rows(rev.parent / "REVIEW_53/CouplingElastic.csv")
        )
        == 600
    )
    for ext in ("docx", "xlsx"):
        with ZipFile(rev / ("Depth650_Review_55." + ext)) as z:
            assert z.testzip() is None
            assert (
                len(
                    [
                        name
                        for name in z.namelist()
                        if "/media/" in name and name.endswith(".png")
                    ]
                )
                == 2
            )
            if ext == "docx":
                body = z.read("word/document.xml").decode()
                assert all(
                    x in body
                    for x in [
                        "75.5 mm",
                        "0.75245",
                        "1.46863",
                        "Ø20 hoops at 50",
                        "1,920 mm",
                        "1.73739",
                    ]
                )
    book = load_workbook(
        rev / "Depth650_Review_55.xlsx", data_only=True, read_only=True
    )
    assert len(book.sheetnames) == 15
    sheet = book["Decision"]
    assert [
        tuple(x)
        for x in sheet.iter_rows(
            min_row=7, max_row=19, min_col=3, max_col=7, values_only=True
        )
    ] == decisions
    metrics = [
        peak(regular, "peak"),
        peak(b, "zero_peak"),
        peak(c, "vt_use"),
        peak(h, "use"),
        peak(w, "NMV"),
        peak(w, "new_rc_shear"),
        peak(w, "plate_stress"),
    ]
    for i, value in enumerate(metrics, 23):
        assert abs(sheet[f"D{i}"].value - value) < 1.0e-9
    for tab in book:
        assert all(cell.data_type != "e" for r in tab for cell in r), tab.title
    book.close()
    print(
        "Review 55 verified",
        len(files),
        "hashes, 29 indexed files, 13 decisions, 15 sheets, 7 formulas and 14,488 IFC links",
    )


if __name__ == "__main__":
    main()
