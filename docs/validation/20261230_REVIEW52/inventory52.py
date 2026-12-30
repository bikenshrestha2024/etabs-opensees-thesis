"""Review 52 point-in-time, offline inventory. No solver or publication calls.

Run from the repository with --write once to create Windows.csv, otherwise
check in memory. B21 archive preparation and later readback are distinct.
Blank or missing checks are never evidence of a passing result.
[REF docs/source/docs/validation/20261230_REVIEW52/inventory52.py.md]
"""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
docs = Path(__file__).resolve().parent.parent
out = repo.parent / "outputs"
study = out / "Study52"
base = out / "OutriggerBeams"
reports = repo / "REPORTS"
rev = reports / "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
release = "https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def only(items):
    result, = items
    return result


def record(variant, job, run, layout, event, axis, model, inputs, plan):
    check(plan["event"] == event and plan["orientation"] == axis and
          plan["peak_part"] == 1 and plan["beam_axial"] == 1e-5, job)
    return dict(variant=variant, job=job, run=run, layout=layout, event=event,
                axis=axis, part=1, beam_EA=plan["beam_axial"], start_s=plan["start_s"],
                length_s=plan["duration_s"], model_sha256=model, inputs_sha256=inputs,
                status="Closed interval")


def archive(row, receipt, office=(), *, prepared=False):
    for item in [receipt, *office]:
        check(item["url"].startswith(release) and int(item["bytes"]) > 0 and
              re.fullmatch("[a-f0-9]{64}", item["sha256"]), row["job"])
    check(receipt["url"].endswith(".zip"), row["job"])
    row.update(archive_status="Prepared only" if prepared else "Local release receipt",
               archive_url=receipt["url"], archive_sha256=receipt["sha256"],
               archive_bytes=receipt["bytes"])
    if office:
        check(len(office) == 2, row["job"])
        for field, suffix in (("excel", ".xlsx"), ("word", ".docx")):
            entry = only(i for i in office if i["url"].endswith(suffix))
            row[field] = entry["url"]
            row[field + "_sha256"] = entry["sha256"]
        row["office_status"] = "Individual release receipts"


def historic():
    build = out / "Depth650_4000/Build"
    checks = rows(rev / "REVIEW_45/ReviewChecks.csv")
    windows = rows(rev / "REVIEW_45/Windows.csv")
    check(len(windows) == 48 and len(checks) == 2064, "Review 45 scope")
    checks = [e for e in checks if e["method"] == "NLTHA"]
    check(len(checks) == 1573 and {e["run"] for e in checks} == {w["run"] for w in windows},
          "Exclude 491 elastic, gravity and frame checks")
    for w in windows:
        key = Path(w["archive_url"]).stem
        pub = read(build / "Published" / (key + ".json"))
        asset = read(build / "Verified" / (key + ".json"))
        info = pub["summary"]["completion_gate"]
        check(pub["archive"] == asset and pub["layout"] == w["layout"] and
              asset["url"] == w["archive_url"] and asset["sha256"] == w["archive_sha256"]
              and asset["model"] == w["model_sha256"] and asset["event"] == w["earthquake"]
              and asset["axis"] == w["direction"] and asset["states"] == info["accepted_states"]
              and info["status"] == "TRUNCATED_DIAGNOSTIC" and w["part"] == "1", key)
        row = record("P36", key, w["run"], w["layout"], w["earthquake"], w["direction"],
                     w["model_sha256"], w["inputs_sha256"], pub["plan"])
        entries = [entry for entry in checks if entry["run"] == w["run"]]
        check(entries and all(entry["model_sha256"] == w["model_sha256"]
              and entry["layout"] == w["layout"] and entry["earthquake"] == w["earthquake"]
              and entry["direction"] == w["direction"] for entry in entries), key)
        counts = Counter(e["status"] for e in entries)
        row.update(states=asset["states"], checks=len(entries),
                   screens=sum(e["role"] == "Screen" for e in entries), over=counts["OVER"],
                   references_above=counts["REVIEW"], gaps=counts["NO DATA"],
                   source="Review 45")
        name = key.removeprefix("window_") + "_" + asset["event"].replace(" ", "_")
        office = read(build / "Verified" / (name + "_" + asset["axis"] + "_reports.json"))
        archive(row, asset, office)
        yield row


