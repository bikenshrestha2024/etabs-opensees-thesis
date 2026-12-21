"""Geometry, simultaneous apex actions and M6 screening limits.

[REF diagonal_screen.py.md, diagonal_select.py.md, apex_projection.py.md, chevron_screen.py.md]
"""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from tools.kobe_recovery import diagonal_screen as screen
from tools.kobe_recovery import diagonal_select as select
from tools.kobe_recovery.apex_projection import axes
from tools.kobe_recovery.chevron_screen import apex


def mirrored_bays(levels):
    """Ten bays per level, with lower nodes on opposite sides of the plan."""
    nodes, links = {}, []
    for level in levels:
        z = level * 3.8
        for bay, axis in enumerate("XXXXYYYYYY"):
            offset = 6 * (bay // 2)
            start = (18 if axis == "X" else 12) if bay % 2 else 0
            n = len(nodes) + 1
            for j, x in enumerate((start, start + 6, start, start + 6)):
                xy = [x, offset] if axis == "X" else [offset, x]
                nodes[str(n + j)] = [*xy, z - 3.8 if j < 2 else z]
            for a, b in ((n, n + 3), (n + 1, n + 2)):
                links.append(
                    {
                        "tag": 105000 + len(links),
                        "storey": level,
                        "axis": axis,
                        "bay": bay,
                        "nodes": [a, b],
                        "node_i": a,
                        "node_j": b,
                        "parameters": {"Cd": 6283, "alpha": 0.4, "K": screen.s.K},
                    }
                )
    # Separate partners and reverse tag order so list order cannot imply slope.
    return links[1::2][::-1] + links[::2], nodes


@pytest.mark.parametrize("levels", [(13,), (13, 25)])
@pytest.mark.parametrize("family,copies", [("Single", 1), ("Twin", 2)])
@pytest.mark.parametrize(
    "pattern,x_in,y_in",
    [
        ("In", True, True),
        ("Out", False, False),
        ("XY", True, False),
        ("YX", False, True),
    ],
)
def test_mirrored_slopes_and_unit_counts(levels, family, copies, pattern, x_in, y_in):
    links, nodes = mirrored_bays(levels)
    ix, units = screen.schedule(links, nodes, family + pattern, 5000)
    assert len(units) == len({u["tag"] for u in units}) == 10 * len(levels) * copies
    assert len(set(ix)) == 10 * len(levels)
    for j, unit in zip(ix, units, strict=True):
        source = links[j]
        assert unit["nodes"] == source["nodes"]
        assert unit["parameters"] == dict(source["parameters"], Cd=5000)
        assert source["parameters"]["Cd"] == 6283
        a, b = (nodes[str(n)] for n in unit["nodes"])
        k = "XY".index(unit["axis"])
        rises_to_right = (x_in, y_in)[k] != bool(unit["bay"] % 2)
        assert b[k] - a[k] == (6 if rises_to_right else -6)
        assert {u["tag"] for i, u in zip(ix, units, strict=True) if i == j} == {
            source["tag"] + 800000 * c for c in range(copies)
        }


def test_crossed_keeps_every_original_chord_and_rejects_shifted_bay():
    links, nodes = mirrored_bays((13,))
    ix, units = screen.schedule(links, nodes, "Crossed", 5471)
    assert sorted(ix) == list(range(20))
    assert {r["tag"] for r in units} == {r["tag"] for r in links}
    for n in links[0]["nodes"]:
        nodes[str(n)][0] += 1  # Still a valid Y diagonal, now a different bay.
    with pytest.raises(ValueError, match="same bay"):
        screen.schedule(links, nodes, "TwinIn", 5471)


def beam_bay(axis):
    nodes = {}
    for j, z in enumerate((0, 3.8)):
        for i, x in enumerate((0, 3, 6), 1):
            nodes[str(i + 3 * j)] = [x, 0, z] if axis == "X" else [0, x, z]
    frames = [
        {"category": "BEAM", "nodes": pair} for pair in ([1, 2], [3, 2], [5, 4], [5, 6])
    ]
    links = [{"axis": axis, "nodes": pair} for pair in ([1, 6], [3, 4])]
    return {"nodes": nodes, "frames": frames}, links


@pytest.mark.parametrize("axis", ["X", "Y"])
@pytest.mark.parametrize("inverted", [False, True])
def test_concurrent_apex_load_uses_signed_legs_at_vertical_peak(axis, inverted):
    mesh, links = beam_bay(axis)
    legs = axes(mesh, links)
    assert legs == {"V": [[2, 6], [2, 4]], "Inverted": [[1, 5], [3, 5]]}
    pairs = legs["Inverted" if inverted else "V"]
    # Opposite large forces give horizontal demand only at t0. At t2 the
    # compressive and tensile legs have signed sum -16 and difference -24.
    forces = np.array([[100, -100], [6, 6], [-20, 4]], dtype=float)
    length = math.hypot(3, 3.8)
    vertical = (16 if inverted else -16) * 3.8 / length
    for sign in (-1, 1):
        mag, node, step, fz, h = apex(sign * forces, pairs, mesh["nodes"], inverted)
        assert (node, step) == (5 if inverted else 2, 2)
        assert mag == pytest.approx(abs(vertical))
        assert fz == pytest.approx(sign * vertical)
        assert h == pytest.approx(24 * 3 / length)


@pytest.mark.parametrize("frame", [0, 1, 2, 3])
def test_apex_requires_beam_on_each_side_at_both_elevations(frame):
    mesh, links = beam_bay("Y")
    mesh["frames"][frame]["category"] = "BRACE"
    with pytest.raises(ValueError, match="Missing beam continuity"):
        axes(mesh, links)


def test_apex_rejects_ambiguous_work_point_and_reused_leg():
    mesh, links = beam_bay("X")
    with pytest.raises(ValueError, match="two distinct legs"):
        axes(mesh, [links[0], links[0]])
    mesh["nodes"]["7"] = mesh["nodes"]["2"]
    with pytest.raises(ValueError):
        axes(mesh, links)


def cases():
    return [
        {
            "event": f"motion-{i // 2}",
            "axis": ("XY", "YX")[i % 2],
            "drift": i / 10,
            "roof": 100 - i,
            "force": 2985 + i,
            "stroke": 125 - i,
            "speed": 0.1,
            "accel": 2,
            "base": 1000,
            "balance_pct": 0.01,
        }
        for i in range(16)
    ]


def test_envelope_uses_independent_maxima_and_inclusive_limits():
    result = select.envelope(cases())
    assert result["mean_drift"] == pytest.approx(0.75)
    assert result["drift"] == 1.5 and result["roof"] == 100
    assert result["force"] == 3000 and result["stroke"] == 125
    assert select.eligible(result)
    assert not select.eligible(dict(result, force=3000.01))
    assert not select.eligible(dict(result, stroke=125.01))


def test_rating_checks_fastest_piston_from_any_run_and_adds_travel_once():
    trials = [
        {"factor": 1.15, "force": 2800, "speed": 0.08, "stroke": 90},
        {"factor": 0.85, "force": 2200, "speed": 0.09, "stroke": 100},
        {"factor": 1.0, "force": 2600, "speed": 0.07, "stroke": 115},
    ]
    rated = select.rating(trials, 5000)
    assert rated == {"force": 2800, "stroke": 125}
    assert select.eligible(rated)
    trials[1]["speed"] = 0.20
    rated = select.rating(trials, 5000)
    assert rated["force"] == pytest.approx(5750 * 0.20**0.4)
    assert all(map(select.eligible, trials)) and not select.eligible(rated)
    trials[1]["speed"] = 0.09
    trials[2]["stroke"] = 115.01
    assert not select.eligible(select.rating(trials, 5000))
    for broken in (trials[:2], trials[:2] + [trials[1]]):
        with pytest.raises(ValueError, match="Missing coefficient extremes"):
            select.rating(broken, 5000)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.01])
