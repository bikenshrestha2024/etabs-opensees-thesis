"""Straight beam bars at one level for each beam line, and what the levels of storeys 12 to 25 cost.

    python -B docs/validation/20261231_MEMBER_DETAILS/bar_levels.py <folder with M0 to M6 of check_trials.py>

In the column the bars of two beams cannot cross at one height. The beams along X touch the stirrup. Those along Y run straight under them, at one level
from the first to the last column of their line. The bending use of the saved checks grows by the lost moment strength, the hoop use by the lost
effective depth. Writes the zones whose bars leave the level of the running models in Tables/Bar_Levels.csv. No solver runs here.
[REF NBC105-2025 Annex A §4.1.2, printed pp. 60–61; IS 456:2000 §38.1 and §40; README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from components.nbc105 import member_details as details, rc_section_design as rc


def saved_use(folder):
    """Largest bending and hoop use of every beam zone in the seven layouts."""
    use = collections.defaultdict(lambda: [0., 0., ""])
    for k in range(7):
        for row in json.loads((folder / f"M{k}/T3_M{k}_AISC.json").read_bytes())["beams_present_bars"]:
            held = use[row["beam"], row["zone"]]
            if row["bending_use"] > held[0]:
                held[0], held[2] = row["bending_use"], f"M{k}"
            held[1] = max(held[1], row["hoop_use"])
    return use


def strength(section, down):
    """Bending strength with the top and with the bottom in tension, with the top and bottom bars ``down`` mm nearer to the middle."""
    half, reach = section["depth_mm"] / 2, max(abs(z) for _, z, _ in section["bars"]) - 100
    bars = [(z - (down[0] if z >= reach else -down[1] if z <= -reach else 0.), math.pi * d * d / 4) for _, z, d in section["bars"]]
    return [float(rc.moment_capacity(rc.interaction(section["width_mm"], 2 * half, [(half + k * z, a) for z, a in bars], details.CUBE, details.BAR_FY), 0.)) for k in (1, -1)]


def rows(folder):
    """One row for each beam zone whose bars have to leave the level of the running models. [REF README.md beside this file]"""
    use, known, out = saved_use(folder), {}, []
    for m in details.members("M0", "Beam"):
        level = details.beam_level(m)
        for zone in (z for z in details.ZONES if m[z.lower()]):
            section = details.sections()[m[zone.lower()]]
            held = details.lower_mm(section)
            down = tuple(round(a - b, 1) for a, b in zip(level, held))
            if not any(down):
                continue
            key = m[zone.lower()], down
            if key not in known:
                known[key] = max(a / b for a, b in zip(strength(section, (0., 0.)), strength(section, down)))
            reach = section["depth_mm"] - min((near + far) / 2 for face in (1, -1) for near, far in details.layers(section, face))
            bending, hoops, layout = use[m["member"], zone]
            out.append(dict(storey=m["storey"], beam=m["member"], zone=zone, along=details.runs_along(m), layout=layout, model_top_mm=held[0], model_bottom_mm=held[1], top_mm=level[0], bottom_mm=level[1],
                            bending_now=bending, bending_then=bending * known[key], hoops_now=hoops, hoops_then=hoops * reach / (reach - max(down))))
    return out


if __name__ == "__main__":
    found = rows(Path(sys.argv[1]))
    with (HERE / "Tables/Bar_Levels.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(found[0]))
        writer.writeheader()
        writer.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in found)
    for storey in sorted({r["storey"] for r in found}):
        own = [r for r in found if r["storey"] == storey]
        print(storey, len(own), "zones, up to", max(max(r["top_mm"], r["bottom_mm"]) for r in own), "mm", *(f"{k} {max(r[k] for r in own):.3f}" for k in ("bending_now", "bending_then", "hoops_now", "hoops_then")))
    print("over 1:", [(r["storey"], r["beam"], r["zone"], round(r["bending_then"], 3), round(r["hoops_then"], 3)) for r in found if max(r["bending_then"], r["hoops_then"]) > 1])
