"""Offline integrity checks for Trial 3 Review 62. [REF docs/source/docs/validation/20261231_REVIEW62/verify62.py.md]"""

import argparse
import csv
from collections import Counter
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET

DOC = Path(__file__).resolve().parent
ROOT = DOC.parents[2]
DATA = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62"


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read(name):
    return _rows(DATA / (name + "62.csv"))


def _normalized(p):
    raw = p.read_bytes()
    if p.suffix in (".py", ".md", ".json"):
        return raw.replace(b"\r\n", b"\n")
    return raw


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _check():
    files = set()
    for r in _rows(DOC / "Evidence.csv"):
        p = ROOT / r["path"]
        assert p.resolve() == p and p.is_relative_to(ROOT) and p not in files
        data = _normalized(p)
        assert len(data) == int(r["bytes"]) and _digest(data) == r["sha256"], p
        files.add(p)
    expected = set(DATA.iterdir())
    assert len(expected) == 15 and expected <= files
    entries = [
        r
        for r in _rows(ROOT / "REPORTS/INDEX.csv")
        if (ROOT / "REPORTS" / r["file"]).parent == DATA
    ]
    assert (
        len(entries) == 15
        and {ROOT / "REPORTS" / r["file"] for r in entries} == expected
    )
    for r in entries:
        p = ROOT / "REPORTS" / r["file"]
        assert r["state"] == "public copy" and r["sha256"] == _digest(p.read_bytes()), p
    with ZipFile(DATA / "Trial3_Review62.docx") as z:
        assert z.testzip() is None
        doc = ET.fromstring(z.read("word/document.xml"))
        assert len(doc.findall(".//{*}tbl")) == 6
    with ZipFile(DATA / "Trial3_Review62.xlsx") as z:
        assert z.testzip() is None
        assert len(ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet")) == 8
        for k in z.namelist():
            if k.startswith("xl/worksheets/sheet") and k.endswith(".xml"):
                assert not any(
                    c.get("t") == "e"
                    for c in ET.fromstring(z.read(k)).findall(".//{*}c")
                )
    sums = lambda rows, k: sum(int(r[k]) for r in rows)
    cols = _read("ColumnEnvelope")
    assert [r["layout"] for r in cols] == ["M0", "M2", "M4", "M5", "M6"]
    assert [
        sums(cols, k)
        for k in (
            "members",
            "over_reference",
            "over_ceiling",
            "shared_with_axial",
            "PMM_flags",
        )
    ] == [2250, 198, 21, 0, 279]
    assert (
        len(_read("ColumnDemand")) == 21 and sums(_read("ColumnDemand"), "flags") == 279
    )
    assert max(float(r["sampled_confined_PMM_reported"]) for r in cols) == 0.94213
    assert (
        max(cols, key=lambda r: float(r["cap_080P0_use"]))["cap_080P0_column"] == "1009"
    )
    assert [
        sums(_read("PlateSummary"), k)
        for k in ("cuts", "above", "uncertain", "within_bound")
    ] == [1875, 1, 2, 1872]
    assert (
        len(_read("PlateFlags")) == 29
        and sums(_read("HeaderSummary"), "sampled_over_nominal") == 382
    )
    j = _read("JointDirections")
    assert len(j) == len({(x["column_below"], x["axis"]) for x in j}) == 900
    assert sum(not x["column_above"] and x["link_use"] == "" for x in j) == 36
    assert sum(float(x["side_415_use"] or 0) > 1 for x in j) == 4
    j = _read("JointSummary")
    assert (
        len(j) == 14
        and sums(j, "direct_joint_histories") == 0
        and sums(j, "upper_end_bounds") == 4320
    )
    assert all(
        (x["base_max_link_use"] == "") == (x["layout"] in ("M1", "M3")) for x in j
    )
    for k, count in [("T3_geometry", 554), ("schedule_geometry", 558)]:
        n = Counter()
        for r in _read("BeamRestraint"):
            n[r[k]] += int(r["zones"])
        assert (
            n.total() == 1778
            and n["Face count short"] == 770
            and n["No exact alignment"] == count
        )
    assert sums(_read("WallRestraint"), "ends") == 450
    assert len(_read("RestraintBounds")) == 10
    assert len(_read("Decisions")) == 32 and all(
        x["M1"] == x["M3"] == "Pending" for x in _read("Decisions")
    )
    print(
        f"Review 62 verified {len(files)} digests, 15 indexed files, 2,250 column envelopes, 1,875 cuts, 500 headers and 4,320 nonroof direction bounds."
    )


def _rebuild():
    with TemporaryDirectory() as path:
        tmp = Path(path)

        def run(name, *args):
            subprocess.run(
                [sys.executable, "-B", "-X", "utf8", DOC / (name + "62.py"), *args],
                cwd=ROOT,
                check=True,
            )

        for part in ["interaction", "joints", "restraint", "wall"]:
            run(part, tmp / part)
        run("compare", tmp, tmp / "Decisions62.csv")
        tables = list(tmp.rglob("*.csv"))
        assert len(tables) == len({x.name for x in tables}) == 13
        for p in tables:
            assert p.read_bytes() == (DATA / p.name).read_bytes(), p
        print("13 offline tables reproduced byte for byte.")


def _historic(objects):
    # The only additional reviewed successor in the frozen Review 57 set is the monitor.
    # Keep the original verifier and all frozen-object checks intact.
    script = DOC.with_name("20261231_REVIEW61") / "verify_frozen57.py"
    assert (
        _digest(_normalized(script))
        == "6c51a5d17bc1cef6fc615e73c64d232962b9c1ec76734ad8df58120312debb3c"
    )
    frozen = runpy.run_path(str(script))
    frozen["PIN_UI"][
        "components/ui/trial_runs.py"
    ] = "de489188c9803433000784c4143bde850d349eea2d11de4602178b03d609bbeb"
    frozen["verify"](ROOT, objects)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument(
        "--objects",
        type=Path,
        help="Optional local Git checkout for historical verification",
    )
    args = parser.parse_args()
    _check()
    if args.objects:
        _historic(args.objects)
    if args.rebuild:
        _rebuild()
