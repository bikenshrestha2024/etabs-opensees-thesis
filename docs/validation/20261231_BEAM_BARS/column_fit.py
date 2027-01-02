"""Do the straight beam bars pass between the column bars?

    python -B docs/validation/20261231_BEAM_BARS/column_fit.py

A beam bar can pass at any place where it stays clear of the column bars above and below the floor. Counts the layers of beam bars at the columns, those
that need bars moved sideways inside the column, and those for which one layer has no room at all. Writes Column_Fit.csv beside the bar tables of new runs (``member_details.BARS``).
[REF IS 456:2000 §26.3.2; README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import line_bars
from components.nbc105 import member_details as details


def layers():
    """One row for each layer of beam bars at a column."""
    out = []
    for m in details.members("M0", "Beam"):
        for end in ("START", "END"):
            blocks, s = line_bars.in_the_way(m, end), details.end_section(m, end)
            if not blocks:
                continue
            reach = max(abs(z) for _, z, _ in s["bars"]) - 100
            for face in (1, -1):
                row = [(v, d) for v, z, d in s["bars"] if face * z >= reach]
                bar = row[0][1]
                hits = sum(any(abs(v - c) < (size + bar) / 2 + line_bars.CLEAR - .1 for c, size in blocks) for v, _ in row)
                out.append(dict(beam=m["member"], storey=m["storey"], end=end, face="top" if face > 0 else "bottom", bars=f"{len(row)}Ø{bar:g}", room_for=line_bars.fitting(s["width_mm"], bar, blocks), bars_to_move=hits))
    return out


if __name__ == "__main__":
    rows = layers()
    with (details.BARS / "Column_Fit.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    short = [r for r in rows if r["room_for"] < int(r["bars"].split("Ø")[0])]
    print(len(rows), "layers,", sum(r["bars_to_move"] > 0 for r in rows), "with bars to move sideways,", len(short), "without room in one layer")
    print(collections.Counter((r["bars"], r["room_for"], r["storey"]) for r in short).most_common(12))
