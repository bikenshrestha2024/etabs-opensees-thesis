"""Check published evidence without opening a model.
[REF docs/source/docs/validation/20261230_REVIEW56/verify56.py.md]
"""

import csv
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

here = Path(__file__).resolve().parent
repo = here.parents[2]
rev = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_56"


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
        if line["path"].startswith("components/"):
            # Git may materialize these three existing library files with CRLF.
            raw = p.read_bytes().replace(b"\r\n", b"\n")
            assert len(raw) == int(line["bytes"])
            assert hashlib.sha256(raw).hexdigest() == line["sha256"], p
        else:
            assert p.stat().st_size == int(line["bytes"]) and sha(p) == line["sha256"], p
    idx = ui._index(rev)
    assert len(idx) == 42 and set(idx) == {p.name for p in rev.iterdir()}
    assert all(sha(rev / f) == digest for f, digest in idx.items())
    decisions = ui._limits56(rev)
    assert len(decisions) == 13 and decisions[-1][-1] == "HOLD"
    assert len(ui._limits55(rev.parent / "REVIEW_55")) == 13
    assert len(ui._limits54(rev.parent / "REVIEW_54")) == 12
    assert len(ui._limits53(rev.parent / "REVIEW_53")) == 14

    def data(name):
        return rows(rev / (name + "56.csv"))

    def peak(table, field):
        return max(float(x[field]) for x in table if x[field])

    b, c = data("FrameBeams"), data("FrameColumns")
    w = data("WallPortal")
    m = data("WallPortalCages")
    h = data("Link")
    u = data("ProjectedTransfer")
    assert len(b) == len({x["beam"] for x in b}) == 750
    assert len(c) == len({x["column"] for x in c}) == 450
    assert all(int(x["width_mm"]) < int(x["depth_mm"]) <= 1200 for x in b)
    assert all(int(x["size_mm"]) <= 1400 for x in c)
    assert all(
        int(x["bar_mm"]) <= 40
        and int(x["fy_MPa"]) == 550
        and int(x["cover_mm"]) >= 40
        and int(x["fck_MPa"]) <= 50
        for x in c + b
    )
    assert all(int(x["side_each"]) == 4 and int(x["side_mm"]) == 16 for x in b)
    regular = [x for x in b if x["receiver"] == "0"]
    assert len(regular) == 694 and peak(regular, "peak") < 1
    assert sum(float(x["zero_peak"]) > 1 for x in b if x["receiver"] == "1") == 56
    assert len(m) == 75 and sum(int(x["piers"]) for x in m) == 225
    assert len(w) == 37 and len(h) == 25 and len(u) == 100
    for x in m:
        assert (
            float(x["gross_mm"]) == 600
            and float(x["fck"]) == 50
            and float(x["fy"]) == 550
        )
        assert int(x["horizontal_mm"]) == 25 and int(x["horizontal_pitch"]) == 75
        assert int(x["vertical_mm"]) == (22 if int(x["plate_mm"]) > 100 else 25)
        assert (
            float(x["vertical_mm"]) <= float(x["leaf_mm"]) / 10
            and float(x["min_clear_mm"]) >= 25
        )
        if x["axis"] == "X":
            assert x["plate_mm"] == h[int(x["storey"]) - 1]["jamb_mm"]
    trace = data("M2Shear")
    assert len(trace) == 2249 and abs(peak(trace, "min_move") - 5772.595565) < 1e-5
    for x in trace:
        for rc, steel in [("Vrc", "Vplate"), ("Vrc98", "Vplate98")]:
            assert (
                abs(
                    float(x["Vcut"])
                    - float(x["Vother"])
                    - float(x[rc])
                    - float(x[steel])
                )
                < 1e-5
            )
    assert len(data("ConfinedBeam")) == 750 and len(data("ConfinedWallCards")) == 300
    assert len(data("ConfinedBase")) == 2268 and len(data("ConfinedWallSaved")) == 9
    assert sum(int(x["states"]) for x in data("ConfinedWallSaved")) == 23972
    direct = [
        x
        for x in data("ConfinedFrame")
        if x["source"] == "Direct 50" and float(x["hoop_MPa"]) == 550
    ]
    assert len(direct) == 3 and sum(int(x["cut_before_peak"]) for x in direct) == 1
    assert abs(float(data("Envelopes")[200]["core50"]) - 61.5552) < 0.0001
    assert (
        abs(
            peak(
                [
                    x
                    for x in data("ConfinedBase")
                    if x["basis"] == "Direct 50"
                    and x["concrete"] == "Net"
                    and float(x["hoop_MPa"]) == 550
                ],
                "pmm_reference",
            )
            - 0.603756
        )
        < 1e-5
    )
    assert (
        len(data("DiagonalLevels")) == 1500
        and len(data("PortalCuts")) == len(data("ProjectedCuts")) == 2700
    )
    assert all(float(x["zone_mm"]) == 1920 for x in data("Transfer"))
    assert all(float(x["load_closure"]) < 1e-6 for x in w)
    assert (
        len({(x["model"], x["guid"]) for x in data("Exchange")})
        == len(data("Exchange"))
        == 14488
    )
    for ext in ["xlsx", "docx"]:
        with ZipFile(rev / ("Depth650_Review_56." + ext)) as z:
            assert z.testzip() is None
            assert (
                len(
                    [
                        name
                        for name in z.namelist()
                        if "/media/" in name and name.endswith(".png")
                    ]
                )
                == 3
            )
            if ext == "docx":
                body = z.read("word/document.xml").decode()
                assert all(
                    x in body
                    for x in [
                        "0.60376",
                        "61.56",
                        "1.93517",
                        "0.80771",
                        "1,920 mm",
                        "1.19620",
                        "0.93904",
                    ]
                )
    book = load_workbook(
        rev / "Depth650_Review_56.xlsx", data_only=True, read_only=True
    )
    assert len(book.sheetnames) == 20
    sheet = book["Decision"]
    assert [
        tuple(x)
        for x in sheet.iter_rows(
            min_row=7, max_row=19, min_col=3, max_col=7, values_only=True
        )
    ] == decisions
    metrics = [
        peak(c, "ref040"),
        peak(b, "zero_peak"),
        peak(w, "frozen_RC"),
        peak(w, "load_end"),
        peak(h, "link_ref"),
        peak(u[:50], "control"),
        peak(u[50:], "control"),
    ]
    for i, value in enumerate(metrics, 23):
        assert abs(sheet[f"D{i}"].value - value) < 1.0e-9
    for tab in book:
        assert all(cell.data_type != "e" for r in tab for cell in r), tab.title
    book.close()
    print(
        "Review 56 verified",
        len(files),
        "hashes, 42 indexed files, 13 decisions, 20 sheets, 7 formulas and 14,488 IFC links",
    )


if __name__ == "__main__":
    main()
