"""[REF docs/source/docs/validation/20261231_REVIEW63/verify63.py.md]
Read-only verification for the seven original Critical XY trials. No model import."""

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import runpy
from zipfile import ZipFile
from xml.etree import ElementTree as ET

DOC = Path(__file__).resolve().parent
ROOT = DOC.parents[2]
DATA = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_63"


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def _hash(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _check():
    names = set()
    for item in _rows(DOC / "Evidence.csv"):
        p = ROOT / item["path"]
        assert p not in names and p.is_file() and p.resolve().is_relative_to(ROOT)
        names.add(p)
        if p.suffix in (".md", ".py", ".json"):
            raw = p.read_bytes().replace(b"\r\n", b"\n")
            size, digest = len(raw), hashlib.sha256(raw).hexdigest()
        else:
            size, digest = p.stat().st_size, _hash(p)
        assert size == int(item["bytes"]) and digest == item["sha256"], p
    paths = {p for p in names if p.parent == DATA}
    assert len(paths) == 57 and paths == set(DATA.iterdir())
    indexed = [
        x
        for x in _rows(ROOT / "REPORTS/INDEX.csv")
        if (ROOT / "REPORTS" / x["file"]).parent == DATA
    ]
    assert (
        len(indexed) == 57 and {ROOT / "REPORTS" / x["file"] for x in indexed} == paths
    )
    for x in indexed:
        assert (
            x["state"] == "public copy"
            and _hash(ROOT / "REPORTS" / x["file"]) == x["sha256"]
        )
    for file in paths:
        if file.suffix == ".csv":
            assert not {"node", "nodes", "node_id", "node_map"}.intersection(
                next(_rows(file))
            )
        elif file.suffix in (".docx", ".xlsx"):
            with ZipFile(file) as z:
                assert z.testzip() is None
                if file.name == "Trial3_Review63.docx":
                    xml = ET.fromstring(z.read("word/document.xml"))
                    assert len(xml.findall(".//{*}tbl")) == 7 and "47.105" in "".join(
                        xml.itertext()
                    )
                if file.name == "Trial3_Review63.xlsx":
                    assert (
                        len(
                            ET.fromstring(z.read("xl/workbook.xml")).findall(
                                ".//{*}sheet"
                            )
                        )
                        == 7
                    )
                    assert any("charts/chart" in n for n in z.namelist())
        else:
            raise AssertionError(file)

    def table(prefix):
        return list(_rows(DATA / (prefix + "63.csv")))

    project = table("Project")
    frozen = list(_rows(DATA.parent / "REVIEW_62/Decisions62.csv"))
    decisions = table("Decisions")
    assert len(frozen) == len(decisions) == 32
    for old, new in zip(frozen, decisions):
        assert all(
            old[k] == new[k]
            for k in ("group", "check", "kind", "M0", "M2", "M4", "M5", "M6")
        )
        assert new["M1"] != "Pending" and new["M3"] != "Pending"
    assert len(project) == len({(r["run"], r["check"]) for r in project}) == 170
    assert all(0 <= float(r["use"]) <= 1 for r in project)
    inputs = {r["layout"]: r for r in _rows(DATA.parent / "REVIEW_57/T3_Inputs57.csv")}
    assert len(inputs) == 7
    for m, identity in inputs.items():
        checks = [r for r in project if r["run"] == identity["job"]]
        assert len(checks) == (22, 24, 24, 24, 26, 24, 26)[int(m[-1])]
        (peak,) = (r for r in checks if r["check"] == "joint_shear")
        (matched,) = (x for x in table("Matched") if x["layout"] == m)
        assert math.isclose(float(peak["use"]), float(matched["published_use"]))
        assert all(
            r["layout"] == m and r["direction"] == "XY" and r["part"] == "1"
            for r in checks
        )
    for m, states, braces, count, nmv, plate, archive in (
        (
            "M1",
            3124,
            20,
            33625,
            4,
            1.22361045,
            "277c9a0166abf248fbcdce7310d1c5f3184a05e4639a3c9f800bcc81065bea93",
        ),
        (
            "M3",
            3122,
            56,
            33797,
            5,
            1.31367079,
            "e171cf2e2ab5f13a0e5c7bc9dad845b140f83e502ec55e41a57d6ccf2418efee",
        ),
    ):
        (record,) = table(m + "Window")
        proof = json.loads((DOC / f"Archive{m}.json").read_bytes())
        assert proof["sha256"] == archive and proof["bytes"] == (
            371087882 if m == "M1" else 373024223
        )
        assert dt.datetime.fromisoformat(proof["read_back_utc"]).tzinfo is not None
        assert (
            inputs[m]["job"]
            == record["job"]
            == proof["job"]
            == f"OutriggerBeamsT3_{m}_Gorkha_XY_ULS_1"
        )
        assert record["model"] == proof["model_sha256"] == inputs[m]["model_sha256"]
        assert record["identity"] == inputs[m]["identity_sha256"]
        assert record["finished_sha256"] == proof["finished_sha256"]
        assert int(record["states"]) == states and int(record["steps"]) == states - 1
        assert (
            int(record["bisected"]) == states - 3001
            and float(record["tolerance"]) == 1e-7
        )
        assert not int(record["relaxed"]) and float(record["achieved_s"]) == 7.5
        assert float(record["device_kJ"]) == 0
        assert (
            _hash(DATA / f"Depth650_Review_63_{m}_Gorkha_XY.xlsx")
            == record["original_xlsx"]
        )
        assert sum(1 for _ in _rows(DATA / (m + "Checks63.csv"))) == count
        peak = table(m + "Peaks")
        assert len(peak) == 34 and sum(x["role"] == "Screen" for x in peak) == 21
        assert [x["role"] for x in peak if float(x["use"]) > 1] == ["Reference"] * 7
        (coverage,) = table(m + "Coverage")
        assert int(coverage["devices"]) == 0 and int(coverage["matched_samples"]) == 376
        assert len(table(m + "Receiver")) == (10 if m == "M1" else 28)
        assert len(table(m + "Brace")) == braces and len(table(m + "Beam")) == 750
        assert len(table(m + "Column")) == 900 and len(table(m + "Axial")) == 450
        assert (
            len(table(m + "WallHeaders")) == 100 and len(table(m + "WallCuts")) == 375
        )
        (summary,) = table(m + "WallSummary")
        assert int(summary["state_cut_pairs"]) == 375 * states
        assert (
            int(summary["NMV_above"]) == nmv
            and abs(float(summary["NMV_reference"]) - plate) < 1e-7
        )
        assert max(float(v) for k, v in summary.items() if "_residual_" in k) < 1e-7
        joints = [x for x in table("JointSummary") if x["layout"] == m]
        assert sum(int(x["upper_end_bounds"]) for x in joints) == 864
        assert sum(int(x["roof"]) for x in joints) == 36
        (cover,) = (x for x in table("Cover") if x["layout"] == m)
        assert cover["beam"] == "287" and int(cover["crossing_samples"]) == (
            17 if m == "M1" else 0
        )
        links = table(m + "Exchange")
        assert {x["destination"] for x in links} == {"OpenSeesPy", "Tcl", "Revit"}
        assert all(x["model_sha256"] == record["model"] for x in links)
    print(
        "Review 63 checked",
        len(names),
        "digests, 57 indexed files, 170 project screens, 67,422 new check rows and 2,342,250 signed cut states.",
    )


def _frozen(objects):
    # These are successor views and reports. Each original blob still has to match
    # the frozen T3 manifest at 74da12890, even when a UI file has changed.
    script = DOC.with_name("20261231_REVIEW61") / "verify_frozen57.py"
    assert (
        hashlib.sha256(script.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        == "6c51a5d17bc1cef6fc615e73c64d232962b9c1ec76734ad8df58120312debb3c"
    )
    original = runpy.run_path(str(script))
    finals = original["FINALS"]
    original["SUCCESSORS"].update(
        {
            finals
            + "Column_Ends.csv": "0566b5e73d0f6d80e9b1152457e2a54de4be2edf1ff12db0759ba84e5875520a",
            finals
            + "Column_Strength.csv": "1a328b27c478e3682a025beaf5b7c6e7996684e69122bbdf1c06160c30468e8d",
            finals
            + "Final_Sizes_M0-M6.docx": "a8c9133960ef527664f1e4d7f43de060d7fdb7179313d3a48ba457d3323e13c9",
            finals
            + "Final_Sizes_M0-M6.xlsx": "480028b344be065bf9b5b7b445f206be1b833d325c7288f6d6ad9cdd6a34a247",
        }
    )
    original["PIN_UI"].update(
        {
            "components/ui/damper_review.py": "fddf1370164c6659d54dc26a54745591b732189d0b30a03c82a474d1a904cca1",
            "components/ui/trial_comparison.py": "43928bf1894e5211ac413fc2b867af1ae5c67ccb4865a22e6c832402897c46fb",
            "components/ui/trial_review.py": "40e524bec7292df794c3d06f38ad55d0b2525b037022873ee5b6e4b2e070f625",
            "components/ui/trial_runs.py": "5a64f5f33e8e44c2f7b6ca7c2c80e0feacfcdd0a18e8f67c6d5cf34319a5224d",
            "components/ui/trial_sizes.py": "ccda9f99bf38d0d7a8bb8b51b3ba6c804e33b5ed1905b4ccb25dfb4a59a3923b",
            "components/ui/trial_t3_reports.py": "b3cb2ec8d9124f13c82622fac3a35a5e0def136df3f1d030e281b8dabf650cac",
        }
    )
    original["verify"](ROOT, objects)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--objects", type=Path)
    args = parser.parse_args()
    _check()
    if args.objects:
        _frozen(args.objects)
