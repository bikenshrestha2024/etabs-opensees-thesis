"""Coordination geometry only. [REF docs/validation/CHS457_DETAIL.md]"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from components.ui import chs457_detail_ifc as overlay

BASE = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457"


def test_heads_clear_the_orthogonal_plate_and_are_unique():
    model = Mock()
    heads = set()

    def cylinder(kind, point, direction, diameter, length):
        if diameter == 0.032:
            x, _y, z = point
            assert -2.4 < z < 0 and length == 0.01
            if direction[1] and 10 < x < 14:
                assert abs(x - 12) - 0.014 - 0.016 >= 0.03249
            heads.add(tuple(point))
        else:
            assert diameter == 0.019 and length == 0.15

    model.cylinder.side_effect = cylinder
    assert overlay._plates(BASE, model) == len(heads) == 7776
    assert model.add.call_count == 9
    assert model.product.call_count == 18
    assert model.cylinder.call_count == 2 * 7776


def test_duplicate_grid_displacing_one_layout_action_is_rejected(monkeypatch):
    data = overlay.rows(BASE / "Plate/Anchorage.csv")
    trial = [r for r in data if r["embed_mm"] == "2400" and r["pitch_mm"] == "125"]
    trial[-1] = trial[0]
    monkeypatch.setattr(overlay, "rows", lambda path: trial)
    with pytest.raises(ValueError, match="anchor grids"):
        overlay._plates(BASE, Mock())
