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
    # Sections are ordered left to right by plan-extent centre: A, the separate wall, then B.
    assert sets["P1"]["objects"] == ["1", "11"] and sets["P1"]["plan"] == [0.0, 2.0, 0.0, 0.0]
    assert sets["P2"]["objects"] == ["4", "14"]
    assert sets["P3"]["objects"] == ["3", "13"]   # the opening keeps pier B apart from A
    assert sets["P1.1"]["objects"] == sets["P1"]["objects"] and sets["P1"]["kind"] == "PIER"
    assert sets["P1.1"]["kind"] == "PIER_WALL_LINE"
    assert "900" not in {o for s in sets.values() for o in s["objects"]}
    cb = sets["CB1"]
    assert cb["piers"] == ["P1", "P3"] and cb["spandrel"] == "S1"
    assert cb["objects"] == ["1", "2", "3", "11", "12", "13"]


def test_h_section_is_one_etabs_pier_with_wall_line_pieces():
    """A Y wall meeting two X piers at its ends is one pier (as in the ETABS pier table)."""
    nodes, shells = {}, []

    def node(x, y, z):
        for tag, xyz in nodes.items():
            if xyz == [x, y, z]:
                return int(tag)
        nodes[str(len(nodes) + 1)] = [x, y, z]
        return len(nodes)

    def panel(obj, a, b):
        shells.append(dict(object=obj, category="SHEAR WALL", nodes=[
            node(*a, 0.), node(*b, 0.), node(*b, 4.), node(*a, 4.)]))

    panel("1", (0., 0.), (2., 0.))     # X pier at y=0
    panel("2", (0., 0.), (0., 6.))     # Y wall joining the ends
    panel("3", (0., 6.), (2., 6.))     # X pier at y=6
    panel("4", (10., 0.), (12., 0.))   # a separate pier
    sets = ws.pier_sets(ws._footprints(dict(nodes=nodes, shells=shells)), set())
    assert sets["P1"] == ["1", "2", "3"] and sets["P2"] == ["4"]
    assert sets["P1.1"] == ["2"] and sets["P1.2"] == ["1"] and sets["P1.3"] == ["3"]


def test_missing_lintel_object_is_a_blocker():
    data, lintels, mapping = _model()
    with pytest.raises(ValueError, match="missing from the model"):
        ws.wall_sets(data, dict(lintels, **{"99": dict(story="S9", bay="W21")}), mapping)


def test_factors_validate_and_resolve():
    data, lintels, mapping = _model()
    sets = ws.wall_sets(data, lintels, mapping)
    got = ws.object_factors({"S1": dict(mode="ELASTIC", factor=0.15), "P2": dict(mode="NONLINEAR")}, sets)
    assert got == {"2": 0.15, "12": 0.15}
    assert ws.object_factors({"CB1": dict(mode="ELASTIC", factor=0.5), "P1": dict(mode="ELASTIC", factor=0.5)},
                             sets)["1"] == 0.5
    with pytest.raises(ValueError, match="different factor"):
        ws.object_factors({"CB1": dict(mode="ELASTIC", factor=0.5), "P1": dict(mode="ELASTIC", factor=0.3)}, sets)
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


import math
from pathlib import Path

REAL = Path(__file__).resolve().parents[1] / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"
ETABS_PIERS = Path(__file__).resolve().parents[1] / "engineering/model_candidates/pier_demand_etabs_storey13_case.json"


@pytest.mark.skipif(not (REAL.is_file() and ETABS_PIERS.is_file()), reason="preserved model or ETABS pier sections absent")
def test_sets_match_the_etabs_pier_and_spandrel_labels():
    """Geometry check against the ETABS pier table (P1 left, P2 centre, P3 right) and S1-S4 lintel bays.

    The preserved V156 model data supplies geometry only. This is not a native
    solver or load check and does not accept the model.
    """
    data = json.loads(REAL.read_text(encoding="utf-8"))
    etabs = json.loads(ETABS_PIERS.read_text(encoding="utf-8"))["sections"]
    sets = ws.wall_sets(data)
    footprints = ws._footprints(data)
    assert [name for name in sets if sets[name]["kind"] == "PIER"] == ["P1", "P2", "P3"] == list(etabs)
    for label, section in etabs.items():
        x0, x1, y0, y1 = sets[label]["plan"]
        assert [x0, x1] == section["x_range"] and (y0 + y1) / 2 == section["cy"]
        # Lowest-storey wall length times thickness equals the ETABS gross section area.
        low = [o for o in sets[label]["objects"] if footprints[o]["z"][1] <= 3.8 + 1e-6]
        length = sum(max(footprints[o]["x"][1] - footprints[o]["x"][0], footprints[o]["y"][1] - footprints[o]["y"][0])
                     for o in low)
        thickness = next(c["properties"]["thickness"] for c in data["shells"] if str(c["object"]) == low[0])
        assert math.isclose(length * thickness, section["area_m2"], rel_tol=1e-6)
        assert math.isclose(thickness, section["thickness_m"])
    spandrels = {name: row for name, row in sets.items() if row["kind"] == "SPANDREL"}
    assert {name: row["bay"] for name, row in spandrels.items()} == {"S1": "W21", "S2": "W22", "S3": "W37", "S4": "W42"}
    assert all(len(row["objects"]) == 25 for row in spandrels.values())
    assert [sets[name]["piers"] for name in ("CB1", "CB2", "CB3", "CB4")] == [["P1", "P2"], ["P2", "P3"]] * 2
    walls = {o for row in sets.values() for o in row["objects"]}
    assert len(walls) == len(footprints) == 375   # 11 pier objects + 4 lintels on each of 25 storeys


LABELS = Path(__file__).resolve().parents[1] / "engineering/model_candidates/wall_pier_spandrel_labels_etabs.json"


@pytest.mark.skipif(not REAL.is_file(), reason="preserved model absent")
def test_every_wall_object_has_the_same_etabs_pier_or_spandrel_label():
    """Object-by-object comparison with Area Assignments - Pier/Spandrel Labels (375 wall objects)."""
    data = json.loads(REAL.read_text(encoding="utf-8"))
    sets = ws.wall_sets(data)
    register = json.loads(LABELS.read_text(encoding="utf-8"))
    assert len(register["objects"]) == 375 and len(register["source_sha256"]) == 64
    assert ws.compare_with_etabs_labels(sets) == []
    # ETABS defines P1-P15 but assigns only P1-P3; S1-S4 are all assigned.
    assert register["defined_pier_labels"][-1] == "P15" and {r["label"] for r in register["objects"]} == {
        "P1", "P2", "P3", "S1", "S2", "S3", "S4"}
    bays = {name: sorted({r["bay"] for r in register["objects"] if str(r["id"]) in set(row["objects"])})
            for name, row in sets.items() if row["kind"] == "PIER_WALL_LINE"}
    assert bays == {"P1.1": ["W11"], "P2.1": ["W9"], "P3.1": ["W12"], "P1.2": ["W1"], "P2.2": ["W2", "W3"],
                    "P3.2": ["W4"], "P1.3": ["W6"], "P2.3": ["W5", "W8"], "P3.3": ["W7"]}


def test_label_mismatch_is_reported():
    data, lintels, mapping = _model()
    sets = ws.wall_sets(data, lintels, mapping)
    register = dict(objects=[dict(id="1", label="P1"), dict(id="11", label="P1"), dict(id="3", label="P1")])
    assert any("P1: ETABS 3 objects, model 2" in line for line in ws.compare_with_etabs_labels(sets, register))
