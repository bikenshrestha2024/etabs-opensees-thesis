"""Coordination geometry and IFC entity regression tests. [REF docs/validation/R90_REVIT.md]"""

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
