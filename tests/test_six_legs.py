"""Six hoop legs in the storey 13 beams above the braces. [REF docs/validation/20261231_SIX_LEGS/README.md]"""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables"


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("six_legs", ROOT / "docs/validation/20261231_SIX_LEGS/six_legs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cage(bars_in_a_row, legs="4"):
    bars = [[100. * k, up * 500., 804.] for up in (1, -1) for k in range(bars_in_a_row)]
    return dict(link_mm="16.0", legs_y=legs, pitch_mm="100.0", fibres_y_z_mm_area_mm2=json.dumps(bars))


def test_only_the_storey_13_beams_above_braces_get_six_legs(script):
    design = dict(clear_spans_m={"287": 5.35, "518": 4.7}, beams=[dict(beam="287", z_m=51.8), dict(beam="518", z_m=99.6), dict(beam="269", z_m=51.8)])
    assert script.receivers(design) == {"287"}
    places = [dict(kind="BEAM", member=m, zone=z, matched_id=c) for m, z, c in (("287", "START", "a"), ("287", "MIDDLE", "b"), ("518", "START", "a"))]
    assert script.hoops(places, dict(a=_cage(7), b=_cage(9)), {"287"}) == {("287", "START"): (16., 6, 100.), ("287", "MIDDLE"): (16., 6, 100.)}


def test_every_leg_needs_a_bar_in_its_corner(script):
    with pytest.raises(ValueError, match="5 bars"):
        script.hoops([dict(kind="BEAM", member="287", zone="START", matched_id="a")], dict(a=_cage(5)), {"287"})


def test_the_published_tables_hold_six_legs_in_28_beams():
    read = lambda name: list(csv.DictReader((TABLES / name).open(encoding="utf-8")))
    held, legs = {r["id"]: r for r in read("Sections.csv")}, {}
    for place in read("Map.csv"):
        cage = held[place["matched_id"]]
        if place["kind"] == "BEAM" and cage["link_mm"] == "16.0" and cage["legs_y"] == "6":
            assert (cage["width_mm"], cage["depth_mm"], cage["pitch_mm"]) == ("950.0", "1150.0", "100.0")
            legs.setdefault(place["member"], set()).add(place["zone"])
    assert len(legs) == 28 and all(z == {"START", "MIDDLE", "END"} for z in legs.values())
    assert "287" in legs and "518" not in legs
