"""One set of bars for M0 to M6. Each layout is checked with the present common bars first, then the tables take the most that any layout needs.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/common_bars.py <outputs folder> <results> <new tables folder> [T3 [<estimate table of estimate_beams.py>]]

``<results>`` holds M0 to M6 with the checks and the folder Tables with the bars that were checked. Sizes stay. Check all layouts again with ``check_trials.py ... --tables <new tables folder>``.
[REF NBC105-2025 Annex A 4.1.2-4.1.3, printed pp. 60-64, and 5.2-5.3, printed pp. 76-78; README.md beside this file]
"""
import collections
import csv
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nonlinear_setup

LAYOUTS = [f"M{i}" for i in range(7)]
CHORD = (6, 28.)                 # side bars per face above two braces: with them the beam alone carries the force along its length, see 20261230_FINAL_SIZES/brace_axial.py


def joined(rows):
    """One cage from the cages that several layouts need: the most steel at the top, at the bottom, at the sides and in the hoops."""
    steel = lambda face: face[0] * face[1] ** 2
    if any(r["reason"] for r in rows):
        raise ValueError(f"{rows[0]['beam']} {rows[0]['zone']}: one layout has no finished design at this size.")
    return dict(rows[0], **{face: max((r[face] for r in rows), key=steel) for face in ("top", "bottom", "side")}, hoops=max((r["hoops"] for r in rows), key=lambda h: h["provided_mm2_per_m"]))


def beam_changes(designs, places):
    """New cages for every zone of each beam that is over in at least one layout or has a new size. Zones are matched by their frame pieces.

    A beam that lacks only hoops keeps its long bars, see ``stronger_hoops``.
    """
    over = {r["beam"] for d in designs.values() for r in d["beams_present_bars"] if r.get("bending_use", r["use"]) > 1} | {b for d in designs.values() for b in d.get("new_size", ())}
    out = {}
    for place in places:
        if place["kind"] == "BEAM" and place["member"] in over:
            pieces = json.loads(place["indices"])
            rows = [r for d in designs.values() for r in d["beams"] if r["beam"] == place["member"] and set(r["segments"]) & set(pieces)]
            out[place["member"], place["zone"]] = dict(joined(rows), zone=place["zone"], segments=pieces)
    return out


def run_uses(estimate, places, limit=.85):
    """{(beam, zone): largest estimated use in the finished nonlinear runs over ``limit``}. The limit leaves room for the earthquakes that were not run yet."""
    zone, out = {(p["member"], i): p["zone"] for p in places if p["kind"] == "BEAM" for i in json.loads(p["indices"])}, {}
    for row in estimate:
        place = row["beam"], zone[row["beam"], int(row["piece"])]
        out[place] = max(out.get(place, 0.), float(row["estimated_use"]) / limit)
    return out


def stronger_hoops(designs, held, runs=None):
    """The least hoops that fit, for each zone where only the hoops are too small in a layout: (bar, legs, spacing).

    The long bars that all layouts share make a beam stronger in bending than one layout needs, and its design shear rises with that strength.
    ``runs`` adds the forces of the nonlinear runs, see ``run_uses``.
    No spacing gets wider and no hoop bar gets thinner, so the limits of the hinge zone and the outer legs for torsion stay met.
    [REF NBC105-2025 Annex A 4.1.3(d) to (g), printed pp. 62-64; IS 456:2000 26.5.1.6, 40.4 and 41.4]
    """
    worst, bent, out = {}, {r["beam"] for d in designs for r in d["beams_present_bars"] if r["bending_use"] > 1}, {}
    for row in (r for d in designs for r in d["beams_present_bars"]):
        worst[row["beam"], row["zone"]] = max(worst.get((row["beam"], row["zone"]), 0.), row["hoop_use"])
    for place, use in (runs or {}).items():
        worst[place] = max(worst.get(place, 0.), use)
    for place, use in worst.items():
        if use <= 1 or place[0] in bent:
            continue
        bar, legs, pitch = (float(held[place][k]) for k in ("link_mm", "legs_y", "pitch_mm"))
        need = use * legs * bar ** 2 / pitch
        fits = [(n * d ** 2 / s, -s, d, n) for d in (10., 12., 16.) if d >= bar for n in (4, 6) if n >= legs for s in (75., 100., 125., 150., 200., 250., 300.) if s <= pitch and n * d ** 2 / s >= need]
        if not fits:
            raise ValueError(f"{place}: no hoops of the table are strong enough.")
        _, spacing, bar, legs = min(fits)
        out[place] = (bar, legs, -spacing)
    return out


