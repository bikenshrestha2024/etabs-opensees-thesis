"""Bind direct M6 scan nodes to three preload inventories. [REF phase_incidence.py.md]"""

import csv
import math
from collections import Counter

from .inverted_design import check, read, sha
from .m6_member_history import MAPPING, MODEL

_PHASES = ("Openings", "Walls", "Building")
_FIELDS = ("PIER", "opening_ids", "HALF", "HINGE", "ARM")


def _inventory(path, fields):
    """Read positive native tags once each, with empty cells for absent channels."""
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        check(
            len(set(names)) == len(names) and {"node", *fields} <= set(names),
            f"Invalid columns in {path.name}",
        )
        for row in reader:
            node = int(row["node"])
            check(
                node > 0
                and node not in rows
                and None not in row
                and None not in row.values()
                and not row.get("failures"),
                f"Invalid or repeated node {node} in {path.name}",
            )
            cells = []
            for key in fields:
                tags = [int(v) for v in row[key].split()]
                check(
                    len(tags) == len(set(tags)) and all(v > 0 for v in tags),
                    f"Invalid {key} at node {node}",
                )
                cells.append(frozenset(tags))
            rows[node] = tuple(cells)
    return rows


def _compare(opening, walls, building, mapping, scan):
    """Only the half, spring and arm tags determine a node's actual header."""
    objects = set().union(*(r[1] for r in opening.values()))
    owners = {}
    for obj in objects:
        members = mapping.get(f"AREA:{obj}", [])
        check(len(members) == 9, f"Missing header members at {obj}")
        for tag, role in zip(members, (0, 0, 1, 2, 2, 2, 2, 2, 2), strict=True):
            check(
                type(tag) is int and tag > 0 and tag not in owners, "Invalid header tag"
            )
            owners[tag] = (obj, role)
    ends, headers = Counter(), {}
    for node, (_, perimeter, *families) in opening.items():
        adjacent = set()
        for role, group in enumerate(families):
            for tag in group:
                check(
                    tag in owners and owners[tag][1] == role,
                    f"Wrong member {tag} at {node}",
                )
                adjacent.add(owners[tag][0])
                ends[tag] += 1
        check(perimeter and adjacent <= perimeter, f"Wrong perimeter at {node}")
        if adjacent:
            check(len(adjacent) == 1, f"Shared header at {node}")
            headers[node] = adjacent
    check(ends == {tag: 2 for tag in owners}, "Incomplete header endpoints")
    check(
        Counter(obj for ids in headers.values() for obj in ids)
        == {obj: 10 for obj in objects},
        "Incomplete header stations",
    )
    corners = Counter(tag for r in walls.values() for tag in r[0])
    check(all(n == 4 for n in corners.values()), "Incomplete panel corners")
    check(
        opening == {n: r for n, r in building.items() if any(r[1:])}
        and walls == {n: r for n, r in building.items() if r[0]},
        "Phase incidence differs from the building",
    )
    check(
        scan.keys() == opening.keys() | walls.keys() == headers.keys() | walls.keys(),
        "Wrong scanned node set",
    )
    for n, (panels, ids) in scan.items():
        check(
            panels == building[n][0] and ids == headers.get(n, set()),
            f"Wrong scan at node {n}",
        )
    return {
        "openings": len(objects),
        "opening_nodes": len(opening),
        "header_nodes": len(headers),
        "perimeter_only_nodes": len(opening.keys() - headers.keys()),
        "shared_perimeter_nodes": sum(len(r[1]) > 1 for r in opening.values()),
        "wall_nodes": len(walls),
        "wall_panels": len(corners),
        "header_wall_nodes": len(headers.keys() & walls.keys()),
        "scan_nodes": len(scan),
        "building_nodes": len(building),
    }


def audit(root, folder):
    """Check a single XY or YX inventory. Does not assess a time step or run a solver."""
    try:
        source = root / "InvertedCommon"
        report = read(source / "Report.json")
        trial = read(folder / "Trial.json")
        progress = read(folder / "Progress.json")
        check(
            folder.name in ("XY", "YX")
            and progress["orientation"] == folder.name
            and progress["layout"] == trial["scope"] == "M6"
            and trial["trial_type"] == "INVERTED_V_RESEARCH"
            and trial["device_layout"] == report["selection"]["selected"] == "Inverted"
            and trial["wall_coupling_scan"] is True
            and report["status"] == "SCREEN_COMPLETE"
            and sha(source / "Schedule.json")
            == report["schedule_sha256"]
            == trial["selection_sha256"]
            and sha(folder / MODEL) == trial["model_sha256"] == report["model_sha256"]
            and sha(folder / MAPPING) == report["inputs_sha256"][MAPPING],
            "Changed model, selection or pilot",
        )
        phases = []
        for i, (name, phase) in enumerate(
            zip(_PHASES, report["phases"], strict=True), 1
        ):
            path = source / f"{i}_{name}.csv"
            check(
                phase["name"] == name
                and phase["csv"] == path.name
                and phase["failures"] == 0
                and sha(path) == phase["csv_sha256"],
                f"Changed phase {name}",
            )
            phases.append(_inventory(path, _FIELDS))
            check(len(phases[-1]) == phase["nodes"], f"Incomplete {name} inventory")
        path = folder / "Scan_Nodes.csv"
        scan = _inventory(path, ("wall_elements", "opening_ids"))
        counts = _compare(*phases, read(folder / MAPPING), scan)
        check(
            counts["openings"] == 100
            and counts["opening_nodes"] == 1408
            and counts["wall_nodes"] == 4662
            and counts["wall_panels"] == 4250
            and counts["building_nodes"] == 20755
            and counts["scan_nodes"] == 5062,
            "Unexpected M6 inventories",
        )
        return dict(orientation=folder.name, scan_sha256=sha(path), **counts)
    except (OSError, KeyError, TypeError, AttributeError, csv.Error) as exc:
        raise ValueError("Missing or malformed phase evidence") from exc


