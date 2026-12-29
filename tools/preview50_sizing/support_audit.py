"""Map Trial F revised beam ends to coincident frame and wall elements.

Run python -B -m tools.preview50_sizing.support_audit ../outputs <new folder>.
No solver or live queue access. Geometry is in m, local bar projections in mm.
The straight strip omits hooks, tie thickness, plate clearance, connectors and
development requirements. A shared node or free strip cannot establish transfer.
[REF tools/preview50_sizing/README.md]
"""

import csv
import gzip
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from itertools import accumulate
from pathlib import Path

from tools.preview50_queue import joint_review as joint
from tools.preview50_sizing.replay import REPORTS

# Read the frozen engine's template cover without importing the solver runtime.
_TEMPLATE = "5418870be3f862f00fc9f0ef7744338e7a3be17a737b4b20aabc77dc410dc967"


def _require(test, why):
    if not test:
        raise ValueError(why)


def _run(edges, start, direction):
    """Follow actual top-edge connectivity of the pier below, excluding lintels."""
    length, tags, seen = 0.0, [], set()
    while direction in edges.get(start, {}):
        _require(start not in seen, "Cycle in pier edges")
        seen.add(start)
        start, span, tag = edges[start][direction]
        _require(math.isfinite(span) and span > 0, "Invalid segment")
        length += span
        if tag not in tags:
            tags.append(tag)
    _require(tags, "No in-plane pier continuation from the beam end")
    return round(length, 6), " ".join(tags)


def _strip(bars, face, width, plates, cover):
    """Count main bars per face in the isolated in-plane web width projection."""
    n, d, layers = face
    low, high = max(plates) / 2 + d / 2, width / 2 - cover - d / 2
    _require(layers == 1 and 0 < low < high, "Unsupported face geometry")
    offsets = []
    for level in (min(t[1] for t in bars), max(t[1] for t in bars)):
        pts = sorted(abs(x) for x, z, dia in bars if z == level and dia == d)
        _require(level != 0 and len(pts) == n, "Missing main bars")
        offsets.append(pts)
    _require(offsets[0] == offsets[1], "Asymmetric faces")
    return dict(
        bars_per_face=n,
        dia_mm=d,
        min_offset_mm=low,
        max_offset_mm=high,
        in_plate=sum(x < low for x in pts),
        outside_cover=sum(x > high for x in pts),
        in_strip=sum(low <= x <= high for x in pts),
        abs_offsets_mm=" ".join(f"{x:.4f}" for x in pts),
    )


def _wall(shell, core, storey):
    props = shell["properties"]
    width = props["thickness"] * 1000
    plate = props["steel_plate_m"] * 1000
    _require(
        1 <= storey <= len(core["plate_schedule_mm"])
        and 0 < plate < width
        and plate
        == core["plate_by_object_mm"][shell["object"]]
        == core["plate_schedule_mm"][storey - 1],
        "Wall plate identity",
    )
    return width, plate


def _model(folder, target):
    cfg = (folder / "OpenSees_Complete_Model_Config_V118.json").read_bytes()
    _require(hashlib.sha256(cfg).hexdigest() == target["config"], "Config changed")
    with (folder / "OpenSees_Complete_Model_Data_V118.json").open("rb") as stream:
        header = stream.read(10 * 2**20)
        digest = hashlib.sha256(header)
        for block in iter(lambda: stream.read(512 * 1024), b""):
            digest.update(block)
    _require(digest.hexdigest() == target["model_sha256"], "Model changed")
    head, sep, _ = header.partition(b'  "gravity":')
    _require(sep, "Unrecognized model header")
    data = json.loads(head + b'"gravity":{}}')
    _require(data["config_sha256"] == target["config"], "Model config mismatch")
    return data, json.loads(cfg)


