"""R84 to CHS 457.2 × 19.05. No change to RC, FVD locations or effective wall areas.
[REF docs/validation/CHS457.md]
"""

import argparse
import math
from collections import defaultdict
from pathlib import Path

from components.model import common_sections as common
from components.nbc105 import p28_move as mv
from components.nbc105.p28_linear import (
    FRAME_SOLVER_TAG_BASE,
    NAMES,
    require,
    rows,
    sha256_file,
)
from components.nonlinear_time_history.buckling_braces import round_section
from components.ui.opensees_studio_case import load_case

EXPORT = "20261226_132221_836049"
SOURCE = dict(
    zip(
        NAMES,
        (
            "73eab3fd5af121d9a33fd947df71224e232cd3ba2622fe2862a28bfad5977e5f",
            "424a5dbbc8258582d807fc8c0c58b2992e827d40dce9d5b7d2ec1512054be1ca",
            "10c4f7f7c2a3c91b7c658ad027b1a647d589c9dd81ab6e09b77c4f6c7be4f4bf",
            "720ae1c21f25ffaa17866f1359dc98068e5dacbffd9775198796b36aaefd4596",
            "6c8f2537e5ab38effff42fa031f6874bc3ec60a8cb05adb342b0c1e6d54efaa3",
            "1e05a2f5308f8fdc4adc2398354abcf70a417a55b160d769b44d72ef49538297",
            "481dd6154f112fbbfb2e955dcdf032a845727c76f066f7bf41681906fba860c2",
        ),
        strict=True,
    )
)
SIZE = (0.4572, 0.01905)
LEGS = dict(zip(NAMES, (0, 20, 0, 56, 36, 112, 72), strict=True))


def plan(root, name, *, size=SIZE):
    """Only the active pin-ended steel legs change. [REF docs/validation/CHS457.md]"""
    folder = root / "OpenSees_Python" / EXPORT
    require(
        name in SOURCE and sha256_file(folder / (name + ".py")) == SOURCE[name],
        "unexpected R84 export",
    )
    case = load_case(root / name)
    data = case.payload
    require(
        data["etabs_beam_weight_policy"] == "ETABS_BEAM_CLEAR_LENGTH",
        "beam weight changed",
    )
    active = {
        int(r["element"]): r
        for r in rows(folder / (name + "_Elements.csv"))
        if r["family"] == "BRACE"
    }
    require(len(active) == LEGS[name], "wrong active steel count")
    area, inertia = round_section(*size)
    storey = [0.0] * 25
    delta = defaultdict(lambda: [0.0] * 6)
    changes = {}
    for tag, row in active.items():
        f = data["frames"][tag - FRAME_SOLVER_TAG_BASE]
        p = f["properties"]
        require(
            f["category"] == "BRACE"
            and f["object"] == row["source"]
            and p["section"] in common.FRAMES["BRACE"]
            and f["nodes"] == [int(row["node_1"]), int(row["node_2"])]
            and f["hinged_brace"]
            and f["release_i"]
            and f["release_j"],
            "brace assignment",
        )
        require(
            math.isclose(p["A"], 0.026416) and math.isclose(p["weight"], 76.972865),
            "old ribbed tube",
        )
        # Both released ends carry half the weight. A lighter tube subtracts gravity and mass.
        q = (area - p["A"]) * p["weight"] * f["length"] / 2
        for node in f["nodes"]:
            z = data["nodes"][str(node)][2]
            level = round(z / 3.8)
            require(1 <= level <= 25 and abs(z - level * 3.8) < 1e-6, "wrong level")
            storey[level - 1] += q
            delta[node][2] -= q
        changes[tag] = {
            "kind": "BRACE",
            "member": f["object"],
            "nodes": f["nodes"],
            "area": area,
            "iy": inertia,
            "iz": inertia,
            "j": 0.0,
            "old_A": p["A"],
            "old_Iy": p["Iy"],
            "old_Iz": p["Iz"],
        }
    return {
        "layout": name,
        "model": case.model_sha256,
        "config": case.config_sha256,
        "base_script": SOURCE[name],
        "section_mm": [round(1000 * dim, 6) for dim in size],
        "changes": changes,
        "delta": dict(delta),
        "storey_kN": storey,
        "steel": len(active),
    }


def solve(root, destination, name):
    """Preserve the unmodified study. Verify native output coverage and compress completed runs. [REF docs/validation/CHS457.md]"""
    require(not destination.exists(), "select an unused destination")
    spec = plan(root, name)
    print(
        name,
        "steel legs",
        spec["steel"],
        "change kN",
        sum(spec["storey_kN"]),
        flush=True,
    )
    mv._solve(
        root / "OpenSees_Python" / EXPORT / "Run", destination, name, spec, SOURCE[name]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("name", choices=NAMES)
    args = parser.parse_args()
    solve(args.root.resolve(), args.run.resolve() / args.name, args.name)
