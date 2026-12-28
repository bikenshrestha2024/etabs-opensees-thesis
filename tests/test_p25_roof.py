"""P25 detail-only checks for the 28 roof headers."""

import math
from collections import Counter
from pathlib import Path

import pytest

from components.nbc105 import p25_roof as roof


def test_candidate_actual_straight_paths_and_cover():
    rows = roof.paths(6000, 8000)
    assert len(rows) == len({r["id"] for r in rows})
    assert Counter(r["kind"] for r in rows) == {
        "diagonal": 32,
        "trim": 16,
        "jamb": 16,
        "boundary": 18,
    }
    for r in rows:
        if r["kind"] == "diagonal":
            assert math.dist(r["a"], r["b"]) == pytest.approx(
                3500 + 2000 / math.cos(math.radians(7.75))
            )
    assert roof.dimensions()["side_mm"] > 5
    assert roof.dimensions()["trim_mm"] > 5
    assert roof.dimensions()["seat_mm"] > 100
    assert roof.dimensions()["hoop_use"] < 1
    assert roof.dimensions()["roof_mm"] > 70
    with pytest.raises(ValueError):
        roof.paths(6000, 8500)


def test_archived_replay_force_and_end_count():
    records = roof.end_rows(
        Path(__file__).parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    )
    assert len(records) == 56
    assert max(r["use"] for r in records) == pytest.approx(0.966884, abs=1e-5)
    assert all(r["pairs"] == 25 and r["use"] < 1 for r in records)


def test_shifted_has_its_own_seats_and_bars():
    with pytest.raises(ValueError):
        roof.shifted_paths(6000, 8000)
    axes = roof.shifted_paths(6000, 8500)
    assert roof.clearance(axes) == pytest.approx(21)
    assert len([r for r in axes if r["kind"] == "diagonal"]) == 72
    d = roof.shifted_dimensions()
    assert d["seat_mm"] > 300 and d["roof_mm"] > 25 and d["side_mm"] > 0
    assert d["trim_mm"] > 10 and d["hoop_use"] < 1


def test_capsules_intersection_and_duplicate():
    a = {"id": "a", "a": (0, 0, 0), "b": (2, 2, 0), "diameter": 1}
    b = {"id": "b", "a": (2, 0, 0), "b": (0, 2, 0), "diameter": 1}
    assert roof.clearance([a, b]) == pytest.approx(-1)
    with pytest.raises(ValueError):
        roof.clearance([a, a])


@pytest.mark.parametrize(
    "x,shift,hoop,gap", [(8000, False, 16, 32), (8500, True, 12, 21)]
)
def test_two_leaf_alternative(x, shift, hoop, gap):
    axes = roof.bridge_paths(6000, x, shifted=shift)
    assert roof.clearance(axes) == pytest.approx(gap)
    for sign in (-1, 1):
        bars = [
            b
            for b in axes
            if b["kind"] == "diagonal" and sign * (b["b"][2] - b["a"][2]) > 0
        ]
        y = [b["a"][1] - 6000 for b in bars]
        assert min(y) < 0 < max(y)
        assert (max(y) - min(y) + bars[0]["diameter"] + 2 * hoop) == 300
    assert roof.bridge_dimensions(shifted=shift)["side_mm"] == pytest.approx(
        1 if shift else 5
    )
    if not shift:
        assert len([b for b in axes if b["kind"] == "jamb"]) == 24
        assert roof.bridge_dimensions()["jamb_area_mm2"] > 6283.19
    assert roof.bridge_dimensions(shifted=shift)["hoop_use"] < 1


@pytest.mark.parametrize("bad", ["missing", "duplicate", "invalid"])
def test_force_integrity(bad):
    root = Path(__file__).parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    rows = roof.read(root / "Details/Roof/Forces.csv")
    if bad == "missing":
        rows.pop()
    elif bad == "duplicate":
        rows.append(rows[0])
    else:
        rows[0]["N_kN"] = "nan"
    with pytest.raises(ValueError):
        roof.end_rows(root, rows)


def test_public_outputs_reproduce():
    root = Path(__file__).parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    out = root / "Details/Roof"
    rows = roof.end_rows(root)
    assert roof.html(rows, roof.geometry_rows()[0]) == (out / "index.html").read_text(
        "utf-8"
    )
    for file, records in (
        ("Axes", roof.axis_rows()),
        ("Bridge_axes", roof.axis_rows(bridge=True)),
        ("Shifted_axes", roof.axis_rows(True)),
        ("Shifted_bridge_axes", roof.axis_rows(True, bridge=True)),
        ("Ends", rows),
    ):
        for record, source in zip(records, roof.read(out / f"{file}.csv"), strict=True):
            assert record.keys() == source.keys()
            for key, value in record.items():
                if isinstance(value, float):
                    assert float(source[key]) == pytest.approx(value, abs=1e-8)
                else:
                    assert str(value) == source[key]
    dims = roof.geometry_rows()
    assert [r["width_mm"] for r in dims] == [300, 128, 300, 134]


def test_staggering_cannot_clear_full_width_links():
    variants = roof.link_windows()
    assert all(r["blocked_mm"] > r["pitch_limit_mm"] for r in variants)
    assert variants[-1]["blocked_mm"] == pytest.approx(95.7907, abs=1e-4)
    assert variants[-1]["pitch_limit_mm"] == pytest.approx(89.0492, abs=1e-4)


def test_changing_angle_and_row_pitch_has_little_room_for_crossings():
    folder = (
        Path(__file__).parents[1]
        / "REPORTS/STUDIES/R90/Standalone/Plate25/Details/Roof"
    )
    trials = list(roof.sweep(roof.read(folder / "Forces.csv")))
    assert len(trials) == 77
    assert max(r["crossing_margin_upper_mm"] for r in trials) == pytest.approx(
        0.91894, abs=0.00001
    )
    assert all(r["release"] == "OPEN" for r in trials)
    reference = next(
        r for r in trials if r["angle_deg"] == 7.75 and r["row_pitch_mm"] == 64
    )
    assert reference["blocked_mm"] == pytest.approx(
        roof.link_windows()[-1]["blocked_mm"]
    )
