"""Plated R90 force extraction, companion to p25.py. [REF docs/validation/P25.md]"""

import json
from pathlib import Path

import numpy as np

from components.nbc105.p25 import (
    EF,
    OFFSET,
    SECTION,
    TE,
    G,
    T,
    plan,
    require,
    sha256_file,
    verified_script,
)


def install(ops, case, stories, state, specfile):
    """Rebuild the same split wall panels on the independent first-order domain. [REF docs/source/components/nbc105/p25_members.py.md]"""
    spec = plan(case, verified_script(case))
    require(
        json.loads(json.dumps(spec)) == json.loads(Path(specfile).read_bytes()),
        "different plate spec",
    )
    require(len(stories) == 25, "story count")
    for row, w in zip(stories, spec["story_added_kN"], strict=True):
        row["dead_load_kN"] = float(row["dead_load_kN"]) + w
    weights = case.payload["unfactored_patterns"]["Self Weight"]
    for n, delta in spec["delta_kN"].items():
        weights.setdefault(str(n), [0.0] * 6)[2] -= delta
        mass = list(ops.nodeMass(n))
        h, v = spec["dm"][n]
        mass[0] += h
        mass[1] += h
        mass[2] += v
        ops.mass(n, *mass)
    # R90 M45 wall tangent used by the source scripts. Validate both sections independently.
    e = {
        round(s["properties"]["E"], 3)
        for s in case.payload["shells"]
        if s["category"] == "SHEAR WALL"
    }
    require(e == {33541020.0}, "M45 only")
    tangent = e.pop() * (0.5 if state == "ULS" else 0.7)
    ops.section("ElasticMembranePlateSection", SECTION - 1, tangent * EF, 0.2, TE, 0.0)
    ops.section("ElasticMembranePlateSection", SECTION, 2.0e8, 0.3, T, 0.0)
    tags = set(ops.getEleTags())
    for tag, nodes in spec["wall_nodes"].items():
        require(
            list(ops.eleNodes(tag)) == nodes
            and ops.eleType(tag) == "ShellMITC4"
            and tag + OFFSET not in tags,
            "wall changed",
        )
        ops.remove("element", tag)
        ops.element("ShellMITC4", tag, *nodes, SECTION - 1)
        ops.element("ShellMITC4", tag + OFFSET, *nodes, SECTION)
    return {
        "spec_sha256": sha256_file(specfile),
        "W_kN": sum(ops.nodeMass(n, 1) for n in ops.getNodeTags()) * G,
        "gravity_delta_kN": spec["full_added_kN"],
        "plate_count": len(spec["plate_ids"]),
        "mm": 25,
    }


def steel_actions(ops, walls):
    """Integrate steel independently, using the identical pier section cut and no connector double count. [REF docs/source/components/nbc105/p25_members.py.md]"""
    forces = np.asarray([ops.eleResponse(tag + OFFSET, "forces") for tag in walls.tags])
    require(
        forces.shape == (3400, 24) and np.isfinite(forces).all(),
        "missing plate end force",
    )
    return (
        walls.map @ np.concatenate((forces.ravel(), np.zeros(30 * len(walls.links))))
    ).reshape(len(walls.cuts), 12)


def solve(root, out, name, state):
    """Member forces of one plated layout at one limit state. [REF docs/source/components/nbc105/p25_members.py.md]"""
    from threadpoolctl import threadpool_limits

    from components.model.outrigger_storey_sweep import SYSTEM
    from components.model.run_all_checks import study_wall_areas
    from components.nbc105.linear_foundation_combinations import run
    from components.shared.disk_space import compress

    source = root / name
    spec = out / name / "Plate.json"
    config = json.loads(
        (source / "OpenSees_Complete_Model_Config_V118.json").read_bytes()
    )
    aw = study_wall_areas(config)
    site = {k: SYSTEM[k] for k in ("soil", "Z", "I", "rmu", "omegau", "omegas")}
    site.update(aw_x_m2=aw["X"], aw_y_m2=aw["Y"])
    target = out / "matched" / f"{name}_{state}"
    with threadpool_limits(limits=1):
        run(
            source,
            target,
            modes=40,
            line_beams=True,
            site=site,
            state=state,
            plate_spec=spec,
        )
    compress(target)


if __name__ == "__main__":
    import sys

    solve(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), *sys.argv[3:])
