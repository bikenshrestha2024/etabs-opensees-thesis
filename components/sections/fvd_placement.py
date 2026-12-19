"""Bind paired exterior brace positions to the selected export without editing it.

[REF docs/source/components/sections/fvd_placement.py.md]
"""
from collections import defaultdict
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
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


def _brace_records(model, source, levels):
    coords = {n["opensees_node_tag"]: n["coordinates_m"] for n in source["node_map"]}
    if len(coords) != len(source["node_map"]):
        raise ValueError("Duplicate source node tag")
    segments = defaultdict(list)
    for frame in frame_solver_tag_catalog(model["frames"]):
        if frame["category"] == "BRACE":
            segments[frame["source_object"]].append(frame)
    export_tags = set()
    for item in source["elements"]:
        if item["category"] != "BRACE":
            continue
        storey = item["storey_number"]
        if storey not in levels:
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
        yield storey, dict(export_tag=tag, object=obj, solver_tag=frame["solver_tag"], nodes=nodes, chord=key,
                           length_mm=1000*math.dist(*(model["nodes"][str(n)] for n in nodes)))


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
    by_tag, caps = defaultdict(list), defaultdict(list)
    for storey, record in _brace_records(model, source, (13, 25)):
        key, tag = record["chord"], record["export_tag"]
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


def _layout_members(folder, config, layout, template):
    # Resolve against the actual assembled segments, even when template tags look valid.
    level, = layout["storeys"]
    model = json.loads((folder / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    source = json.loads((folder / "OpenSees_Element_Connectivity.json").read_bytes())
    if model["config_sha256"] != sha256_file(folder / "OpenSees_Complete_Model_Config_V118.json"):
        raise ValueError("Stale model/config pair")
    levels = (level, 25) if layout["cap"] else (level,)
    allowed = {"CO"}
    if layout["belt"]:
        allowed.add("BT")
    if layout["cap"]:
        allowed.add("CT")
    roles = config["display_member_roles"]
    braces = [f for f in model["frames"] if f["category"] == "BRACE"]
    if (any(not f.get("hinged_brace") for f in braces)
            or {roles.get(str(f["object"])) for f in braces} != allowed):
        raise ValueError("Brace roles or releases disagree with the selected layout.")
    if {r["bay"] for r in template[:20]} != set(LEGACY_TAYLOR_BAYS.values()):
        raise ValueError("Expected the ten named Taylor grid bays.")
    by_chord = defaultdict(list)
    for storey, member in _brace_records(model, source, levels):
        by_chord[storey, member["chord"]].append(member)
    if sum(map(len, by_chord.values())) != len(braces) or sum(
            roles[str(f["object"])] == "CO" for f in braces) != 20:
        raise ValueError("Incomplete or extra outrigger diagonals in the assembled layout.")
    result = []
    for index, row in enumerate(template[:20*len(levels)]):
        storey = levels[index // 20]
        bay, chord = row["bay"], row["chord"]
        if set(chord) != _grid_ends(bay):
            raise ValueError("The Taylor template does not match the source grid.")
        if row["axis"] == "X":
            grid, span = bay.split("-")
            # Translate both ends equally so each diagonal keeps its lower-to-upper slope.
            dest = {"AB": "BC", "GH": "FG"}[span]
            dx = _GRID_X[dest[0]] - _GRID_X[span[0]]
            bay = f"{grid}-{dest}"
            chord = tuple((x + dx, y) for x, y in chord)
        matches = by_chord[storey, chord]
        role = "CT" if storey == 25 else "CO"
        if len(matches) != 1 or roles.get(matches[0]["object"]) != role:
            raise ValueError(f"Missing, ambiguous or wrong-role diagonal in {bay}.")
        member = matches[0]
        if storey == row["level"] and bay == row["bay"] and (member["object"], member["nodes"]) != (row["object"], row["nodes"]):
            raise ValueError(f"Retained source brace identity changed in {bay}.")
        result.append(dict(**member, level=storey, axis=row["axis"], bay=bay,
                           workbook_bay=row["bay"], workbook_source_frame=row["object"]))
    return result


def bind_schedule(rows, folder, *, layout_trial=False):
    """Resolve the full workbook first, then bind a research layout to its own tags.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    folder = Path(folder)
    if [row["level"] for row in rows] != [13]*20 + [25]*20:
        raise ValueError("Expected 20 Storey 13 and 20 cap rows in schedule order")
    config = json.loads((folder / "OpenSees_Complete_Model_Config_V118.json").read_bytes())
    layout = config.get("outrigger_layout")
    single = bool(layout and layout["variant"] in ("M2", "M4"))
    reference = folder
    if layout:
        belt = layout["variant"] != "M2"
        if (layout["variant"] not in ("M2", "M4", "M6") or not layout["damped"]
                or layout["belt"] != belt or layout["cap"] != (not single)
                or len(layout["storeys"]) != 1 or layout["belt_storeys"] != (layout["storeys"] if belt else [])):
            raise ValueError("Choose a verified damped M2, M4 or M6 layout for Taylor devices.")
    if single and not layout_trial:
        raise ValueError("The single-level layout requires a research trial. Two-level activation is separate.")
    # Re-meshing splits beams and can renumber all later frame tags. Validate
    # the workbook on its source before matching the new diagonals by chord.
    if single or (layout and config.get("regular_grid_m") is not None):
        reference = require_unlinked_export_path(Path(layout["source_export"]))
        for name in ("OpenSees_Complete_Model_Config_V118.json", "OpenSees_Complete_Model_Data_V118.json",
                     "OpenSees_Element_Connectivity.json"):
            if sha256_file(require_unlinked_export_path(reference / name)) != layout["source_sha256"].get(name):
                raise ValueError("The original Taylor placement source changed.")
    binding = bind_pairs(rows[:20], reference)
    locations = []
    for i, row in enumerate(rows):
        pair = binding["placement"][i % 20]
        member = pair["storey13" if i < 20 else "cap25"]
        if (any(row.get(key) != pair.get(key) for key in ("bay", "axis", "pair"))
                or any(row[key] not in (None, member[key]) for key in ("export_tag", "solver_tag"))):
            raise ValueError(f"Taylor placement mismatch at {row['cell']}")
        locations.append(dict(**member, level=row["level"], axis=row["axis"], bay=row["bay"]))
    if layout:
        locations = _layout_members(folder, config, layout, locations)
        if layout["cap"] and any(a["chord"] != b["chord"] for a, b in zip(
                locations[:20], locations[20:], strict=True)):
            raise ValueError("Cap links must align with their outrigger diagonals.")
        for start in range(0, len(locations), 20):
            group = locations[start:start+20]
            if (sum(m["axis"] == "X" for m in group) != 8 or sum(m["axis"] == "Y" for m in group) != 12
                    or len({m["chord"] for m in group}) != 20):
                raise ValueError("Expected eight X and twelve Y links per damped level.")
    if any(len({m[key] for m in locations}) != len(locations) for key in ("solver_tag", "export_tag", "object")):
        raise ValueError("Duplicate Taylor assignment in the selected layout.")
    return locations
