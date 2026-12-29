"""Fixed-force and projection invariants. [REF tools/preview50_sizing/README.md]"""

from copy import deepcopy
import math
from types import SimpleNamespace

import pytest

from tools.preview50_sizing import routing, projection


def fixture():
    return {
        "beams": [
            dict(
                beam=b,
                zone=z,
                top=[4 if z == "START" else 5, 40, 1],
                bottom=[4, 40, 1],
                width_mm=900,
                depth_mm=1150,
                inward_mm=0,
            )
            for b in ("269", "341")
            for z in ("START", "END")
        ]
    }


@pytest.mark.parametrize("profile,last", [("G36", 5), ("H36", 4)])
def test_separate_variants(monkeypatch, profile, last):
    def change(rc, row, top, bottom, dia, width, depth):
        row.update(
            top=[top, dia, 1], bottom=[bottom, dia, 1], width_mm=width, depth_mm=depth
        )

    monkeypatch.setattr(routing.replay, "change", change)
    data = fixture()
    f = routing.variant(SimpleNamespace(rc=None), deepcopy(data), profile)
    assert all(
        r["depth_mm"] == 1250
        and r["width_mm"] == 900
        and r["top"][0] == (last if r["zone"] == "END" else 4)
        for r in f["beams"]
    )
    assert data == fixture() and profile not in routing.replay.TRIALS


def test_stale_inventory_rejected():
    data = fixture()
    data["beams"][0]["width_mm"] = 901
    with pytest.raises(ValueError, match="Secondary section"):
        routing.variant(None, data, "H36")
    data["beams"].pop()
    with pytest.raises(ValueError, match="inventory"):
        routing.variant(None, data, "G36")
    with pytest.raises(ValueError, match="Unknown"):
        routing.variant(None, fixture(), "F")


@pytest.mark.parametrize("dia,count", [(32, 8), (40, 6)])
def test_strip_is_at_best_a_necessary_condition(dia, count):
    s = projection.strip(
        dict(dia_mm=dia, width_mm=600, plate_mm=36, template_cover_mm=40)
    )
    assert (s["strip_each_mm"], s["max_one_layer"], s["release"]) == (
        242,
        count,
        "HELD",
    )
    assert s["tail_12db_mm"] == 12 * dia


@pytest.mark.parametrize("dense,offset", [(None, 564), (True, 531), (False, 486)])
def test_only_move_outer_bars_at_columns(dense, offset):
    sec = (
        None,
        1250,
        1250,
        None,
        [(x, 499, math.pi * 400) for x in (-564, -282, 0, 282, 564)],
        25,
        16,
    )
    pts, gap = projection.route(sec, 0, dense)
    assert [r[0] for r in pts] == [-offset, -282, 0, 282, offset]
    assert gap >= 40


def test_refuse_colliding_proposals():
    sec = (None, 900, 1250, None, [(x, 499, math.pi * 400) for x in (120, 205)], 25, 12)
    with pytest.raises(ValueError, match="clearance"):
        projection.route(sec, 1, False)
