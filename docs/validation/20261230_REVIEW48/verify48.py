"""Offline checks for Review 48. Run with Python 3.12 from any directory."""
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET
from zipfile import ZipFile


if not __debug__:
    raise RuntimeError("Enable assertions")


def near(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-8), (a, b)


def verify(root, report, evidence, office):
    helpers = runpy.run_path(str(evidence / "build_tables.py"))
    digest, rows, load = (helpers[k] for k in ("digest", "rows", "load"))
    name, model = helpers["JOB"], helpers["MODEL"]
    job = helpers["job_record"](root)

    def data(key):
        return rows(report / (key + ".csv"))

    def one(key):
        row, = data(key)
        return row

    audit, summary = one("L5Audit"), one("L5CutSummary")
    trial = evidence / "Trial"
    ident, finished, inputs, capture, receipt, response = (
        load(trial / (k + ".json")) for k in ("Identity", "Finished", "Inputs", "Capture", "Receipt", "Response"))
    assert ident["matrix_sha256"] == helpers["MATRIX"] and ident["job"]["id"] == summary["job"] == name
    assert digest(trial / "Identity.json") == finished["identity_sha256"]
    assert digest(trial / "Inputs.json") == ident["binding"]["inputs_sha256"]
    assert digest(trial / "Receipt.json") == capture["receipt_sha256"]
    assert capture["binding"] == ident["binding"] == receipt["identity"]
    original = json.dumps(ident["job"], sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(original).hexdigest() == ident["binding"]["job_sha256"] == job["job_sha256"]
    assert model == inputs["model_sha256"] == response["model_sha256"] == audit["model_sha256"] == summary["model_sha256"]
    assert inputs["config_sha256"] == audit["config_sha256"] == ident["job"]["config_sha256"]
    assert inputs["records"] == ident["records"] and [x["component"] for x in inputs["records"]] == ["B", "A"]
    assert [x["source_sha256"] for x in inputs["records"]] == [ident["job"]["source_" + k + "_sha256"] for k in "xy"]
    assert inputs["plan"] == ident["job"]["plan"] and not inputs["devices"] and not ident["job"]["enable"]
    assert ident["job"]["plate_schedule_mm"] == [55] * 5 + [36] * 20 == list(map(int, audit["plate_mm"].split()))
    assert (audit["layout"], audit["event"], audit["orientation"], audit["status"]) == ("M5", "Kocaeli", "YX", "INVENTORY CHECKED")
    assert not audit["errors"] and audit["energy_balance"] == response["energy_balance_status"] == "PASS"
    assert audit["design_release"] == "NO" and audit["unread_elements"] == audit["unavailable_responses"] == "0"
    assert [int(audit[k]) for k in ("beam", "column", "brace", "coupling_beam", "wall", "plate", "fvd",
            "member_snapshots", "sampled_plate_channels", "reduced_steps")] == [3300, 450, 112, 100, 3200, 3200, 0, 276, 6, 265]
    assert response["failed_attempts"] == response["bisections"] == 158 and response["relaxed"] == 0
    assert response["accepted_test_tolerance"] == float(audit["tolerance"]) == 1e-7
    assert [r["source"] for r in data("L5Coverage") if r["status"] != "CHECKED"] == ["FVD"]
    assert len(data("L5Channels")) == 641 and len({r["member"] for r in data("L5Braces")}) == 112
    gate = finished["gate"]
    assert gate["time_monotonic"] and gate["accepted_channels_finite"] and not gate["full_record_completed"]
    assert gate["status"] == audit["gate"] == "TRUNCATED_DIAGNOSTIC"
    assert gate["achieved_time_s"] == float(job["duration_s"]) == 5.5
    assert receipt["states"] == gate["accepted_states"] == int(audit["accepted_states"]) == capture["states"] == 2359
    assert receipt["data_sha256"] == finished["signed"]["data_sha256"]
    assert len(set(receipt["channels"])) == 24 and finished["signed"]["peak_matches"] == 375
    assert int(summary["state_cut_pairs"]) == 2359 * 375
    for label in ("Members", "CutCheck"):
        sources = rows(evidence / label / name / "Sources.csv")
        assert len(sources) == len({r["path"] for r in sources})
        item, = [r for r in sources if r["path"].endswith("/Case_Summary.json")]
        assert item["sha256"] == response["summary_sha256"]
    cuts = data("L5Cuts")
    assert len(cuts) == len({c["cut"] for c in cuts}) == 375
    assert {(c["pier"], float(c["z_m"])) for c in cuts} == {tuple(v) for v in receipt["cuts"]}
    piers = {p["pier"]: p for p in rows(trial / "Pier.csv")}
    assert len(piers) == 375
    for c in cuts:
        assert 1 <= int(c["storey"]) <= 25 and float(c["plate_mm"]) == (55 if int(c["storey"]) <= 5 else 36)
        near(float(c["plate_mm"]) + float(c["net_mm"]), 600)
        near(c["pier_screen"], 1.3 * abs(float(c["total_V_kN"])) / float(c["capacity_kN"]))
        for key in ("total_record_s", "plate_record_s", "NMV_record_s", "rc_record_s"):
            assert 2.125 <= float(c[key]) <= 7.62500001
        p = piers[c["cut"]]
        near(c["total_record_s"], p["record_s"])
        for key in ("total", "plate", "rc", "link"):
            near(c[key + "_V_kN"], p["V_" + ("RC" if key == "rc" else key) + "_kN"])
            if key != "total":
                near(c[key + "_fraction"], float(c[key + "_V_kN"]) / float(c["total_V_kN"]))
        for act in receipt["channels"][:6]:
            near(c["total_" + act], math.fsum(float(c[k + "_" + act]) for k in ("rc", "plate", "link")))
            near(summary["max_" + act.replace("_k", "_residual_k")], 0)
    for field, location in (("pier_screen", "pier_cut"), ("plate_screen", "plate_cut"),
                            ("NMV_reference", "NMV_cut"), ("RC_stress_reference", "RC_cut")):
        peak = max(cuts, key=lambda c: float(c[field]))
        near(peak[field], summary[field])
        assert peak["cut"] == summary[location]
    assert sum(float(c["NMV_reference"]) > 1 for c in cuts) == int(summary["NMV_above"]) == 6
    assert sum(float(c["RC_stress_reference"]) >= 1 for c in cuts) == int(summary["RC_at_or_above"]) == 33
    floors = data("L5Floors")
    assert len(floors) == len({(r["storey"], r["axis"]) for r in floors}) == 50
    near(summary["storey_screen"], max(float(r["storey_screen"]) for r in floors))
    with gzip.open(evidence / "CutCheck" / name / "Peaks.csv.gz", "rt", encoding="utf-8-sig", newline="") as fp:
        peaks = list(csv.DictReader(fp, strict=True))
    assert len(peaks) == len({(r["cut"], r["criterion"]) for r in peaks}) == 375 * 13
    for row in peaks:
        assert row["cut"] in piers and 0 <= int(row["step"]) < 2359
        near(row["record_s"], 2.125 + float(row["time_s"]))
        for act in receipt["channels"][:6]:
            near(row["total_" + act], math.fsum(float(row[k + "_" + act]) for k in ("rc", "plate", "link")))
    checks = data("L5Checks")
    governing = {r["key"]: r for r in checks}
    assert len(governing) == len(checks) == 31
    assert Counter(r["status"] for r in checks) == {"WITHIN": 21, "REVIEW": 7, "N/A": 1, "SEPARATE": 2}
    by_key = defaultdict(list)
    identifiers = set()
    with gzip.open(evidence / "Members" / name / "Details.csv.gz", "rt", encoding="utf-8-sig", newline="") as fp:
        for r in csv.DictReader(fp, strict=True):
            assert r["model_sha256"] == model and r["source"] == name
            key = (r["key"], r["storey"], r["object"])
            assert key not in identifiers
            identifiers.add(key)
            v = float(r["ratio"])
            assert math.isfinite(v) and v >= 0
            by_key[r["key"]].append(v)
    inventory = data("L5Inventory")
    assert len(identifiers) == 39409 and len(inventory) == len(by_key) == 28
    assert {r["key"] for r in inventory} == set(by_key)
    for item in inventory:
        values = by_key[item["key"]]
        assert len(values) == int(item["entries"]) == int(item["expected"] or audit["wall"])
        assert sum(v > 1 for v in values) == int(item["above_one"])
        near(max(values), item["peak"])
        near(item["peak"], governing[item["key"]]["ratio"])
    impact = data("Impact")
    assert impact == helpers["impact"](root, checks, summary)
    for flag in ident["elastic_flags"]:
        member, = [r for r in impact if r["study"] == "L5R40" and r["method"] == flag["method"]
                   and r["member"] == flag["member"] and r["check"] == flag["check"]]
        near(member["ratio"], flag["peak"])
        assert member["status"] == "REVIEW"
    for item in impact:
        if item["status"] in ("PENDING", "NA", "MISSING"):
            assert not item["ratio"]
        else:
            assert (float(item["ratio"]) > 1) == (item["status"] in ("OVER", "REVIEW"))
    workbook(office, cuts, impact)
    pub = one("L5Published")
    asset, = (evidence / "Archive" / name).glob("*.zip.verified.json")
    release = load(asset)
    assert release["job"] == name == pub["id"] and release["run"] == finished["run"] == pub["run"]
    assert release["model_sha256"] == pub["model_sha256"] == model and pub["job_sha256"] == job["job_sha256"]
    assert release["url"] == pub["archive_url"] and release["url"].endswith("/" + asset.name.removesuffix(".verified.json"))
    assert release["sha256"] == pub["archive_sha256"] and int(pub["bytes"]) == release["bytes"] and release["read_back_utc"]
    assert release["finished_sha256"] == digest(trial / "Finished.json")
    assert pub["completed_sha256"] == finished["completed_sha256"] and pub["signed_sha256"] == receipt["data_sha256"]
    assert (pub["cuts"], pub["states"], pub["relaxed"], pub["elapsed_s"], pub["status"]) == ("375", "2359", "0", "5.5", gate["status"])


def workbook(office, cuts, impact):
    with ZipFile(office / "Depth650_Review_48.xlsx") as book:
        assert book.testzip() is None
        assert [v.get("name") for v in ET.fromstring(book.read("xl/workbook.xml")).findall(".//{*}sheet")] == ["Intervals", "Checks", "Cuts"]
        tables = [{c.get("r"): c for c in ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml")).findall(".//{*}c")} for i in (1, 2, 3)]
        assert sum(cell.find("{*}f") is not None for table in tables for cell in table.values()) == 766
        assert all(cell.get("t") != "e" for table in tables for cell in table.values())

        def num(sheet, key):
            return float(tables[sheet][key].findtext("{*}v"))

        for axis, col, checks in [("YX", "C", "E"), ("XY", "D", "J")]:
            entries = [r for r in impact if (r["study"], r["layout"], r["axis"], r["method"]) == ("L5R40", "M5", axis, "NLTHA")]
            assert len(entries) == 34
            for statuses, start, end in [(("WITHIN", "OVER"), 6, 24), (("REFERENCE", "REVIEW"), 24, 39)]:
                observed = sorted(num(1, f"{checks}{i}") for i in range(start, end))
                expected = sorted(float(r["ratio"]) for r in entries if r["status"] in statuses)
                for left, right in zip(observed, expected, strict=True):
                    near(left, right)
            for index, state in enumerate(("WITHIN", "OVER", "REVIEW"), 6):
                near(num(0, f"{col}{index}"), sum(r["status"] == state for r in entries))
            near(num(0, col + "9"), max(float(r["ratio"]) for r in entries if r["status"] == "WITHIN"))
            for pos, check in (("10", "Whole pier shear"), ("11", "In-plane shear")):
                row, = [r for r in entries if r["check"] == check]
                near(num(0, col + pos), row["ratio"])
            for index in (29, 30):
                near(num(0, col + str(index + 3)), num(0, col + str(index)) / num(0, col + "28"))
        for i, c in enumerate(cuts, 6):
            assert tables[2]["C" + str(i)].findtext("{*}v") == c["cut"]
            for col, key in zip("BDEFGHIJKLMNO", ("storey", "plate_mm", "total_record_s", "total_V_kN", "plate_V_kN",
                                "rc_V_kN", "link_V_kN", "pier_screen", "plate_screen", "NMV_reference",
                                "RC_stress_reference", "plate_fraction", "rc_fraction"), strict=True):
                near(num(2, col + str(i)), c[key])
    with ZipFile(office / "Depth650_Review_48.docx") as z:
        assert z.testzip() is None
        doc = ET.fromstring(z.read("word/document.xml"))
        assert len(doc.findall(".//{*}tbl")) == 1 and "Kocaeli" in "".join(doc.itertext())


def main():
    evidence = Path(__file__).resolve().parent
    root = evidence.parents[2]
    report = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_48"
    helpers = runpy.run_path(str(evidence / "build_tables.py"))
    rows, digest = helpers["rows"], helpers["digest"]
    items = rows(evidence / "Evidence.csv")
    assert items and len(items) == len({r["path"] for r in items})
    for item in items:
        f = (root / item["path"]).resolve()
        assert f.is_relative_to(root) and f.stat().st_size == int(item["bytes"]) and digest(f) == item["sha256"], item["path"]
    index = rows(root / "REPORTS/INDEX.csv")
    for f in report.iterdir():
        if f.is_file():
            assert [r["sha256"] for r in index if r["file"] == f.relative_to(root / "REPORTS").as_posix()] == [digest(f)], f.name
    entries = [q for p in report.parent.glob("REVIEW_*/L5Published.csv") for q in rows(p) if q["id"] == helpers["JOB"]]
    assert len(entries) == 1 and entries == rows(report / "L5Published.csv")
    verify(root, report, evidence, report)
    print(f"Review 48 verified {len(items)} files, 2,359 accepted states, 375 signed cuts, 39,409 details, 656 impacts and 766 formulas.")


if __name__ == "__main__":
    main()
