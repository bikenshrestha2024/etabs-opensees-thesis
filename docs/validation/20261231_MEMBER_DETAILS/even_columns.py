"""Column bars as singles and pairs in the stirrup corners against the bars of the running models: bending with axial force in every load case.

    python -B docs/validation/20261231_MEMBER_DETAILS/even_columns.py <outputs folder> <result folder> [M0 M1 ...]

Give the layouts in several calls at once to save time. A call without a layout joins the seven results in Tables/Even_Columns.csv and counts the
beam bars that do not fit between the column bars.

Same saved forces and the same check as the final sizes. Only the places of the bars inside the column change. No earthquake run here.
[REF NBC105-2025 Annex A §4.2, printed p. 65; IS 456:2000 §38.1 and §39.6; README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
import check_trials as trials
from components.nbc105 import member_details as details
from components.shared.file_hashing import sha256_file


def even(cages):
    """The same cages with one bar or one pair in every stirrup corner."""
    drawn, out = {m["member"]: details.drawn_bars(details.sections()[m["start"]]) for m in details.members("M0", "Column")}, []
    for row in cages:
        bars = drawn[str(row["column"])]
        if sorted(d for *_, d in bars) != sorted(d for *_, d in row["section_bar_centres_mm"]):
            raise ValueError(f"Column {row['column']}: the drawing has other bars.")
        out.append(dict(row, section_bar_centres_mm=[list(b) for b in bars]))
    return out


def check(layout, outputs):
    from components.nbc105 import reinforcement_design as rd

    case = trials.cases(outputs)[f"T3_{layout}"]
    payload, sha = json.loads((case / trials.MODEL).read_bytes()), sha256_file(case / trials.MODEL)
    actions, place, _ = rd.gather(payload, sha, rd.design_folders(case, sha), frame_alone=case)
    cages = json.loads(gzip.decompress((outputs / trials.CAGES).read_bytes()))["columns"]
    now, then = trials.held_columns(payload, actions, place, cages), trials.held_columns(payload, actions, place, even(cages))
    return [dict(column=a["column"], storey=a["storey"], cage=a["cage"], grouped=a["use"], even=b["use"], case=b["case"]) for a, b in zip(now, then)]


def table(target):
    """The largest use of every column in the seven layouts, with the bars of the running models (grouped) and with singles and pairs (even)."""
    held = {}
    for k in range(7):
        for r in json.loads((target / f"M{k}.json").read_text(encoding="utf-8")):
            row = held.setdefault(r["column"], dict(column=r["column"], storey=r["storey"], cage=r["cage"], grouped=0., even=0., largest_rise=0.))
            row.update(grouped=max(row["grouped"], r["grouped"]), even=max(row["even"], r["even"]), largest_rise=max(row["largest_rise"], r["even"] / r["grouped"] - 1))
    return sorted(held.values(), key=lambda r: (r["storey"], r["column"]))


def fitting(width, bar, blocks, clear, edge=41.):
    """Bars of one layer that fit between the column bars, with the code gap to each other and ``clear`` to a column bar."""
    at, count, step = edge + bar / 2 - width / 2, 0, bar + max(25., bar)
    while at <= width / 2 - edge - bar / 2 + 1e-6:
        stop = [v + (size + bar) / 2 + clear for v, size in blocks if abs(at - v) < (size + bar) / 2 + clear - 1e-6]
        if stop:
            at = max(stop)
        else:
            at, count = at + step, count + 1
    return count


def tight_layers(place, clear=5.):
    """Number of beam bar layers at a column, and of those that do not fit in one layer between the bars of the columns above and below."""
    sections, columns = details.sections(), {}
    for m in details.members("M0", "Column"):
        s = sections[m["start"]]
        columns[round(m["x1_m"], 2), round(m["y1_m"], 2), m["storey"]] = [(v, max(d for *_, d in s["bars"])) for v in sorted({round(b[0], 1) for b in place(s)})]
    total = tight = 0
    for m in details.members("M0", "Beam"):
        for k, end in (("1", "START"), ("2", "END")):
            x, y = round(m[f"x{k}_m"], 2), round(m[f"y{k}_m"], 2)
            blocks = [b for storey in (m["storey"], m["storey"] + 1) for b in columns.get((x, y, storey), ())]
            if not blocks:
                continue
            s = details.end_section(m, end)
            reach = max(abs(z) for _, z, _ in s["bars"]) - 100
            for (_, bar), count in collections.Counter((round(z), d) for _, z, d in s["bars"] if abs(z) >= reach).items():
                total, tight = total + 1, tight + (fitting(s["width_mm"], bar, blocks, clear) < count)
    return total, tight


if __name__ == "__main__":
    outputs, target = Path(sys.argv[1]), Path(sys.argv[2])
    if not sys.argv[3:]:
        found = table(target)
        with (HERE / "Tables/Even_Columns.csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, list(found[0]))
            writer.writeheader()
            writer.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in found)
        print(len(found), "columns, largest use", *(f"{k} {max(r[k] for r in found):.3f}" for k in ("grouped", "even")), f"largest rise {max(r['largest_rise'] for r in found):.3f}")
        for name, place in (("grouped", lambda s: s["bars"]), ("even", details.drawn_bars)):
            print(name, "beam bar layers that do not fit, 5 mm clear: {1} of {0}".format(*tight_layers(place)), "touching: {1} of {0}".format(*tight_layers(place, 0.)))
    for layout in sys.argv[3:]:
        rows = check(layout, outputs)
        (target / f"{layout}.json").write_text(json.dumps(rows), encoding="utf-8")
        for cage in sorted({r["cage"] for r in rows}):
            own = [r for r in rows if r["cage"] == cage]
            print(layout, cage, len(own), *(f"{k} {max(r[k] for r in own):.3f}" for k in ("grouped", "even")), "over 1:", sum(r["even"] > 1 for r in own), flush=True)
