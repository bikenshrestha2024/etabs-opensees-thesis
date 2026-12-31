"""Where bars and stirrup legs stand: beams, columns, coupling beams and braces. [REF docs/source/components/nbc105/member_details.py.md]"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

import pytest

from components.nbc105 import member_details as details
from components.ui import member_drawings as drawings


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


def pick(name, family="Beam", layout="M0"):
    return next(m for m in details.members(layout, family) if m["member"] == name)


def words(figure):
    return " ".join(t.get_text() for ax in figure.axes for t in ax.texts)


def shapes(figure, name):
    return [p for ax in figure.axes for p in ax.patches if p.get_gid() == name]


def test_column_bars_stand_as_singles_or_pairs_in_every_stirrup_corner():
    """The user on 31 December 2026: even stirrups, main bars in their corners, never at random. Two bars in contact are a bundle (IS 456 §26.1.1)."""
    seen = {}
    for name in {m["start"] for m in details.members("M0", "Column")}:
        s = details.sections()[name]
        across, up = details.leg_places(s)
        assert (len(across), len(up)) == (s["legs_y"], s["legs_z"]) and across == up
        steps = [b - a for a, b in zip(across, across[1:])]
        assert max(steps) - min(steps) < 1e-6 and max(steps) <= 300                            # NBC Annex A 4.2.3(d), p. 65
        bars, outer = details.drawn_bars(s), max(abs(y) for y, _, _ in s["bars"])
        assert sorted(d for *_, d in bars) == sorted(d for *_, d in s["bars"])                 # the same bars, only their places differ
        groups = []
        for bar in bars:
            near = [g for g in groups if any(((bar[0] - b[0]) ** 2 + (bar[1] - b[1]) ** 2) ** .5 < (bar[2] + b[2]) / 2 + .01 for b in g)]
            near[0].append(bar) if near else groups.append([bar])
        assert len(groups) == 4 * (len(across) - 1) and max(map(len, groups)) <= 2                # one group for every corner on the edge, nothing between
        corners = [(a, b) for a in across for b in across if across[-1] in (abs(a), abs(b))]
        for a, b in corners:
            assert any(abs(y - a) < 32 and abs(z - b) < 32 for g in groups for y, z, _ in g)
        here = {(round(y, 3), round(z, 3), d) for y, z, d in bars}
        assert here == {(-y, z, d) for y, z, d in here} == {(z, y, d) for y, z, d in here}        # the same from all four sides, bar sizes included
        for k, g in enumerate(groups):
            for other in groups[:k]:
                clear = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5 - (a[2] + b[2]) / 2 for a in g for b in other)
                assert clear >= 1.5 * sum(d * d for *_, d in g) ** .5                            # 1.5 times the diameter of a bar with the area of the pair
        seen[len(bars)] = sorted(map(len, groups)).count(2)
        assert details.open_corners(s) == []
    assert seen == {20: 0, 28: 0, 48: 20, 56: 28}


def test_beam_stirrups_are_even_and_their_corners_touch_the_main_bars():
    moved = {}
    for name in {m[z] for m in details.members("M0", "Beam") for z in ("start", "middle", "end") if m[z]}:
        s = details.sections()[name]
        across, _ = details.leg_places(s)
        steps, reach = [b - a for a, b in zip(across, across[1:])], max(abs(z) for _, z, _ in s["bars"]) - 100
        if max(steps) - min(steps) > 1e-6:                                    # a full layer leaves no room beside even legs
            moved[name] = max(abs(a - b) for a, b in zip(across, details._spread(len(across), across[-1])))
        bars = details.drawn_bars(s)
        for face in (1, -1):
            layer = {}
            for y, z, d in bars:
                if face * z >= reach:
                    layer.setdefault(round(z), []).append((y, d))
            row = sorted(layer[max(layer, key=lambda z: face * z)])
            assert all(b[0] - a[0] - (a[1] + b[1]) / 2 >= 24.9 for a, b in zip(row, row[1:])), name
            if len(row) >= len(across):
                assert all(min(abs(y - v) - (d + s["link_mm"]) / 2 for y, d in row) < .6 for v in across), name
    assert len(moved) == 8 and max(moved.values()) <= 20, moved                 # 23 of 1,778 zones


def test_beam_legs_without_a_bar_are_counted():
    zones = {(m["member"], z): m[z] for m in details.members("M0", "Beam") for z in ("start", "middle", "end") if m[z]}
    short = [k for k, name in zones.items() if details.open_corners(details.sections()[name])]
    assert (len(zones), len(short)) == (1778, 770)                            # row 33 of the work list has the same number
    assert len(details.open_corners(details.sections()[pick("620")["start"]])) == 4


def test_beam_bars_are_straight_over_the_whole_length():
    """The user on 31 December 2026: "don't haunch it". A beam line has one level from its first to its last column."""
    lines = {}
    for m in details.members("M0", "Beam"):
        way = details.runs_along(m)
        lines.setdefault((m["storey"], way, m["y1_m"] if way == "X" else m["x1_m"]), set()).add(details.beam_level(m))
        s, level = details.sections()[m["start"]], details.beam_level(m)
        assert sum(d ** 2 for *_, d in details.drawn_bars(s, level)) == pytest.approx(sum(d ** 2 for *_, d in s["bars"]))
    assert all(len(v) == 1 for v in lines.values())
    assert all(v == {(0, 0)} for (_, way, _), v in lines.items() if way == "X")
    assert all(max(max(v)) <= 41 for (k, way, _), v in lines.items() if k < 12)                  # the bars of the crossing beam are 40 mm thick
    assert max(max(max(v)) for v in lines.values()) <= 65
    for name in ("620", "612", "1124"):
        figure = drawings.figure(pick(name), "M0", "Side view")
        drawn = [l for ax in figure.axes for l in ax.lines if l.get_gid() == "bar"]
        assert drawn and all(len(set(l.get_ydata())) == 1 for l in drawn)


def test_every_main_bar_of_a_beam_sits_on_its_stirrup():
    """The user on 31 December 2026: "how would bottom bar of beam get tied to stirrup". The stirrup goes with the bars, no bar hangs free."""
    for m in details.members("M0", "Beam"):
        level = details.beam_level(m)
        for name in {m[z] for z in ("start", "middle", "end") if m[z]}:
            s = details.sections()[name]
            across, up = details.leg_places(s, level)
            bars, link = details.drawn_bars(s, level), s["link_mm"] / 2
            top, bottom = max(z + d / 2 for _, z, d in bars), min(z - d / 2 for _, z, d in bars)
            assert up[-1] - link == pytest.approx(top, abs=.15) and up[0] + link == pytest.approx(bottom, abs=.15), (m["member"], name)
            assert s["depth_mm"] / 2 - up[-1] - link >= s["cover_mm"] and s["width_mm"] / 2 - across[-1] - link >= s["cover_mm"]
            for face in (top, bottom):                                                       # a bar in both outer corners
                row = [y for y, z, d in bars if abs(abs(z - face) - d / 2) < .2]
                assert min(row) < across[0] + 60 and max(row) > across[-1] - 60
            small = details.open_corners(s, level)
            assert all(up[0] < z < up[-1] and across[0] < y < across[-1] for y, z in small)


def test_no_stirrup_leg_runs_through_a_main_bar():
    """A leg stands beside the bar that it holds."""
    levels = {}
    for family in ("Beam", "Column"):
        for m in details.members("M0", family):
            for name in {m[z] for z in ("start", "middle", "end") if m[z]}:
                levels.setdefault(name, set()).add(details.beam_level(m) if family == "Beam" else (0., 0.))
    for name, level in ((n, v) for n, all_ in levels.items() for v in all_):
        s = details.sections()[name]
        (across, up), link = details.leg_places(s, level), s["link_mm"]
        bars = [*details.drawn_bars(s, level), *((*p, details.SMALL_BAR) for p in details.open_corners(s, level))]
        for y, z, d in bars:
            assert all(abs(y - v) >= (d + link) / 2 - .1 for v in across) and all(abs(z - v) >= (d + link) / 2 - .1 for v in up), (name, y, z, d)
        for k, a in enumerate(bars):
            assert all(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5 >= (a[2] + b[2]) / 2 - .1 for b in bars[:k]), (name, a)
        rows = {}
        for y, z, d in details.drawn_bars(s, level):
            rows.setdefault((round(z), d), []).append(y)
        if len(across) % 2 == 0:                                              # without a leg in the middle both halves are the same
            assert all(sum(sorted(row)[k] + sorted(row)[-1 - k] for k in range(len(row))) == pytest.approx(0, abs=.5) for row in rows.values()), name


def test_wall_end_hoops_match_the_main_bars_and_clear_the_plate():
    """The user on 31 December 2026: the stirrups of the confined ends have to match the main bars. No leg crosses the steel plate."""
    kinds = {}
    for m in details.members("M0", "Shear wall"):
        w, e = details.wall(m["member"]), details.wall_end(m)
        half, link, end = m["plate_mm"] / 2, w["end_hoops"]["hoop_mm"], w["end_zone_mm"]
        count, size = int(w["end_bars"][0]), w["end_bars"][1]
        assert len(e["bars"]) == count and len({x for x, _, _ in e["bars"]}) == count // 2
        assert all(abs(y) + d / 2 == pytest.approx(300 - details.WALL_COVER - w["horizontal_bars"][0]) for _, y, d in e["bars"])        # inside the horizontal bars, on the hoop
        for x, y, d in e["bars"]:                                                            # each main bar has a tie on its side of the plate
            tie = [t for t in e["ties"] if t[0][1] * y > 0 and abs(abs(t[0][0] - x) - (d + link) / 2) < .1 and t[0][0] == t[1][0]]
            corner = [h for h in e["hoops"] if h[1] * y > 0 and min(abs(h[0] - x), abs(h[2] - x)) < d / 2 + link + 1]
            assert 1 <= len(tie) + len(corner) <= 2                                             # the middle bar of an odd row has one on both sides
        for x0, y0, x1, y1 in e["hoops"]:
            assert min(abs(y0), abs(y1)) - link / 2 >= half + 19.9 and max(abs(y0), abs(y1)) == pytest.approx(300 - details.WALL_COVER - w["horizontal_bars"][0] + link / 2)
            assert y0 * y1 > 0
        assert len(e["hoops"]) == 2 and all(a[1] * b[1] > 0 for a, b in e["ties"])
        ends = [q for tie in e["ties"] for q in tie] + [(x, y) for x0, y0, x1, y1 in e["hoops"] for x in (x0, x1) for y in (y0, y1)]
        held = [(x, y, d) for x, y, d in e["bars"]] + [(x, y, details.SMALL_BAR) for x, y in e["small"]]
        for x, y in ends:                                                                     # a bar at every hook and corner
            assert any(((x - a) ** 2 + (y - b) ** 2) ** .5 <= 1.5 * (d / 2 + link) for a, b, d in held), (m["member"], x, y)
        along = sorted({round(v, 1) for x0, _, x1, _ in e["hoops"] for v in (x0, x1)} | {round(a[0], 1) for a, b in e["ties"] if a[0] == b[0]})
        assert max(b - a for a, b in zip(along, along[1:])) <= w["end_hoops"]["link_mm"]
        kinds[end] = count // 2, len(e["small"])
    assert {k: v[0] for k, v in kinds.items()} == {400: 3, 800: 6, 1200: 9}
    wall = details.members("M0", "Shear wall", 1)[0]
    figure = drawings.figure(wall, "M0", "Section")
    assert not shapes(figure, "open corner") and shapes(figure, "small bar")
    assert len(shapes(figure, "end hoop")) == 2 * (2 if details.wall(wall["member"])["length_mm"] <= 2000 else 1)
    rows = {(g, i): v for g, i, v in details.rows(wall)}
    assert "at every main bar" in rows["Hoops", "Ties"]


def test_bars_of_two_beams_do_not_cross_at_one_height():
    a, b = [(41., 81.)], [(41., 81.)]
    assert details.lowering(b, a) == 40
    assert details.lowering([(106., 146.)], a) == 0
    assert details.lowering([(41., 57.)], [(41., 57.), (82., 98.)]) == 16       # between the two layers there is room


def test_the_straight_bars_are_free_of_every_crossing_layer():
    for m in details.members("M0", "Beam"):
        for end in ("START", "END"):
            joint = details.at_the_column(m, end)
            for face, name in ((1, "top"), (-1, "bottom")):
                for near, far in joint["own"][name]:
                    assert all(near >= b - .11 or far <= a + .11 for f, a, b in joint["crossing"] if f == face), (m["member"], end, face)


def test_the_section_shows_the_beam_and_the_column_cut():
    figure = drawings.figure(pick("612"), "M0", "Section")
    assert len(shapes(figure, "bar")) == 13 and len(shapes(figure, "bar at the column")) == 13 and shapes(figure, "crossing")
    assert "in the beam" in words(figure) and "in the column" in words(figure)
    highest = lambda name: max(p.center[1] for p in shapes(figure, name))
    assert highest("bar") == pytest.approx(highest("bar at the column"))                 # straight bars, one height in both cuts
    small = shapes(figure, "small bar")
    assert len(small) == len(details.open_corners(details.sections()[pick("612")["start"]], details.beam_level(pick("612")))) == 2      # three bars for four legs at the bottom
    main = [(p.center, p.radius) for p in shapes(figure, "bar")]
    assert all(((p.center[0] - c[0]) ** 2 + (p.center[1] - c[1]) ** 2) ** .5 >= p.radius + r - .1 for p in small for c, r in main)
    assert "small bars" in words(figure)


def test_the_table_names_the_level_and_the_small_bars():
    rows = {(g, i): v for g, i, v in details.rows(pick("612"))}
    assert rows["Bars", "Level"].startswith("straight, 40 mm inside") and rows["Bars", "In the running NLTHA"].startswith("65 mm inside")
    assert "every main bar sits on a leg" in rows["Hoops", "Height"]
    assert "Ø12 in the stirrup corners" in rows["Bars", "Small bars"]
    roof = {(g, i): v for g, i, v in details.rows(pick("1124"))}
    assert roof["Bars", "Level"].startswith("straight, ") and "not yet lower" in roof["Bars", "In the running NLTHA"]
    column = {(g, i): v for g, i, v in details.rows(pick("1002", "Column", "M6"))}
    assert "one bar in every stirrup corner" in column["Bars", "Place"] and "bending strength" in column["Bars", "In the running NLTHA"]
    lower = {(g, i): v for g, i, v in details.rows(pick("100", "Column", "M0"))}
    assert lower["Bars", "Place"].startswith("28 pairs")
    assert all(len(v) <= 74 for m in details.members("M6") for _, _, v in details.rows(m))                                 # longer values are cut in the form


def test_the_side_view_has_columns_and_crossing_bars():
    beam = pick("612")
    ends = details.supports(beam)
    assert {e["kind"] for e in ends} <= {"column", "wall"} and all(e["half_m"] == (.65 if e["kind"] == "column" else .3) for e in ends)
    places = drawings.hoop_places(beam)
    assert places[0] == pytest.approx(ends[0]["half_m"] + .05) and places[-1] < beam["length_m"] - ends[1]["half_m"]
    figure = drawings.figure(beam, "M0", "Side view")
    assert len(shapes(figure, "support")) == 2


def test_coupling_beams_have_a_mesh_and_a_diagonal_at_each_side():
    """NBC 105:2025 Annex A Fig. 5-1, p. 80. ACI 318-25 §18.10.7.4(c), p. 368: 0.002 bw s in both directions, not over 305 mm."""
    mesh = details.COUPLING_MESH
    assert 2 * 3.1416 / 4 * mesh["size_mm"] ** 2 / mesh["spacing_mm"] >= .0025 * 600 - 1e-3 and mesh["spacing_mm"] <= 305
    for storey in range(1, 26):
        for m in details.members("M0", "Coupling beam", storey):
            c = drawings.cage(m)
            inside = details.WALL_COVER + 2 * mesh["size_mm"]
            wall = details.wall(details.members("M0", "Shear wall", storey)[0]["member"])
            outer = 300 - c["side_mm"] - c["size"]                               # face to the centre of the outer diagonal bars
            assert outer - c["size"] / 2 - c["hoop"] >= inside                    # diagonal stirrups inside the mesh
            assert outer - c["size"] / 2 >= details.WALL_COVER + wall["horizontal_bars"][0] + wall["end_bars"][1]        # inside the wall bars
            assert outer - c["size"] / 2 >= details.WALL_COVER + wall["horizontal_bars"][0] + wall["web_bars"][0]
            assert c["side_mm"] - c["wide_mm"] / 2 - m_plate(storey) / 2 >= 25
            assert 1e3 * c["tan"] + (c["high_mm"] / 2 - c["hoop"]) / c["cos"] <= 750 - details.WALL_COVER - mesh["size_mm"]
    rows = {(g, i): v for g, i, v in details.rows(details.members("M0", "Coupling beam", 5)[0])}
    assert rows["Bars", "Horizontal, each face"].startswith("Ø12 at 150 mm") and rows["Bars", "Vertical, closed hoops"].startswith("Ø12 at 150 mm")
    figure = drawings.figure(details.members("M0", "Coupling beam", 5)[0], "M0", "Section")
    assert len(shapes(figure, "bar")) == 28 and len(shapes(figure, "mesh")) == 28


def m_plate(storey):
    return details.members("M0", "Shear wall", storey)[0]["plate_mm"]


def test_the_brace_drawing_has_the_real_storey_height():
    for layout, family, storey in (("M6", "Steel brace", 13), ("M6", "Damper", 13), ("M5", "Steel brace", 25)):
        m = details.members(layout, family, storey)[0]
        frame = details.brace_frame(m)
        assert frame["high_m"] == pytest.approx(3.8) and frame["bay_m"] == pytest.approx(6.)
        assert frame["upper_mm"][1] in (950, 1050, 1150) and frame["lower_mm"][1] in (950, 1050, 1150)
        assert 2. < frame["clear_m"] < m["length_m"]
        figure = drawings.figure(m, layout, "Side view")
        beams = sorted(p.get_y() + p.get_height() / 2 for p in shapes(figure, "beam"))
        assert beams[1] - beams[0] == pytest.approx(3.8)
        assert "3,800" in words(figure)
    assert "3D view" in drawings.views("Steel brace") and "3D bars" not in drawings.views("Steel brace")


def test_a_damper_at_the_core_ends_at_the_wall():
    m = pick("1226", "Damper", "M6")
    assert [e["kind"] for e in details.brace_frame(m)["ends"]] == ["column", "wall"]


def test_the_drawn_hoops_confine_as_well_as_the_hoops_of_the_running_models():
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "docs/validation/20261231_MEMBER_DETAILS/wall_ends.py"
    spec = importlib.util.spec_from_file_location("wall_ends", path)
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    ends, beams = made.wall_rows(), made.beam_rows()
    assert sum(r["piers"] for r in ends) == 225 and sum(r["zones"] for r in beams) == 1778
    assert all(r["confined_drawing_MPa"] >= r["confined_model_MPa"] - .01 for r in ends + beams)
    assert all(r["force_drawing_kN"] > .95 * r["force_model_kN"] and r["ash_one_leg_mm2"] > r["ash_needed_mm2"] for r in ends)
