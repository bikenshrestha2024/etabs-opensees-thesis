"""Checks of the isolated floor mesh. [REF docs/validation/FLOOR_TRANSFER.md]"""

import numpy as np
import pytest

from components.nbc105.net550_floor import _grid, differences


def tiled():
    points = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (0.0, 1.0), (1.0, 1.0), (2.0, 1.0)]
    model = {"nodes": {str(t): [x, y, 3.8] for t, (x, y) in enumerate(points, 1)}}
    # Parent wall nodes at the same level do not belong to this submodel.
    model["nodes"]["14"] = [8.0, 9.0, 3.8]
    floor = [
        {
            "nodes": ns,
            "area": 1.0,
            "properties": {"thickness": 0.14, "weight": 24.992618},
        }
        for ns in ([1, 2, 5, 4], [2, 3, 6, 5])
    ]
    return model, floor, {100001: {"nodes": [2, 5]}}


@pytest.mark.parametrize("factor", [1, 2, 4, 8])
def test_split_preserves_floor_load_and_shared_nodes(factor):
    xyz, cells, loads, segments = _grid(*tiled(), factor)
    assert len(xyz) == (factor + 1) * (2 * factor + 1)
    assert 14 not in xyz
    assert len(segments) == factor and len(cells) == 2 * factor**2
    for _, _, edge in segments:
        assert sum(set(edge) <= set(c) for c in cells) == 2
    q = 0.14 * 24.992618 + 1.5 + 1.5 + 4.0
    assert sum(loads.values()) == pytest.approx(2 * q)
    assert sum(xyz[n] * v for n, v in loads.items()) == pytest.approx(
        np.array([2 * q, q])
    )


def test_reject_inconsistent_area():
    model, floor, beams = tiled()
    floor[0]["area"] = 0.75
    with pytest.raises(ValueError, match="cell shape"):
        _grid(model, floor, beams, 2)


def test_signed_station_comparison():
    rows = [
        {
            "tag": 3,
            "node": 6,
            "member": 87,
            "form": "ShellDKGQ",
            "mesh": m,
            "Fz_kN": v,
            "Mx_kNm": 2.0,
            "My_kNm": 0.0,
        }
        for m, v in ((1, -5.0), (2, 3.0))
    ]
    assert [r["max_abs_difference"] for r in differences(rows)] == [8.0, 0.0, 0.0]
    with pytest.raises(ValueError, match="duplicate"):
        differences(rows + rows)
    rows[1]["tag"] = 4
    with pytest.raises(ValueError, match="missing"):
        differences(rows)
