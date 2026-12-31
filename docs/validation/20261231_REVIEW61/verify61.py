"""Offline integrity and consistency checks for Review 61. No model is created.
[REF docs/source/docs/validation/20261231_REVIEW61/verify61.py.md]
"""

import csv
import hashlib
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61"
DOC = Path(__file__).resolve().parent


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _check():
    assert __debug__
    evidence = _rows(DOC / "Evidence.csv")
    names = set()
    for entry in evidence:
        p = ROOT / entry["path"]
        assert p.is_file() and p.resolve() == p and ROOT in p.parents and p not in names
        names.add(p)
        raw = p.read_bytes()
        if p.suffix in (".py", ".md", ".json"):
            raw = raw.replace(b"\r\n", b"\n")
        assert (
            len(raw) == int(entry["bytes"])
            and hashlib.sha256(raw).hexdigest() == entry["sha256"]
        ), p
    indexed = [
        r
        for r in _rows(ROOT / "REPORTS/INDEX.csv")
        if (ROOT / "REPORTS" / r["file"]).parent == BASE
    ]
    assert len(indexed) == len(set(r["file"] for r in indexed)) == 13
    assert (
        set(BASE.iterdir())
        == {p for p in names if p.parent == BASE}
        == {ROOT / "REPORTS" / r["file"] for r in indexed}
    )
    for r in indexed:
        assert (
            r["state"] == "public copy"
            and hashlib.sha256((ROOT / "REPORTS" / r["file"]).read_bytes()).hexdigest()
            == r["sha256"]
        )
    snap = _rows(BASE / "Snapshot61.csv")
    all_cases = [f"M{i}" for i in range(7)]
    done = {r["layout"] for r in snap if r["finished_sha256"]}
    assert done == {"M0", "M2", "M4", "M5", "M6"}
    assert [r["layout"] for r in snap] == all_cases
    for r in snap:
        assert (
            r["verified_exchanges"] == "3"
            and r["S13_T3_legs"] == "4"
            and r["S13_schedule_legs"] == "6"
        )
        if r["layout"] in done:
            assert (
                r["plate_basis"] == "0.9 Fy"
                and r["over"] == "0"
                and float(r["relaxed_steps"]) == 0
            )
        else:
            assert not any(
                r[k] for k in ("over", "states", "report_pairs", "plate_basis")
            )
    assert sum(int(r["states"] or 0) for r in snap) == 13868
    grades = _rows(BASE / "UniformGrade61.csv")
    assert sorted(r["layout"] for r in grades) == all_cases
    assert all(
        r["cube_grade"] == "M45"
        and r["grade_exceptions"] == "0"
        and r["limit_cube_MPa"] == "50"
        and r["unconfined_frame_and_wall_MPa"] == "36"
        and r["confined_beam_segments"] == r["beam_segments"] == "3300"
        and r["confined_columns"] == r["columns"] == "450"
        and r["restrained_boundary_shells"] == "1150"
        and r["unconfined_web_shells"] == "2050"
        and len(r["installed_XY_sha256"]) == 64
        for r in grades
    )
    params = _rows(BASE / "GradeEnvelope61.csv")
    for label, family in (
        ("beam", "Beam"),
        ("column", "Column"),
        ("wall_end", "Wall ends"),
    ):
        (expected,) = [
            x
            for x in params
            if x["cube_MPa"] == "45"
            and x["family"] == family
            and x["scope"] in ("All reviewed sections", "All six pier families")
        ]
        for row in grades:
            for side in ("min", "max"):
                assert (
                    abs(
                        float(row[label + "_fcc_" + side + "_MPa"])
                        - float(expected[side + "_fcc_MPa"])
                    )
                    < 1e-8
                )
    assert {float(r["cube_MPa"]) for r in params} == {45, 50}
    for r in params:
        assert (
            float(r["plain_MPa"])
            == 0.8 * float(r["cube_MPa"])
            < float(r["min_fcc_MPa"])
            <= float(r["max_fcc_MPa"])
        )
        assert (
            float(r["min_paired_gap"]) > 0 and int(r["cutoff_at_or_before_peak"]) == 0
        )
    basis = _rows(BASE / "ColumnBasis61.csv")
    assert len(basis) == 5 and {r["layout"] for r in basis} == done
    assert (
        sum(int(r["ends"]) for r in basis) == 4500
        and sum(int(r["design_above"]) for r in basis) == 21
    )
    assert max(float(r["confined_reported"]) for r in basis) == 0.94213
    retained = _rows(BASE / "ColumnTiming61.csv")
    assert len(retained) == 92 and all(
        not r["confined_record_s"] for r in retained + basis
    )
    walls = _rows(BASE / "WallPartition61.csv")
    assert {r["layout"] for r in walls} == done
    assert (
        sum(int(r["cuts"]) for r in walls) == 1875
        and sum(int(r["varying_link_cuts"]) for r in walls) == 750
    )
    assert sum(int(r["extrema_rows"]) for r in walls) == 24375
    for r in walls:
        assert (
            abs(
                abs(float(r["RC_peak_signed_kN"]))
                * 1000
                / float(r["RC_net_area_mm2"])
                / float(r["expected_MPa"])
                - float(r["RC_peak_ratio"])
            )
            < 1e-8
        )
    changes = _rows(BASE / "BeamChanges61.csv")
    assert len({(r["beam"], r["zone"]) for r in changes}) == len(changes) == 84
    assert set(Counter(r["beam"] for r in changes).values()) == {3}
    zones = _rows(BASE / "BeamSupports61.csv")
    assert (
        len({(r["beam"], r["zone"]) for r in zones}) == len(zones) == 770
        and len({r["beam"] for r in zones}) == 416
    )
    assert len({r["section"] for r in zones}) == 40 and not {
        r["beam"] for r in zones
    }.intersection(r["beam"] for r in changes)
    assert {
        (r["beam"], r["zone"], r["storey"])
        for r in zones
        if r["relocation_required"] == "YES"
    } == {(b, "MIDDLE", "18") for b in ("316", "326", "544", "549")}
    html = (BASE / "BeamSupports61.html").read_text("utf8")
    assert html.count("<svg") == 40 and "<script" not in html.lower()
    checks = _rows(BASE / "MemberChecks61.csv")
    assert len(checks) == len({(r["layout"], r["check"]) for r in checks}) == 146
    assert (
        sum(int(r["records"]) for r in checks) == 147716
        and sum(int(r["same_values"]) for r in checks) == 3
    )
    for role, num, over in [("Screen", 140577, 0), ("Reference", 7139, 1346)]:
        subset = [r for r in checks if r["role"] == role]
        assert (
            sum(int(r["records"]) for r in subset) == num
            and sum(int(r["over"]) for r in subset) == over
        )
    assert all(
        float(r["demand"]) / float(r["limit"]) == float(r["peak_use"]) for r in checks
    )
    with ZipFile(BASE / "Trial3_Review61.docx") as doc:
        assert not doc.testzip()
        xml = ET.fromstring(doc.read("word/document.xml"))
        assert len(xml.findall(".//{*}tbl")) == 5 and "M50" in "".join(xml.itertext())
    with ZipFile(BASE / "Trial3_Review61.xlsx") as book:
        assert not book.testzip()
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        cells = {
            cell.attrib["r"]: cell.findtext("{*}v")
            for cell in sheet.iter(
                "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"
            )
            if cell.get("t", "n") == "n"
        }
        formulas = [
            cell for cell in sheet.findall(".//{*}c") if cell.find("{*}f") is not None
        ]
        assert len(formulas) == 30
        for cell in formulas:
            name = cell.attrib["r"]
            assert name.startswith("H")
            values = [
                float(cells[c + name[1:]])
                for c in "CDEFG"
                if cells.get(c + name[1:]) is not None
            ]
            assert abs(float(cells[name]) - max(values)) < 1e-8
    print(
        "Review 61 verified",
        len(evidence),
        "hashes, 13 publications, 7 uniform M45 inputs, 5 XY windows, 147716 records, 4500 column ends, 1875 cuts, 84 changed zones and 40 diagrams.",
    )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    _check()
