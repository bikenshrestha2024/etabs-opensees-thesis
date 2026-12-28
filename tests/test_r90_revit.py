"""Coordination geometry and IFC entity regression tests. [REF docs/validation/R90_REVIT.md]"""

import itertools
import re

import pytest

from components.ui.r90_revit import Ifc, Part, box, conflicts, guid, merge_frames


def test_guid_and_three_dimensional_placement():
    assert guid("A") == guid("A") != guid("B")
    assert re.fullmatch(r"[0-3][0-9A-Za-z_$]{21}", guid("A"))
    s = Ifc("M0")
    marker = Part(
        "COLUMN", "F1", 1, "1100 square", (box((0, 0, 1.9), (1.1, 1.1, 3.8)),)
    )
    s.add(marker)
    with pytest.raises(ValueError):
        s.add(marker)
    text = s.finish()
    assert text.count("=IFCCOLUMN(") == 1
    assert "IFCRELCONTAINEDINSPATIALSTRUCTURE" in text
    assert set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text))
    assert "IFC2X3" in text


def test_frame_chain():
    a = {"nodes": [1, 2], "start": 0, "end": 3, "length": 3}
    b = {"nodes": [2, 3], "start": 3, "end": 6, "length": 3}
    assert merge_frames([b, a], {1: (0, 0, 0), 2: (3, 0, 0), 3: (6, 0, 0)}) == (
        (0, 0, 0),
        (6, 0, 0),
    )
    with pytest.raises(ValueError):
        merge_frames([a, dict(b, nodes=[4, 3])], {})


def test_central_plate_junctions_and_opening():
    x = Part("PLATE", "PX", 1, "25", (box((7.0, 6.0, 1.9), (2.0, 0.025, 3.8)),))
    y = Part("PLATE", "PY", 1, "25", (box((6.0, 9.0, 1.9), (0.025, 6.0, 3.8)),))
    p = Part("COUPLING", "C", 1, "header", (box((9.0, 6.0, 3.05), (2.0, 0.6, 1.5)),))
    item = list(conflicts([x, y, p]))
    assert len(item) == 1 and item[0]["scope"] == "PLATE_JUNCTION"
    intruder = Part("COLUMN", "F1", 1, "bad", (box((9.0, 6.0, 1.9), (1.0, 1.0, 3.8)),))
    assert next(iter(conflicts([intruder, p])))["scope"] == "OPENING_ENVELOPE"


def test_ribbed_tube_and_device_are_mutually_exclusive():
    import math

    import numpy as np

    from components.ui.r90_revit import brace_bodies

    a = np.array((0.0, 0.0, 0.0))
    b = np.array((3.0, 0.0, 3.8))
    horizontal = np.array((0.0, 1.0, 0.0))
    ribs = brace_bodies(a, b, horizontal, False)
    assert len(ribs) == 8
    assert sum(math.prod(body.size) for body in ribs) == pytest.approx(
        0.026416 * math.dist(a, b)
    )
    assert len(brace_bodies(a, b, horizontal, True)) == 1


def test_ifc_rectangles_use_required_2d_profile_axis():
    model = Ifc("M1")
    model.add(Part("WALL", "A", 13, "600 mm", (box((0, 0, 47.5), (0.6, 6.0, 3.8)),)))
    text = model.finish()
    axis = re.search(r"(#\d+)=IFCAXIS2PLACEMENT2D", text).group(1)
    assert f"IFCRECTANGLEPROFILEDEF(.AREA.,$,{axis}," in text
    assert "IFCWALL(" in text


def test_connector_stagger_including_storey_transition():
    from components.model.p25_connector_grid import HEAD_MM, stud_grid

    rows = {}
    total = 0
    for width, count in [(2000, 4), (4000, 2), (6000, 3)]:
        columns, z = stud_grid(width)
        assert columns[0] == 125 and columns[-1] == width - 125
        assert max(b - a for a, b in itertools.pairwise(columns)) == 250
        rows[width] = z
        assert len(z) == 16 and z[0] + 3800 - z[-1] == 237.5
        total += len(columns) * len(z) * 2 * count
    assert total == 4352
    assert rows[2000] == rows[4000]
    assert min(abs(x - y) for x in rows[2000] for y in rows[6000]) - HEAD_MM == 28
    with pytest.raises(ValueError):
        stud_grid(2200)
    with pytest.raises(ValueError):
        stud_grid(2000, 3700)