def test_envelope_rejects_invalid_response(bad):
    rows = cases()
    rows[-1]["speed"] = bad
    with pytest.raises(ValueError, match="Incomplete envelope"):
        select.envelope(rows)


def test_envelope_rejects_missing_or_duplicate_events():
    rows = cases()
    for broken in (rows[:-1], rows[:-1] + [rows[0]]):
        with pytest.raises(ValueError, match="Incomplete envelope"):
            select.envelope(broken)


def test_twin_refinement_uses_repeated_projection_and_fine_results(monkeypatch):
    motion = SimpleNamespace(
        x_m_s2=[1, 2],
        y_m_s2=[3, 4],
        duration_s=0.01,
        dt_s=0.01,
        event="Kobe",
        orientation="XY",
    )
    steps = []
    coarse = np.array([100.4])

    def solve(modes, ag, dt, cd, step):
        steps.append(step)
        np.testing.assert_array_equal(modes["axial"], [[-3], [-3]])
        np.testing.assert_array_equal(cd, [5000, 5000])
        np.testing.assert_array_equal(ag, [[1, 3], [2, 4]])
        peak = coarse if step == 0.0025 else np.array([100.0])
        f = np.repeat(peak, 2)
        u = np.array([[-2.0]])
        return peak, (None, u, u, u, u, f, f / 10000, f / 1000, f / 10, 0, 0, 0.0001)

    monkeypatch.setattr(screen.s, "solve", solve)
    args = ({"axial": np.array([[2], [-3]])}, [1, 1], motion, 5000)
    row, _, _ = screen.run(*args, refine=True)
    assert steps == [0.0025, 0.00125]
    assert row["refinement"] == pytest.approx(0.004)
    assert (row["force"], row["stroke"], row["work"]) == (100, 10, 20)
    coarse[0] = 100.6
    with pytest.raises(ValueError, match="Refine integration"):
        screen.run(*args, refine=True)
