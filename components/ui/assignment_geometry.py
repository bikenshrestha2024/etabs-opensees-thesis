"""Compact, read-only Depth650 drawing data shared by Studio and coordination exports.

[REF docs/source/components/ui/assignment_geometry.py.md]
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

REVIEW = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_27")
DRAWING = Path(__file__).with_suffix(".json")
DRAWING_SHA256 = "d05bfe9eccdb75372935052cf8fcf3c6e73511f312829873bb631de853de5d0c"
LEVELS = tuple(3.8 if i in (13, 25) else 4.0 for i in range(1, 26))


def _check(ok, reason):
    if not ok:
        raise ValueError(f"Assignment drawing unavailable. {reason}")


def _tables(review):
    tables, hashes = {}, {}
    for key in ("Manifest", "SectionDetail", "LayoutDevices"):
        text = (review / f"{key}.csv").read_text(encoding="utf-8-sig")
        tables[key] = list(csv.DictReader(io.StringIO(text)))
        hashes[key] = hashlib.sha256(text.encode()).hexdigest()
    return tables, hashes


def read_snapshot(cases_root=None):
    """Read the paired review files without accessing a runner. [REF docs/source/components/ui/assignment_geometry.py.md]"""
    drawing = DRAWING.read_bytes().strip()
    _check(hashlib.sha256(drawing).hexdigest() == DRAWING_SHA256, "Unexpected drawing digest.")
    data = json.loads(drawing)
    root = Path(cases_root) if cases_root else None
    review = root / REVIEW if root and (root / REVIEW).is_dir() else DRAWING.parents[2] / REVIEW
    tables, hashes = _tables(review)
    _check(hashes == data["hashes"], "The section register differs from the drawing. Refresh both together.")
    data["sections"] = tables["SectionDetail"]
    _check(len(data["sections"]) == len(data["indices"]) == 2553, "Incomplete section index.")
    return data


def _verified(path, sha):
    with path.open("rb") as f:
        _check(hashlib.file_digest(f, "sha256").hexdigest() == sha, f"Unexpected SHA-256 on {path.name}.")
    return path


def _xyz(point):
    return [round(float(v), 7) for v in point]


def _cages(base, trial, rows):
    from components.nonlinear_time_history.depth650_sections import _beam

    lookup, indices = {}, []
    for source in (base, trial):
        _check(source["cover_mm"] == {"BEAM": 25, "COLUMN": 40, "WALL": 40}, "Unrecognized cover.")
    for source in (base, trial):
        members = {}
        for r in source["beams"]:
            bars = _beam(r, 25)[4]
            members["Beam", str(r["beam"]), r["zone"]] = [(x, y, math.sqrt(4 * a / math.pi)) for x, y, a in bars]
        for r in source["columns"]:
            members["Column", str(r["column"]), ""] = r["section_bar_centres_mm"]
        layer = []
        for row in rows:
            key = row["component"], row["object_id"], row["zone"]
            if key[0] in ("Beam", "Column"):
                coords = tuple(tuple(_xyz(p)) for p in members.pop(key))
                layer.append(lookup.setdefault(coords, len(lookup)))
            else:
                layer.append(None)
        _check(not members, "Unmatched beam or column.")
        indices.append(layer)
    return {"bars": list(lookup), "indices": list(zip(*indices, strict=True))}


def _panels(part):
    """Match reinforcement pier identifiers by the actual lower cut and wall line."""
    box = part.bodies[0]
    x, y, z = _xyz(box.centre)
    dx, dy, dz = _xyz(box.size)
    lo, hi = z - dz / 2, z + dz / 2
    if part.kind == "COUPLING":
        key = f"X{y:g}_Z{lo:g}_gap{x - dx / 2:g}-{x + dx / 2:g}"
    elif part.kind == "PLATE":
        if dx > dy:
            key = f"X{y:g}_Z{lo:g}-{hi - 1.5:g}_X{x - dx / 2:g}-{x + dx / 2:g}"
            dy = 0.6
        else:
            key = f"Y{x:g}_Z{lo:g}-{hi:g}_X{y - dy / 2:g}-{y + dy / 2:g}"
            dx = 0.6
    else:
        key = part.source
    return {
        "kind": "WALL" if part.kind == "PLATE" else part.kind,
        "object_id": key,
        "source": part.source,
        "storey": part.level,
        "centre": [x, y, z],
        "size": [dx, dy, dz],
    }


def _model(root, sha, config, devices, trial):
    from components.ui.r90_revit import members

    model = _verified(root / "OpenSees_Complete_Model_Data_V118.json", sha)
    with model.open("rb") as f:
        head, separator, _ = f.read(12 * 1024 * 1024).replace(b"\r\n", b"\n").partition(b',\n  "gravity": {')
    _check(separator, "Missing geometry prefix.")
    payload = json.loads(head + b"}")
    _check(payload["config_sha256"] == config, "Unmatched model and configuration.")
    case = SimpleNamespace(root=root, model_sha256=sha, payload=payload)
    # Read each plated pier's gross envelope. Plate thickness comes from each floor's verified schedule.
    frames, panels, legs = [], [], []
    hosts = {str(r["object"]): r for r in payload["frames"] if r["category"] == "BRACE"}
    nodes = payload["nodes"]
    fvd = {str(d["source_frame"]): d for d in devices}
    shells = {str(s["object"]): s["properties"] for s in payload["shells"] if s["category"] == "SHEAR WALL"}
    for part in members(case, layout={"legs": len(fvd)}, plate=0.036, storey_height_m=LEVELS):
        if part.kind == "WALL":
            continue
        if part.kind not in ("BRACE", "FVD"):
            row = _panels(part)
            if part.kind == "PLATE":
                expected = ([55, 55, 45, 45] + 21 * [36])[part.level - 1] if trial else 36
                for oid in part.source.split("/"):
                    p = shells[oid]
                    _check(
                        p["thickness"] == 0.6 and math.isclose(1000 * p["steel_plate_m"], expected),
                        f"Unexpected shell {oid} thickness.",
                    )
            (frames if part.kind in ("BEAM", "COLUMN") else panels).append(row)
            continue
        frame = hosts.pop(part.source)
        ends = sorted([_xyz(nodes[str(i)]) for i in frame["nodes"]], key=lambda v: v[2])
        info = {"object_id": part.source, "storey": part.level}
        if part.kind == "FVD":
            d = fvd.pop(part.source)
            a, b = [_xyz(nodes[str(d[k])]) for k in ("node_i", "node_j")]
            _check(
                a in ends
                and b not in ends
                and math.dist(_xyz(part.bodies[0].centre), [(x + y) / 2 for x, y in zip(a, b)]) < 1e-6,
                "FVD work point differs from review.",
            )
            info.update(kind="FVD", host=ends, tag=d["tag"], bay=d["bay"], **d["parameters"])
        else:
            a, b = ends
            _check(frame["properties"]["section"] == "406.4*20 CHS", "Unexpected steel section.")
            info.update(kind="CHS", section="406.4 × 20 mm")
        _check(math.isclose(math.dist(a, b), math.hypot(3, 3.8)), "Unexpected inverted-V leg length.")
        legs.append(dict(info, a=a, b=b))
    _check(not hosts and not fvd, "Unmatched brace or device.")
    key = lambda row: (row["kind"], row["object_id"])
    return sorted(frames, key=key), sorted(panels, key=key), sorted(legs, key=key)


def build_snapshot(outputs, review):
    """Check both generations of all layouts and reduce repeated coordinates. [REF docs/source/components/ui/assignment_geometry.py.md]"""
    tables, hashes = _tables(review)
    result = {"hashes": hashes, "layouts": {}}
    rows = tables["SectionDetail"]
    for record in tables["Manifest"]:
        name = record["layout"]
        case = outputs / "Depth650_4000/Cases" / name
        alt = outputs / "Taper17/Cases" / name
        run = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / record["source_run"]
        inputs = json.loads(_verified(run / "Inputs.json", record["inputs_sha256"]).read_bytes())
        _check(inputs["plan"]["host_policy"] == "REPLACE", "Only replacement cases are supported.")
        base = json.loads(_verified(run / "Reinforcement_Design.json", record["design_sha256"]).read_bytes())
        with gzip.open(
            _verified(outputs / "Cage17" / name / "CandidateSections.json.gz", record["trial_cages_sha256"])
        ) as f:
            trial = json.load(f)
        parts = _model(case, record["model_sha256"], record["config_sha256"], inputs["devices"], False)
        _check(
            parts
            == _model(alt, record["trial_model_sha256"], record["trial_config_sha256"], inputs["devices"], True),
            f"{name} trial geometry changed.",
        )
        frames, panels, legs = parts
        common = dict(frames=frames, panels=panels, **_cages(base, trial, rows))
        for key, value in common.items():
            _check(result.setdefault(key, value) == value, f"{key} differs in {name}.")
        for d in (row for row in tables["LayoutDevices"] if row["layout"] == name):
            counts = Counter(x["kind"] for x in legs if x["storey"] == int(d["storey"]))
            _check(all(counts[k] == int(d[k + "_legs"]) for k in ("CHS", "FVD")), "Unexpected number of legs.")
        result["layouts"][name] = dict(record, legs=legs)
    names = {"BEAM": "Beam", "COLUMN": "Column", "WALL": "Shear wall", "COUPLING": "Coupling beam"}
    matched = {(names[p["kind"]], p["object_id"], p["storey"]) for p in frames + panels if p["kind"] in names}
    expected = {(r["component"], r["object_id"], int(r["storey"])) for r in rows}
    _check(matched == expected, f"Unmatched members {sorted(matched ^ expected)[:4]}.")
    _check(len(result["layouts"]) == 7, "Seven layouts required.")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    snapshot = build_snapshot(args.outputs, DRAWING.parents[2] / REVIEW)
    args.destination.write_text(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
    )
