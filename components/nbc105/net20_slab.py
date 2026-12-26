"""Signed floor transfer at shared joints of the NET20 service gravity replay.
[REF docs/source/components/nbc105/net20_slab.py.md]
"""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from components.nbc105 import chs406, chs457, chs457_forces
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file


def _resultants(domain, cells):
    """Sum global shell Fz at each node, preserving signs and node order."""
    tags, sizes, forces = (domain[k] for k in ("tags", "sizes", "global_end_forces"))
    start = dict(zip(tags, np.cumsum(sizes) - sizes, strict=True))
    lengths = dict(zip(tags, sizes, strict=True))
    require(len(start) == len(tags) and sum(sizes) == len(forces), "invalid end-force offsets")
    out = Counter()
    for tag, nodes in cells.items():
        require(lengths.get(tag) == 24 and len(set(nodes)) == len(nodes) == 4, "floor shell record")
        fz = forces[start[tag]+2:start[tag]+24:6]
        require(np.isfinite(fz).all() and abs(sum(fz)) < 1e-6, "shell self-equilibrium")
        for node, force in zip(nodes, fz, strict=True):
            out[node] += float(force)
    return out


def _groups(floor, columns, walls, beams):
    require(not (columns & walls & floor), "ambiguous vertical support")
    return {
        "column": floor & columns,
        "wall_or_arm": floor & walls,
        "beam_line": floor & beams - columns - walls,
        "interior": floor - beams - columns - walls,
    }


def _surface(model, script):
    # Rebuild only surface loads; frame weight and line loads stay in the full
    # solved response. The physical slab thickness controls its weight.
    load = Counter()
    for s in model["shells"]:
        if s["category"] != "FLOOR":
            continue
        p = s["properties"]
        require(p["material"] == "M45" and p["thickness"] == .14, "physical floor")
        for node in s["nodes"]:
            load[node] += s["area"] * p["weight"] * p["thickness"] / 4
    require(abs(sum(load.values()) - 41987.59824) < 1e-4, "slab weight")
    gravity = script.split("def _loads_gravity():")[1].split("def _loads_uls():")[0]
    for label, total in (("Floor Finish", 18000), ("Live", 48000), ("Partition", 18000)):
        block = gravity.split(f"# '{label}' (nodal forces and moments)")[1]
        entries = json.loads(block.split("json.loads('''", 1)[1].split("'''", 1)[0])
        require(len(entries) == len(load) and {r[0] for r in entries} == set(load)
                and abs(sum(r[3] for r in entries) + total) < 1e-5, label)
        for row in entries:
            load[row[0]] -= row[3]
    return load


def _layout(root, study, name):
    info, _, _, case, _, _ = chs457_forces.verify(root, study, name, net45=True)
    folder = root / "OpenSees_Python" / chs457.EXPORT
    script = (folder / f"{name}.py").read_text(encoding="utf-8-sig")
    cells = {}
    mapped = defaultdict(set)
    beams = defaultdict(set)
    braces = defaultdict(set)
    embeds = Counter()
    for r in rows(folder / f"{name}_Elements.csv"):
        tag, family = int(r["element"]), r["family"]
        nodes = tuple(int(r[k]) for k in ("node_1","node_2","node_3","node_4","node_5") if r[k])
        mapped[family].update(nodes)
        if family == "FLOOR":
            cells[tag] = nodes
        elif family == "BEAM":
            beams[r["source"]].update(nodes)
        elif family == "BRACE":
            for node in nodes:
                braces[node].add(r["source"])
        elif family == "wall-slab":
            embeds.update(nodes)
    pinned = {int(tag): tuple(map(int, nodes.split(", "))) for tag, nodes in re.findall(
        r"ops\.element\('ShellMITC4', (\d+), ([\d, ]+), 500001\)", script.split("def _loads_gravity():")[0])}
    require(cells == pinned and len(cells) == 7000 and set(cells.values()) ==
            {tuple(s["nodes"]) for s in case.payload["shells"] if s["category"] == "FLOOR"},
            "slab connectivity mismatch")
    archive = study / "Run" / name / "gravity_domain.npz"
    with np.load(archive, allow_pickle=False) as domain:
        forces = _resultants(domain, cells)
    load = _surface(case.payload, script)
    require(len(load) == 8325 and set(load) == set(forces), "floor nodes")
    wall = set().union(*(mapped[k] for k in ("SHEAR WALL", "wall-slab", "wall-corner",
                                             "transfer arm", "jamb tie", "COUPLING BEAM")))
    groups = _groups(set(load), mapped["COLUMN"], wall, mapped["BEAM"])
    require([len(g) for g in groups.values()] == [450, 1761, 2439, 3675], "floor groups")
    total = sum(load.values())
    digest = sha256_file(archive)
    summary, joints = [], []
    for group, nodes in groups.items():
        external = sum(load[i] for i in nodes)
        transferred = sum(forces[i] for i in nodes) + external
        peak = max(abs(load[i] + forces[i]) for i in nodes)
        require(group != "interior" or peak < 1e-5, "interior equilibrium")
        summary.append(dict(layout=name, group=group, joints=len(nodes), service_slab_kN=total,
                            applied_kN=external, shell_Fz_kN=transferred-external,
                            downward_kN=transferred, pct=100*transferred/total, peak_abs_kN=peak,
                            model=info["model"], gravity_sha256=digest))
        for i in sorted(nodes):
            x,y,z = case.payload["nodes"][str(i)]
            joints.append(dict(layout=name, level=round(z/3.8), node=i, x_m=x, y_m=y, z_m=z,
                               group=group, brace_ids=" ".join(sorted(braces[i])),
                               wall_slab_links=embeds[i], applied_kN=load[i], shell_Fz_kN=forces[i],
                               downward_kN=load[i]+forces[i]))
    require(abs(sum(r["pct"] for r in summary)-100) < 1e-6, "transfer balance")
    detail = [dict(beam=beam, **r) for beam in ("287", "331") for r in joints if r["node"] in beams[beam]]
    require(len(detail) == 10, "beam traces")
    return summary, joints, detail


def build(study):
    """Postprocess all layouts without modifying or rerunning the solver.
    [REF docs/source/components/nbc105/net20_slab.py.md]
    """
    study = Path(study)
    require(study.name == chs406.NET20, "NET20 only")
    root = study.parent / "Common480_SHS350x16_R84x15_P28"
    results = [_layout(root, study, name) for name in NAMES]
    for i, label in enumerate(("Summary", "Joints", "BeamJoints")):
        save(study / "Slab20" / f"{label}.csv", (r for result in results for r in result[i]))


if __name__ == "__main__":
    import sys
    build(sys.argv[1])
