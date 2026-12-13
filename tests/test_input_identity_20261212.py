"""Outrigger storey identity: the study levels 3,5,...,23 of a 25-storey building are read from the data, a wrong declaration is refused."""
import pytest

from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
from components.sections import brace_lot_plan as plan

STUDY_STOREYS = [3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23]


def _model(outrigger_storey, n=25, h=3.8):
    nodes, frames, shells, tag = {}, [], [], [0]

    def node(x, y, z):
        tag[0] += 1
        nodes[str(tag[0])] = [x, y, z]
        return tag[0]
    wall_mid = None
    for s in range(0, n + 1):
        pass
    cols = {}
    for s in range(0, n + 1):
        cols[s] = (node(0, 0, s * h), node(6, 0, s * h))
    for s in range(1, n + 1):
        frames.append(dict(object=f"C{s}", category="COLUMN", nodes=[cols[s - 1][1], cols[s][1]]))
        mid = node(0, 0, (s - 0.5) * h)  # wall mesh joint at mid-storey must not count as a storey
        shells.append(dict(object=f"W{s}", category="SHEAR WALL", nodes=[cols[s - 1][0], mid, cols[s][0]]))
        if s == outrigger_storey:
            frames.append(dict(object=f"CO{s}", category="BRACE", nodes=[cols[s][0], cols[s - 1][1]]))
            frames.append(dict(object=f"BT{s}", category="BRACE", nodes=[cols[s - 1][1], cols[s][1]]))
        if s == n:
            frames.append(dict(object=f"CT{s}", category="BRACE", nodes=[cols[s - 1][1], cols[s][1]]))
    return dict(nodes=nodes, frames=frames, shells=shells)


@pytest.mark.parametrize("storey", STUDY_STOREYS)
def test_study_storeys_are_identified_from_the_data(storey):
    ident = input_identity(_model(storey))
    assert ident["outrigger_storeys"] == [storey] and ident["cap_truss_storeys"] == [25] and ident["n_storeys"] == 25
    assert ident["label"] == f"OUTRIGGER_STOREY_{storey}_OF_25"


def test_declared_storey_must_match_the_loaded_data():
    ident = input_identity(_model(23))
    assert verify_expected_outrigger_storeys(ident, 23) is ident
    assert verify_expected_outrigger_storeys(ident, None) is ident
    with pytest.raises(ValueError, match="declared outrigger storey.*\\[3\\].*\\[23\\]"):
        verify_expected_outrigger_storeys(ident, 3)


def test_published_25_storey_ranges_are_secondary_context():
    chk = plan.published_range_check(eta=0.5, n_storeys=25)
    assert chk["drift"]["range"] == (0.3, 0.6) and chk["drift"]["inside"]
    assert chk["fundamental_period"]["range"] == (0.2, 0.52) and chk["fundamental_period"]["inside"]
    assert "SECONDARY_REVIEW_SUMMARY" in chk["basis"]
    assert not plan.published_range_check(eta=0.9, n_storeys=25)["drift"]["inside"]
    assert plan.published_range_check(eta=0.5, n_storeys=12) == {}


def test_solver_entry_rejects_mixed_report_before_model_build(tmp_path):
    import json
    from components.model.assembly import build_complete_model
    from components.model.input_identity import geometry_sha256

    data = _model(23)
    original = _model(13)
    files = {
        "OpenSees_Complete_Model_Data_V118.json": data,
        "OpenSees_Complete_Model_Config_V118.json": {},
        "OpenSees_Complete_Export_Report_V118.json": {
            "assembly_errors": [], "elastic_assembled": True,
            "input_identity": input_identity(original), "model_geometry_sha256": geometry_sha256(original),
        },
    }
    for name, value in files.items():
        (tmp_path / name).write_text(json.dumps(value))
    with pytest.raises(ValueError, match="geometry SHA-256"):
        build_complete_model(tmp_path, mode="elastic")
    with pytest.raises(ValueError, match="geometry SHA-256"):
        build_complete_model(tmp_path, mode="nonlinear")


@pytest.mark.parametrize("storey", [3, 13, 23])
def test_full_tower_without_cap_keeps_lower_outrigger_and_belt(storey):
    from components.model.input_identity import verify_assembly_identity

    model = _model(storey)
    model["frames"] = [f for f in model["frames"] if f["object"] != "CT25"]
    identity = verify_assembly_identity(model, {}, expected=[storey], expected_cap=[])
    assert identity["outrigger_storeys"] == [storey]
    assert identity["cap_truss_storeys"] == []
    assert plan.classify_model_brace_roles(model)[f"BT{storey}"]["role"] == "BT"
    with pytest.raises(ValueError, match=r"cap truss.*25"):
        verify_assembly_identity(model, {}, expected=[storey], expected_cap=[25])
