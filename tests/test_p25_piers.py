"""Regression checks for the plated return walls. [REF docs/source/components/nbc105/p25_piers.py.md]"""

import csv
from pathlib import Path

import pytest

from components.nbc105 import p25_piers as piers


def test_shift_cannot_hide_central_seat_conflict():
    side = piers.option(2500, 2000)
    assert side["centre_mm"] == 3000
    assert side["min_local_ratio"] > 4
    assert side["lower_seat_margin_mm"] == pytest.approx(-475.48, abs=0.01)
    assert side["roof_seat_margin_mm"] > 0
    assert side["length_flags"] == 0
    assert side["seat_conflict_headers"] == 672
    assert side["net_added_m3"] == 0


def test_candidate_is_separate_from_the_baseline():
    old, trial = piers.option(2000, 2000), piers.option(2500, 1500)
    assert old["length_flags"] == 700
    assert trial["length_flags"] == trial["seat_conflict_headers"] == 0
    assert trial["net_added_m3"] == pytest.approx(69.0)
    assert trial["plate_added_m3"] == pytest.approx(4.75)
    assert trial["min_local_ratio"] == pytest.approx(4.16667, abs=0.00001)
    assert trial["lower_seat_margin_mm"] == pytest.approx(24.52, abs=0.01)
    assert trial["status"] == "UNSOLVED"
    with pytest.raises(ValueError):
        piers.option(4000, 2000)


def test_edge_interpolation_excludes_rotations():
    import numpy as np

    u = np.array([[0, 0, 0, 1], [0, 0, 0.038, 2], [0, 0, 0.02325, 3]])
    assert piers.edge_error(u, [0], [1], [2])[0] == pytest.approx(0.25)


def test_shifted_lower_cages_must_be_rechecked():
    source = (
        Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    )
    shifts = list(piers.shifted_lower(source))
    assert len(shifts) == 2
    assert all(0 < t["link_use"] < 1 and t["seat_mm"] > 0 for t in shifts)
    assert all(t["old_peak_scaled"] < 1 and t["old_headers"] == 672 for t in shifts)
    assert all(t["side_extra_mm"] < 5 for t in shifts)
    assert all(t["single_leaf_width_gap_mm"] < 0 for t in shifts)
    split = piers.split_envelope()
    assert split["projected_width_mm"] == 311
    assert split["minimum_bar_clear_mm"] == 25
    assert split["centroid_offset_mm"] == pytest.approx(110 / 3)
    assert split["link_closure"] == "OPEN"
    assert [t["frozen_governing_flags"] for t in piers.alternatives(source)] == [
        0,
        0,
        190,
        230,
    ]


def test_gross_mesh_floor_overrides_net_section_minimum():
    source = (
        Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    )
    data = piers.tables(source)
    assert len(data) == 1575
    assert sum(d["length_mm"] == 2000 for d in data.values()) == 700
    assert sum(d["gross_lifts"] for d in data.values()) == 4377
    assert not any(d["steel_flags"] for d in data.values())
    with (source / "Piers.csv").open(encoding="utf-8-sig") as f:
        records = list(csv.DictReader(f))
    with pytest.raises(ValueError, match="duplicate"):
        piers.unique(records + records[:1], "layout", "member")


def test_missing_web_to_arm_constraint_cannot_be_assumed_from_coordinates():
    edges, points, tied, fixed = {}, {}, {}, set()
    for floor in range(25):
        low, mid, high = (3800 * floor + t for t in (0, 2300, 3800))
        for y in (6000, 12000):
            for a, b in ((low, mid), (mid, high)):
                edges["X", y, a, b] = [[6000, 8000], [10000, 14000], [16000, 18000]]
        for x in (6000, 12000, 18000):
            for a, b in [(low, mid), (mid, high)] if x == 12000 else [(low, high)]:
                edges["Y", x, a, b] = [[6000, 12000]]
            for y in (6000, 12000):
                bottom, tip, top = (
                    points.setdefault((x, y, z), len(points) + 1)
                    for z in (low, mid, high)
                )
                if floor == 0:
                    fixed.add(bottom)
                if x != 12000:
                    tied[tip] = [(10000 + tip, {bottom, top, 9998, 9999})]
    assert len(piers._corners((edges.copy(), points, fixed, tied))) == 100
    tied[points[6000, 6000, 2300]] = []
    with pytest.raises(ValueError, match="intermediate edge tie"):
        piers._corners((edges.copy(), points, fixed, tied))
