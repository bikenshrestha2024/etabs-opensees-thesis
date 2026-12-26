"""CHS406.4 × 19.05 M45 net RC study on the pinned explicit-coupler mesh.
[REF docs/validation/CHS406.md]
"""

import json
from math import isclose
from pathlib import Path

from components.nbc105 import chs457, chs457_net
from components.nbc105.p28_linear import require, sha256_file
from components.nbc105.p28_move import _solve

SIZE = (0.4064, 0.01905)
PRIORITY = ("M0", "M1", "M3", "M5", "M2", "M4", "M6")
SOURCE = "Common480_CHS406x19_P28"


def plan(root, name):
    """Reconcile active legs with Claude's M45 assignment. [REF docs/validation/CHS406.md]"""
    spec = chs457.plan(root, name, size=SIZE)
    spec["wall_trial"] = chs457_net.wall_card(45)
    path = root.parent / SOURCE / name / "OpenSees_Complete_Model_Data_V118.json"
    candidate = json.loads(path.read_bytes())
    design = (
        path.parent
        / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_190621/Reinforcement_Design.json"
    )
    spec["comparison_sha256"] = sha256_file(path)
    require(
        spec["comparison_sha256"] == json.loads(design.read_bytes())["model_sha256"],
        "changed comparison",
    )
    by_id = {
        str(f["object"]): f for f in candidate["frames"] if f["category"] == "BRACE"
    }
    for row in spec["changes"].values():
        f = by_id[str(row["member"])]
        p = f["properties"]
        require(
            f["nodes"] == row["nodes"]
            and p["round_m"] == list(SIZE)
            and isclose(p["A"], row["area"])
            and isclose(p["Iy"], row["iy"])
            and isclose(p["Iz"], row["iz"]),
            "brace mismatch",
        )
    return spec


def solve(root, study, name):
    """Solve and verify a single clean layout. [REF docs/validation/CHS406.md]"""
    folder = study / "Run" / name
    require(name in PRIORITY and not folder.exists(), "need a fresh layout")
    folder.parent.mkdir(parents=True, exist_ok=True)
    spec = plan(root, name)
    from contextlib import redirect_stdout

    with (
        folder.with_suffix(".log").open("x", encoding="utf8") as stream,
        redirect_stdout(stream),
    ):
        _solve(
            root / "OpenSees_Python" / chs457.EXPORT / "Run",
            folder,
            name,
            spec,
            chs457.SOURCE[name],
        )


def review(root, study):
    """Replay the checks on the seven fresh solves. [REF docs/validation/CHS406.md]"""
    from components.nbc105 import (
        chs406_anchors,
        chs406_ends,
    )
    from components.nbc105 import (
        chs457_beam_bars as beams,
    )
    from components.nbc105 import (
        chs457_column_bars as columns,
    )
    from components.nbc105 import (
        chs457_forces as forces,
    )
    from components.nbc105 import (
        chs457_modes as modes,
    )
    from components.nbc105 import (
        chs457_plate as plate,
    )
    from components.nbc105 import (
        chs457_reactions as reactions,
    )
    from components.nbc105 import (
        chs457_transfer as transfer,
    )
    from components.nbc105 import (
        chs457_wall_bars as web,
    )
    from components.nbc105 import (
        chs457_walls as walls,
    )

    for name in PRIORITY:
        forces.extract(root, study, name, net45=True)
        modes.replay(root, study, name, net45=True)
    forces.combine(study)
    walls.build(root, study, study / "Walls", net45=True)
    reactions.build(root, study, study / "Reactions45", grade=45, net45=True)
    modes.build(root, study, net45=True)
    web.build(study, net45=True)
    plate.build(study, study / "Plate", net45=True)
    transfer.build(study, study / "Transfer", net45=True)
    beams.build(root, study, study / "BeamBars", net45=True)
    columns.build(root, study, study / "ColumnBars", net45=True)
    chs406_ends.build(study)
    chs406_anchors.build(study)


def finish(root, study):
    """Reconcile isolated 20 mm cases, the reduced study and view exports. [REF docs/validation/CHS406.md]"""
    from components.nbc105 import (
        chs406_compare,
        chs406_fvd,
        chs406_isolation,
        chs406_report,
        chs406_thickness,
        chs406_transfer,
    )
    from components.ui import chs406_views

    alt = study.with_name("CHS406_NET45_20")
    chs406_thickness.build(root, study, alt)
    chs406_transfer.build(root, study)
    chs406_compare.build(root, study)
    chs406_isolation.build(root, study, alt)
    chs406_fvd.build(root, study)
    chs406_views.build(study)
    return chs406_report.publish(study)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("step", choices=(*PRIORITY, "review", "finish", "controls"))
    args = parser.parse_args()
    root, study = args.root.resolve(), args.study.resolve()
    if args.step == "review":
        review(root, study)
    elif args.step == "finish":
        print(finish(root, study))
    elif args.step == "controls":
        from components.nbc105 import chs406_compare, chs406_thickness

        for name in ("M1", "M3"):
            chs406_thickness.solve(root, study.with_name("CHS406_NET45_20"), name)
            chs406_compare.solve_gross(root, study, name)
    else:
        solve(root, study, args.step)