def _errors(span, actions):
    """Translate j to i and test all six components of this unloaded linear arm."""
    from .m6_joint_equilibrium import resultant

    check(
        len(actions) == 12 and all(map(math.isfinite, actions)), "Invalid tie actions"
    )
    moved = resultant(span, actions[6:])
    error = [abs(a + b) for a, b in zip(actions[:6], moved, strict=True)]
    check(all(map(math.isfinite, error)), "Invalid tie equilibrium")
    return max(error[:3]), max(error[3:])


def _tie(native, tags, slab_nodes):
    """Read the fifth of the six vertical arms, from left spring node to slab."""
    left, right, spring, *arms = [native["elements"][str(t)] for t in tags]
    upper, lower = arms[-2:]
    i, j = upper["nodes"]
    other = right["nodes"][0]
    a, b = (native["nodes"][str(n)] for n in (i, j))
    (master,) = b["parents"]
    retained = native["nodes"][str(master)]
    span = tuple(y - x for x, y in zip(a["xyz"], b["xyz"], strict=True))
    check(
        left["kind"] == right["kind"] == "ElasticTimoshenkoBeam3d"
        and all(e["kind"] == "ElasticBeam3d" for e in arms)
        and spring["kind"] == "ZeroLength"
        and len(spring["shear"]) == 3
        and all(map(math.isfinite, spring["shear"]))
        and spring["nodes"] == [i, other]
        and left["nodes"][1] == i
        and lower["nodes"][1] == other
        and native["nodes"][str(other)]["xyz"] == a["xyz"]
        and not (a["fixed"] or a["tied"] or a["parents"] or b["fixed"])
        and b["tied"] == [1, 2, 6]
        and j in slab_nodes
        and retained["fixed"] == [3, 4, 5]
        and not retained["tied"]
        and retained["xyz"][2] == b["xyz"][2]
        and span[:2] == (0, 0)
        and span[2] > 0
        and all(map(math.isfinite, span)),
        f"Unexpected upper tie at {tags[7]}",
    )
    actions = upper["actions"]
    force, moment = _errors(span, actions)
    return {
        "node_i": i,
        "node_j": j,
        "tag": tags[7],
        "spring_tag": tags[2],
        "spring_gravity": spring["shear"],
        "master": master,
        "height_m": span[2],
        "Fx_kN": actions[0],
        "My_kNm": actions[4],
        "force_error_kN": force,
        "moment_error_kNm": moment,
    }


def ties(root):
    """Measure upper arm actions from the common M6 seismic gravity snapshot."""
    folder = root / "InvertedCommon"
    try:
        report = read(folder / "Report.json")
        capture = read(folder / "Capture.json")
        path = folder / "Native.json"
        mapping = folder / "Domain" / MAPPING
        check(
            sha(folder / "Capture.json") == report["capture_sha256"]
            and sha(path) == capture["files"]["Native.json"]
            and sha(mapping) == report["inputs_sha256"][MAPPING]
            and report["status"] == "SCREEN_COMPLETE"
            and capture["selection"]["selected"] == "Inverted"
            and sha(folder / "Schedule.json")
            == capture["selection"]["schedule_sha256"]
            == report["schedule_sha256"],
            "Changed tie capture",
        )
        native = read(path)
        slab = {
            n
            for e in native["elements"].values()
            if e["kind"] == "ShellDKGQ"
            for n in e["nodes"]
        }
        result = {
            k[5:]: _tie(native, tags, slab)
            for k, tags in read(mapping).items()
            if k.startswith("AREA:") and len(tags) == 9
        }
        check(
            len(result) == 100
            and all(
                len({row[key] for row in result.values()}) == 100
                for key in ("tag", "node_i", "node_j")
            ),
            "Incomplete upper ties",
        )
        return result
    except (OSError, KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("Missing or malformed tie evidence") from exc
