"""Two changes of the bar tables, the same in M0 to M6. All sizes stay.

    python -B docs/validation/20270102_PAIR_BARS/pair_bars.py

1. Walls along X: a second bar beside each of the first seven vertical bars, counted from both ends of every pier, on both faces. It has the size of the
   web bars. At a door these are the vertical bars that the door cuts, half on each side. The outer wall ends get the same bars.
2. Four beams along Y above the steel braces of storey 13: 8Ø36 at the top and the bottom instead of 8Ø32, and side bars Ø20 instead of Ø28.

The second bar stands beside the first along the wall, not behind it, so the cages of the coupling beam diagonals keep their room.
Writes Tables from the tables of 31 December 2026. Runs before this change keep their own tables.
[REF NBC105-2025 Annex A §5.3(4), printed p. 78, and §5.6(2), printed p. 79; IS 456:2000 §26.3.2; README.md beside this file]
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2])]
BEFORE = HERE.parent / "20261231_BEAM_BARS/Tables"
PAIRS = 7                                       # second bars on each face, counted from each end of a pier. A 2 m door cuts 13 bars of each face
BEAMS = "287", "295", "321", "331"              # storey 13, along Y at X = 6 and 18 m, above the steel braces of M1 and M3 to M6
FACE_MM, SIDE_MM = 36., 20.
area = lambda d: math.pi * d * d / 4


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def wall(row):
    """One pier with the second bars in its steel ratios. ``end_bars`` and ``web_bars`` keep the first bars."""
    if not row["pier"].startswith("X"):
        return dict(row)
    size, zone, thick = row["web_bars"][0], row["end_zone_mm"], row["thickness_mm"]
    inside = min(PAIRS, int(row["end_bars"][0]) // 2)
    middle = PAIRS - inside
    return dict(row, pair_bars=[PAIRS, size], end_ratio=row["end_ratio"] + 2 * inside * area(size) / (thick * zone),
                web_ratio=row["web_ratio"] + 4 * middle * area(size) / (thick * (row["length_mm"] - 2 * zone)))


def beam(row):
    """One section of the four beams with every bar at the place of the drawing."""
    lines = _module("line_bars", HERE.parent / "20261231_BEAM_BARS/line_bars.py")
    line = next(r for r in _rows(BEFORE / "Lines.csv") if r["beams"] in BEAMS)
    bars, depth = json.loads(row["fibres_y_z_mm_area_mm2"]), float(row["depth_mm"])
    reach = max(abs(z) for _, z, _ in bars) - 100.
    count = sum(z > reach for _, z, _ in bars)
    thin = dict(row, fibres_y_z_mm_area_mm2=json.dumps([(y, z, a if abs(z) >= reach else area(SIDE_MM)) for y, z, a in bars]))
    down = float(line["top_level_mm"]), float(line["bottom_level_mm"])
    return lines.cage(thin, int(row["legs_y"]), float(row["link_mm"]), float(row["pitch_mm"]), (count, FACE_MM), (count, FACE_MM), down)


def write(target):
    """The three tables and their digest."""
    frames = _module("frame40", HERE.parent / "20261229_REVIEW40/Frames/frame40.py")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    held, places = {r["id"]: r for r in _rows(BEFORE / "Sections.csv")}, _rows(BEFORE / "Map.csv")
    for p in places:
        if p["kind"] == "BEAM" and p["member"] in BEAMS:
            section = beam(held[p["matched_id"]])
            code = frames.ident(frames.signature(section))[:16]
            held.setdefault(code, {k: str(v) for k, v in frames.row_record(code, section).items()})
            p.update(matched_id=code, source="PAIR_BARS")
    used = {p["matched_id"] for p in places}
    for name, table in (("Sections.csv", [r for k, r in held.items() if k in used]), ("Map.csv", places)):
        with (target / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    ends = {p["member"]: next(held[q["matched_id"]] for q in places if q["kind"] == "BEAM" and q["member"] == p["member"]) for p in places if p["member"] in BEAMS and p["kind"] == "BEAM"}
    lines = [dict(r, top=(text := f"{sum(z > 0 and a > 900 for _, z, a in json.loads(ends[r['beams']]['fibres_y_z_mm_area_mm2']))}Ø{FACE_MM:g}"), bottom=text) if r["beams"] in BEAMS else r
             for r in _rows(BEFORE / "Lines.csv")]
    with (target / "Lines.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(lines[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(lines)
    table = json.loads((BEFORE / "WallAndHeader.json").read_bytes())
    table["walls"] = [wall(w) for w in table["walls"]]
    (target / "WallAndHeader.json").write_text(json.dumps(table, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="")
    digest = {n: hashlib.sha256((target / n).read_bytes()).hexdigest() for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}
    (target / "Digest.json").write_text(json.dumps(digest, sort_keys=True) + "\n", "utf8", newline="")
    return table


if __name__ == "__main__":
    write(HERE / "Tables")
