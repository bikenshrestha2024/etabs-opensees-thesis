"""Bind paired exterior brace positions to the selected export without editing it.

[REF docs/source/components/sections/fvd_placement.py.md]
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
from components.shared.file_hashing import sha256_file
from components.shared.response_recorders import frame_solver_tag_catalog


def read_pairs(path):
    """Read the placement worksheet as data, retaining cell addresses.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        sheet = book.worksheets[0]
        if str(sheet["B2"].value).strip().lower() != "opensees tag":
            raise ValueError("Expected OpenSees Tag in B2")
        rows, seen, bay = [], set(), None
        for i, (_, raw, _, label) in enumerate(sheet.iter_rows(min_row=3, max_col=4, values_only=True), 3):
            if raw is None and label is None:
                continue
            if label is not None:
                bay = re.sub(r"\s+", "", str(label)).upper()
            if not bay or not re.fullmatch(r"(?:\d-[A-Z]{2}|[A-Z]-\d{2})", bay):
                raise ValueError(f"Invalid bay at D{i}")
            if type(raw) is not int or not 13000 < raw < 14000 or raw in seen:
                raise ValueError(f"Invalid or duplicate Storey 13 export tag at B{i}")
            seen.add(raw)
            rows.append(dict(cell=f"{sheet.title}!B{i}", bay=bay, axis="X" if bay[0].isdigit() else "Y",
                             export_tag=raw, cap_bay=bay))
    finally:
        book.close()
    counts = Counter(r["bay"] for r in rows)
    if len(counts) != 10 or set(counts.values()) != {2} or sum(r["axis"] == "X" for r in rows) != 8:
        raise ValueError("Expected two diagonals in each of four X and six Y bays")
    return rows


def chord_key(points):
    """Lower-to-upper plan chord. Preserve the diagonal's slope when lifting to the cap.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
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
    model = json.loads(data_path.read_bytes())
    case = verify_expected_outrigger_storeys(input_identity(model), [13])
    if case["cap_truss_storeys"] != [25] or case["n_storeys"] != 25:
        raise ValueError("Expected a 25-storey model with a Storey 25 cap")
    if model.get("config_sha256") != sha256_file(folder / "OpenSees_Complete_Model_Config_V118.json"):
        raise ValueError("Stale model/config pair")
    source = json.loads(source_path.read_bytes())
    coords = {n["opensees_node_tag"]: n["coordinates_m"] for n in source["node_map"]}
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
                any(abs(x-y) > 1e-6 for x, y in zip(model["nodes"][str(n)], coords[n])) for n in nodes):
            raise ValueError(f"Source node mismatch for {tag}")
        record = dict(export_tag=tag, object=obj, solver_tag=frame["solver_tag"], nodes=nodes, chord=key)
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
    if len({r[level]["solver_tag"] for r in result for level in ("storey13", "cap25")}) != 40:
        raise ValueError("Expected 40 different solver positions")
    if any(sha256_file(folder / k) != v for k, v in hashes.items()):
        raise ValueError("Source files changed during placement review")
    return dict(status="GEOMETRY_ONLY_INACTIVE", input_identity=case, files=hashes, placement=result)


def require_active_layout(path, folder, model):
    """Verify the already approved devices at both levels. Never create or enable assignments.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    from components.nonlinear_time_history.device_recording import active_device_catalog
    before = sha256_file(path)
    binding = bind_pairs(read_pairs(path), folder)
    if before != sha256_file(path):
        raise ValueError("Placement changed during checks")
    expected = sorted(r[level]["solver_tag"] for r in binding["placement"] for level in ("storey13", "cap25"))
    actual = sorted(d["tag"] for d in active_device_catalog(folder, model["frames"], validate=True)
                    if d["kind"] == "FVD")
    if actual != expected:
        raise ValueError("Require all 40 reviewed and active Storey 13 and cap FVD positions. "
                         "A placement workbook cannot activate devices.")
    return dict(solver_tags=expected, workbook_sha256=before, source_sha256=binding["files"])
