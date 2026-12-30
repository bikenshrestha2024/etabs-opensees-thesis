"""Verify Review 49 from the checkout or Downloads tree. Optional --raw requires the original histories."""
import argparse
import csv
import gzip
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from sources49 import rows, digest, sources

if not __debug__:
    raise RuntimeError("Run with assertions enabled")


def verify(raw):
    here = Path(__file__).resolve().parent
    repo = here.parents[2]
    shelf = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
    report, previous = shelf / "REVIEW_49", shelf / "REVIEW_48"

    def run(script, *args, cwd=repo):
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(here/script), *map(str, args)], cwd=cwd, check=True)

    index = rows(repo / "REPORTS/INDEX.csv")
    reports = [r for r in index if (repo/"REPORTS"/r["file"]).parent == report]
    assert len(reports) == len(set(r["file"] for r in reports)) == 12
    for r in reports:
        assert digest(repo / "REPORTS" / r["file"]) == r["sha256"], r["file"]
    bindings = rows(report / "TrialSources.csv")
    assert [r["axis"] for r in bindings] == ["YX", "XY"]
    for item in bindings:
        published, = [r for r in rows(shelf / ("REVIEW_" + item["source_review"]) / "L5Published.csv")
                      if r["id"] == item["job"]]
        assert all(item[k] == published[k] for k in ("run", "states", "completed_sha256"))
        subset = [r for r in rows(previous / "Impact.csv") if r["method"]=="NLTHA"
                  and all(item[k] == r[k] for k in ("study", "layout", "axis", "part", "event"))]
        assert len(subset) == int(item["checks"]) == 34
        assert sum(r["status"]=="REVIEW" for r in subset) == int(item["references_above"])
    run("Audit/audit49.py", report, *(["--raw"] if raw else []))
    with gzip.open(here / "Columns/Ends.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        ends = list(csv.DictReader(stream))
    assert len(ends) == len({(r["variant"],r["column"],r["end"]) for r in ends}) == 1800
    flags = rows(report / "ColumnFlags.csv")
    assert {r["column"] for r in flags} == {"985"} and {r["end"] for r in flags} == {"I"}
    assert len(flags) == len({r["record_s"] for r in flags}) == 5
    assert all(float(r["PMM"]) > 1 and r["variant"] == "L5R40" for r in flags)
    assert math.isclose(max(float(r["PMM"]) for r in flags), 1.0609876389110067)
    for model in rows(report / "ColumnSummary.csv"):
        group = [r for r in ends if r["variant"] == model["variant"]]
        assert len(group) == 900 and {int(r["samples"]) for r in group} == {276}
        assert int(model["missing_states"]) == 2359 - 276
        assert not any(int(r["unresolved"]) for r in group)
        assert sum(int(r["over_one"]) for r in group) == int(model["above_one_samples"])
        top = max(group, key=lambda r:float(r["PMM"]))
        assert top["PMM"] == model["peak_PMM"] and all(top[k]==model[k] for k in ("storey","column","end","record_s"))
    data = json.loads((here/"Office/data49.json").read_bytes())
    for key, sha in data["hashes"].items():
        file = (previous if key.startswith("L5") else report) / (key + ".csv")
        assert digest(file) == sha, key
    run("Office/verify_office49.py", report, here/"Office/data49.json")
    if raw:
        assert list(sources(repo, repo.parent/"outputs")) == [
            dict(item, part=int(item["part"]), source_review=int(item["source_review"]),
                 impact_review=int(item["impact_review"]), column_review=int(item["column_review"]),
                 checks=int(item["checks"]), references_above=int(item["references_above"])) for item in bindings]
        with tempfile.TemporaryDirectory() as temp:
            run("Columns/pmm49.py", temp)
            for name in ("Cages.csv","Summary.csv","Flags.csv"):
                assert digest(Path(temp)/name)==digest(report/("Column"+name))
            for name in ("Sources.csv","Ends.csv.gz"):
                assert digest(Path(temp)/name)==digest(here/"Columns"/name)
            run("Office/build49.py", previous, report, cwd=temp)
            assert data == json.loads((Path(temp)/"data49.json").read_bytes())
    print("Review 49 verified. 12 reports, 900 installed column ends, 248400 matched samples, 5 flagged states.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true")
    verify(parser.parse_args().raw)