def _levels(bars):
    """(levels of the side bars, innermost bottom and top level of the main bars), up from the middle of the section. A side level has two bars, one at each face."""
    count = collections.Counter(round(float(z), 6) for _, z, _ in bars)
    ends = min(count), max(count)
    side = sorted(z for z, n in count.items() if n == 2 and z not in ends)
    main = [z for z in count if z not in side]
    return side, max(z for z in main if z < 0), min(z for z in main if z > 0)


def side_face(width, depth, bars):
    """Side face bars against the rule: 0.1 % of the web area on the two faces together, not farther apart than 300 mm or the width, in a beam deeper than 750 mm.

    [REF IS 456:2000 26.5.1.3 and 26.5.1.7(b)]
    """
    side, low, high = _levels(bars)
    area = sum(a for _, z, a in bars if round(float(z), 6) in side)
    levels = [low, *side, high]
    spacing, needed = max(b - a for a, b in zip(levels, levels[1:])), .001 * width * depth if depth > 750 else 0.
    use = max(needed / area if area else math.inf, spacing / min(300., width)) if needed else 0.
    return dict(per_face=len(side), area_mm2=area, needed_mm2=needed, spacing_mm=spacing, use=use)


def with_sides(bars, depth, width, per_face, size):
    """The same main bars with ``per_face`` side bars at each face, evenly between the innermost main bars."""
    side, low, high = _levels(bars)
    x, step = width / 2 - nonlinear_setup.COVER - nonlinear_setup.HOOP_ALLOWANCE - size / 2, (high - low) / (per_face + 1)
    return [b for b in bars if round(float(b[1]), 6) not in side] + [[a * x, low + step * k, math.pi * size ** 2 / 4] for k in range(1, per_face + 1) for a in (-1, 1)]


def side_changes(places, held, brace_beams):
    """{beam: (bars per face, bar size)} for the beams above braces, and for each beam that misses the side face rule. The others keep their three 16 mm bars."""
    out = {}
    for place in (p for p in places if p["kind"] == "BEAM"):
        cage = held[place["matched_id"]]
        now = side_face(float(cage["width_mm"]), float(cage["depth_mm"]), json.loads(cage["fibres_y_z_mm_area_mm2"]))
        if place["member"] in brace_beams:
            if now["per_face"] < CHORD[0]:
                out[place["member"]] = CHORD
        elif now["use"] > 1:
            out[place["member"]] = (3, 16.)
    return out


def put_cages(target, hoops, sides, frames):
    """Give zones their new hoops and beams their new side bars. The main bars and the places stay, and a cage that other zones share is kept for them.

    The legs that count for confinement stay as they were. Ties at the added side bars are a matter for the drawings and get no credit.
    """
    held, places = {r["id"]: r for r in nonlinear_setup.rows(target / "Sections.csv")}, nonlinear_setup.rows(target / "Map.csv")
    for place in (p for p in places if p["kind"] == "BEAM"):
        old = held[place["matched_id"]]
        number = lambda key: float(old[key])
        bar, legs, pitch = hoops.get((place["member"], place["zone"]), (number("link_mm"), int(number("legs_y")), number("pitch_mm")))
        side, bars = sides.get(place["member"]), json.loads(old["fibres_y_z_mm_area_mm2"])
        if not side and (place["member"], place["zone"]) not in hoops:
            continue
        if side:
            bars = with_sides(bars, number("depth_mm"), number("width_mm"), *side)
        section = (old["kind"], number("width_mm"), number("depth_mm"), number("fck_MPa"), [tuple(p) for p in bars], nonlinear_setup.COVER, bar, pitch, number("tie_bar_mm"), legs, int(number("legs_z")))
        code = frames.ident(frames.signature(section))[:16]
        held.setdefault(code, {k: str(v) for k, v in frames.row_record(code, section).items()})
        place.update(matched_id=code, **({"hoop_change": "1"} if (place["member"], place["zone"]) in hoops else {}), **({"bar_change": "1"} if side else {}))
    used = {p["matched_id"] for p in places}
    for name, table in (("Sections.csv", [r for k, r in held.items() if k in used]), ("Map.csv", places)):
        with (target / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)


def wall_changes(designs, source):
    """The most web and horizontal bars that any layout asks for, as changes of the present table."""
    from check_trials import most_bars

    keys = "web_bars", "web_ratio", "horizontal_bars", "horizontal_ratio"
    now = {w["pier"]: {k: w[k] for k in keys} for w in json.loads((source / "WallAndHeader.json").read_bytes())["walls"]}
    most = most_bars(now, [dict(d["wall_bar_changes"]) for d in designs.values()])
    return {pier: values for pier, values in most.items() if values != now[pier]}


