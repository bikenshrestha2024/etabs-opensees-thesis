"""Audit saved M6 geometry and assembly receipts (kN, m, s). No solver calls.

[REF components/model/assembly.py, components/model/lintel_beam_hinge.py,
tools/kobe_recovery/history.py and m6_connectivity.py.md]
"""

import argparse
import hashlib
import itertools
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from components.model.support_case_contract import PROJECT_PRIMARY_32


def require(ok, message):
    if not ok:
        raise ValueError(message)


def resultant(xyz, values):
    """Transport force and moment to the global origin."""
    x, y, z = xyz
    a, b, c, u, v, w = values
    return a, b, c, u + y * c - z * b, v + z * a - x * c, w + x * b - y * a


def check_transfer(node, station, xyz, anchors):
    """Apply the transpose of each stored operator to six independent unit loads."""
    label = f"Invalid base transfer at station {node}"
    a, b = station["supports"]
    require(a != b and {a, b} <= anchors and node not in anchors, label)
    require(math.dist(station["xyz"], xyz[node]) < 1e-7, label)
    for n, p in zip((a, b), station["support_coordinates_m"], strict=True):
        require(math.dist(xyz[n], p) < 1e-7, label)
    length = math.dist(xyz[a], xyz[b])
    legs = [math.dist(xyz[n], xyz[node]) for n in (a, b)]
    require(min(legs) > 0 and abs(sum(legs) - length) < 1e-7, label)
    left, right = station["operators"]
    require(len(left) == len(right) == 6, label)
    errors = []
    for j in range(6):
        expected = resultant(xyz[node], [int(i == j) for i in range(6)])
        for x, y, z in zip(
            resultant(xyz[a], left[j]), resultant(xyz[b], right[j]), expected
        ):
            error = abs(x + y - z)
            require(error < 1e-10, label)
            errors.append(error)
    return max(errors)


def check_floors(groups, source, xyz, slab):
    """Check one master per floor, with all source members and all slab nodes."""
    original = {d["storey_number"]: d for d in source}
    require(len(groups) == len(original) == len(source), "Diaphragm count")
    masters, slaves, elevations = set(), set(), set()
    for g in groups:
        ref = original.pop(g["storey_number"], None)
        master, center, tags = g["master_tag"], g["master_xyz"], g["slave_node_tags"]
        label = f"Diaphragm master {master}"
        require(
            ref
            and g["diaphragm_name"] == ref["diaphragm_name"]
            and math.dist(center, ref["master_xyz"]) < 1e-7,
            label,
        )
        require(
            master not in masters and master not in xyz and center[2] not in elevations,
            label,
        )
        members = set(tags)
        require(
            len(tags) == len(members)
            and not members & slaves
            and set(ref["slave_node_tags"]) <= members,
            label,
        )
        require(all(xyz[n][2] == center[2] for n in tags), label)
        masters.add(master)
        slaves.update(members)
        elevations.add(center[2])
    require(
        slaves == slab == {n for n, p in xyz.items() if p[2] in elevations},
        "Floor membership differs from assembled nodes",
    )
    return {
        "masters": sorted(masters),
        "tied_dofs": [1, 2, 6],
        "free_slave_dofs": [3, 4, 5],
        "slaves_per_floor": [len(g["slave_node_tags"]) for g in groups],
    }


def check_edges(xyz, edges):
    """Find undeclared interior joints on shell edges and RC segments, including skew edges."""
    axes = [sorted((p[i], n) for n, p in xyz.items()) for i in range(3)]
    for a, b in sorted(edges):
        u, v = xyz[a], xyz[b]
        axis = max(range(3), key=lambda i: abs(u[i] - v[i]))
        lo, hi = sorted((u[axis], v[axis]))
        require(hi > lo, f"Zero length edge {a}, {b}")
        line = axes[axis]
        start = bisect_right(line, (lo, math.inf))
        end = bisect_left(line, (hi,))
        for t, node in line[start:end]:
            fraction = (t - u[axis]) / (v[axis] - u[axis])
            p = tuple(x + fraction * (y - x) for x, y in zip(u, v))
            require(
                math.dist(xyz[node], p) > 1e-7, f"Hanging node {node} on edge {a}, {b}"
            )


