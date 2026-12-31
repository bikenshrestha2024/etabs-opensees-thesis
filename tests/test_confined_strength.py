"""Confined column strength, the common wall bars and the diagonals of the final sizes."""
import json
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs/validation/20261230_CONFINED_STRENGTH"
FINAL = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables/WallAndHeader.json"


@pytest.fixture(scope="module", autouse=True)
def path():
    sys.path.insert(0, str(FOLDER))
    yield
    sys.path.remove(str(FOLDER))


def test_both_moments_count_at_the_axial_force_of_the_same_instant():
    import confined_columns as c

    curve = [0., 1000.], [100., 300.]
    assert c.closeness([0., 500.], [50., -50.], [-25., 50.], curve) == pytest.approx([.75, .5])
    with pytest.raises(ValueError, match="outside"):
        c.closeness([1200.], [0.], [0.], curve)


def test_bending_in_both_directions_uses_the_strength_of_that_direction():
    import confined_columns as c
    from components.nbc105.member_strengths import bend

    at = [-520., -260., 0., 260., 520.]
    bars = tuple((y, z, 1017.9) for y in at for z in at if 520. in (abs(y), abs(z)))
    section = "COLUMN", 1300., 1300., 45., bars, 40., 12., 75., 36., 5, 5
    one, slanted = c.bend_both(section, 777., 0.), c.bend_both(section, 777., 45.)
    assert one == pytest.approx(bend(section, 550., 777., 1, True)[0], rel=.005)               # one direction alone is the known check
    assert one / 2 ** .5 < slanted < one                                                      # the straight line between the axes is on the safe side
    surface = [0., 1000.], [0., 45.], [[100., 80.], [200., 160.]]
    assert c.both_axes([0., 500.], [100., -60.], [0., 60.], surface) == pytest.approx([1., 60 * 2 ** .5 / 120])


def test_every_column_check_names_its_own_column():
    import confined_columns as c

    rows = [dict(column="9", storey=2, design_use=.5, axial_use=.76, M45_confined_use=.4), dict(column="193", storey=25, design_use=1.3, axial_use=.2, M45_confined_use=.94)]
    row = c.run_row("M0", rows)
    assert (row["ends"], row["over_design_use"], row["over_M45_confined_use"]) == (2, 1, 0)
    assert [(row[k], row[k + "_storey"], row[k + "_column"]) for k in ("axial_use", "M45_confined_use")] == [(.76, 2, "9"), (.94, 25, "193")]


def test_every_pier_of_a_storey_has_the_same_bars_and_none_is_thicker_than_40_mm():
    import common_wall_bars as w

    table = w.new_table(json.loads(w.EARLIER.read_bytes()))
    rows = {}
    for wall in table["walls"]:
        count, bar = wall["end_bars"]
        rows.setdefault(w.storey(wall["z_m"]), set()).add((tuple(wall["web_bars"]), tuple(wall["horizontal_bars"]), count / wall["end_zone_mm"], bar))
        assert max(bar, wall["web_bars"][0], wall["horizontal_bars"][0]) <= 40
        assert wall["web_ratio"] == pytest.approx(2 * math.pi / 4 * wall["web_bars"][0] ** 2 / (wall["web_bars"][1] * 600))
    assert len(rows) == 25 and all(len(v) == 1 for v in rows.values())
    assert len({next(iter(v)) for v in rows.values()}) == 2


def test_the_bars_beside_a_door_stay_below_6_percent_of_the_concrete_beside_the_plate():
    import common_wall_bars as w

    for band, plate in zip(w.BANDS, (55., 36.), strict=True):
        assert w.jamb_ratio(band, plate) <= .06


def test_every_diagonal_ends_inside_the_2_m_pier_and_passes_beside_the_plate():
    import common_wall_bars as w

    table, before = w.new_table(json.loads(w.EARLIER.read_bytes())), {r["beam"]: r for r in json.loads(w.EARLIER.read_bytes())["coupling_beams"]}
    assert w.DEVELOPMENT == pytest.approx(59.4)
    for row in table["coupling_beams"]:
        fit = w.fit(row)
        assert fit["end_from_opening_mm"] <= 2000 and fit["cage_width_mm"] <= fit["free_width_mm"] and fit["cover_mm"] >= 40
        assert 1 <= row["design_strength_kN"] / before[row["beam"]]["design_strength_kN"] <= 1.03, "The finished runs would no longer speak for these beams."


def test_the_old_36_mm_diagonals_did_not_end_inside_the_pier():
    import common_wall_bars as w

    row = next(r for r in json.loads(w.EARLIER.read_bytes())["coupling_beams"] if w.beam_storey(r["beam"]) == 4)
    assert w.fit(row)["end_from_opening_mm"] > 2000


def test_the_table_folder_describes_its_own_files(tmp_path):
    import hashlib
    import common_wall_bars as w

    source, target = tmp_path / "old", tmp_path / "new"
    source.mkdir()
    for name in ("Map.csv", "Sections.csv"):
        (source / name).write_bytes(b"a,b\r\n1,2\r\n")
    w.main(source, target)
    assert (target / "Map.csv").read_bytes() == b"a,b\n1,2\n"             # the line ends of Git, so that the digest holds in every copy
    assert json.loads((target / "Digest.json").read_bytes()) == {n: hashlib.sha256((target / n).read_bytes()).hexdigest() for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}


def test_the_published_table_is_the_one_of_this_step():
    import common_wall_bars as w

    assert json.loads(FINAL.read_bytes()) == json.loads(json.dumps(w.new_table(json.loads(w.EARLIER.read_bytes()))))
