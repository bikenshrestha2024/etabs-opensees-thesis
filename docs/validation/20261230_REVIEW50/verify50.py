"""Verify the archived M5 pair without a solver, network or run directory.

[REF docs/source/docs/validation/20261230_REVIEW50/verify50.py.md]
"""
import csv
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pair50 import HERE, NAMES, REPORT, PIN, _digest, _paired, _rows

ROOT = HERE.parents[2]
FOLDER = REPORT / "REVIEW_50"
JOB = "L5R40_M5_Gorkha_XY_ULS_1"
sys.path.insert(0, str(ROOT))


def _read(p):
    return json.loads(p.read_bytes())


def _table(name):
    return _rows(FOLDER / (name + ".csv"))


def _close(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-8), (a, b)


def _verify_columns(pair):
    for key, name in zip(("L5", "T1"), NAMES, strict=True):
        sub = HERE / "Pair" / key
        summary, = _rows(sub / "Summary.csv")
        assert summary == pair["sampled_column_interaction"][name]
        with gzip.open(sub / "Ends.csv.gz", "rt", encoding="utf-8-sig", newline="") as f:
            ends = list(csv.DictReader(f))
        assert len(ends) == len({(r["column"], r["end"]) for r in ends}) == 900
        assert sum(int(r["samples"]) for r in ends) == 338400
        for k in ("My", "Mz"):
            assert sum(int(r[k + "_peak_gap"]) for r in ends) == int(summary[k + "_peak_gaps"])
        flags = _rows(sub / "Flags.csv")
        assert all(float(r["PMM"]) > 1 for r in flags)
        assert len(flags) == sum(int(r["over_one"]) for r in ends) == int(summary["above_one_samples"])
        assert len({r["column"] for r in flags}) == int(summary["flagged_columns"])
        peak = max(flags, key=lambda r: float(r["PMM"]))
        assert (peak["column"], peak["end"], peak["storey"]) == ("1009", "I", "2")
        _close(peak["record_s"], 47.125)
        _close(peak["PMM"], summary["peak_PMM"])
    for key in ("Cages", "Summary", "Flags"):
        assert _table("Column" + key) == [r for tag in ("L5", "T1") for r in _rows(HERE / "Pair" / tag / (key + ".csv"))]