def test_ifc_connector_layer_reuses_mesh_and_tracks_faces():
    from components.ui.r90_revit import connector_overlay

    parts = [
        Part(
            "PLATE",
            f"P{level:02d}-X6-6",
            level,
            "25",
            (box((7, 6, 3.8 * (level - 0.5)), (2, 0.025, 3.8)),),
        )
        for level in (1, 25)
    ]
    text, rows = connector_overlay(parts)
    assert len(rows) == 4
    assert len({r["global_id"] for r in rows}) == 4
    assert sum(r["studs"] for r in rows) == 512
    assert text.count("=IFCREPRESENTATIONMAP(") == 2
    assert text.count("=IFCMAPPEDITEM(") == 4
    assert text.count("=IFCEXTRUDEDAREASOLID(") == 512
    assert set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text))
    assert rows[0]["first_z_mm"] == pytest.approx(88.75)
    assert rows[-1]["first_z_mm"] == pytest.approx(91288.75)
    assert rows[0]["clear_to_wall_face_mm"] == pytest.approx(107.5)
    with pytest.raises(ValueError):
        connector_overlay(
            [Part("PLATE", "P", 1, "30", (box((7, 6, 1.9), (2, 0.03, 3.8)),))]
        )


def test_true_stud_envelopes_detect_perpendicular_crossing_or_opening():
    from components.ui.r90_revit import connector_clearances

    p = Part("PLATE", "P1", 1, "25", (box((7, 6, 1.9), (2, 0.025, 3.8)),))
    q = Part("PLATE", "P2", 1, "25", (box((6, 9, 1.9), (0.025, 6, 3.8)),))
    h = Part("COUPLING", "CB", 1, "header", (box((9, 6, 3.05), (2, 0.6, 1.5)),))
    data = connector_clearances([p, q, h])
    assert data["orthogonal_studs_mm"] == pytest.approx(28)
    assert data["other_plate_mm"] == pytest.approx(96.5)
    assert data["opening_mm"] == pytest.approx(109)
    h = Part("COUPLING", "CB", 1, "bad", (box((8.875, 6, 3.05), (2, 0.6, 1.5)),))
    assert connector_clearances([p, q, h])["opening_mm"] < 0


def test_roof_bar_collision_and_shift_are_metric_and_conservative():
    import numpy as np

    from components.ui.r90_revit import bar_clearance, move_rows

    start = np.array([[0.0, 12.5, 0], [0.0, 12.5, 50], [0, 12.5, 100]])
    bar = {"id": "D1", "diameter": 32, "a": (-100, 60, 0), "b": (100, 60, 0)}
    assert bar_clearance(start, np.array([0, 1, 0]), bar).tolist() == pytest.approx(
        [-25.5, 24.5, 74.5]
    )
    far = dict(bar, a=(-100, 187, 100), b=(100, 187, 100))
    assert bar_clearance(start, np.array([0, 1, 0]), far)[-1] == pytest.approx(-20.5)
    parallel = dict(bar, a=(0.0, 225.0, 0.0), b=(0.0, 400.0, 0.0))
    assert bar_clearance(start, np.array([0, 1, 0]), parallel)[0] == pytest.approx(16.5)
    z = np.arange(16) * 237.5 + 88.75
    moved = move_rows(z, lambda q: abs(q - z[9]) - 30)
    assert len(moved) == len(z)
    assert min(abs(moved - z[9])) >= 30
    assert np.max(np.diff(moved)) <= 250
    assert move_rows(z, lambda q: np.full(len(q), -1.0)) is None


