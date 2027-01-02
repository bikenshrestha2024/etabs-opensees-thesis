"""Drawings of one member. [REF docs/source/components/ui/member_drawings.py.md]"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from components.nbc105 import member_details as details
from components.ui import member_drawings as drawings

PICKS = (("M0", "Beam", 13), ("M0", "Beam", 3), ("M0", "Column", 1), ("M6", "Shear wall", 1), ("M0", "Coupling beam", 5), ("M5", "Steel brace", 25), ("M2", "Damper", 13))


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


@pytest.mark.parametrize("layout, family, storey", PICKS)
def test_every_view_of_every_family_draws(layout, family, storey):
    member = details.members(layout, family, storey)[0]
    for view in drawings.views(family):
        figure = drawings.figure(member, layout, view)
        assert figure.axes and any(ax.has_data() or ax.patches or ax.texts for ax in figure.axes), view
        assert member["member"] in figure._suptitle.get_text()


def test_all_bars_lie_inside_the_hoop():
    for name, s in details.sections().items():
        inside = s["cover_mm"] + s["link_mm"]
        for y, z, d in s["bars"]:
            assert abs(y) + d / 2 <= s["width_mm"] / 2 - inside + .6, name
            assert abs(z) + d / 2 <= s["depth_mm"] / 2 - inside + .6, name


def test_the_section_shows_every_bar_and_its_size():
    member = next(m for m in details.members("M0", "Beam") if m["member"] == "251")
    figure = drawings.figure(member, "M0", "Section")
    circles = [p for ax in figure.axes for p in ax.patches if p.get_gid() == "bar"]
    assert len(circles) == 16
    words = " ".join(t.get_text() for ax in figure.axes for t in ax.texts)
    assert words.count("5Ø32") == 2 and "650" in words and "1,050" in words and "cover 25" in words


def test_the_side_view_has_the_real_hoop_spacing():
    member = next(m for m in details.members("M0", "Column") if m["storey"] == 1)
    spacing = details.sections()[member["start"]]["pitch_mm"]
    places = drawings.hoop_places(member)
    steps = {round(b - a, 6) for a, b in zip(places, places[1:])}
    assert max(steps) == pytest.approx(spacing / 1e3)


def test_the_stress_strain_view_names_the_strengths():
    member = details.members("M0", "Column", 1)[0]
    figure = drawings.figure(member, "M0", "Stress and strain")
    words = " ".join(t.get_text() for ax in figure.axes for t in (*ax.texts, *(ax.get_legend().get_texts() if ax.get_legend() else ())))
    assert "Unconfined" in words and "Confined" in words and "36" in words and "cube 45" in words


def test_a_recorded_loop_is_drawn_beside_the_calculated_one():
    member = next(m for m in details.members("M0", "Beam") if m["member"] == "251")
    loop = dict(x=[0, .001, 0, -.001], y=[0, 500, 0, -500], xlabel="Curvature (1/km)", ylabel="Moment (kN·m)", scale=1000, where="start of the beam", run="M0 Gorkha XY")
    figure = drawings.figure(member, "M0", "Hysteresis", loop=loop)
    assert any("M0 Gorkha XY" in t.get_text() for ax in figure.axes for t in (ax.title, *ax.texts, *(ax.get_legend().get_texts() if ax.get_legend() else ())))


@pytest.mark.parametrize("axis, expected", [("Y", 2), ("Z", 1)])
def test_local_y_benchmark_only_shares_axes_with_local_y(axis, expected):
    member = details.members("M0", "Column", 1)[0]
    loop = dict(x=[.001, .002], y=[-420, -490], xlabel=f"Local {axis} curvature (1/km)",
                ylabel="Moment (kN·m)", scale=1000, axis=axis, where="lower end", run="M0 Gorkha XY")
    ax = drawings.figure(member, "M0", "Hysteresis", loop=loop).axes[0]
    labels = [l.get_text() for l in ax.get_legend().get_texts()]
    assert len(labels) == expected and "Earthquake run" in labels[-1]
    assert axis == "Z" or ("Y" in labels[0] and "kN" in labels[0])
    assert ax.get_ylim()[0] < -490 and ax.get_ylim()[1] > -420


def test_dashpot_law_is_signed_and_nameplate_is_a_target():
    figure = drawings.figure(details.members("M2", "Damper")[0], "M2", "Force and speed")
    ax = figure.axes[0]
    v, force = ax.lines[0].get_data()
    assert min(v) < 0 < max(v) and np.allclose(force, -force[::-1]) and force[len(v) // 2] == 0
    assert "dashpot" in ax.get_xlabel().lower()
    assert any("target" in t.get_text().lower() for t in ax.get_legend().get_texts())


def test_the_calculated_loops_reach_the_named_strengths():
    beam = details.members("M0", "Coupling beam", 5)[0]
    strength = details.curves()["hinges"][beam["member"]]["points"][0][1]
    assert max(drawings.calculated(beam)[1]) == pytest.approx(strength, rel=.01)
    brace, b = details.members("M1", "Steel brace")[0], details.curves()["brace"]
    force = drawings.calculated(brace)[1]
    assert b["nominal_tension_kN"] < max(force) < 1.1 * b["nominal_tension_kN"] and .9 < -min(force) / b["nominal_compression_kN"] < 1.1
    move, force = drawings.calculated(details.members("M2", "Damper")[0])[:2]
    assert move[0] == move[-1] and force[0] == force[-1]                      # a closed loop


def test_the_diagonals_are_drawn_as_designed():
    """Two bars side by side, one diagonal on each side of the wall plate, and the cage stays inside the cover at the wall face."""
    for storey, count, rows in ((1, 14, 7), (11, 10, 5), (18, 6, 3), (25, 12, 6)):
        cage = drawings.cage(details.members("M0", "Coupling beam", storey)[0])
        assert (cage["count"], cage["rows"]) == (count, rows)
        assert cage["side_mm"] - cage["wide_mm"] / 2 >= 55 / 2 + 25           # clear of the 55 mm plate
        assert cage["side_mm"] + cage["wide_mm"] / 2 <= 300 - 40
        assert 1000 * cage["tan"] + cage["high_mm"] / 2 / cage["cos"] <= 750 - 40 + 1


def test_the_drawings_keep_their_scale_without_warnings(caplog):
    for layout, family, storey in PICKS:
        figure = drawings.figure(details.members(layout, family, storey)[0], layout)
        figure.canvas.draw()
    assert not caplog.records


@pytest.mark.parametrize("length, end, middle", [(2., "400 mm", "1,200 mm"), (4., "800 mm", "2,400 mm"), (6., "1,200 mm", "3,600 mm")])
def test_a_wall_shows_the_length_of_both_boundary_elements_and_of_the_central_part(length, end, middle):
    """The user asked for these lengths. The walls along Y are 6 m long and had no drawing at all. NBC 105:2025 Annex A §5.3(2), p. 78: 0.2 times the length."""
    member = next(m for m in details.members("M6", "Shear wall", 1) if m["length_m"] == length)
    assert details.wall(member["member"])["end_zone_mm"] == pytest.approx(.2 * 1e3 * length)
    for view in ("Section", "Side view"):
        found = [t.get_text() for ax in drawings.figure(member, "M6", view).axes for t in ax.texts]
        assert sum(t.startswith(end) and "boundary" in t for t in found) >= 2 and sum(t.startswith(middle) and "central" in t for t in found) >= 1, view
    rows = {(a, b): c for a, b, c in details.rows(member)}
    assert rows["Size", "Boundary elements"] == f"{end} at each end, 0.20 × length, NBC 105:2025 Annex A §5.3(2), p. 78"
    assert rows["Size", "Central part"] == f"{middle}, 0.60 × length"


@pytest.mark.parametrize("length", [2., 4., 6.])
def test_the_bars_of_a_wall_in_3d_have_the_true_length(length):
    """A long wall was cut to 2 m, so its ends looked longer than the part between them."""
    member = next(m for m in details.members("M6", "Shear wall", 1) if m["length_m"] == length)
    ax = next(a for a in drawings.figure(member, "M6", "3D bars").axes if hasattr(a, "get_zlim"))
    assert ax.get_xlim() == pytest.approx((0, length))
    assert f"{200 * length:,.0f} + {600 * length:,.0f} + {200 * length:,.0f} mm" in " ".join(t.get_text() for t in ax.texts)
