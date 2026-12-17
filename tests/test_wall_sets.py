"""Wall pier, spandrel and coupling-beam sets: geometry grouping, modes and model binding."""

import json

import pytest

from components.model import wall_sets as ws


def _model():
    """Two storeys of a wall on y=0: pier A | opening+lintel L | pier B, plus a separate wall on y=9."""
    nodes, shells = {}, []

    def node(x, y, z):
        key = len(nodes) + 1
        for tag, xyz in nodes.items():
            if xyz == [x, y, z]:
                return int(tag)
        nodes[str(key)] = [x, y, z]
        return key

    def panel(obj, x0, x1, z0, z1, y=0.):
        shells.append(dict(object=obj, category="SHEAR WALL", nodes=[
            node(x0, y, z0), node(x1, y, z0), node(x1, y, z1), node(x0, y, z1)]))

    for storey, (z0, z1) in enumerate(((0., 4.), (4., 8.))):
        base = storey * 10
        panel(str(base + 1), 0., 2., z0, z1)           # pier A
        panel(str(base + 2), 2., 4., z0 + 2.5, z1)     # lintel above the opening
        panel(str(base + 3), 4., 6., z0, z1)           # pier B
        panel(str(base + 4), 0., 3., z0, z1, y=9.)     # separate wall
    shells.append(dict(object="900", category="SLAB", nodes=[1, 2, 3, 4]))
    lintels = {"2": dict(story="S1", bay="W21"), "12": dict(story="S2", bay="W21")}
    return dict(nodes=nodes, shells=shells), lintels, {"S1": "W21"}


def test_sets_are_derived_from_geometry():
    data, lintels, mapping = _model()
    sets = ws.wall_sets(data, lintels, mapping)
    assert sets["S1"]["objects"] == ["2", "12"] and sets["S1"]["bay"] == "W21"
    assert sets["P01"]["objects"] == ["1", "11"]      # pier A across both storeys
    assert sets["P02"]["objects"] == ["3", "13"]      # pier B: the opening keeps it apart
    assert sets["P03"]["objects"] == ["4", "14"]      # separate wall line
    assert sets["P01"]["kind"] == "PIER" and "900" not in {o for s in sets.values() for o in s["objects"]}
    cb = sets["CB1"]
    assert cb["piers"] == ["P01", "P02"] and cb["spandrel"] == "S1"
    assert cb["objects"] == ["1", "2", "3", "11", "12", "13"]


def test_missing_lintel_object_is_a_blocker():
    data, lintels, mapping = _model()
    with pytest.raises(ValueError, match="missing from the model"):
        ws.wall_sets(data, dict(lintels, **{"99": dict(story="S9", bay="W21")}), mapping)


def test_factors_validate_and_resolve():
    data, lintels, mapping = _model()
    sets = ws.wall_sets(data, lintels, mapping)
    got = ws.object_factors({"S1": dict(mode="ELASTIC", factor=0.15), "P03": dict(mode="NONLINEAR")}, sets)
    assert got == {"2": 0.15, "12": 0.15}
    assert ws.object_factors({"CB1": dict(mode="ELASTIC", factor=0.5), "P01": dict(mode="ELASTIC", factor=0.5)},
                             sets)["1"] == 0.5
    with pytest.raises(ValueError, match="different factor"):
        ws.object_factors({"CB1": dict(mode="ELASTIC", factor=0.5), "P01": dict(mode="ELASTIC", factor=0.3)}, sets)
    for bad in (0, -0.1, 1.5, None, "0.2"):
        with pytest.raises(ValueError, match=r"\(0, 1\]"):
            ws.validate_selection({"S1": dict(mode="ELASTIC", factor=bad)}, sets)
    with pytest.raises(ValueError, match="Unknown wall set"):
        ws.validate_selection({"P99": dict(mode="ELASTIC", factor=0.2)}, sets)
    with pytest.raises(ValueError, match="mode must be"):
        ws.validate_selection({"S1": dict(mode="HINGE", factor=0.2)}, sets)


def test_saved_selection_is_bound_to_the_model(tmp_path, monkeypatch):
    data, lintels, mapping = _model()
    (tmp_path / ws.DATA_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr("components.model.lintel_beam_hinge.lintel_objects", lambda: lintels)
    monkeypatch.setattr("components.model.lintel_beam_hinge.spandrel_bay_map", lambda: mapping)
    assert ws.load_factors(tmp_path, data) == {}
    sets = ws.wall_sets(data, lintels, mapping)
    record = ws.save_selection(tmp_path, {"S1": dict(mode="ELASTIC", factor=0.15)}, sets)
    assert record["member_counts"] == {"S1": 2}
    assert ws.load_factors(tmp_path, data) == {"2": 0.15, "12": 0.15}
    (tmp_path / ws.DATA_FILENAME).write_text(json.dumps(dict(data, changed=True)), encoding="utf-8")
    with pytest.raises(ValueError, match="different model"):
        ws.load_factors(tmp_path, data)
