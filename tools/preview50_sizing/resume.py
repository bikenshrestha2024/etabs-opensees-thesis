"""Resume the independent, non-solver sizing queue on fully archived elastic layouts.

[REF tools/preview50_sizing/README.md]
"""

import argparse
import json
from pathlib import Path

from collect import LAYOUTS, consume
from replay import ROOT, evaluate, require, sha


def settled(study, m):
    build = study / "Build"
    model = json.loads((build / f"Built{m}.json").read_bytes())
    path = build / f"Solved{m}.json"
    if not path.exists():
        return None
    done = json.loads(path.read_bytes())
    require(
        done["model_sha256"] == model["model_sha256"]
        and done["config_sha256"] == model["config"],
        "Solved identity mismatch",
    )
    require(
        done["status"] == "FINISHED"
        and len(done["jobs"]) == 13
        and len({j["key"] for j in done["jobs"] if j["status"] == "DONE"}) == 13,
        "Incomplete elastic receipt",
    )
    return model["model_sha256"]


def resume(st, out, run=False):
    for m in LAYOUTS:
        receipt = json.loads(
            (out / "Study28/Preview50/Build" / f"Built{m}.json").read_bytes()
        )
        batch = [
            parent / m
            for parent in (st / "Replay", st / "Revised")
            if (parent / m).exists()
        ]
        if m == "M2" and (out / "Study33/M2Forces/M2/Done.csv").is_file():
            require(not batch, "Duplicate M2 replay")
            batch = [out / "Study33/M2Forces/M2"]
            if not settled(out / "Study28/Preview50", m):
                print(m, "combination screen available, independent stages pending")
        if batch:
            consume(batch, m, receipt["model_sha256"])
            print(m, "already checked")
            continue
        if not settled(out / "Study28/Preview50", m):
            print(m, "waiting for complete elastic study")
            continue
        if not run:
            print(m, "ready for fixed-force replay")
            continue
        folder = st / "Replay" / m
        folder.parent.mkdir(parents=True, exist_ok=True)
        lock = folder.with_suffix(".lock")
        with lock.open("x") as stream:
            stream.write(sha(Path(__file__).with_name("replay.py")))
        try:
            evaluate(out, m, folder)
            consume([folder], m, receipt["model_sha256"])
        finally:
            lock.unlink()
        return  # only one newly settled layout per invocation


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable validation assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--outputs", type=Path, default=ROOT.parent / "outputs")
    parser.add_argument(
        "--one",
        action="store_true",
        help="Process at most one new fixed-force job. Never starts analyses.",
    )
    args = parser.parse_args()
    resume(args.outputs / "Study32", args.outputs, args.one)