def check_release(segment, raw):
    """Validate the Export 5 rotational release pattern and rule out partial fixity."""
    i, j, spring_i, spring_j, code = raw
    brace = segment["category"] == "BRACE"
    require(
        code == 0
        and i == [False] * 3 + [brace] * 3
        and j == [False] * 4 + [brace] * 2
        and spring_i == spring_j == [0] * 6
        and all(
            segment[k] is brace for k in ("hinged_brace", "release_i", "release_j")
        ),
        f"Release mismatch on frame {segment['object']}",
    )


def check_frames(data, source, meta, extra, xyz):
    frames = defaultdict(list)
    for segment in data["frames"]:
        frames[segment["object"]].append(segment)
    require(
        meta.keys() == source.keys()
        and frames.keys() == source.keys() | extra
        and not source.keys() & extra,
        "Frame identity",
    )
    offsets = defaultdict(list)
    released = []
    for key, rows in frames.items():
        label = f"Frame {key}"
        start, end = rows[0]["nodes"][0], rows[-1]["nodes"][1]
        require(
            all(a["nodes"][1] == b["nodes"][0] for a, b in itertools.pairwise(rows)),
            label,
        )
        length = math.fsum(math.dist(*(xyz[n] for n in e["nodes"])) for e in rows)
        require(abs(length - math.dist(xyz[start], xyz[end])) < 1e-7, label)
        if key in extra:
            require(
                all(
                    e["category"] == "BEAM"
                    and e["edge_beam"]
                    and not (e["release_i"] or e["release_j"] or e["hinged_brace"])
                    for e in rows
                ),
                label,
            )
            continue
        ref = source[key]
        require([start, end] == ref["node_tags"], label)
        for e in rows:
            require(
                e["category"] == ref["category"]
                and e["properties"]["section"] == ref["assigned_section"],
                label,
            )
            check_release(e, meta[key]["GetReleases"])
        if ref["category"] == "BRACE":
            released.append(key)
        _, i, j, factor, code = meta[key]["GetEndLengthOffset"]
        require(
            code == 0 and i >= 0 and j >= 0 and i + j < length and 0 <= factor <= 1,
            label,
        )
        if factor and (i or j):
            offsets[ref["category"]].append(
                {"id": key, "i_m": i, "j_m": j, "factor": factor}
            )
    require(not data.get("elastic_etabs_comparison"), "Different frame offset policy")
    return {
        "source_offsets": offsets,
        "applied_joint_offsets": 0,
        "added_beams": sorted(extra),
        "released_braces": sorted(released),
        "brace_release_i": [4, 5, 6],
        "brace_release_j": [5, 6],
    }


def mesh(data, xyz, mapping, areas, lintels, stations=4):
    """Check the physical graph before diaphragm constraints or base ties are imposed."""
    nodes, edges, corners = defaultdict(set), defaultdict(set), defaultdict(set)
    graph = defaultdict(set)
    expected = defaultdict(list)
    tag = 100000
    for row in itertools.chain(data["frames"], data["shells"]):
        key, tags, role = row["object"], row["nodes"], row["category"]
        family = "AREA:" if len(tags) == 4 else "FRAME:"
        if len(tags) == 4:
            require(areas[key]["category"] == role, f"Area {key}")
            corners[key].update(tags)
            if key in lintels:
                role = "HEADER"
        if role != "HEADER":
            tag += 1
            expected[family + key].append(tag)
        nodes[role].update(tags)
        for a, b in zip(tags, tags[1:] + (tags[:1] if len(tags) == 4 else [])):
            graph[a].add(b)
            graph[b].add(a)
            edges[role].add(tuple(sorted((a, b))))
    require(
        mapping.keys() == expected.keys() | {"AREA:" + k for k in lintels},
        "Element map coverage",
    )
    for key, elements in expected.items():
        require(elements == mapping[key], f"Wrong solver tags for {key}")
    for key, ref in areas.items():
        require(set(ref["node_tags"]) <= corners[key], f"Missing corner of area {key}")
    floor, wall = nodes["FLOOR"], nodes["SHEAR WALL"]
    for key in lintels:
        tags = mapping["AREA:" + key]
        require(
            len(corners[key]) == 9
            and len(corners[key] & wall) == 6
            and len(corners[key] & floor) == 3
            and len(tags) == 9 + 3 * stations
            and sum(9000000 <= t < 9500000 for t in tags) == 3 + stations
            and sum(t >= 9500000 for t in tags) == 6 + 2 * stations,
            f"Lintel {key}",
        )
    require(
        len(edges["BEAM"]) == sum(e["category"] == "BEAM" for e in data["frames"])
        and edges["BEAM"] <= edges["FLOOR"],
        "Duplicate beam or missing slab edge",
    )
    shared = {e for e in edges["SHEAR WALL"] if set(e) <= floor}
    require(shared <= edges["FLOOR"], "Wall without a slab edge")
    require(
        nodes["BRACE"] <= floor & nodes["BEAM"] & (wall | nodes["COLUMN"]),
        "Brace end missing its floor or vertical load path",
    )
    check_edges(
        xyz, edges["FLOOR"] | edges["SHEAR WALL"] | edges["HEADER"] | edges["COLUMN"]
    )
    seen = {min(PROJECT_PRIMARY_32)}
    stack = list(seen)
    while stack:
        adjacent = graph[stack.pop()] - seen
        seen.update(adjacent)
        stack.extend(adjacent)
    require(seen == xyz.keys(), f"Disconnected nodes {sorted(xyz.keys() - seen)[:10]}")
    return nodes, {
        "shared_wall_nodes": len(wall & floor),
        "shared_wall_edges": len(shared),
        "beam_slab_edges": len(edges["BEAM"]),
        "hanging_nodes": 0,
        "disconnected_nodes": 0,
    }