def _geometry(model, cfg, cage, projections):
    points = {int(k): v for k, v in model["nodes"].items()}
    levels = [0, *accumulate(cfg["storey_heights_mm"])]
    _require(len(levels) == 26 and levels[-1] == 99600, "Storey elevations")
    checks = defaultdict(list)
    for row in projections:
        checks[int(row["node"])].append(row)
    floors, columns, beams, wall, connectors = (defaultdict(list) for _ in range(5))
    edges = defaultdict(dict)
    for frame in model["frames"]:
        for n in set(frame["nodes"]) & checks.keys():
            if frame["category"] == "BEAM":
                beams[n].append(frame)
            elif frame["category"] == "COLUMN":
                columns[n].append(frame)
    for item in cfg["elastic_wall_edge_plan"]["connectors"]:
        for n in set(item["nodes"]) & checks.keys():
            connectors[n].append(item)
    core = cfg["core_trial"]
    lintels = set(core["beam_shell_objects"])
    _require(len(lintels) == 100, "Coupling object register")
    heights = {points[n][2] for n in checks}
    for panel in model["shells"]:
        ids = panel["nodes"]
        if panel["category"] == "FLOOR":
            for n in set(ids) & checks.keys():
                floors[n].append(panel["object"])
            continue
        if panel["category"] != "SHEAR WALL" or panel["object"] in lintels:
            continue
        top = max(points[n][2] for n in ids)
        for n in set(ids) & checks.keys():
            wall[n].append((panel, top == points[n][2]))
        if top not in heights:
            continue
        i, j = [n for n in ids if points[n][2] == top]
        for u, v in ((i, j), (j, i)):
            # Generated centres deviate by up to 5.1e-10 m in the transverse axis.
            # Use tolerance for direction only. Incidence always requires exact tags.
            (axis,) = [k for k in range(2) if abs(points[u][k] - points[v][k]) > 1.0e-8]
            delta = points[v][axis] - points[u][axis]
            key = axis, 1 if delta > 0 else -1
            _require(key not in edges[u], "Duplicate top edge")
            edges[u][key] = v, abs(delta), panel["object"]

    sections = {(r["beam"], r["zone"]): r for r in cage["beams"]}
    nodes, ends = [], []
    for n, rows in sorted(checks.items()):
        x, y, z = points[n]
        storey = levels.index(round(z * 1000))
        beam_ids = {f["object"] for f in beams[n]}
        below, above = [
            [f["object"] for f in columns[n] if f["nodes"][k] == n] for k in (1, 0)
        ]
        slopes = edges[n]
        kind = {0: "COLUMN", 2: "L_WALL", 3: "T_WALL"}[len(slopes)]
        is_wall = kind != "COLUMN"
        _require(floors[n] and bool(wall[n]) == is_wall, "Missing floor or wall")
        _require(
            len(below) == int(not is_wall)
            and len(above) == int(not is_wall and storey < 25),
            "Unexpected column incidence",
        )
        if is_wall:
            _require({k for k, sign in slopes} == {0, 1}, "Missing wall return")
        dims = {
            side: [_wall(p, core, storey + (not side)) for p, s in wall[n] if side == s]
            for side in (True, False)
        }
        if is_wall:
            _require(
                len(dims[True]) == len(slopes)
                and len(dims[False]) == len(slopes) * (storey < 25),
                "Wall continuation",
            )
        plates = [v for ds in dims.values() for _, v in ds]
        walls = [w for ds in dims.values() for w, _ in ds]
        _require(not is_wall or len(set(walls)) == 1, "Different web widths")
        node = dict(
            node=n,
            storey=storey,
            x_m=x,
            y_m=y,
            z_m=z,
            receiver=kind,
            column_below=" ".join(below),
            column_above=" ".join(above),
            beams=" ".join(sorted(beam_ids)),
            floor_cells=len(floors[n]),
            wall_below=" ".join(sorted({p["object"] for p, s in wall[n] if s})),
            wall_above=" ".join(sorted({p["object"] for p, s in wall[n] if not s})),
            plate_below_mm=max((v for _, v in dims[True]), default=""),
            plate_above_mm=max((v for _, v in dims[False]), default=""),
            edge_connector_tags=" ".join(sorted(str(i["tag"]) for i in connectors[n])),
            connector_kinds=" ".join(sorted(i["kind"] for i in connectors[n])),
            projected_pairs=sum(i["review"] == "Projected overlap" for i in rows),
            no_column_ends=sum(i["other"] == "No column below" for i in rows),
            status="HELD",
        )
        nodes.append(node)
        for r in rows:
            key = r["beam"], r["zone"]
            sec = sections[key]
            k = 0 if key[1] == "START" else -1
            f = model["frames"][sec["segments"][k]]
            _require(
                f["object"] == key[0]
                and f["nodes"][k] == n
                and f["category"] == "BEAM"
                and not f["release_i" if k == 0 else "release_j"]
                and math.isclose(f["physical_width_m"] * 1000, sec["width_mm"])
                and math.isclose(f["physical_depth_m"] * 1000, sec["depth_mm"]),
                "Beam endpoint changed",
            )
            if r["other"] == "Column below":
                _require(below == [r["object"]], "Column identity")
            elif r["other"] == "Crossing beam":
                tag, zone = r["object"].split()
                _require(
                    any(
                        t["object"] == tag
                        and t["nodes"][0 if zone == "START" else -1] == n
                        and t["basis"][0] != f["basis"][0]
                        for t in beams[n]
                    ),
                    "Missing crossing",
                )
            else:
                _require(
                    is_wall and sec["top"] == sec["bottom"],
                    "No-column end or cage mismatch",
                )
                axis = f["basis"][0].index(1)
                sign = -1 if k == 0 else 1
                run, tags = _run(edges, n, (axis, sign))
                bars = cage["beam_bar_centres_mm"]["_".join(key)]
                ends.append(
                    dict(
                        node=n,
                        storey=storey,
                        beam=key[0],
                        zone=key[1],
                        receiver=kind,
                        continuation=("+" if sign > 0 else "-") + "XY"[axis],
                        pier_run_m=run,
                        pier_objects=tags,
                        width_mm=walls[0],
                        plate_mm=max(plates),
                        template_cover_mm=40,
                        **_strip(bars, sec["top"], walls[0], plates, 40),
                        development="UNVERIFIED",
                        transverse_plate="REVIEW",
                    )
                )
    _require(len(nodes) == 54 and len(ends) == 26, "Coverage")
    return nodes, ends