def trials():
    known = rows(rev / "REVIEW_51/Reviews.csv")
    series = rows(rev / "T1_INTERACTION/ClosedRuns.csv") + rows(rev / "REVIEW_49/TrialSources.csv")
    check(len(known) == len(series) == 8, "Earlier trials")
    series.append(only(rows(study / "Checks/ClosedRuns.csv")))
    folders = dict(Common=base/"T1/Nonlinear_M0_M6", Original=base/"T1/Nonlinear",
                   B21=base/"B21/Nonlinear", L5R40=out/"Study42/Trials")
    indexed = {i["file"]: i["sha256"] for i in rows(reports / "INDEX.csv")}
    for w in series:
        variant = w.get("variant", w.get("study"))
        job, run = w["job"], w["run"]
        home = folders[variant]
        path = home / "Runs" / job
        for file, folder in (("Identity", path), ("Finished", path),
                             ("Inputs", path/run), ("Completed", path/run)):
            check(sha(folder/(file + ".json")) == w[file.lower() + "_sha256"], (job, file))
        assignment = read(path / "Identity.json")["job"]
        final = read(path / "Finished.json")
        cuts = final.get("cuts", final.get("signed"))
        check(assignment["id"] == job and final["run"] == run and
              final["identity_sha256"] == w["identity_sha256"] and
              final["completed_sha256"] == w["completed_sha256"] and
              final["gate"]["status"] == "TRUNCATED_DIAGNOSTIC" and
              final["gate"]["accepted_states"] == cuts["states"] == int(w["states"])
              and cuts["peak_matches"] == 375, job)
        row = record(variant, job, run, w["layout"], w["event"], w["axis"],
                     assignment["model_sha256"], w["inputs_sha256"], assignment["plan"])
        row.update(states=w["states"], checks=w["checks"], identity_sha256=w["identity_sha256"],
                   finished_sha256=w["finished_sha256"], source="Review 51")
        if variant == "B21":
            row.update(source="Review 52", plate_NMV=w["plate"], sampled_PMM=w["pmm"])
            scores = w
        else:
            scores = only(i for i in known if i["trial"] == w["layout"] + " " + variant
                          and i["motion"] == w["event"] + " " + w["axis"])
            row.update(plate_NMV=scores["plate_NMV"], sampled_PMM=scores["sampled_PMM"])
        for key in ("screens", "over", "references_above", "gaps"):
            check(w.get(key, scores[key]) == scores[key], (job, key))
            row[key] = scores[key]
        if variant in ("Common", "Original"):
            folder = home / "Uploaded"
            asset = read(only(i for i in folder.glob("*_" + w["layout"] + "_*.json")
                              if not i.name.endswith("_reports.json")))
            check(asset["model"] == row["model_sha256"] and asset["event"] == w["event"]
                  and asset["axis"] == w["axis"] and asset["states"] == int(w["states"])
                  and asset["member_sha256"] == w["member_sha256"], job)
            archive(row, asset, read(only(folder.glob("*_" + w["layout"] + "_*reports.json"))))
        else:
            if variant == "B21":
                asset = read(study / "Archive/Prepared.json")
                proof = study / "Archive" / (Path(asset["url"]).name + ".verified.json")
                if proof.exists():
                    receipt = read(proof)
                    check(all(receipt[k] == v for k,v in asset.items()) and receipt["read_back_utc"], job)
                archive(row, asset, prepared=not proof.exists())
                row["office_status"] = "Corrected B21 pair. Original hashes in Summary.json"
                for field, suffix in (("excel", ".xlsx"), ("word", ".docx")):
                    file = study/"Review"/("B21_Gorkha_XY" + suffix)
                    row[field] = (rev/"REVIEW_52"/file.name).relative_to(reports).as_posix()
                    row[field + "_sha256"] = sha(file)
            else:
                number = int(w.get("source_review", "50"))
                published = only(rows(rev / f"REVIEW_{number}/L5Published.csv"))
                folder = out / ("Study45" if number == 45 else "Study46") / "Archive" / job
                asset = read(only(folder.glob("*.zip.verified.json")))
                check(asset["sha256"] == published["archive_sha256"] and
                      asset["url"] == published["archive_url"] and published["id"] == job and
                      published["completed_sha256"] == w["completed_sha256"], job)
                archive(row, asset)
                row["office_status"] = "Indexed review pair. No individual release receipts"
                for field, suffix in (("excel", ".xlsx"), ("word", ".docx")):
                    file = rev / f"REVIEW_{number}" / f"Depth650_Review_{number}{suffix}"
                    row[field] = file.relative_to(reports).as_posix()
                    row[field + "_sha256"] = sha(file)
                    check(indexed[row[field]] == row[field + "_sha256"], file)
            check(asset["job"] == job and asset["run"] == run and
                  asset["finished_sha256"] == w["finished_sha256"] and
                  asset["model_sha256"] == row["model_sha256"], job)
        yield row