def audit(case):
    """Read a single M6 attempt, without reading changing histories or rejected trials."""
    hashes = {}

    def load(name):
        raw = (case / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    assembly = load("Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    base = load("Base_Transfer.json")
    devices = load("Native_Device_Assignment.json")
    contact = load("Native_Contact_Check.json")
    demand = load("M6_Coupling_Research_Demand.json")
    cfg = load("model/OpenSees_Complete_Model_Config_V118.json")
    mapping = load("model/OpenSees_Complete_Element_Map_V118.json")
    meta = load("model/OpenSees_Source_Model_Metadata_V118.json")
    source = load("model/OpenSees_Element_Connectivity.json")
    data = load("model/OpenSees_Complete_Model_Data_V118.json")
    for key in ("load_provenance", "unfactored_patterns", "gravity"):
        data.pop(key, None)
    model = hashes["model/OpenSees_Complete_Model_Data_V118.json"]
    option = cfg["core_edge_option"]
    require(
        scope["layout"] == option["layout"] == devices["layout"] == "M6"
        and scope["orientation"] in ("XY", "YX")
        and model
        == scope["model_sha256"]
        == base["model"]
        == devices["model_sha256"]
        == demand["model_data_sha256"],
        "M6 model identity",
    )
    require(
        data["config_sha256"]
        == demand["model_config_sha256"]
        == hashes["model/OpenSees_Complete_Model_Config_V118.json"],
        "Configuration identity",
    )
    for name in (
        "OpenSees_Source_Model_Metadata_V118.json",
        "OpenSees_Element_Connectivity.json",
    ):
        require(
            hashes["model/" + name] == option["source_files"][name],
            f"Source changed {name}",
        )

    xyz = {int(n): tuple(p) for n, p in data["nodes"].items()}
    coordinates = {tuple(round(v, 7) for v in p) for p in xyz.values()}
    require(
        len(coordinates) == len(xyz)
        and all(math.isfinite(v) for p in xyz.values() for v in p),
        "Duplicate or nonfinite coordinates",
    )
    for p in source["node_map"]:
        tag = p["opensees_node_tag"]
        require(
            math.dist(xyz[tag], p["coordinates_m"]) < 1e-7, f"Moved source node {tag}"
        )
    areas, lines = {}, {}
    for ref in source["elements"]:
        target = lines if ref["dimension"] == "line_2_node" else areas
        target[ref["etabs_object"]] = ref
    extra = set(option["edge_frame_objects"])
    frames = check_frames(data, lines, meta["frames"], extra, xyz)
    shared = scope.get("header_attachment") == "SHARED_NODES"
    nstation = 0 if shared else 4
    lintels = {r["object"] for r in demand["lintels"]}
    require(
        len(lintels) == scope["shear_hinges"] == 100
        and (
            (
                "top_edge_transfer" not in demand
                and demand.get("header_attachment") == "SHARED_NODES"
            )
            if shared
            else demand["top_edge_transfer"]["fractions"] == [0.2, 0.4, 0.6, 0.8]
        ),
        "Lintel topology",
    )
    nodes, counts = mesh(data, xyz, mapping, areas, lintels, nstation)
    floor, wall, column = nodes["FLOOR"], nodes["SHEAR WALL"], nodes["COLUMN"]
    floors = check_floors(
        data["diaphragms"], source["rigid_diaphragm_groups"], xyz, floor
    )
    require(
        len(floor) == contact["slab_joints"]
        and counts["shared_wall_nodes"]
        == contact["shared_wall_joints"]
        == assembly["wall_slab"]["shared_wall_joints"],
        "Native contact receipt",
    )
    anchors = set(PROJECT_PRIMARY_32)
    stations = {int(k): v for k, v in base["stations"].items()}
    require(
        meta["supports"] == data["supports"] == {str(n): [1] * 6 for n in anchors}
        and sorted(anchors) == base["anchors"] == scope["physical_supports"],
        "Physical supports",
    )
    require(
        anchors | stations.keys() == {n for n, p in xyz.items() if p[2] == 0}
        and stations.keys() <= wall
        and not floor & (anchors | stations.keys())
        and assembly["wall_slab"]["max_base_gap"] == 0,
        "Base station coverage",
    )
    error = max(check_transfer(n, r, xyz, anchors & wall) for n, r in stations.items())
    transfer = {
        "column_anchors": sorted(anchors & column),
        "wall_anchors": sorted(anchors & wall),
        "station_anchors": {n: r["supports"] for n, r in stations.items()},
        "tied_to": "first fixed anchor, DOFs 1-6",
        "reaction_recovery": "both anchors",
        "max_unit_resultant_error": error,
    }
    links = devices["links"]
    require(
        sorted(r["tag"] for r in links)
        == sorted(scope["active_fvd_tags"])
        == sorted(assembly["damping"]["active_fvd_tags"])
        and len(links) == 40,
        "FVD inventory",
    )
    for r in links:
        a, b = r["nodes"]
        require(
            mapping["FRAME:" + r["source_frame"]] == [r["tag"]]
            and lines[r["source_frame"]]["category"] == "BRACE"
            and lines[r["source_frame"]]["node_tags"] == r["nodes"]
            and ((a in wall and b in column) or (b in wall and a in column)),
            f"FVD {r['tag']}",
        )
    types = assembly["damping"]["element_types"]
    tags = [t for values in mapping.values() for t in values]
    require(
        len(tags) == len(set(tags)) == sum(types.values())
        and types["ShellMITC4"] == scope["wall_panels"]
        and types["ShellDKGQ"] == scope["slab_panels"]
        and types["TwoNodeLink"] == len(links)
        and types["CorotTruss"] + len(links) == len(frames["released_braces"])
        and types.get("ASDEmbeddedNodeElement", 0) == nstation * len(lintels),
        "Native element inventory",
    )
    masters = len(floors["masters"])
    # One extra shear spring node and two nodes at each embedded top-edge station.
    native = (
        len(xyz) + masters + len(lintels) + 2 * types.get("ASDEmbeddedNodeElement", 0)
    )
    fixed = 6 * (len(anchors) + len(stations)) + 3 * (masters + len(floor))
    offsets = frames["source_offsets"]
    counts.update(
        nodes=len(xyz),
        source_nodes=len(source["node_map"]),
        native_nodes_expected=native,
        elements=len(tags),
        equations_expected=6 * native - fixed,
        supports=len(anchors),
        stations=len(stations),
        masters=masters,
        slaves=len(floor),
        lintels=len(lintels),
        offset_beams=len(offsets["BEAM"]),
        offset_columns=len(offsets["COLUMN"]),
        released_braces=len(frames["released_braces"]),
        fvds=len(links),
        added_beams=len(extra),
        steel_trusses=types["CorotTruss"],
    )
    return {
        "model_sha256": model,
        "orientation": scope["orientation"],
        "files": hashes,
        "source_edb_sha256": scope["source_edb_sha256"],
        "builder_sha256": scope["builder_sha256"],
        "counts": counts,
        "base": transfer,
        "frames": frames,
        "diaphragms": floors,
        "element_types": types,
        "shared_wall_tags": sorted(wall & floor),
        "fvd_endpoints": {r["tag"]: r["nodes"] for r in links},
        "status": "TOPOLOGY_CHECKED",
        "engineering_acceptance": "NOT_VERIFIED",
        "review": "Source rigid end offsets are absent from this nonlinear frame model. "
        "Reaction recovery preserves resultants. Per-support force equivalence remains open.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.case)
    report = json.dumps(result, sort_keys=True, allow_nan=False, indent=2) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not args.output.is_file() or args.output.read_bytes() != report.encode("utf8"):
        with args.output.open("x", encoding="utf8", newline="\n") as f:
            f.write(report)
    print(json.dumps(result["counts"], sort_keys=True))
