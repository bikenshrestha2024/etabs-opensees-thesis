"""Six hoop legs instead of four in the storey 13 beams above the braces. Size, bar, spacing and all other cages stay.

    python -B docs/validation/20261231_SIX_LEGS/six_legs.py <outputs folder> <bar tables> <member check of T3_M5> <new table folder>

One rule for M0 to M6, so the layouts keep one common set of bars. No building is solved here.
[REF NBC105-2025 Annex A 4.1.3, printed pp. 61-64; IS 456:2000 40.4 and 41.4; README.md beside this file]
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "20261230_OUTRIGGER_BEAMS"), str(HERE.parents[2])]
LEGS, LEVEL_M = 6, 51.8                                  # top of storey 13, the outrigger floor


def receivers(design):
    """The beams of storey 13 that carry a brace pair. ``design`` is the member check of M5, which has braces at every place that any layout uses."""
    level = {r["beam"]: r["z_m"] for r in design["beams"]}
    return {beam for beam in design["clear_spans_m"] if abs(level[beam] - LEVEL_M) < .01}


def hoops(places, held, beams):
    """{(beam, zone): (hoop bar, legs, spacing)}. Each leg must hold a bar of the outer layer at the top and at the bottom."""
    out = {}
    for place in (p for p in places if p["kind"] == "BEAM" and p["member"] in beams):
        cage = held[place["matched_id"]]
        level = [bar[1] for bar in json.loads(cage["fibres_y_z_mm_area_mm2"])]
        fewest = min(sum(abs(z - edge) < 1 for z in level) for edge in (max(level), min(level)))
        if fewest < LEGS:
            raise ValueError(f"Beam {place['member']} {place['zone']}: {fewest} bars in a layer cannot hold {LEGS} legs.")
        out[place["member"], place["zone"]] = float(cage["link_mm"]), LEGS, float(cage["pitch_mm"])
    return out


def main(outputs, tables, check, target):
    import common_bars
    import nonlinear_setup

    shutil.copytree(tables, target)
    held, places = {r["id"]: r for r in nonlinear_setup.rows(target / "Sections.csv")}, nonlinear_setup.rows(target / "Map.csv")
    beams = receivers(json.loads(check.read_bytes()))
    new = hoops(places, held, beams)
    common_bars.put_cages(target, new, {}, nonlinear_setup.load("frame40", outputs / "Study40/Frames/frame40.py"))
    names = "Map.csv", "Sections.csv", "WallAndHeader.json"
    (target / "Digest.json").write_text(json.dumps({n: hashlib.sha256((target / n).read_bytes()).hexdigest() for n in names}, sort_keys=True) + "\n", "utf8", newline="")
    print(json.dumps(dict(beams=len(beams), zones=len(new), legs=LEGS)))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:5]))