def sensitivities(ordinary):
    for number, path, folder in (
        (26, "TAPER17_REVIEW_26/AxialRuns.csv", "20261229_TAPER26/Trial"),
        (44, "REVIEW_44/AxialRunsYX.csv", "20261230_REVIEW44/Release"),
    ):
        pair = rows(rev / path)
        baseline = only(i for i in pair if float(i["beam_EA"]) == 1e-5)
        w = only(i for i in pair if float(i["beam_EA"]) == 1)
        row = only(i for i in ordinary if i["run"] == baseline["run"]).copy()
        check(row["inputs_sha256"] == baseline["inputs_sha256"] and
              row["layout"] == w["layout"] == "M6" and row["event"] == w["motion"] and
              row["axis"] == w["direction"] and row["model_sha256"] == w["model_sha256"]
              and row["length_s"] == float(w["length_s"]) and row["start_s"] == float(w["start_s"]),
              path)
        assets = [read(f) for f in (docs / folder).glob("*.verified.json")]
        asset = only(i for i in assets if i["url"].endswith(".zip"))
        check(all(i["run"] == w["run"] and w["config_sha256"][:8] in i["url"]
                  for i in assets), path)
        row.update(variant="EA1", job=Path(asset["url"]).stem, run=w["run"], beam_EA=1,
                   inputs_sha256=w["inputs_sha256"], accepted_steps=w["accepted_steps"],
                   states="", source=f"Review {number}", checks="", screens="", over="",
                   references_above="", gaps="", status="Separate axial sensitivity")
        archive(row, asset, [i for i in assets if i != asset])
        yield row


def interrupted():
    folder = base / "T1/Critical"
    for w in rows(docs / "20261230_REVIEW51/Launches.csv"):
        job, layout = w["job"], w["layout"]
        home = folder / "Runs" / job
        run = layout + "_Kocaeli_YX_ULS_1"
        admission = folder / layout / "Launch.json"
        check(sha(admission) == w["launch_sha256"] and sha(home/"Identity.json") == w["identity"], job)
        launch = read(admission)
        assignment = read(home/"Identity.json")["job"]
        progress = read(home/run/"Control/Progress.json")
        check(launch["pid"] == progress["pid"] and float(w["birth"]) == launch["birth"] and
              launch["job"] == job == assignment["id"] and progress["time_s"] < 5.5 and
              not any(p.exists() for p in (home/"Finished.json", home/"Recorded.json",
                                           home/run/"Completed.json")), job)
        row = record("Critical", job, run, layout, "Kocaeli", "YX", assignment["model_sha256"],
                     "", assignment["plan"])
        row.update(status="Interrupted. Excluded", identity_sha256=w["identity"],
                   last_progress_s=progress["time_s"], source="Review 51 launch only",
                   archive_status="Excluded", office_status="Excluded")
        yield row


def collect():
    ordinary = list(historic())
    results = ordinary + list(trials()) + list(sensitivities(ordinary))
    attempts = list(interrupted())
    check(len(results) == 59 and {i["layout"] for i in attempts} == {"M2", "M4", "M6"}
          and len(attempts) == 3, "Review scope")
    for key in ("archive_sha256", "archive_url", "inputs_sha256", "excel", "word", "excel_sha256", "word_sha256"):
        check(len({i[key] for i in results}) == 59, "Duplicate " + key)
    for fields in (("job",), ("variant", "run"), ("variant", "layout", "event", "axis", "part")):
        check(len({tuple(i[k] for k in fields) for i in results + attempts}) == 62, fields)
    return results + attempts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create a fresh Windows.csv")
    args = parser.parse_args()
    data = collect()
    for name in ("variant", "status", "archive_status", "office_status"):
        print(name, dict(Counter(i[name] for i in data)))
    if args.write:
        with (study / "Review/Windows.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in data for k in r)))
            writer.writeheader()
            writer.writerows(data)
