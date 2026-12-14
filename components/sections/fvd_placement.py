"""Bind paired exterior brace positions to the selected export without editing it.

[REF docs/source/components/sections/fvd_placement.py.md]
"""
from collections import defaultdict
import json
import math
from pathlib import Path

from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
from components.shared.file_hashing import sha256_file
from components.shared.response_recorders import frame_solver_tag_catalog


# Coordinates are in metres in the source G1 grid's global coordinate system.
_GRID_X = dict(zip("ABCDFGH", range(-6, 31, 6)))
_GRID_Y = dict(zip("2345", range(0, 19, 6)))
LEGACY_TAYLOR_BAYS = {
    "4-AB": "4-GH", "3-AB": "3-GH", "4-GH": "3-AB", "3-GH": "4-AB",
    "C-45": "F-23", "D-45": "D-23", "E-45": "C-23",
    "C-23": "F-45", "D-23": "D-45", "E-23": "C-45",
}


def _grid_ends(bay):
    first, last = bay.split("-")
    if first in _GRID_Y:
        return {(_GRID_X[letter], _GRID_Y[first]) for letter in last}
    return {(_GRID_X[first], _GRID_Y[number]) for number in last}


def chord_key(points):
    """Lower-to-upper plan chord. Preserve the diagonal's slope when lifting to the cap.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    if any(len(p) != 3 or not all(map(math.isfinite, p)) for p in points):
        raise ValueError("Invalid brace coordinates")
    a, b = sorted([tuple(round(float(x), 6) for x in p) for p in points], key=lambda p: p[2])
    if b[2] <= a[2] or sum(a[i] != b[i] for i in (0, 1)) != 1:
        raise ValueError("Expected an inclined diagonal in a single vertical plane")
    return a[:2], b[:2]


def verify_diagonal(model, nodes, storey, axis=None):
    """Check the actual endpoints in metres, independent of the tag or case label.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    levels = {g["storey_number"]: round(g["master_xyz"][2], 6) for g in model["diaphragms"]}
    pts = [model["nodes"][str(n)] for n in nodes]
    key = chord_key(pts)
    if sorted(round(p[2], 6) for p in pts) != [levels[storey-1], levels[storey]]:
        raise ValueError(f"Source elevation mismatch at Storey {storey}")
    if axis is not None and axis != ("X" if key[0][0] != key[1][0] else "Y"):
        raise ValueError(f"Source axis mismatch at Storey {storey}")
    return key


def bind_pairs(rows, folder):
    """Return only unique source-to-segment matches at both verified elevations.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    folder = Path(folder)
    data_path = folder / "OpenSees_Complete_Model_Data_V118.json"
    source_path = folder / "OpenSees_Element_Connectivity.json"
    hashes = {p.name: sha256_file(p) for p in (source_path, data_path)}
    model = json.loads(data_path.read_text(encoding="utf-8-sig"))
    case = verify_expected_outrigger_storeys(input_identity(model), [13])
    if case["cap_truss_storeys"] != [25] or case["n_storeys"] != 25:
        raise ValueError("Expected a 25-storey model with a Storey 25 cap")
    if model.get("config_sha256") != sha256_file(folder / "OpenSees_Complete_Model_Config_V118.json"):
        raise ValueError("Stale model/config pair")
    source = json.loads(source_path.read_text(encoding="utf-8-sig"))
    coords = {n["opensees_node_tag"]: n["coordinates_m"] for n in source["node_map"]}
    if len(coords) != len(source["node_map"]):
        raise ValueError("Duplicate source node tag")
    by_tag, caps, segments = defaultdict(list), defaultdict(list), defaultdict(list)
    for frame in frame_solver_tag_catalog(model["frames"]):
        if frame["category"] == "BRACE":
            segments[frame["source_object"]].append(frame)
    if len(coords) != len(source["node_map"]):
        raise ValueError("Duplicate source node")
    export_tags = set()
    for item in source["elements"]:
        if item["category"] != "BRACE":
            continue
        storey = item["storey_number"]
        if storey not in (13, 25):
            continue
        key = verify_diagonal(model, item["node_tags"], storey)
        tag = item["opensees_element_tag"]
        if tag in export_tags:
            raise ValueError("Duplicate brace export tag")
        export_tags.add(tag)
        obj = str(item["etabs_object"])
        if len(segments[obj]) != 1:
            raise ValueError(f"Missing or split brace {obj}")
        frame = segments[obj][0]
        nodes = [frame["node_i"], frame["node_j"]]
        if set(nodes) != set(item["node_tags"]) or any(
                len(coords[n]) != 3 or any(not math.isfinite(y) or abs(x-y) > 1e-6 for x, y in zip(model["nodes"][str(n)], coords[n])) for n in nodes):
            raise ValueError(f"Source node mismatch for {tag}")
        record = dict(export_tag=tag, object=obj, solver_tag=frame["solver_tag"], nodes=nodes, chord=key,
                      length_mm=1000*math.dist(*(model["nodes"][str(n)] for n in nodes)))
        if storey == 13:
            by_tag[tag].append(record)
        else:
            caps[key].append(record)
    result, keys = [], defaultdict(list)
    for row in rows:
        matches = by_tag[row["export_tag"]]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous Storey 13 brace at {row['cell']}")
        member = matches[0]
        key = member["chord"]
        keys[row["bay"]].append(key)
        axis = "X" if key[0][0] != key[1][0] else "Y"
        if row["axis"] != axis or len(caps[key]) != 1:
            raise ValueError(f"Axis mismatch or missing/ambiguous cap at {row['cell']}")
        result.append(dict(**row, storey13=member, cap25=caps[key][0]))
    if len(keys) != 10 or any(len(pair) != 2 or pair[0] != pair[1][::-1] for pair in keys.values()):
        raise ValueError("Both slopes of each crossed bay must match")
    if keys.keys() == set(LEGACY_TAYLOR_BAYS.values()):
        for bay, pair in keys.items():
            if set(pair[0]) != _grid_ends(bay):
                raise ValueError(f"Source chord does not match ETABS grid bay {bay}")
    if len({r[level]["solver_tag"] for r in result for level in ("storey13", "cap25")}) != 40:
        raise ValueError("Expected 40 different solver positions")
    if any(sha256_file(folder / k) != v for k, v in hashes.items()):
        raise ValueError("Source files changed during placement review")
    return dict(status="GEOMETRY_ONLY_INACTIVE", input_identity=case, files=hashes, placement=result)
