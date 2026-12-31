"""Where bars and stirrup legs stand: beams, columns, coupling beams and braces. [REF docs/source/components/nbc105/member_details.py.md]"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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


def test_column_stirrups_are_even_and_every_corner_holds_a_main_bar():
    """The user on 31 December 2026: the stirrup spacing was right, the main bars have to go to their corners."""
    for name in {m["start"] for m in details.members("M0", "Column")}:
        s = details.sections()[name]
        across, up = details.leg_places(s)
        assert (len(across), len(up)) == (s["legs_y"], s["legs_z"]) and across == up
        steps = [b - a for a, b in zip(across, across[1:])]
        assert max(steps) - min(steps) < 1e-6 and max(steps) <= 300                            # NBC Annex A 4.2.3(d), p. 65
        bars, outer = details.drawn_bars(s), max(abs(y) for y, _, _ in s["bars"])
        assert sorted(d for *_, d in bars) == sorted(d for *_, d in s["bars"])                 # the same bars, only their places differ
        for v in across:                                                                    # a leg and its bar differ by the half diameters at most
            for face in (1, -1):
                assert any(abs(z - face * outer) < 1 and abs(y - v) < 32 for y, z, _ in bars) and any(abs(y - face * outer) < 1 and abs(z - v) < 32 for y, z, _ in bars)
        gap = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5 - (a[2] + b[2]) / 2 for k, a in enumerate(bars) for b in bars[:k])
        assert gap >= 1.5 * 25                                                                # IS 456 26.3.2 asks for one bar diameter in beams, more room in a column
        assert details.open_corners(s) == []


def test_beam_stirrups_are_even_and_their_corners_touch_the_main_bars():
    for name in {m[z] for m in details.members("M0", "Beam") for z in ("start", "middle", "end") if m[z]}:
        s = details.sections()[name]
        across, _ = details.leg_places(s)
        steps, reach = [b - a for a, b in zip(across, across[1:])], max(abs(z) for _, z, _ in s["bars"]) - 100
        assert max(steps) - min(steps) < 1e-6
        bars = details.drawn_bars(s)
        for face in (1, -1):
            layer = {}
            for y, z, d in bars:
                if face * z >= reach:
                    layer.setdefault(round(z), []).append((y, d))
            row = sorted(layer[max(layer, key=lambda z: face * z)])
            assert all(b[0] - a[0] - (a[1] + b[1]) / 2 >= 24.9 for a, b in zip(row, row[1:])), name
            if len(row) >= len(across):
                assert all(min(abs(y - v) - (d + s["link_mm"]) / 2 for y, d in row) < .6 for v in across[1:-1]), name      # the outer legs have room for a stirrup of 16 mm


def test_beam_legs_without_a_bar_are_counted():
    zones = {(m["member"], z): m[z] for m in details.members("M0", "Beam") for z in ("start", "middle", "end") if m[z]}
    short = [k for k, name in zones.items() if details.open_corners(details.sections()[name])]
    assert (len(zones), len(short)) == (1778, 770)                            # row 33 of the work list has the same number
    assert len(details.open_corners(details.sections()[pick("620")["start"]])) == 4


def test_beam_bars_touch_the_stirrup_between_the_columns():
    """The model keeps the bars of beam 612 at 126 mm, where they pass under the crossing beam."""
    s = details.sections()[pick("612")["start"]]
    assert details.lower_mm(s) == (pytest.approx(65), pytest.approx(65))
    top = max(z + d / 2 for _, z, d in details.drawn_bars(s))
    assert s["depth_mm"] / 2 - top == pytest.approx(s["cover_mm"] + 16, abs=1)          # room for a stirrup of 16 mm
    assert sum(d ** 2 for *_, d in details.drawn_bars(s)) == pytest.approx(sum(d ** 2 for *_, d in s["bars"]))
    along_x = next(m for m in details.members("M0", "Beam", 9) if details.runs_along(m) == "X")
    assert details.lower_mm(details.sections()[along_x["start"]]) == (0, 0)


def test_bars_of_two_beams_do_not_cross_at_one_height():
    a, b = [(41., 81.)], [(41., 81.)]
    assert details.lowering(b, a) == 40
    assert details.lowering([(106., 146.)], a) == 0
    assert details.lowering([(41., 57.)], [(41., 57.), (82., 98.)]) == 16       # between the two layers there is room
    lower = {k: v for m in details.members("M0", "Beam") for k in ("START", "END") if m["storey"] < 12 and any(v := details.at_the_column(m, k)["still_lower_mm"])}
    assert not lower
    upper = [max(details.at_the_column(m, "START")["still_lower_mm"]) for m in details.members("M0", "Beam", 18)]
    assert max(upper) >= 20


def test_the_lowered_bars_are_free_of_every_crossing_layer():
    """Each face goes down by its own amount. Beam 402 has two bottom layers, and the crossing bars fit between them."""
    for m in details.members("M0", "Beam"):
        for end in ("START", "END"):
            joint = details.at_the_column(m, end)
            for face, down in zip((1, -1), joint["still_lower_mm"]):
                for near, far in details.layers(details.end_section(m, end), face):
                    assert all(near + down >= b - .11 or far + down <= a + .11 for f, a, b in joint["crossing"] if f == face), (m["member"], end, face)


def test_the_section_shows_the_beam_and_the_column_cut():
    figure = drawings.figure(pick("612"), "M0", "Section")
    assert len(shapes(figure, "bar")) == 13 and len(shapes(figure, "bar at the column")) == 13 and shapes(figure, "crossing")
    assert "in the beam" in words(figure) and "in the column" in words(figure)
    highest = lambda name: max(p.center[1] for p in shapes(figure, name))
    assert highest("bar") - highest("bar at the column") == pytest.approx(65)
    open_ = drawings.figure(pick("620"), "M0", "Section")
    assert len(shapes(open_, "open corner")) == 4 and "small bar" in words(open_)


def test_the_table_names_the_level_and_the_open_corners():
    rows = {(g, i): v for g, i, v in details.rows(pick("612"))}
    assert rows["Bars", "At the column"].startswith("65 mm lower")
    assert "2 inner corners" in rows["Hoops", "Corners without a bar"]
    column = {(g, i): v for g, i, v in details.rows(pick("1002", "Column", "M6"))}
    assert ("Hoops", "Corners without a bar") not in column
    assert "every stirrup corner" in column["Bars", "Place"] and "% more bending strength" in column["Bars", "In the running NLTHA"]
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
            assert outer - c["size"] / 2 >= details.WALL_COVER + wall["end_hoops"]["hoop_mm"] + wall["end_bars"][1]        # inside the wall bars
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
