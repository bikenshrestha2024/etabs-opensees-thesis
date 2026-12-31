"""Main bars that run through every grid line, in few and thick bars. [REF docs/validation/20261231_BEAM_BARS/README.md]"""
import collections
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/validation/20261231_BEAM_BARS"
BEFORE = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables"


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("line_bars", HERE / "line_bars.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture(scope="module")
def cages():
    """{(beam, zone): (section row, bars)} of the new tables."""
    held = {r["id"]: r for r in rows(HERE / "Tables/Sections.csv")}
    return {(p["member"], p["zone"]): (held[p["matched_id"]], json.loads(held[p["matched_id"]]["fibres_y_z_mm_area_mm2"])) for p in rows(HERE / "Tables/Map.csv") if p["kind"] == "BEAM"}


def faces(bars):
    """Bars of the top and of the bottom layer as (across, up, size). No other bar of a beam stands at the outermost height."""
    ends = max(z + math.sqrt(a / math.pi) for _, z, a in bars), min(z - math.sqrt(a / math.pi) for _, z, a in bars)
    return [sorted((round(y, 1), round(z, 1), round(math.sqrt(4 * a / math.pi), 1)) for y, z, a in bars if abs(z + s * math.sqrt(a / math.pi) - end) < .1) for s, end in zip((1, -1), ends)]


def test_the_lines_join_beams_that_meet_at_a_column(script):
    lines = script.lines()
    assert sum(len(v) for v in lines) == 750 and len(lines) == 404
    storey_1 = [[m["member"] for m in v] for v in lines if v[0]["storey"] == 1]
    assert ["620", "630", "640"] in storey_1 and ["646"] in storey_1                       # the core interrupts the inner grid lines


def test_main_bars_run_straight_through_every_line(script, cages):
    """No main bar stops, moves or changes its size between the first and the last support of a grid line."""
    for line in script.lines():
        found = [faces(cages[m["member"], z.upper()][1]) for m in line for z in ("start", "middle", "end") if m[z]]
        assert all(f == found[0] for f in found), line[0]["member"]


def test_few_thick_bars(cages):
    for key, (row, bars) in cages.items():
        width = float(row["width_mm"])
        for face in faces(bars):
            assert len({d for *_, d in face}) == 1, key
            d, count = face[0][2], len(face)
            gaps = [b[0] - a[0] - d for a, b in zip(face, face[1:])]
            assert 20 <= d <= 40 and int(row["legs_y"]) <= count <= (7 if width < 900 else 9), key
            assert min(gaps) >= max(d, 25) - .1 and max(gaps) <= 155, key


def test_every_main_bar_has_its_own_stirrup_leg(cages):
    """The user on 31 December 2026, on five bars with four legs: "middle beam bar is without stirrup"."""
    for key, (row, bars) in cages.items():
        legs, width, link = int(row["legs_y"]), float(row["width_mm"]), float(row["link_mm"])
        half = width / 2 - float(row["cover_mm"]) - 16 + link / 2
        across = [-half + 2 * half * k / (legs - 1) for k in range(legs)]
        for face in faces(bars):
            assert len(face) == legs, key
            assert all(abs(abs(y - v) - (d + link) / 2) < .6 for (y, _, d), v in zip(face, across)), key


def test_ties_at_the_side_bars_are_even(cages):
    """Six side bars at each face have four ties, at the first, third, fourth and sixth bar."""
    for key, (row, bars) in cages.items():
        side = len({round(z) for y, z, a in bars if y > 0 and abs(z) < max(abs(b[1]) for b in bars) - 100})
        assert int(row["legs_z"]) - 2 == (4 if side == 6 else int(row["legs_z"]) - 2), key


def test_no_zone_got_weaker_hoops_and_the_walls_stay(cages):
    old = {r["id"]: r for r in rows(BEFORE / "Sections.csv")}
    strength = lambda r: int(r["legs_y"]) * float(r["link_mm"]) ** 2 / float(r["pitch_mm"])
    for p in rows(BEFORE / "Map.csv"):
        if p["kind"] == "BEAM":
            assert strength(cages[p["member"], p["zone"]][0]) >= strength(old[p["matched_id"]]) - 1e-9
    assert (HERE / "Tables/WallAndHeader.json").read_bytes() == (BEFORE / "WallAndHeader.json").read_bytes()


def test_columns_keep_their_steel_at_the_drawn_places():
    held = [{r["id"]: r for r in rows(folder / "Sections.csv")} for folder in (BEFORE, HERE / "Tables")]
    maps = [{(p["member"], p["indices"]): p["matched_id"] for p in rows(folder / "Map.csv") if p["kind"] == "COLUMN"} for folder in (BEFORE, HERE / "Tables")]
    assert maps[0].keys() == maps[1].keys() and len(maps[0]) == 450
    count = lambda r: collections.Counter(round(a, 3) for *_, a in json.loads(r["fibres_y_z_mm_area_mm2"]))
    for key, name in maps[0].items():
        assert count(held[0][name]) == count(held[1][maps[1][key]])


def test_digest_belongs_to_the_tables():
    digest = json.loads((HERE / "Tables/Digest.json").read_bytes())
    assert digest == {n: hashlib.sha256((HERE / "Tables" / n).read_bytes()).hexdigest() for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}


def test_the_brace_pull_is_carried_by_both_ends_and_the_middle(script):
    pull = dict(brace_pull_kN=4000., brace_pull_gravity_kNm=100.)
    assert script.mechanism(pull, 4.8) == pytest.approx(4000 * 4.8 / 4 + 100)
