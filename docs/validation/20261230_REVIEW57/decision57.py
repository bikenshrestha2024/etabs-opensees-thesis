"""Build the read-only Studio comparison for Review 57. No analysis or model edits.

[REF docs/source/docs/validation/20261230_REVIEW57/decision57.py.md]
[REF README_column.md]
[REF README_wall.md]
[REF README_diagonal.md]
"""

import argparse
import csv
import hashlib
import os
from pathlib import Path

import psutil

PUBLIC = (
    Path(__file__).resolve().parents[3]
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES"
)


def read(path, n, pin=None):
    if pin:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == pin
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == n, path
    return rows


def peak(rows, field):
    return max(float(r[field]) for r in rows if r[field])


def decisions(dest):
    c = read(dest / "ColumnClaude57.csv", 9)
    m = read(dest / "ColumnMembers57.csv", 1350)
    col = [x for x in m if x["study"] == "R57"]
    stock = [x for x in m if x["study"] == "T3"]
    assert len(col) == len(stock) == 450 and all(
        x["peak_reachable"] == "1" for x in col + stock
    )
    dg = read(dest / "DiagonalChecks57.csv", 100)
    w = read(dest / "WallComponents57.csv", 3375)
    el = read(dest / "WallElastic57.csv", 1575)
    j = read(dest / "Jamb57.csv", 50)
    assert {(int(x["t_mm"]), int(x["fy"])) for x in j} == {
        (t, 440 if t == 150 else 335) for t in [85, 100, 115, 130, 140, 150]
    }
    saved = peak([x for x in j if x["basis"] == "Saved"], "control")
    protected = peak([x for x in j if x["basis"] == "Protected"], "control")
    layouts = read(
        PUBLIC / "Layouts.csv",
        7,
        "8cab90af9b706d61fb2d21fc6a2ed527d21fb42fa5ee63a80c9df4306e7982a4",
    )
    schedule = read(
        PUBLIC / "Final_Sizes.csv",
        12,
        "3248190fffd0a4d452f9405a272a55e706a63608af1f9f7fb5c5154cf6509911",
    )
    assert [x["number"] for x in schedule[:4]] == ["342", "330", "50", "28"]
    assert "2,643.65" in schedule[10]["state"] and "5,200" in schedule[10]["size_mm"]
    assert abs(peak(el, "ceiling_use_500") - peak(layouts, "walls")) < 1e-9
    assert abs(peak(dg, "elastic") - peak(layouts, "coupling")) < 1e-9
    values = [
        (
            "C1",
            "Column",
            "1–25",
            "T3 · 1300 square M45 · 450 cages",
            f"Confined {peak(c, 'M45_confined_use'):.5f} · design {peak(c, 'design_use'):.5f}",
            "EXCEEDS",
        ),
        (
            "C2",
            "Column",
            "1",
            "T3 cage · 0.002 net strain check",
            f"Base 985 {peak(c, 'base_net002'):.5f} · Kocaeli YX",
            "EXCEEDS",
        ),
        (
            "C3",
            "Column option",
            "1–13",
            "1400 M50 · 56Ø40 · Ø16 perimeter",
            f"Gross ref {peak(col, 'ref040_fck'):.5f} · V/T {peak([x for x in col if int(x['storey']) <= 13], 'vt_use'):.5f}",
            "EXCEEDS",
        ),
        (
            "C4",
            "Column option",
            "14–25",
            "1300 M45 · 52 / 28Ø40 · Ø16 hoop",
            f"V/T {peak(col, 'vt_use'):.5f} · mixed ties S14, 25",
            "OPEN",
        ),
        (
            "B1",
            "Brace",
            "13 / 25",
            "T3 · CHS 406.4 × 20 where fitted",
            f"Elastic {peak(layouts, 'braces'):.5f} · T3 history open",
            "OPEN",
        ),
        (
            "R1",
            "Main beam",
            "1–25",
            "T3 · 650 × 1050 · 650 × 950 S14–24",
            "330 shallower beams need NLTHA",
            "OPEN",
        ),
        (
            "R2",
            "Receiver",
            "12 / 13 / 25",
            "T3 · 78 beams · 950 × 1150",
            f"Elastic {peak(layouts, 'beams'):.5f} · cap M6",
            "OPEN",
        ),
        (
            "H1",
            "RC coupling",
            "1–25",
            "T3 · 600 × 1500 · Ø32 / Ø36",
            f"Elastic {peak(dg, 'elastic'):.5f} · old loads {peak(dg, 'sample'):.5f}",
            "EXCEEDS",
        ),
        (
            "H2",
            "Steel transfer",
            "1–25",
            "440 MPa only at 150 mm · conditional",
            f"Saved {saved:.5f} · protected {protected:.5f}",
            "CONCEPT",
        ),
        (
            "W1",
            "Wall mesh",
            "1–25",
            "T3 · 600 M45 · two curtains",
            f"Mesh {peak(el, 'ceiling_use_500'):.5f} · saved RC {peak(w, 'M45_RC'):.5f}",
            "EXCEEDS",
        ),
        (
            "W2",
            "Central plate",
            "1–5 / 6–25",
            "T3 · 55 / 36 mm · 150 mm separate",
            f"Plate ref {peak(w, 'old_plate_NMV'):.5f} · split open",
            "EXCEEDS",
        ),
        (
            "F1",
            "FVD",
            "13 / 25",
            "Cd 5200 · α 0.4 · K 362478 kN/m",
            "M2/4/6 · 20/20/40 · same Cd",
            "OPEN",
        ),
        (
            "D1",
            "Release",
            "M0–M6",
            "Keep M45 · 7 critical ULS windows",
            "T3 nonlinear response still open",
            "HOLD",
        ),
    ]
    return [
        dict(
            zip(("id", "member", "level", "option", "check", "status"), r, strict=True)
        )
        for r in values
    ]


def main(dest, write):
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    else:
        os.nice(15)
    if not __debug__:
        raise RuntimeError("Enable verification assertions")
    rows = decisions(dest)
    path = dest / "Decision57.csv"
    if write and not path.exists():
        with path.open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    if path.exists():
        assert read(path, 13) == rows
    print(len(rows), "decisions", rows[-1]["status"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    main(args.destination, args.write)
