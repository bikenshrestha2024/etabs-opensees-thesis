"""Check published evidence without opening a model.
[REF docs/source/docs/validation/20261230_REVIEW57/verify57.py.md]
"""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl import load_workbook

here = Path(__file__).resolve().parent
repo = here.parents[2]
rev = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57"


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
            # Git may materialize these library files with CRLF.
            raw = p.read_bytes().replace(b"\r\n", b"\n")
            assert len(raw) == int(line["bytes"])
            assert hashlib.sha256(raw).hexdigest() == line["sha256"], p
        else:
            assert (
                p.stat().st_size == int(line["bytes"]) and sha(p) == line["sha256"]
            ), p
    idx = ui._index(rev)
    assert set(idx) == {p.name for p in rev.iterdir()}
    assert all(sha(rev / f) == digest for f, digest in idx.items())
    choices = ui._limits57(rev)
    assert len(choices) == 13 and choices[-1][-1] == "HOLD"
    assert len(ui._limits56(rev.parent / "REVIEW_56")) == 13

    def data(tag):
        return rows(rev / (tag + "57.csv"))

    def peak(table, field):
        return max(float(x[field]) for x in table)

    from components.nonlinear_time_history import designed_reinforcement as dr

    members = data("ColumnMembers")
    for key, invalid in (("T3", 0), ("R56", 238), ("R57", 0)):
        matches = [x for x in members if x["study"] == key]
        assert (
            len(matches) == 450
            and sum(x["peak_reachable"] == "0" for x in matches) == invalid
        )
    for row in data("ColumnCards"):
        if not row["card"].startswith("R57_") or row["geometry"] != "Project gaps":
            continue
        size, spacing, cross, fco = (
            float(row[k]) for k in ("size_mm", "pitch_mm", "cross_mm", "fco_MPa")
        )
        assert size <= 1400 and fco <= 50
        core = dr.confined_concrete(
            size,
            size,
            40,
            16,
            spacing,
            40,
            8,
            8,
            fco,
            0.002,
            550,
            0.6,
            cross_tie_mm=cross,
        )
        dr.checked_concrete04(core, fco, 0.002, row["card"])
        for k, tag in (("fcc", "fcc_MPa"), ("ecc", "eps_cc"), ("ecu", "eps_cu")):
            assert math.isclose(float(row[tag]), core[k], rel_tol=1e-8), (
                row["card"],
                k,
            )
    w = data("WallComponents")
    assert len(w) == 3375 and len(data("WallTangent")) == 3375
    assert round(peak(w, "M45_RC"), 5) == 1.64685
    assert round(peak(w, "R56_frozen_M50"), 5) == 1.93517
    assert round(peak(data("DiagonalChecks"), "sample"), 5) == 1.47421
    assert len(data("JambCuts")) == 3375
    assert round(peak(data("Jamb"), "control"), 5) == 0.98749
    critical = data("Critical")
    assert (
        len(critical)
        == len({(x["layout"], x["event"], x["axis"], x["part"]) for x in critical})
        == 133
    )
    selected = {r["layout"]: r for r in critical if r["selected"] == "1"}
    assert len(selected) == 7 and sum(bool(r["rank"]) for r in critical) == 48
    assert len(idx) == 25
    inputs = data("T3_Inputs")
    assert len(inputs) == len({r["job"] for r in inputs}) == 7
    links = data("Exchange")
    assert len(links) == len({(r["layout"], r["destination"]) for r in links}) == 21
    for x in inputs:
        m = x["layout"]
        match = selected[m]
        assert x["event"] == match["event"] and x["axis"] == match["axis"] == "XY"
        assert float(x["duration_s"]) == float(match["duration_s"]) and float(
            x["start_s"]
        ) == float(match["start_s"])
        assert int(x["FVD"]) == {"M2": 20, "M4": 20, "M6": 40}.get(m, 0)
        assert (
            min(float(x[k]) for k in ("mass_X", "mass_Y")) >= 0.90
            and x["modes"] == "96"
        )
        assert float(x["min_eps_cu_minus_eps_cc"]) > 0
        assert float(x["dt_s"]) == 0.0025 and float(x["tolerance_m"]) == 1e-7
        assert all(
            r["model_sha256"] == x["model_sha256"]
            and r["config_sha256"] == x["config_sha256"]
            for r in links
            if r["layout"] == m
        )
    assert len(data("T3_Elastic")) == 40 and peak(data("T3_Elastic"), "highest") < 1
    assert len(data("T3_Zero")) == 15 and peak(data("T3_Zero"), "flagged_rows") > 0
    receipt = json.loads((here / "Launch.json").read_bytes())
    assert receipt["controller_sha256"] == sha(here / "dispatch57.py")
    jobs = {x["job"]: x["identity_sha256"] for x in inputs}
    assert len(receipt["intervals"]) == 7
    assert jobs == {x["job"]: x["identity_sha256"] for x in receipt["intervals"]}
    for status, count in receipt["counts"].items():
        assert sum(r["state"] == status for r in receipt["intervals"]) == count
    assert all(
        0 <= x.get("elapsed_s", 0) <= x["target_s"] for x in receipt["intervals"]
    )
    with ZipFile(rev / "Depth650_Review_57.docx") as z:
        assert z.testzip() is None
        xml = ET.fromstring(z.read("word/document.xml"))
        assert len(xml.findall(".//{*}tbl")) == 6
    book = load_workbook(rev / "Depth650_Review_57.xlsx", read_only=True)
    assert len(book.sheetnames) == 20
    assert (
        list(
            book["Decision"].iter_rows(
                min_row=7, max_row=19, min_col=3, max_col=7, values_only=True
            )
        )
        == choices
    )
    formula_count = 0
    for tab in book:
        for line in tab:
            assert not any(cell.data_type == "e" for cell in line)
            formula_count += sum(cell.data_type == "f" for cell in line)
    book.close()
    assert formula_count == 42
    print(
        "Review 57 verified",
        len(files),
        "hashes,",
        len(idx),
        "reports, 13 decisions, 42 formulas, 19 saved-data tables and seven target motions",
    )


if __name__ == "__main__":
    main()