def _verify_release(pair):
    pub, = _table("L5Published")
    archived, = (HERE / "Archive").glob("*.zip.verified.json")
    release = _read(archived)
    prep = _read(HERE / "Archive/Prepared.json")
    assert all(release[k] == v for k, v in prep.items())
    assert release["read_back_utc"] and release["bytes"] == int(pub["bytes"]) == 389498459
    assert release["sha256"] == pub["archive_sha256"] and release["url"] == pub["archive_url"]
    assert release["job"] == pub["id"] == JOB
    assert release["url"].endswith("/" + archived.name.removesuffix(".verified.json"))
    run = pair["runs"]["L5R40"]
    trial = HERE / "Trial"
    assert _digest(trial / "Finished.json") == release["finished_sha256"] == run["finished_sha256"]
    info = _read(trial / "Finished.json")
    assert _digest(trial / "Identity.json") == info["identity_sha256"] == run["identity_sha256"]
    assert _digest(trial / "Inputs.json") == pair["inputs"]["L5R40"]["inputs_sha256"]
    assert info["completed_sha256"] == pub["completed_sha256"] == run["completed_sha256"]
    assert _digest(trial / "Receipt.json") == _read(trial / "Capture.json")["receipt_sha256"]
    cuts = _read(trial / "Receipt.json")
    assert cuts["data_sha256"] == pub["signed_sha256"] == run["signed"]["sha256"]
    assert cuts["identity"]["job_sha256"] == pub["job_sha256"]
    assert cuts["states"] == info["gate"]["accepted_states"] == int(pub["states"]) == 3131
    assert info["gate"]["status"] == "TRUNCATED_DIAGNOSTIC" and not info["gate"]["full_record_completed"]
    assert len(cuts["cuts"]) == 375 and {tuple(c) for c in cuts["cuts"]} == {
        (r["pier"], float(r["z_m"])) for r in _table("L5Cuts")}
    with gzip.open(HERE / "CutCheck/Peaks.csv.gz", "rt", newline="") as f:
        seen = set()
        for r in csv.DictReader(f):
            seen.add((r["cut"], r["criterion"]))
            _close(float(r["time_s"]) + 41.785, r["record_s"])
            for field in ("V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm"):
                _close(r["total_" + field], sum(float(r[k + field]) for k in ("rc_", "plate_", "link_")))
        assert len(seen) == 4875
    details = Counter()
    with gzip.open(HERE / "Members/Details.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            assert r["source"] == JOB and r["model_sha256"] == pub["model_sha256"]
            details[r["key"]] += 1
    assert sum(details.values()) == 39409
    assert _table("Impact")[:656] == _rows(REPORT / "REVIEW_48/Impact.csv")
    addition = _table("Impact")[656:]
    assert all((r["study"], r["layout"], r["event"], r["axis"], r["part"]) ==
               ("L5R40", "M5", "Gorkha", "XY", "1") for r in addition)
    assert Counter(r["status"] for r in addition) == dict(WITHIN=18, REVIEW=10, REFERENCE=5, NA=1)


def _office():
    with ZipFile(FOLDER / "Depth650_Review_50.docx") as z:
        assert z.testzip() is None
        document = ET.fromstring(z.read("word/document.xml"))
        assert len(document.findall(".//{*}tbl")) == 5
        assert all(w in "".join(document.itertext()) for w in ("1.29823", "1.02667", "17.50670", "41.45%", "41.36%"))
    with ZipFile(FOLDER / "Depth650_Review_50.xlsx") as z:
        assert z.testzip() is None
        names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet")]
        assert names == ["Decision", "Members", "Wall balance", "PMM flags", "Brace pairs", "Receiver forces", "L5 cuts"]
        tables = []
        for i in range(1, len(names) + 1):
            cells = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")).findall(".//{*}c")
            assert all(c.get("t") != "e" for c in cells)
            tables.append({c.get("r"): c.findtext("{*}v") for c in cells})
        for i, row in enumerate(_table("PairChecks"), 7):
            for col, tag in (("F", "L5"), ("K", "T1")):
                expected = row[tag + "_ratio"]
                if expected:
                    _close(tables[1][col + str(i)], expected)
                else:
                    assert not tables[1].get(col + str(i))
        for i, row in enumerate(_table("PairedCuts"), 7):
            _close(tables[2]["J" + str(i)], float(row["plate_kN"]) / float(row["total_kN"]))
            _close(tables[2]["K" + str(i)], 0)
        for table, name, col, field in [(3, "ColumnFlags", "J", "PMM"), (4, "BracePairs", "J", "down_kN"),
                                        (5, "ReceiverActions", "I", "VZ"), (6, "L5Cuts", "L", "NMV_reference")]:
            for i, row in enumerate(_table(name), 7):
                _close(tables[table][col + str(i)], row[field])
        for i in (*range(7, 13), *range(14, 23), 24, 25, 27, 28, 29):
            a, b, c, d = [float(tables[0][k + str(i)]) for k in "CDEF"]
            _close(c, b - a)
            _close(d, b / a - 1)


def _studio():
    from components.ui import assignment_tabs, member_checks, trial_gorkha, trial_review, plate_comparison as pc
    folder = REPORT / "REVIEW_40"
    for ext in ("xlsx", "docx"):
        assert trial_gorkha._pair_report(ext).resolve() == FOLDER / ("Depth650_Review_50." + ext)
    sources = trial_review._sources(REPORT)
    for name in NAMES:
        entry = sources[name + "_M5_Gorkha_XY_ULS_1"]
        assert len(trial_review._checks(REPORT, entry)[0]) == 38
    jobs = list(pc.trial_rows(folder))
    assert len(jobs) == 133 and any(r[:4] == ("M5", "Gorkha", "XY", "1") and r[7] == "Published" for _, r in jobs)
    assert len(pc.signed_cuts(folder, JOB)) == 375
    n, data = pc.impact_data(folder)
    assert n >= 50 and len(list(pc.impact_rows(data, event="Gorkha", layout="M5", axis="XY"))) >= 34
    assert len(pc.sizing_trials(folder)[1]) >= 143 and len(pc.axial_pair(folder)[1]) >= 32
    ids = {r["layout"]: r["model_sha256"] for r in _rows(REPORT / "REVIEW_45/Sizing.csv") if r["model"] == "P36"}
    assert len(member_checks._indexed([ROOT / "REPORTS"], ids)) >= 2064
    assert len(assignment_tabs._read_sizing([ROOT], "M5", ids["M5"])[1]) >= 3316


def _main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for row in _rows(HERE / "Evidence.csv"):
        p = ROOT / row["path"]
        assert p.resolve().is_relative_to(ROOT) and _digest(p) == row["sha256"] and p.stat().st_size == int(row["bytes"]), p
    index = _rows(ROOT / "REPORTS/INDEX.csv")
    for p in FOLDER.iterdir():
        assert [r["sha256"] for r in index if r["file"] == p.relative_to(ROOT / "REPORTS").as_posix()] == [_digest(p)]
    hashes = HERE / "Pair/Evidence.json"
    assert _digest(hashes) == PIN
    for name, digest in _read(hashes).items():
        assert _digest((FOLDER if name == "GorkhaXY.json" else hashes.parent) / name) == digest
    pair = _read(FOLDER / "GorkhaXY.json")
    closed = REPORT / "T1_INTERACTION"
    tables = _paired(pair, _rows(closed / "ClosedRuns.csv"), _rows(closed / "ClosedChecks.csv"))
    for key, values in tables.items():
        expected = [{k: str(v) for k, v in r.items()} for r in values]
        assert _table(key) == expected, key
    _verify_columns(pair)
    _verify_release(pair)
    _office()
    _studio()
    print("Review 50 verified. Two M5 intervals, 3,011 shared states, 375 cuts each, 74 PMM flags, 690 impact rows.")


if __name__ == "__main__":
    _main()
