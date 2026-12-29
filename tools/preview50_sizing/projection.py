"""Offline straight-bar projections at the 54 Trial F nodes. No approval or solver.
[REF tools/preview50_sizing/README.md]
"""

import gzip
import json
import math
from copy import deepcopy
from types import SimpleNamespace

from .cages import _bars, _joint_screen
from .replay import ROOT, guard, read, require, save, sha
from .routing import PROFILES, variant


def strip(r):
    """Necessary single-layer packing limit ignoring links and transverse plate."""
    d = int(r["dia_mm"])
    width = (float(r["width_mm"]) - float(r["plate_mm"])) / 2 - float(
        r["template_cover_mm"]
    )
    gap = max(d, 25)
    require(width > 0 and d in (32, 40), "Strip inputs")
    return dict(
        r,
        strip_each_mm=width,
        max_one_layer=2 * int((width + gap) // (d + gap)),
        tail_12db_mm=12 * d,
        release="HELD",
    )


def route(section, axis, dense):
    """Trial offsets in mm. No bends or development inferred from node projections."""
    w, h = section[1:3]
    base = _bars(section)[0]
    require(w in (650, 900, 1250) and axis in (0, 1), "Unexpected beam")
    outer = 531 if dense else 486
    sides = {1250: (-352, 45, 220), 650: (-320, -60, 205)}
    bars = []
    for x, z, d in base:
        if w == 1250 and dense is not None and abs(x) > 500:
            x = math.copysign(outer, x)
        if w == 900 and x:
            x = math.copysign(315 if abs(x) > 250 else 195, x)
        if axis == 0 and d <= 20:
            z = sides[w][0 if z < 0 else 2 if z > 0 else 1]
        bars.append((x, z, math.pi * d**2 / 4))
    return _bars((*section[:4], bars, *section[5:]))


def project(data, a, nodes):
    from components.nonlinear_time_history import depth650_sections as dp
    from components.nbc105 import rc_section_design as rc

    pos = {tuple(k.split("_")): v for k, v in a["beam_bar_centres_mm"].items()}
    dense = {}
    for r in a["columns"]:
        node = data["frames"][r["segment"]]["nodes"][1]
        if node in nodes:
            offsets = {abs(p[0]) for p in r["section_bar_centres_mm"]}
            require(
                offsets in ({108, 396, 576}, {108, 396, 486, 576}), "Column coordinates"
            )
            dense[node] = 486 in offsets

    def selected(detail):
        for r in detail["beams"]:
            if r["zone"] == "MIDDLE":
                continue
            i = 0 if r["zone"] == "START" else -1
            frame = data["frames"][r["segments"][i]]
            node = frame["nodes"][i]
            if node in nodes:
                yield (r["beam"], r["zone"]), r, node, frame["basis"][0].index(1)

    keys = {k for k, *_ in selected(a)}
    require(
        len(nodes) == 54 and len(keys) == 130 and len(dense) == 36, "Joint inventory"
    )
    baseline = _joint_screen(data, a, pos, keys)
    require(len(baseline) == 214, "Baseline count")
    pairs = []
    paths = []
    for profile in PROFILES:
        detail = variant(SimpleNamespace(rc=rc), deepcopy(a), profile)
        moved = pos.copy()
        for key, r, node, axis in selected(detail):
            section = dp._beam(r, 25)
            pts, gap = route(section, axis, dense.get(node))
            moved[key] = pts
            paths.append(
                dict(
                    profile=profile,
                    node=node,
                    beam=key[0],
                    zone=key[1],
                    axis="XY"[axis],
                    width_mm=r["width_mm"],
                    depth_mm=r["depth_mm"],
                    min_section_gap_mm=gap,
                    local_x_z_d_mm=json.dumps(pts, separators=(",", ":")),
                    release="HELD",
                )
            )
        for old, new in zip(
            baseline, _joint_screen(data, detail, moved, keys), strict=True
        ):
            row = {k: new[k] for k in ("node", "beam", "zone", "other", "object")}
            require(all(old[k] == v for k, v in row.items()), "Different joint pair")
            pairs.append(
                dict(
                    profile=profile,
                    **row,
                    F_centre_mm=old["centre_gap_mm"],
                    F_flush_mm=old["top_flush_gap_mm"],
                    trial_centre_mm=new["centre_gap_mm"],
                    trial_flush_mm=new["top_flush_gap_mm"],
                    release="HELD",
                )
            )
    return pairs, paths


def main():
    guard()
    out = ROOT.parent / "outputs"
    st = out / "Study33"
    x = out / "Study36"
    nodes = {int(r["node"]) for r in read(x / "Supports/Nodes.csv")}
    sources = read(x / "Supports/Sources.csv")
    require([r["layout"] for r in sources] == [f"M{i}" for i in range(7)], "Sources")
    for i, r in enumerate(sources):
        layout = r["layout"]
        model = st / "TrialF/Cases" / layout / "OpenSees_Complete_Model_Data_V118.json"
        cage = st / "Cages" / layout / "FrameSections.json.gz"
        require(
            sha(model) == r["model_sha256"] and sha(cage) == r["frame_sha256"],
            "Source update",
        )
        a = json.loads(gzip.decompress(cage.read_bytes()))
        require(
            a["trial"] == "F" and a["layout"] == layout and a["approved"] is False,
            "Trial identity",
        )
        result = project(json.loads(model.read_bytes()), a, nodes)
        if not i:
            first = result
        require(first == result, "Projections differ across layouts")
        print(layout, len(result[0]), len(result[1]), flush=True)
    dest = x / "Paths"
    dest.mkdir(exist_ok=False)
    save(dest / "Pairs.csv", first[0])
    save(dest / "Paths.csv", first[1])
    save(dest / "Strip.csv", [strip(r) for r in read(x / "Supports/WallEnds.csv")])


if __name__ == "__main__":
    main()
