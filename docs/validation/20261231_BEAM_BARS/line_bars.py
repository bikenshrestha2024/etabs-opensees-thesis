"""Main bars of the beams that run through every grid line, in few and thick bars, the same in M0 to M6.

    python -B docs/validation/20261231_BEAM_BARS/line_bars.py <outputs folder> <folder with M0 to M6 of check_trials.py> [<the same folder after a check of these tables>]

Every line of beams from its first to its last support gets one number and one size of top bars and one of bottom bars, at the same places, and one
stirrup size with the same legs. Only the spacing of the stirrups changes. The third argument gives the shear of the new bars, and the stirrups follow it.
Sizes of the beams, side bars, column bars and walls stay. Writes Tables. Runs before 1 January 2027 keep their own tables.
[REF NBC105-2025 Annex A §4.1.2 and §4.1.3, printed pp. 60-64, Annex B §6.1, printed p. 93; IS 456:2000 §26.3.2, §26.3.3 and §38.1; README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
import functools
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
from components.nbc105 import member_details as details, rc_section_design as rc

BEFORE = HERE.parent / "20261230_FINAL_SIZES/Tables"
SIZES = (20., 25., 28., 32., 36., 40.)          # mm
COUNTS = {650.: (4, 5, 6), 950.: (6, 7, 8)}     # bars of a face, by the width of the beam. The stirrups have as many legs, one for every bar
EACH_BAR = 150.                                 # mm2 of steel that one bar less is worth. A choice of this project, for fewer and thicker bars
LIMIT = .98                                     # of the bending strength and of the stirrups, for the saved forces of gravity, ESM and MRSM
OUTER = {12: "Y"}                               # storeys where the beams along Y have the outer place. Everywhere else the beams along X have it
CLEAR = 5.                                      # mm between a beam bar and a column bar, for placing
EDGE = 25. + details.LARGEST_HOOP               # cover and room for the stirrup, as in all beams of the model
LINKS, PITCHES = (10., 12., 16.), (75., 100., 125., 150., 200., 250., 300.)
zones_of = lambda m: [z for z in ("start", "middle", "end") if m[z]]


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@functools.lru_cache(None)
def before():
    """{(beam, zone): row of the running tables}"""
    held = {r["id"]: r for r in _rows(BEFORE / "Sections.csv")}
    return {(p["member"], p["zone"]): held[p["matched_id"]] for p in _rows(BEFORE / "Map.csv") if p["kind"] == "BEAM"}


def lines():
    """Beams that meet end to end with the same width and depth, in order. [REF README.md beside this file]"""
    held, groups, out = before(), {}, []
    size = lambda m: tuple(float(held[m["member"], "START"][k]) for k in ("width_mm", "depth_mm"))
    for m in details.members("M0", "Beam"):
        groups.setdefault(details._line(m), []).append(m)
    for (_, way, _), row in groups.items():
        a = way.lower()
        row.sort(key=lambda m: min(m[a + "1_m"], m[a + "2_m"]))
        for before_, m in zip([None, *row], row):
            touches = before_ and abs(max(before_[a + "1_m"], before_[a + "2_m"]) - min(m[a + "1_m"], m[a + "2_m"])) < .01
            if touches and size(before_) == size(m):
                out[-1].append(m)
            else:
                out.append([m])
    return out


def mechanism(row, clear_m):
    """Moment in kNm that the hinges at both ends and under the brace joint carry together, for the pull of the braces and the gravity load.

    [REF NBC105-2025 Annex B §6.1, printed p. 93; components/nbc105/reinforcement_design.py, _carry_pull]
    """
    return row["brace_pull_kN"] * clear_m / 4 + row["brace_pull_gravity_kNm"]


def needs(folder):
    """({(beam, zone): (hogging, sagging) in kNm}, {beam: moment of the mechanism in kNm}), the most of the seven layouts."""
    pieces, pull = collections.defaultdict(lambda: [0., 0.]), collections.defaultdict(float)
    for k in range(7):
        result = json.loads((folder / f"M{k}/T3_M{k}_AISC.json").read_bytes())
        for b in result["beams"]:
            if "brace_pull_kN" in b:
                pull[b["beam"]] = max(pull[b["beam"]], mechanism(b, result["clear_spans_m"][b["beam"]]))
            for s in b["segments"]:
                for i, side in enumerate(("hogging", "sagging")):
                    pieces[b["beam"], s][i] = max(pieces[b["beam"], s][i], b["use_" + side] * b[f"Mr_{side}_kNm"])
    zone = {}
    for p in (p for p in _rows(BEFORE / "Map.csv") if p["kind"] == "BEAM"):
        own = [pieces[p["member"], s] for s in json.loads(p["indices"])]
        zone[p["member"], p["zone"]] = tuple(max(v[i] for v in own) for i in (0, 1))
    return zone, dict(pull)


@functools.lru_cache(None)
def strength(width, depth, top, bottom, down, side=()):
    """Hogging and sagging strength in kNm with the top and bottom bars ``down`` mm inside their highest place. ``side`` holds (mm from the top, mm2) of the side bars."""
    at = [(EDGE + top[1] / 2 + down[0], top[0] * rc.bar_area(top[1])), (depth - EDGE - bottom[1] / 2 - down[1], bottom[0] * rc.bar_area(bottom[1])), *side]
    return tuple(float(rc.moment_capacity(rc.interaction(width, depth, layers, details.CUBE, details.BAR_FY), 0.)) for layers in ([(depth - z, a) for z, a in at], at))


def is_outer(line):
    """True for a line whose bars have the outer place where it crosses other beams."""
    return details.runs_along(line[0]) == OUTER.get(line[0]["storey"], "X")


def level(line, sizes, outer):
    """How far the other bars stand inside, to pass straight under the bars at the outer place. ``outer`` is {beam: (top size, bottom size, depth)}."""
    if is_outer(line):
        return 0., 0.
    depth, out = float(before()[line[0]["member"], "START"]["depth_mm"]), []
    for k, size in enumerate(sizes):
        crossing = []
        for m in line:
            for end in ("START", "END"):
                for other, _ in details._nodes()[1][details._at(m, end)]:
                    if other["member"] in outer:
                        *bars, deep = outer[other["member"]]
                        step = depth - deep if k else 0.
                        crossing.append((EDGE + step, EDGE + step + bars[k]))
        out.append(details.lowering([(EDGE, EDGE + size)], crossing))
    return tuple(out)


def length(m, zone):
    """Length of a zone in m."""
    return {"start": m["start_m"], "end": m["end_m"]}.get(zone, m["length_m"] - (m["start_m"] or 0.) - (m["end_m"] or 0.))


def side_of(row):
    """Side bars of a zone as ((mm from the top, mm2), ...)."""
    bars = json.loads(row["fibres_y_z_mm_area_mm2"])
    reach, rows_ = max(abs(b[1]) for b in bars) - 100., collections.defaultdict(float)
    for _, z, a in bars:
        if abs(z) < reach:
            rows_[round(float(row["depth_mm"]) / 2 - z, 1)] += a
    return tuple(sorted(rows_.items()))


def ties_of(row):
    """Stirrup legs over the depth. Six side bars at each face get four ties, because three cannot stand symmetrically."""
    return max(int(row["legs_z"]), 6) if len(side_of(row)) == 6 else int(row["legs_z"])


@functools.lru_cache(None)
def column_bars():
    """{column section of the running tables: its bars at the places of the drawing}, single or in pairs, one at every stirrup corner."""
    made = {r["id"]: details.section_of_row(r) for r in _rows(BEFORE / "Sections.csv") if r["kind"] == "COLUMN"}
    return {name: details.even_bars(s["bars"], details.leg_places(s)[0], s["link_mm"]) for name, s in made.items()}


@functools.lru_cache(None)
def _columns():
    """{(x, y, storey): (place, size) of the column bars seen from a beam}"""
    held, out = {p["member"]: column_bars()[p["matched_id"]] for p in _rows(BEFORE / "Map.csv") if p["kind"] == "COLUMN"}, {}
    for m in details.members("M0", "Column"):
        bars = held[m["member"]]
        out[details._at(m, "START")] = tuple((v, max(d for *_, d in bars)) for v in sorted({round(b[0], 1) for b in bars}))
    return out


def in_the_way(m, end):
    """Bars of the columns below and above one end of a beam, as (place across the beam, size)."""
    x, y, storey = details._at(m, end)
    return tuple(b for k in (storey, storey + 1) for b in _columns().get((x, y, k), ()))


@functools.lru_cache(None)
def fitting(width, bar, blocks):
    """Bars of one layer that pass between the column bars, one bar size and 25 mm apart and ``CLEAR`` from a column bar. [REF IS 456:2000 §26.3.2]"""
    at, count, step = EDGE + bar / 2 - width / 2, 0, bar + max(details.LEAST_GAP, bar)
    while at <= width / 2 - EDGE - bar / 2 + 1e-6:
        stop = [v + (size + bar) / 2 + CLEAR for v, size in blocks if abs(at - v) < (size + bar) / 2 + CLEAR - 1e-6]
        if stop:
            at = max(stop)
        else:
            at, count = at + step, count + 1
    return count


def hoop_steel(line, legs, link, pitch):
    """Steel of the vertical stirrup legs, spread over the length of the line, in mm2."""
    held = before()
    volume = sum(legs * rc.bar_area(link) * float(held[m["member"], "START"]["depth_mm"]) / pitch[m["member"], z.upper()] * length(m, z) for m in line for z in zones_of(m))
    return volume / sum(m["length_m"] for m in line)


def choices(line, zone, pull, outer, hoops):
    """Bars of a line that carry every zone, the best first: top, bottom and level. Both faces have the same number of bars, one for every stirrup leg.

    ``hoops`` is {number of legs: steel of hoop_steel}. Bars that pass between the column bars in one layer come first, then the least steel.
    """
    row = before()[line[0]["member"], "START"]
    width, depth = float(row["width_mm"]), float(row["depth_mm"])
    least = rc.beam_minimum_ratio(details.CUBE, details.BAR_FY) * width * depth
    groups = {}                                                                    # by the side bars, because the beams above braces have more: hogging, sagging, mechanism
    for m in line:
        for z in zones_of(m):
            most = groups.setdefault(side_of(before()[m["member"], z.upper()]), [0., 0., 0.])
            most[:] = map(max, most, (*zone[m["member"], z.upper()], pull.get(m["member"], 0.)))
    clear = lambda n, d: (width - 2 * EDGE - n * d) / (n - 1)
    faces = [(n, d) for d in SIZES for n in hoops if least <= n * rc.bar_area(d) <= rc.BEAM_MAX_RATIO * width * (depth - 60)
             and max(d, 25.) <= clear(n, d) <= details.WIDEST_GAP]
    area = lambda f: f[0] * rc.bar_area(f[1])
    lever = lambda steel: steel * .87 * details.BAR_FY * depth / 1e6               # more than the bars can give, to leave out what is far too weak
    columns = {b for m in line for end in ("START", "END") for b in (in_the_way(m, end),) if b}
    passes = {f: all(f[0] <= fitting(width, f[1], b) for b in columns) for f in faces}
    for *_, top, bottom in sorted((not (passes[t] and passes[b]), area(t) + area(b) + EACH_BAR * (t[0] + b[0]) + hoops[t[0]], t, b) for t in faces for b in faces if t[0] == b[0] and .5 * area(t) <= area(b) <= 2 * area(t)):
        down = None
        for side, (hogging, sagging, carry) in groups.items():
            beside = sum(a for _, a in side)
            if lever(area(top) + beside) < hogging or lever(area(bottom) + beside) < sagging:
                break
            down = down or level(line, (top[1], bottom[1]), outer)
            has = strength(width, depth, top, bottom, down, side)
            if has[0] * LIMIT < hogging or has[1] * LIMIT < sagging or sum(has) * LIMIT < carry:
                break
        else:
            yield top, bottom, down


def stirrups(line, legs, after):
    """One stirrup size for the line and a spacing for each zone: not weaker than before, and enough for the shear of the new bars."""
    held, need = before(), {}
    for m in line:
        for z in zones_of(m):
            old = held[m["member"], z.upper()]
            given = int(old["legs_y"]) * rc.bar_area(float(old["link_mm"])) / float(old["pitch_mm"])
            need[m["member"], z.upper()] = max(given, after.get((m["member"], z.upper()), 0.) / LIMIT), max(100., float(old["pitch_mm"]))
    largest = max(float(held[k]["link_mm"]) for k in need)
    found = []
    for link in (d for d in LINKS if d >= largest or d >= 12):
        pitch = {k: max((s for s in PITCHES if s <= widest and legs * rc.bar_area(link) / s >= v - 1e-9), default=None) for k, (v, widest) in need.items()}
        if all(pitch.values()):
            found.append((sum(legs * rc.bar_area(link) / s for s in pitch.values()), link, pitch))
    if not found:
        raise ValueError(f"{line[0]['member']}: no stirrups of the table are strong enough.")
    return min(found, key=lambda f: f[:2])[1:]


def cage(row, legs, link, pitch, top, bottom, down):
    """One section of the bar table with every bar at its place in the drawing."""
    width, depth = float(row["width_mm"]), float(row["depth_mm"])
    old = json.loads(row["fibres_y_z_mm_area_mm2"])
    reach = max(abs(b[1]) for b in old) - 100.
    size = lambda a: round(math.sqrt(4 * a / math.pi), 2)
    bars = [(-x + 2 * x * k / (n - 1), s * (depth / 2 - EDGE - d / 2), d) for s, (n, d) in ((1, top), (-1, bottom)) for x in (width / 2 - EDGE - d / 2,) for k in range(n)]
    bars += [(y, z, size(a)) for y, z, a in old if abs(z) < reach]
    placed = details.drawn_bars(dict(id="", kind="BEAM", width_mm=width, depth_mm=depth, cover_mm=float(row["cover_mm"]), link_mm=link, pitch_mm=pitch, legs_y=legs, legs_z=ties_of(row), bars=bars), down)
    for face in (sorted(placed[:top[0]]), sorted(placed[top[0]:top[0] + bottom[0]])):
        gaps = [b[0] - a[0] - a[2] for a, b in zip(face, face[1:])]
        if min(gaps) < max(face[0][2], details.LEAST_GAP) - .1 or max(gaps) > details.WIDEST_GAP + .1:
            raise ValueError("The bars do not fit beside even stirrup legs.")
    return ("BEAM", width, depth, details.CUBE, [(round(y, 4), round(z, 4), math.pi * d * d / 4) for y, z, d in placed], float(row["cover_mm"]), link, pitch, min(top[1], bottom[1]), legs, ties_of(row))


def beams(folder, after):
    """{(beam, zone): section} for all beams, the lines at the outer place first because the others pass under them."""
    zone, pull = needs(folder)
    held, outer, out, report = before(), {}, {}, []
    for line in sorted(lines(), key=lambda v: not is_outer(v)):
        tied = {n: stirrups(line, n, after) for n in COUNTS[float(held[line[0]["member"], "START"]["width_mm"])]}
        for top, bottom, down in choices(line, zone, pull, outer, {n: hoop_steel(line, n, *v) for n, v in tied.items()}):
            legs, (link, pitch) = top[0], tied[top[0]]
            try:
                made = {k: cage(held[k], legs, link, pitch[k], top, bottom, down) for k in pitch}
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"No bars fit the line of beam {line[0]['member']}, storey {line[0]['storey']}.")
        out.update(made)
        if is_outer(line):
            outer.update({m["member"]: (top[1], bottom[1], float(held[m["member"], "START"]["depth_mm"])) for m in line})
        report.append(dict(storey=line[0]["storey"], along=details.runs_along(line[0]), at_m=details._line(line[0])[2], beams=" ".join(m["member"] for m in line), width_mm=made[next(iter(made))][1], depth_mm=made[next(iter(made))][2],
                           top=f"{top[0]}Ø{top[1]:g}", bottom=f"{bottom[0]}Ø{bottom[1]:g}", top_level_mm=down[0], bottom_level_mm=down[1], stirrup_mm=link, legs=legs, spacing_mm=" ".join(f"{pitch[m['member'], z.upper()]:g}" for m in line for z in zones_of(m))))
    return out, report


def shear_steel(folder):
    """{(beam, zone): stirrup steel in mm2/mm that a check of these tables asks for}, the most of the seven layouts."""
    held = {r["id"]: r for r in _rows(folder / "Tables/Sections.csv")}
    out = collections.defaultdict(float)
    for k in range(7):
        for b in json.loads((folder / f"M{k}/T3_M{k}_AISC.json").read_bytes())["beams_present_bars"]:
            c = held[b["cage"]]
            out[b["beam"], b["zone"]] = max(out[b["beam"], b["zone"]], b["hoop_use"] * int(c["legs_y"]) * rc.bar_area(float(c["link_mm"])) / float(c["pitch_mm"]))
    return out


def main(outputs, folder, after=None):
    spec = importlib.util.spec_from_file_location("frame40", Path(outputs) / "Study40/Frames/frame40.py")
    frames = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frames)
    sections, report = beams(Path(folder), shear_steel(Path(after)) if after else {})
    old, held, places = {r["id"]: r for r in _rows(BEFORE / "Sections.csv")}, {}, _rows(BEFORE / "Map.csv")
    for p in places:
        if p["kind"] == "BEAM":
            section = sections[p["member"], p["zone"]]
        else:
            r = old[p["matched_id"]]
            now = [(round(y, 4), round(z, 4), math.pi * d * d / 4) for y, z, d in column_bars()[r["id"]]]
            section = ("COLUMN", *(float(r[k]) for k in ("width_mm", "depth_mm", "fck_MPa")), now, *(float(r[k]) for k in ("cover_mm", "link_mm", "pitch_mm", "tie_bar_mm")), int(r["legs_y"]), int(r["legs_z"]))
        code = frames.ident(frames.signature(section))[:16]
        held.setdefault(code, {k: str(v) for k, v in frames.row_record(code, section).items()})
        p.update(matched_id=code, bar_change="1", source="LINE_BARS" if p["kind"] == "BEAM" else p["source"])
    target = HERE / "Tables"
    target.mkdir(exist_ok=True)
    for name, table in (("Sections.csv", list(held.values())), ("Map.csv", places), ("Lines.csv", report)):
        with (target / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    shutil.copyfile(BEFORE / "WallAndHeader.json", target / "WallAndHeader.json")
    (target / "Digest.json").write_text(json.dumps({n: frames.sha(target / n) for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}, sort_keys=True) + "\n", "utf8", newline="")
    weigh = lambda table, of: sum(float(m["length_m"]) * share * sum(a for _, z, a in json.loads(r["fibres_y_z_mm_area_mm2"]) if abs(z) > .3 * float(r["depth_mm"])) for m in details.members("M0", "Beam")
                                  for z in zones_of(m) for share in (length(m, z) / m["length_m"],) for r in (table[of(m["member"], z.upper())],)) * 7850e-9
    now = {(p["member"], p["zone"]): p["matched_id"] for p in places}
    print(json.dumps(dict(lines=len(report), sections=len(held), bars=dict(collections.Counter(r["top"] for r in report).most_common()), main_bars_before_t=round(weigh(before(), lambda *k: k), 1), main_bars_t=round(weigh(held, lambda *k: now[k]), 1)), ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
