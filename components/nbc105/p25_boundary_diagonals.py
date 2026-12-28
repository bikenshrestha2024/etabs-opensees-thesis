"""Replay all gravity, ESM and MRSM coupling cuts for an explicit vertical rise.
[REF docs/validation/P25_BOUNDARY.md] No change to solver stiffness or acceptance.
"""

import json
from collections import defaultdict
from pathlib import Path

from components.nbc105 import p25_coupling
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p25 import load_case, require, sha256_file
from components.nbc105.p25_h6 import _write
from components.nbc105.r90_beam_review import verified_cases


def replay(batch):
    """Repeat the diagonal check for every layout of a finished batch. [REF docs/source/components/nbc105/p25_boundary_diagonals.py.md]"""
    root = batch.parents[2]
    manifest = json.loads((batch / "review/Snapshot.json").read_bytes())
    results = []
    for i in range(7):
        name = f"M{i}"
        print("Checking diagonal rise", name, flush=True)
        case = load_case(root / name)
        d = manifest["study"][name]
        design = rd.latest_design(case.root, case.model_sha256)
        require(
            sha256_file(design) == d["bars"]
            and sha256_file(batch / name / "Plate.json") == d["spec"],
            "changed input",
        )
        a = rd.Actions(verified_cases(case, batch, defaultdict(list), plate=True))
        results.extend(check(name, a, json.loads(design.read_bytes())))
    _write(batch, "Rise", results)


def check(name, actions, design):
    """Coupling beam checks of one layout with the diagonal rise moved by −2, 0 and +2 mm. [REF docs/source/components/nbc105/p25_boundary_diagonals.py.md]"""
    rows = []
    for change in (-2, 0, 2):
        for r in p25_coupling.trial(name, actions, design, rise_offset_mm=change):
            rows.append(
                dict(
                    offset_mm=change, rise_mm=(294 if r["roof"] else 694) + change, **r
                )
            )
    require(len(rows) == 300, "missing beam trial")
    return rows


if __name__ == "__main__":
    import sys

    replay(Path(sys.argv[1]).resolve())