def roof_diagonals(designs, held):
    """The cage of the lower storeys for each roof coupling beam that is over in a layout. The flat angle stays, because the bars must end below the roof.

    The bars run 1.5 times the development length, 54 bar diameters, past the opening into a pier of 2 m.
    [REF NBC105-2025 Annex A 5.5, printed pp. 78-80]
    """
    worst = {}
    for design in designs:
        for row in design["coupling_beams_present_bars"]:
            worst[row["beam"]] = max(worst.get(row["beam"], 0.), row["use"])
    held, out = {r["beam"]: r for r in held}, {}
    cage = max(held.values(), key=lambda r: r["diagonal_provided_mm2"])
    count, bar = cage["diagonal_bars"]
    for beam in (b for b, use in worst.items() if use > 1):
        now = held[beam]
        if now["diagonal_angle_deg"] > 15:
            raise ValueError(f"{beam}: this steep cage needs its own design.")
        if worst[beam] * now["diagonal_provided_mm2"] > cage["diagonal_provided_mm2"]:
            raise ValueError(f"{beam}: still over with {count} bars of {bar} mm.")
        angle, half = math.radians(now["diagonal_angle_deg"]), ((count // 2 - 1) * 2 * bar + bar + 2 * cage["diagonal_hoops_mm"][0] + 4) / 2      # 348 mm deep for 10 bars of 36 mm
        reach = 54 * bar * math.cos(angle)
        end, cover = reach + half * math.sin(angle) + 40, 750 - (1000 + reach) * math.tan(angle) - half / math.cos(angle)
        if end > 2000 or cover < 40:
            raise ValueError(f"{beam}: the bars do not end inside the wall.")
        out[beam] = dict({k: cage[k] for k in ("diagonal_bars", "diagonal_hoops_mm", "diagonal_provided_mm2")}, diagonal_angle_deg=now["diagonal_angle_deg"], design_strength_kN=1.74 * .55 * cage["diagonal_provided_mm2"] * math.sin(angle),
                         end_from_opening_mm=end, top_cover_mm=cover)
    return out


def put_diagonals(target, changes):
    """Write the new diagonals into the bar tables and renew their hashes."""
    path = target / "WallAndHeader.json"
    table = json.loads(path.read_bytes())
    for row in table["coupling_beams"]:
        row.update({k: v for k, v in changes.get(row["beam"], {}).items() if k in row})
    path.write_text(json.dumps(table, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="")
    (target / "Digest.json").write_text(json.dumps({n: nonlinear_setup.sha(target / n) for n in ("Map.csv", "Sections.csv", path.name)}, sort_keys=True) + "\n", "utf8", newline="")


def main(outputs, results, target, trial="T1", estimate=None):
    designs = {m: json.loads((results / m / f"{trial}_{m}_AISC.json").read_bytes()) for m in LAYOUTS if (results / m / f"{trial}_{m}_AISC.json").is_file()}
    source, frames = results / "Tables", nonlinear_setup.load("frame40", outputs / "Study40/Frames/frame40.py")
    beams, walls = beam_changes(designs, nonlinear_setup.rows(source / "Map.csv")), wall_changes(designs, source)
    diagonals = roof_diagonals(designs.values(), json.loads((source / "WallAndHeader.json").read_bytes())["coupling_beams"])
    changed = nonlinear_setup.write_tables(source, beams, walls, target, frames)
    held, places = {r["id"]: r for r in nonlinear_setup.rows(target / "Sections.csv")}, nonlinear_setup.rows(target / "Map.csv")
    runs = run_uses(nonlinear_setup.rows(Path(estimate)), places) if estimate else {}
    hoops = {k: v for k, v in stronger_hoops(designs.values(), {(p["member"], p["zone"]): held[p["matched_id"]] for p in places if p["kind"] == "BEAM"}, runs).items() if k not in beams}
    sides = side_changes(places, held, set(designs["M5"]["clear_spans_m"])) if trial == "T3" else {}             # the tables of Trial 1 belong to finished runs and stay
    put_cages(target, hoops, sides, frames)
    put_diagonals(target, diagonals)                                      # renews the hashes, so it comes last
    print(json.dumps(dict(layouts=list(designs), beams=len({b for b, _ in beams}), beam_zones=changed, hoop_zones=len(hoops), side_beams=len(sides), piers=len(walls), roof_coupling_beams=diagonals)))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:4]), *sys.argv[4:6])
