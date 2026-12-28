"""Coupled P28 stiffness experiments. [REF docs/validation/P28_LINEAR.md]"""

import argparse
import json
from math import isclose
from pathlib import Path

from components.nbc105.p25 import require
from components.nbc105.p25_ribs import section
from components.nonlinear_time_history import wall_steel_plates as wp
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

# Factors bracket sensitivity only. No cyclic material calibration or capacity credit.
TRIALS = {
    "R70": (1.0, 1.0, 70, 18),
    "Brace50": (0.5, 1.0, 90, 14),
    "Plate50": (1.0, 0.5, 90, 14),
    "Both50": (0.5, 0.5, 90, 14),
}


# Joint comparisons are isolated from the earlier four fixed P28 tests.
# Each entry denotes condensed brace EA, steel-layer modulus, rib projection and thickness.
# Two equal springs at the ends give 1 / (1 + 2 EA / (L k_end)).
JOINT_TRIALS = {
    "B90P90": (0.90, 0.90, 84, 15),
    "B75P75": (0.75, 0.75, 45, 14),
    "B90P75": (0.90, 0.75, 84, 15),
    "B75P90": (0.75, 0.90, 45, 14),
}
OPTIONS = TRIALS | JOINT_TRIALS


def rib_section(b, t):
    """Four single plates or eight smaller radial plates at ±80 mm on the SHS flats. [REF docs/validation/P28_LINEAR.md]"""
    if (b, t) not in ((84, 15), (45, 14)):
        return section(b, t)
    copies, offset = (2, 80) if b == 45 else (1, 0)
    tube, inertia = section(0, 0)
    area = tube + 4 * copies * b * t
    inertia += (
        2 * copies * b * t * ((b * b + t * t) / 12 + (175 + b / 2) ** 2 + offset**2)
    )
    require(area == 26416, "Rib comparison changed mass")
    return area, inertia


def install(ops, case, trial):
    """Rebuild affected elements before static loading. Hold all mass and geometry fixed. [REF docs/validation/P28_LINEAR.md]"""
    from components.ui.r90_plated_ifc import PINS

    name = case.root.name
    require(
        PINS.get(name, ())[:2] == (case.model_sha256, case.config_sha256),
        "Use the verified P28 cohort",
    )
    fb, fp, b, t = OPTIONS[trial]
    before = set(ops.getEleTags())
    tags = sorted(i for i in before if wp.TAG_BASE <= i < wp.TAG_END)
    require(len(tags) == 3400, "Unexpected steel wall mesh")
    count = 0
    for i, member in enumerate(case.payload["frames"], FRAME_SOLVER_TAG_BASE):
        if member["category"] != "BRACE" or i not in before:
            continue
        p = member["properties"]
        a, inertia = rib_section(b, t)
        require(
            p.get("ribs_m") == [0.09, 0.014]
            and isclose(a, p["A"] * 1e6)
            and member["release_i"]
            and member["release_j"]
            and member["hinged_brace"]
            and list(ops.eleNodes(i)) == member["nodes"],
            "Unexpected brace area, pin or location",
        )
        count += 1
        if fb != 1 or b != 90:
            # Same released element and transform as the replay-verified Python export.
            ops.remove("element", i)
            ops.element(
                "elasticBeamColumn",
                i,
                *member["nodes"],
                p["A"],
                fb * p["E"],
                fb * p["G"],
                0.0,
                inertia * 1e-12,
                inertia * 1e-12,
                i,
                "-releasey",
                3,
                "-releasez",
                3,
            )
    require(
        count == [0, 20, 0, 56, 36, 112, 72][int(name[1])],
        "Damper host included or leg missing",
    )
    if fp != 1:
        sec = wp.SECTION_BASE + 5000
        ops.section(
            "ElasticMembranePlateSection", sec, fp * wp.E, wp.POISSON, 0.028, 0.0
        )
        for tag in tags:
            nodes = list(ops.eleNodes(tag))
            ops.remove("element", tag)
            ops.element("ShellMITC4", tag, *nodes, sec)
    require(set(ops.getEleTags()) == before, "Trial changed element tags")
    return {
        "trial": trial,
        "ribs_per_face": 2 if b == 45 else 1,
        "offset_mm": 80 if b == 45 else 0,
        "end_spring_multiple_EA_L": 2 * fb / (1 - fb)
        if trial in JOINT_TRIALS
        else None,
        "brace_E": fb,
        "plate_E": fp,
        "b_mm": b,
        "t_mm": t,
        "legs": count,
        "plate_tags": len(tags),
        "weight": "unchanged",
        "status": "SENSITIVITY_ONLY",
    }


def solve(root, out, trial, name, state):
    """One member-force solution per isolated process, including base shear scaling. [REF docs/validation/P28_LINEAR.md]"""
    from components.nbc105.linear_foundation_combinations import run
    from components.shared.disk_space import compress

    case = root / name
    site = json.loads((out.parent / "site.json").read_bytes())
    dest = out / trial / f"{name}_{state}"
    run(
        case, dest, modes=40, state=state, site=site, line_beams=True, interaction=trial
    )
    compress(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("trial", choices=OPTIONS)
    parser.add_argument("name", choices=tuple(f"M{i}" for i in range(7)))
    parser.add_argument("state", choices=("ULS", "SLS"))
    solve(**vars(parser.parse_args()))
