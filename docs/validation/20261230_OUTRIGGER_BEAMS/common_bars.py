"""One set of bars for M0 to M6. Each layout is checked with the present common bars first, then the tables take the most that any layout needs.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/common_bars.py <outputs folder> <results> <new tables folder>

``<results>`` holds M0 to M6 with the checks and the folder Tables with the bars that were checked. Sizes stay. Check all layouts again with ``check_trials.py ... --tables <new tables folder>``.
[REF NBC105-2025 Annex A 4.1.2-4.1.3, printed pp. 60-64, and 5.2-5.3, printed pp. 76-78; README.md beside this file]
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nonlinear_setup

LAYOUTS = [f"M{i}" for i in range(7)]


def joined(rows):
    """One cage from the cages that several layouts need: the most steel at the top, at the bottom, at the sides and in the hoops."""
    steel = lambda face: face[0] * face[1] ** 2
    if any(r["reason"] for r in rows):
        raise ValueError(f"{rows[0]['beam']} {rows[0]['zone']}: one layout has no finished design at this size.")
    return dict(rows[0], **{face: max((r[face] for r in rows), key=steel) for face in ("top", "bottom", "side")}, hoops=max((r["hoops"] for r in rows), key=lambda h: h["provided_mm2_per_m"]))


def beam_changes(designs, places):
    """New cages for every zone of each beam that is over in at least one layout. Zones are matched by their frame pieces."""
    over = {r["beam"] for d in designs.values() for r in d["beams_present_bars"] if r["reason"] or r["use"] > 1}
    out = {}
    for place in places:
        if place["kind"] == "BEAM" and place["member"] in over:
            pieces = json.loads(place["indices"])
            rows = [r for d in designs.values() for r in d["beams"] if r["beam"] == place["member"] and set(r["segments"]) & set(pieces)]
            out[place["member"], place["zone"]] = dict(joined(rows), zone=place["zone"], segments=pieces)
    return out


def wall_changes(designs, source):
    """The most web and horizontal bars that any layout asks for, as changes of the present table."""
    from check_trials import most_bars

    keys = "web_bars", "web_ratio", "horizontal_bars", "horizontal_ratio"
    now = {w["pier"]: {k: w[k] for k in keys} for w in json.loads((source / "WallAndHeader.json").read_bytes())["walls"]}
    most = most_bars(now, [dict(d["wall_bar_changes"]) for d in designs.values()])
    return {pier: values for pier, values in most.items() if values != now[pier]}


def main(outputs, results, target):
    designs = {m: json.loads((results / m / f"T1_{m}_AISC.json").read_bytes()) for m in LAYOUTS if (results / m / f"T1_{m}_AISC.json").is_file()}
    source, frames = results / "Tables", nonlinear_setup.load("frame40", outputs / "Study40/Frames/frame40.py")
    beams, walls = beam_changes(designs, nonlinear_setup.rows(source / "Map.csv")), wall_changes(designs, source)
    changed = nonlinear_setup.write_tables(source, beams, walls, target, frames)
    print(json.dumps(dict(layouts=list(designs), beams=len({b for b, _ in beams}), beam_zones=changed, piers=len(walls))))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:4]))