def _audit(outputs):
    root = outputs / "Study33"
    private = root / "Cages"
    trial = root / "TrialF"
    template = (trial / "Engine/components/nbc105/reinforcement_design.py").read_bytes()
    _require(
        hashlib.sha256(template).hexdigest() == _TEMPLATE and b"WALL=40." in template,
        "Wall cover template changed",
    )
    rows, targets, changes, projections = joint._read_pinned(
        REPORTS / "REVIEW_33", private
    )
    joint._nodes(changes, projections)
    jobs = json.loads((root / "Matched/HeldManifest.json").read_bytes())["jobs"]
    sources = []
    common = None
    connector_tags = {}
    for name in sorted(targets):
        target = targets[name]
        raw = (private / name / "FrameSections.json.gz").read_bytes()
        (job,) = [
            j
            for j in jobs
            if j["layout"] == name and j["id"].endswith("_Gorkha_XY_ULS_1")
        ]
        joint._frame(job, rows[name], target, raw)
        geom = _geometry(
            *_model(trial / "Cases" / name, target),
            json.loads(gzip.decompress(raw)),
            projections,
        )
        # Connector tags depend on the number of elements in the layout.
        connector_tags[name] = {
            r["node"]: r.pop("edge_connector_tags") for r in geom[0]
        }
        proof = joint._digest(geom)
        _require(common is None or geom == common, f"{name} incidence differs")
        common = geom
        sources.append(
            dict(
                layout=name,
                model_sha256=target["model_sha256"],
                config_sha256=target["config"],
                frame_sha256=target["frame_sha256"],
                cover_template_sha256=_TEMPLATE,
                mapping_sha256=proof,
                connector_map_sha256=joint._digest(connector_tags[name]),
                nodes=len(geom[0]),
                wall_ends=len(geom[1]),
                status="HELD",
            )
        )
        print(name, len(geom[0]), len(geom[1]), proof[:12], flush=True)
    for row in common[0]:
        for name, mapping in connector_tags.items():
            row[name + "_edge_tags"] = mapping[row["node"]]
    return *common, sources


def _main():
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    output, dest = map(Path, sys.argv[1:])
    _require(not dest.exists(), "Destination exists")
    tables = _audit(output)
    dest.mkdir(parents=True)
    for name, rows in zip(("Nodes", "WallEnds", "Sources"), tables, strict=True):
        with (dest / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    _main()
