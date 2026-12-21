"""Isolated M6 static schedule experiment. [REF nodal_devices.py.md]"""

import json
import math
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from . import m6_direct_trial as direct

SCHEDULE = Path("Layouts_Study/Diagonal/Selected/M6.json")
PAIR_OFFSET = 800000


def check_bay(original, active, kind):
    """Select one source diagonal with one or two independently tagged axial links."""
    original_tags = {r["tag"] for r in original}
    tags = {r["tag"] for r in active}
    if len(original_tags) != 2 or len(active) != len(tags):
        raise ValueError("Missing source pair or duplicate selected tag")
    if kind == "Single":
        valid = len(tags) == 1 and tags < original_tags
    elif kind == "Twin":
        valid = any(tags == {t, t + PAIR_OFFSET} for t in original_tags)
    else:
        raise ValueError("Unknown selected diagonal scheme")
    if not valid:
        raise ValueError("Unexpected diagonal combination")
    for row in active:
        (source,) = [
            r for r in original if row["tag"] in (r["tag"], r["tag"] + PAIR_OFFSET)
        ]
        if any(
            row[k] != source[k]
            for k in ("storey", "bay", "axis", "source_frame", "nodes")
        ):
            raise ValueError("Changed diagonal identity or end order")


def full_x(steel, xyz):
    """Require two distinct diagonals joining opposite corners of each vertical bay."""
    groups = defaultdict(list)
    for tag, (i, j) in steel.items():
        a, b = xyz[i], xyz[j]
        if a[2] == b[2] or (a[0] == b[0]) == (a[1] == b[1]):
            raise ValueError(f"Non-diagonal steel chord {tag}")
        key = tuple((min(x, y), max(x, y)) for x, y in zip(a, b, strict=True))
        groups[key].append(tag)
    for tags in groups.values():
        endpoints = {n for t in tags for n in steel[t]}
        if len(tags) != 2 or len({tuple(xyz[n]) for n in endpoints}) != 4:
            raise ValueError(f"Incomplete steel X {tags}")
    return sorted(sorted(tags) for tags in groups.values())


def validate(plan, original):
    """Validate the selected physical hosts and the kN-m-s Maxwell cards."""
    if (
        plan["layout"] != "M6"
        or plan["model_sha256"] != original["model_sha256"]
        or plan["workbook_sha256"] != original["workbook_sha256"]
    ):
        raise ValueError("Different M6 source")
    name = plan["selected"]
    kind = next((k for k in ("Single", "Twin") if name.startswith(k)), None)
    if (
        not kind
        or type(plan["units_per_bay"]) is not int
        or plan["units_per_bay"] != (1 if kind == "Single" else 2)
    ):
        raise ValueError("Inconsistent scheme or device count")

    def group(links):
        bays = defaultdict(list)
        for r in links:
            bays[r["storey"], r["bay"]].append(r)
        return bays

    old = group([dict(r, storey=r["level"]) for r in original["links"]])
    new = group(plan["links"])
    if old.keys() != new.keys() or len(old) != 20 or len(original["links"]) != 40:
        raise ValueError("Incomplete M6 schedule")
    for bay in old:
        check_bay(old[bay], new[bay], kind)
    active = {}
    for r in plan["links"]:
        tag, params = r["tag"], r["parameters"]
        if (
            type(tag) is not int
            or tag in active
            or set(params) != {"K", "Cd", "alpha"}
            or not all(
                type(x) in (int, float) and math.isfinite(x) and x > 0
                for x in params.values()
            )
            or params["alpha"] > 1
        ):
            raise ValueError(f"Invalid device or Maxwell parameters {tag}")
        active[tag] = r
    return active


