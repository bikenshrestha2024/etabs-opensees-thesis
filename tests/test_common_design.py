"""One set of bars has to carry every layout. [REF docs/source/components/nbc105/common_design.py.md]"""
import copy

import numpy as np
import pytest

from components.nbc105 import combination_checks as checks
from components.nbc105 import common_design as common
from components.nbc105.reinforcement_design import design_beams, design_columns, design_coupling_beams, design_walls
from tests.test_combination_checks import _case

BARS = dict(beams=("top", "bottom", "side"), columns=("bars_per_side", "bar_mm", "bundle"), walls=("web_bars", "end_bars", "horizontal_bars"),
            coupling_beams=("diagonal_bars",))


def _part(quake, *, brace=True, turned=False):
    """One layout: its building, forces and member places. ``turned`` lists the members in another order."""
    payload, actions, place = _case(quake)
    count = 4 if brace else 3
    payload["frames"] = payload["frames"][:count]
    order = list(range(count))[::-1] if turned else list(range(count))
    for name in ("frame_g", "frame_e"):
        setattr(actions, name, getattr(actions, name)[:, order])
    actions.shear_gravity = actions.shear_gravity[order]
    actions.frames = [dict(object=payload["frames"][i]["object"]) for i in order]
    return common.Part(payload, actions, {i: at for at, i in enumerate(order)})


def _own(part):
    beams = design_beams(part.payload, part.actions, part.place)
    walls = design_walls(part.actions)
    return dict(beams=beams, columns=design_columns(part.payload, part.actions, part.place, beams)[0], walls=walls,
                coupling_beams=design_coupling_beams(part.actions, walls), braces=[])


def test_one_layout_alone_keeps_its_own_design():
    part = _part(1.)
    own, both = _own(part), common.design_members({"M1": part}, wall_bars=None)
    for group, keys in BARS.items():
        assert [[r[k] for k in keys] for r in both[group]] == [[r[k] for k in keys] for r in own[group]]
        assert [r["use"] for r in both[group]] == pytest.approx([r["use"] for r in own[group]])


def test_the_common_bars_carry_every_layout_and_name_the_governing_one():
    """The second layout shakes harder in the frame, the first one in the walls, and its members stand in another order."""
    frame, wall = _part(1.6, turned=True, brace=False), _part(1.)
    wall.actions.wall_e[1, 0] *= 1.8
    parts = {"M0": frame, "M1": wall}
    both = common.design_members(parts)
    for name, part in parts.items():
        for group, (_, uses) in checks.member_uses(part.payload, dict(both, braces=[]), part.actions, part.place).items():
            assert uses.max() <= 1 + 1e-9, (name, group)
    assert {r["case"].split()[0] for r in both["columns"]} <= {"M0", "M1"}
    assert both["walls"][0]["case"].startswith("M1 ") and both["coupling_beams"][0]["shear_case"].startswith("M0 ")


def test_every_wall_of_the_common_design_has_the_same_bars():
    from components.nbc105.reinforcement_design import SAME_WALL_BARS

    row = common.design_members({"M1": _part(1.)})["walls"][0]
    first = SAME_WALL_BARS[0]
    assert (tuple(row["web_bars"]), tuple(row["end_bars"]), tuple(row["horizontal_bars"])) == (first["web"], first["end_bars"], first["horizontal"])
    assert row["reason"] == "" and SAME_WALL_BARS[-1]["storeys"] is None


def test_the_raised_brace_force_stays_in_its_own_layout():
    plain, braced = _part(1.), _part(1.)
    braced.actions.adjacent = {0: 2.}
    actions, place = common.combine({"M0": plain, "M1": braced})
    values, cases = actions.bending_sets(place[0], [0, 4, 5])
    own, own_cases = braced.actions.bending_sets(0, [0, 4, 5])
    second = cases >= len(plain.actions.names)
    assert len(values[second]) == len(own) and np.sort(values[second], axis=0) == pytest.approx(np.sort(own, axis=0))
    assert len(values[~second]) == len(plain.actions.bending_sets(0, [0, 4, 5])[0])
    assert set(cases[second] - len(plain.actions.names)) == set(own_cases) and actions.adjacent == {place[0]: 2.}


def test_the_gravity_shear_of_a_yielding_beam_is_the_largest_of_the_layouts():
    light, heavy = _part(1.), _part(1.)
    heavy.actions.shear_gravity[2, 0, 2], heavy.actions.shear_gravity[2, 1, 2] = 500., -500.
    alone = common.design_members({"M0": heavy})["beams"][0]["V_capacity_kN"]
    assert common.design_members({"M0": light, "M1": heavy})["beams"][0]["V_capacity_kN"] == pytest.approx(alone)


def test_a_pier_follows_the_records_of_every_layout():
    parts = {"M0": _part(1.), "M1": _part(1.)._replace(history=lambda row: 3e4 / row["vertical_steel_mm2"])}
    row = common.design_members(parts, wall_bars=None)["walls"][0]
    assert row["vertical_steel_mm2"] >= 3e4 and row["elastic_history_use"] <= 1
    fixed = common.design_members(parts)["walls"][0]                 # chosen bars do not grow, so the pier is named
    assert fixed["elastic_history_use"] > 1 and "ELASTIC_TIME_HISTORY" in fixed["reason"]


def test_layouts_with_another_size_or_place_are_refused():
    other = _part(1.)
    payload = copy.deepcopy(other.payload)
    payload["frames"][2]["physical_depth_m"] = .9
    with pytest.raises(ValueError, match="M2.*B1"):
        common.combine({"M0": _part(1.), "M2": other._replace(payload=payload)})


def test_the_check_table_says_whether_the_bars_are_the_same_in_every_layout():
    rows = common.design_members({"M0": _part(1.)})
    changed = copy.deepcopy(rows)
    assert common.different_bars({"M0": rows, "M1": changed}) == {}
    changed["walls"][0]["end_bars"] = [99, 40.]
    assert common.different_bars({"M0": rows, "M1": changed}) == {"walls": 1}


def test_the_check_table_compares_the_bars_of_the_layouts_beside_it(tmp_path, monkeypatch):
    from components.nbc105 import case_check

    rows = common.design_members({"M0": _part(1.)})
    changed = copy.deepcopy(rows)
    changed["columns"][0]["bar_mm"] = 99.
    monkeypatch.setattr(common, "saved_designs", lambda folder: {"M0": rows, "M1": rows, "M2": rows})
    row, = case_check.common_rows(tmp_path / "M0")
    assert (row["result"], row["value"]) == ("PASS", "the same in 3 layouts")
    monkeypatch.setattr(common, "saved_designs", lambda folder: {"M0": rows, "M1": changed})
    row, = case_check.common_rows(tmp_path / "M0")
    assert row["result"] == "REVIEW" and "1 columns" in row["value"] and row["source"] == "project check"
    monkeypatch.setattr(common, "saved_designs", lambda folder: {"M0": rows})
    assert case_check.common_rows(tmp_path / "M0") == []
    assert case_check.common_rows(tmp_path / "Some building") == []
