"""Bind each completed L5 interval to one published member review, without copying results."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, strict=True))


def sources(repo, outputs):
    reports = repo / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
    checks = rows(reports / "REVIEW_48/Impact.csv")
    for direction, original, column in [("YX", 48, 49), ("XY", 45, 46)]:
        job = f"L5R40_M5_Kocaeli_{direction}_ULS_1"
        entry, = [r for r in rows(reports / f"REVIEW_{original}/L5Published.csv") if r["id"] == job]
        folder = outputs / "Study42/Trials/Runs" / job
        run = folder / entry["run"]
        assert run.resolve().parent == folder.resolve()
        result = json.loads((folder / "Finished.json").read_bytes())
        inputs = json.loads((run / "Inputs.json").read_bytes())
        plan = inputs["plan"]
        assert (inputs["layout"], plan["event"], plan["orientation"], plan["peak_part"]) == ("M5","Kocaeli",direction,1)
        assert entry["model_sha256"] == inputs["model_sha256"] and result["run"] == run.name
        assert digest(folder / "Identity.json") == result["identity_sha256"]
        assert digest(run / "Completed.json") == entry["completed_sha256"] == result["completed_sha256"]
        assert entry["signed_sha256"] == result["signed"]["data_sha256"]
        assert result["gate"]["accepted_states"] == int(entry["states"])
        assert result["gate"]["accepted_channels_finite"] and entry["status"] == "TRUNCATED_DIAGNOSTIC"
        subset = [r for r in checks if (r["layout"],r["axis"],r["event"],r["method"],r["study"],r["part"])
                  == ("M5",direction,"Kocaeli","NLTHA","L5R40","1")]
        assert len(subset) == 34
        yield dict(job=job, run=run.name, study="L5R40", layout="M5", event="Kocaeli", axis=direction,
                   part=1, states=entry["states"], source_review=original, impact_review=48, column_review=column,
                   checks=len(subset), references_above=sum(r["status"] == "REVIEW" for r in subset),
                   identity_sha256=result["identity_sha256"], inputs_sha256=digest(run/"Inputs.json"),
                   completed_sha256=entry["completed_sha256"], finished_sha256=digest(folder/"Finished.json"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    data = list(sources(Path.cwd(), Path(sys.argv[1])))
    with Path(sys.argv[2]).open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