def test_roof_stud_lookup_validates_identity_and_nominal_elevation():
    from components.model.p25_connector_grid import roof_grid

    row = {
        "plate": "P25-X6-6",
        "face": "-Y",
        "column": "2",
        "row": "12",
        "x_mm": "6375",
        "y_mm": "5987.5",
        "z_mm": "93901.25",
        "trial_z_mm": "93913.75",
        "result": "TRIAL_SHIFT",
    }
    assert (375, 2713.75) in roof_grid("P25-X6-6", "-Y", [row])
    assert (375, 2701.25) in roof_grid("P25-X6-6", "+Y", [row])
    assert len(roof_grid("P25-X12-10", "+Y", [])) == 256
    with pytest.raises(ValueError):
        roof_grid("P25-X6-6", "-Y", [dict(row, z_mm="93900")])
    with pytest.raises(ValueError):
        roof_grid("P25-X6-6", "-Y", [row, row])


def test_retained_roof_overlay_and_movement_schedule():
    from components.model.p25_connector_grid import roof_grid
    from components.ui.r90_revit import (
        bridge_check,
        connector_overlay,
        roof_paths,
        roof_studs,
    )

    parts = []
    for y in (6, 12):
        for x, span in ((6, 2), (10, 4), (16, 2)):
            plate = box((x + span / 2, y, 93.1), (span, 0.025, 3.8))
            parts.append(Part("PLATE", f"P25-X{y}-{x}", 25, "25", (plate,)))
        for x in (9, 15):
            beam = box((x, y, 94.25), (2, 0.6, 1.5))
            parts.append(Part("COUPLING", f"CB{x}-{y}", 25, "600x1500", (beam,)))
    for x in (6, 12, 18):
        plate = box((x, 9, 93.1), (0.025, 6, 3.8))
        parts.append(Part("PLATE", f"P25-Y{x}-6", 25, "25", (plate,)))
    bars = roof_paths(parts)
    assert len(bars) == 328
    movements = roof_studs(parts, bars)
    assert sum(r["nominal_gap_bound_mm"] <= 0 for r in movements) == 344
    assert len(movements) == 632
    assert min(r["trial_gap_bound_mm"] for r in movements) >= 5
    assert max(abs(r["trial_z_mm"] - r["z_mm"]) for r in movements) == 85
    text, faces = connector_overlay(parts, movements)
    assert text.count("=IFCMAPPEDITEM(") == len(faces) == 18
    assert sum(r["changed_rows"] for r in faces) == 632
    assert sum(r["studs"] for r in faces) == 4352
    for r in faces:
        if r["axis"] == "X":
            points = roof_grid(r["plate"], r["face"], movements)
            assert len(points) == r["studs"]
    with pytest.raises(ValueError):
        connector_overlay(parts, [dict(movements[0], result="UNRESOLVED")])
    bridge = roof_paths(parts, bridge=True)
    assert len(bridge) == 360
    review, stations = bridge_check(parts, bridge)
    assert len(stations) == 2080
    assert sum(r["nominal_possible_contacts"] for r in review) == 528
    assert sum(r["bridge_possible_contacts"] for r in review) == 0
    assert min(r["bar_to_plate_mm"] for r in review) == 40.5
    assert min(r["stud_to_bar_mm"] for r in review) >= 5
    _, faces = connector_overlay(parts, bridge=True)
    assert sum(r["studs"] for r in faces) == 4384
    with pytest.raises(ValueError):
        bridge_check(
            parts, [dict(bridge[0], a=(6050, 6000, 92200), b=(6400, 6000, 92200))]
        )


def test_bridge_grid_both_faces_mirror_jambs():
    from components.model.p25_connector_grid import bridge_grid

    left = bridge_grid("P25-X6-6")
    right = bridge_grid("P25-X6-16")
    assert len(left) == len(right) == 130
    assert {(2000 - u, z) for u, z in left} == set(right)
    assert sorted(list(right) + [(2000 + u, z) for u, z in left]) == list(
        bridge_grid("P25-X6-10")
    )
    assert len(bridge_grid("P25-X6-10")) == 260
    with pytest.raises(ValueError):
        bridge_grid("P25-Y6-6")
