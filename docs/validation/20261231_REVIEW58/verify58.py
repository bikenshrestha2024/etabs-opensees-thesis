"""Check the published M4 Trial 3 tables without a live job or a solver.
[REF docs/source/docs/validation/20261231_REVIEW58/verify58.py.md]
"""

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from openpyxl import load_workbook

here = Path(__file__).resolve().parent
root = here.parents[2]
report = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_58"
job = "OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1"


def _hash(path):
    b = path.read_bytes()
    if path.suffix in (".py", ".md", ".json"):
        b = b.replace(b"\r\n", b"\n")
    return hashlib.sha256(b).hexdigest()


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _data(name, n):
    lines = _read(report / ("M4" + name + "58.csv"))
    assert len(lines) == n and all(r.get("job", job) == job for r in lines), name
    return lines


def _check():
    if not __debug__:
        raise ValueError("Verification requires assertions")
    files = _read(here / "Evidence.csv")
    assert len(files) == len({x["path"] for x in files})
    for x in files:
        assert _hash(root / x["path"]) == x["sha256"], x
    indexed = [
        x for x in _read(root / "REPORTS/INDEX.csv") if "/REVIEW_58/" in x["file"]
    ]
    assert len(indexed) == 18 == len(set(report.iterdir()))
    assert {root / "REPORTS" / x["file"] for x in indexed} == set(report.iterdir())
    assert all(_hash(root / "REPORTS" / x["file"]) == x["sha256"] for x in indexed)
    (w,) = _data("Window", 1)
    (original,) = [
        x for x in _read(report.parent / "REVIEW_57/T3_Inputs57.csv") if x["job"] == job
    ]
    assert (
        w["model"] == original["model_sha256"]
        and w["identity"] == original["identity_sha256"]
    )
    assert (
        int(w["states"]) == int(w["steps"]) + 1 == 2262
        and float(w["achieved_s"]) == 5.5
    )
    assert math.isclose(float(w["end_s"]) - float(w["start_s"]), 5.5)
    assert w["relaxed"] == "0" and float(w["tolerance"]) == 1e-7
    proof = json.loads((here / "Archive.json").read_bytes())
    assert (
        proof["job"] == job
        and proof["finished_sha256"] == w["finished_sha256"]
        and proof["read_back_utc"]
    )
    assert (
        proof["bytes"] == 300393883
        and proof["sha256"]
        == "9edbfd1ce0c52ec9e77c08e2f56c02eedb0f11987ccf90bf99ea86fec6542768"
    )
    links = _data("Exchange", 3)
    assert links == [
        x
        for x in _read(report.parent / "REVIEW_57/Exchange57.csv")
        if x["layout"] == "M4"
    ]
    checks = defaultdict(list)
    for x in _data("Checks", 29495):
        v = float(x["use"])
        assert math.isclose(
            v, float(x["demand"]) / float(x["limit"])
        ) and math.isfinite(v)
        checks[x["check"]].append(v)
    peaks = _data("Peaks", 32)
    assert len(checks) == 32 and {x["check"] for x in peaks} == set(checks)
    for x in peaks:
        ratios = checks[x["check"]]
        assert int(x["rows"]) == len(ratios) and int(x["over"]) == sum(
            v > 1 for v in ratios
        )
        assert max(ratios) == float(x["use"])
    assert sum(x["role"] == "Screen" and float(x["use"]) <= 1 for x in peaks) == 22
    assert sum(x["role"] == "Reference" and float(x["use"]) > 1 for x in peaks) == 8
    assert 1 < max(checks["coupling_shear"]) < 1.0001
    assert len({x["beam"] for x in _data("Beam", 750)}) == 750
    assert len({x["beam"] for x in _data("Receiver", 28)}) == 28
    ends = _data("Column", 900)
    assert len({(x["column"], x["end"]) for x in ends}) == 900
    flagged = _data("ColumnFlags", 61)
    assert {x["column"] for x in flagged} == {"193", "199", "195", "200", "197", "194"}
    assert all(
        x["storey"] == "25" and float(x["ratio"]) > 1 and x["end"] == "J"
        for x in flagged
    )
    assert sum(int(x["above"]) for x in ends) == 61
    assert round(max(float(x["ratio"]) for x in flagged), 5) == 1.22619
    devices = _data("Device", 20)
    assert len({x["tag"] for x in devices}) == 20
    assert math.isclose(
        sum(float(x["work_Fdu_kJ"]) for x in devices),
        float(w["device_kJ"]),
        abs_tol=0.001,
    )
    for k in ["force", "stroke"]:
        assert math.isclose(
            max(float(x[k + "_use"]) for x in devices),
            max(checks["damper_" + k]),
            rel_tol=1e-5,
        )
    cuts = _data("WallCuts", 375)
    assert len({x["cut"] for x in cuts}) == 375
    assert sum(float(x["NMV_reference"]) > 1 for x in cuts) == 6
    assert sum(float(x["RC_stress_reference"]) >= 1 for x in cuts) == 56
    (summary,) = _data("WallSummary", 1)
    assert int(summary["state_cut_pairs"]) == 375 * int(w["states"])
    assert round(float(summary["NMV_reference"]), 5) == 1.16410
    assert round(float(summary["RC_stress_reference"]), 5) == 1.58112
    snaps = _data("WallPeaks", 4875)
    assert len({(x["cut"], x["criterion"]) for x in snaps}) == 4875
    for x in snaps:
        for k in ["V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm"]:
            assert (
                abs(
                    float(x["total_" + k])
                    - sum(float(x[p + "_" + k]) for p in ["plate", "rc", "link"])
                )
                < 1e-7
            )
    assert max(float(x["storey_screen"]) for x in _data("WallFloors", 50)) < 1
    headers = _data("WallHeaders", 100)
    assert sum(float(x["diagonal_shear_ref"]) > 1 for x in headers) == 82
    assert sum(float(x["sampled_combined_ref"]) > 1 for x in headers) == 83
    assert max(float(x["rotation_screen"]) for x in headers) < 1
    braces = _data("Brace", 36)
    xlsx = report / "Depth650_Review_58.xlsx"
    assert _hash(xlsx) == w["original_xlsx"]
    with ZipFile(xlsx) as z:
        assert z.testzip() is None
    book = load_workbook(xlsx, read_only=True, data_only=True)
    assert len(book.sheetnames) == 29
    force = {
        str(c[1]): (c[10], c[7])
        for c in book["Braces"].iter_rows(min_row=5, max_row=40, values_only=True)
    }
    assert len(force) == 36
    for b in braces:
        assert all(
            math.isclose(float(b[k]), f, rel_tol=1e-7)
            for k, f in zip(
                ["nominal_compression", "nominal_tension"], force[b["brace"]]
            )
        )
    assert [
        [sum(v[i] >= t for v in force.values()) for i in [0, 1]] for t in [0.95, 1]
    ] == [[8, 4], [6, 2]]
    book.close()
    doc = Document(report / "Depth650_Review_58.docx")
    prose = " ".join(x.text for x in doc.paragraphs)
    assert (
        len(doc.inline_shapes) == 38
        and "Of 36 braces, 8 reached" in prose
        and "0 of 36 braces" not in prose
    )
    assert "1.22619" in prose and "1.58112" in prose
    print(
        "Review 58 verified",
        len(files),
        "hashes, 18 indexed files, 29 sheets, 38 inline figures, 29,495 results, 375 cuts, 20 dampers and six flagged column ends",
    )


if __name__ == "__main__":
    _check()