def check_design(plan, xyz):
    """Reproduce the selected slope and resized cards on the actual work points."""
    from . import diagonal_screen, diagonal_select

    checks = plan["checks"][-3:]
    if (
        len(checks) != 3
        or {r["factor"] for r in checks} != {0.85, 1.0, 1.15}
        or any(
            r["candidate"] != plan["selected"]
            or not diagonal_select.eligible(r)
            or r["nominal"] != checks[0]["nominal"]
            for r in checks
        )
    ):
        raise ValueError("Missing selected schedule checks")
    basis = Path("Layouts_Study/Bases/M6")
    source = basis / "Plan.json"
    if (
        direct.digest(source)
        != direct.read(basis / "Basis.json")["artifacts"]["Plan.json"]
    ):
        raise ValueError("Changed source schedule")
    original = direct.read(source)
    _, expected = diagonal_screen.schedule(
        original["links"], xyz, plan["selected"], checks[0]["nominal"]
    )
    if (
        expected != plan["links"]
        or plan["model_sha256"] != original["model_sha256"]
        or plan["workbook_sha256"] != original["workbook_sha256"]
    ):
        raise ValueError("Candidate work points or parameters do not reproduce")


def install(op, folder):
    """Replace the forty original links before gravity on a disposable domain."""
    from components.sections import devices

    original = direct.read(folder / "Domain/Native_Device_Assignment.json")
    contents = SCHEDULE.read_bytes()
    plan = json.loads(contents)
    active = validate(plan, original)
    tags = {r["tag"]: r["nodes"] for r in original["links"]}
    check_design(
        plan, {str(n): op.nodeCoord(n) for pair in tags.values() for n in pair}
    )

    def inventory():
        return {t: (op.eleType(t), op.eleNodes(t)) for t in op.getEleTags()}

    prior = inventory()
    unchanged = {t: record for t, record in prior.items() if t not in tags}
    if (
        {t: ends for t, (kind, ends) in prior.items() if kind == "TwoNodeLink"} != tags
        or unchanged.keys() & active.keys()
        or op.getTime() != 0
    ):
        raise ValueError("Changed original links, occupied tag or started analysis")
    steel = {t: ends for t, (kind, ends) in prior.items() if kind == "CorotTruss"}
    pairs = full_x(
        steel, {n: op.nodeCoord(n) for n in {n for ij in steel.values() for n in ij}}
    )
    if len(pairs) != 36:
        raise ValueError("Unexpected M6 steel X count")
    with (folder / "Schedule.json").open("xb") as f:
        f.write(contents)
    for tag in tags:
        op.remove("element", tag)
    for tag, r in active.items():
        i, j = r["nodes"]
        material = 20000000 + tag
        devices.define_fvd_material(op, material_tag=material, **r["parameters"])
        devices.add_fvd_link(
            op, element_tag=tag, i_node=i, j_node=j, material_tag=material
        )
    expected = {t: ("TwoNodeLink", r["nodes"]) for t, r in active.items()}
    if inventory() != {**unchanged, **expected}:
        raise ValueError(
            "Changed retained elements or incorrect native device placement"
        )
    return {
        "selected": plan["selected"],
        "units_per_bay": plan["units_per_bay"],
        "schedule_sha256": sha256(contents).hexdigest(),
        "active_fvd_tags": sorted(active),
        "steel_x_pairs": pairs,
        "adapter_sha256": direct.digest(Path(__file__)),
        "device_factory_sha256": direct.digest(Path(devices.__file__)),
        "weight_basis": "Original diagonal weights retained as proxies",
    }


def remap(folder, expected, mapping, receipt):
    """Assign actual FVD tags in the audit only. Leave source maps immutable."""
    schedule = folder / "Schedule.json"
    if direct.digest(schedule) != receipt["schedule_sha256"]:
        raise ValueError("Changed device schedule")
    original = direct.read(folder / "Domain/Native_Device_Assignment.json")
    active = validate(direct.read(schedule), original)
    if sorted(active) != receipt["active_fvd_tags"]:
        raise ValueError("Incomplete active device list")
    for n in expected.values():
        n["FVD"] = []
    for r in original["links"]:
        mapping["FRAME:" + r["source_frame"]] = []
    for t, row in active.items():
        mapping["FRAME:" + row["source_frame"]].append(t)
        for n in row["nodes"]:
            expected[n]["FVD"].append(t)
