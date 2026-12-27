"""Link the eight registered Soil C record pairs to the seven released exports.

Run from the repository root and supply the directory of matched originals.
The CSV retains the A/B source order before any XY or YX orientation is chosen.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import (
    EVENT_ORDER, _linked_motions, link_registered_motions, register_rows,
)

BUILD = Path(__file__).resolve().parent
STUDY = BUILD.parent
LAYOUTS = tuple(f"M{i}" for i in range(7))


def identity(layout):
    case = load_case(STUDY / "Cases" / layout)
    scope = json.loads(case.config_path.read_bytes())["member_scope"]
    if (not case.can_launch_analyses or scope["study"] != STUDY.name
            or STUDY.name != "Depth650_4000" or scope["layout"] != layout
            or case.model_sha256 != (STUDY / "Done" / layout).read_text().strip()):
        raise ValueError(f"Unreleased or incompatible export {layout}")
    return case.model_sha256, case.config_sha256, case.source_edb_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matched", type=Path)
    source = parser.parse_args().matched.resolve(strict=True)
    register = register_rows()
    keys = [(event, axis) for event in EVENT_ORDER for axis in ("A", "B")]
    if len(set(keys)) != 16 or set(keys) != set(register):
        raise ValueError("Expected exactly eight A/B pairs")
    for key in keys:
        item = register[key]
        if sha256_file(source / item["source_filename"]) != item["matched_sha256"]:
            raise ValueError(f"Source hash mismatch for {key}")
    before = {name: identity(name) for name in LAYOUTS}
    rows = []
    for name in LAYOUTS:
        case = load_case(STUDY / "Cases" / name)
        if (case.model_sha256, case.config_sha256, case.source_edb_sha256) != before[name]:
            raise ValueError(f"Input identity changed for {name}")
        link_registered_motions(case, source)
        records = _linked_motions(case)
        if [(r["event"], r["component"]) for r in records] != keys:
            raise ValueError(f"Unexpected A/B catalog for {name}")
        for r in records:
            samples = Path(r["samples_path"])
            item = register[r["event"], r["component"]]
            if (sha256_file(samples) != r["content_hash"]
                    or samples.read_bytes().count(b"\n") != r["npts"]
                    or sha256_file(source / item["source_filename"]) != r["source_sha256"]):
                raise ValueError(f"Record verification failed for {name} {r['event']} {r['component']}")
            rows.append(dict(layout=name, event=r["event"], axis=r["component"],
                             model_sha256=case.model_sha256, samples=r["npts"],
                             source_sha256=r["source_sha256"]))
        print(name, len(records), "verified components", flush=True)
        del case
    if len(rows) != 112 or before != {name: identity(name) for name in LAYOUTS}:
        raise ValueError("Linked catalog or export identities changed")
    report = BUILD / "LinkedPairs.csv"
    tmp = report.with_suffix(".csv.part")
    with tmp.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(report)
    print("Verified unchanged model and config identities.", len(rows), "rows.", sha256_file(report))


if __name__ == "__main__":
    main()
