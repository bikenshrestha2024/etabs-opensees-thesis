"""Exercise the DESIGNED route with a recording stub. No OpenSees domain."""
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history import designed_reinforcement as dr


def test_frame_result_tracks_the_installed_section(tmp_path):
    import json
    from components.nonlinear_time_history.building_exploratory import _frame_model_label

    assert _frame_model_label(tmp_path, None, True, {}) == "LITERATURE_CONCRETE01_NOMINAL_FE500"
    key = "f" * 64
    with pytest.raises(FileNotFoundError):
        _frame_model_label(tmp_path, key, True, {})
    installed = dict(design_sha256=key, steel_fy_MPa=550.0, frame_elements=3750,
                     layouts=[dict(core_law=["Concrete04"]), dict(core_law=["Concrete01"])])
    (tmp_path / dr.REPORT).write_text(json.dumps(installed))
    assert _frame_model_label(tmp_path, key, True, {}) == "DESIGNED_Concrete01_Concrete04_Fe550"
    with pytest.raises(ValueError, match="design"):
        _frame_model_label(tmp_path, "b"*64, True, {})
    assert _frame_model_label(tmp_path, None, False, {}) == "NONLINEAR_ILLUSTRATIVE_RC_FIBERS"


@pytest.fixture
def frame(monkeypatch):
    for variable in ("OPENSEES_BEAM_CORE_CONFINEMENT", "OPENSEES_COLUMN_CORE_CONFINEMENT",
                     "OPENSEES_COLUMN_CORE_MODEL", "OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT"):
        monkeypatch.delenv(variable, raising=False)
    beam = dict(segments=[0], width_mm=550, depth_mm=1000, fck_MPa=45.,
                top=[6, 25., 1], bottom=[8, 25., 1], side=[2, 16.],
                hoops=dict(hoop_mm=12., spacing_mm=75., legs=4))
    column = dict(segment=1, size_mm=1100., bars_per_side=8, bar_mm=25., fck_MPa=45.,
                  hoops=dict(hoop_mm=16., spacing_mm=100., legs=5))
    design = dict(steel_fy_MPa=500., cover_mm=dict(BEAM=25., COLUMN=40.), beams=[beam], columns=[column])
    return dr.DesignedModel(Mock(), design), dict(frames=[dict(category="BEAM"), dict(category="COLUMN")])


@pytest.mark.parametrize("beam,column", [(True, True), (False, True), (False, False), (None, None)])
def test_frame_switches_update_patch_and_recorded_law(frame, monkeypatch, beam, column):
    built, payload = frame
    if column is not None:
        monkeypatch.setenv("OPENSEES_COLUMN_CORE_CONFINEMENT", "LITERATURE_CONSISTENT" if column else "UNCONFINED")
        monkeypatch.setenv("OPENSEES_COLUMN_CORE_MODEL", "Concrete04" if column else "Concrete01")
        monkeypatch.setenv("OPENSEES_BEAM_CORE_CONFINEMENT", "LITERATURE_CONSISTENT" if beam else "")
    tags = built.frames(payload)
    expected = {"BEAM": beam is not False, "COLUMN": column is not False}
    assert built.frame_cores == expected
    materials = {args[1]: [args[0], *args[2:]] for args, _ in built.ops.uniaxialMaterial.call_args_list}
    for i, row in enumerate(built.rows):
        assert tags[i] == row["section_tag"]
        confined = expected[row["kind"]]
        assert row["core_confined"] is confined
        tag = row["core_material_tag"]
        assert built.ops.patch.call_args_list[5*i].args[1] == tag
        assert materials[tag] == row["core_law"]
        law = materials[tag]
        assert law[0] == ("Concrete04" if confined else "Concrete01")
        assert row["fcc_MPa"] == pytest.approx(-law[1] / 1000)
        assert row["eps_cc"] == pytest.approx(-law[2])
        assert row["eps_cu"] == pytest.approx(-law[3 if confined else 4])
        if not confined:
            assert tag == row["cover_material_tag"]
            assert row["fcc_MPa"] == row["fco_MPa"]


@pytest.mark.parametrize("beam,column,law", [
    ("LITERATURE_CONSISTENT", "UNCONFINED", "Concrete01"),
    ("unknown", "LITERATURE_CONSISTENT", "Concrete04"),
    ("", "UNCONFINED", "Concrete04"),
])
def test_reject_inconsistent_core_pair_before_creating_materials(frame, monkeypatch, beam, column, law):
    built, payload = frame
    monkeypatch.setenv("OPENSEES_BEAM_CORE_CONFINEMENT", beam)
    monkeypatch.setenv("OPENSEES_COLUMN_CORE_CONFINEMENT", column)
    monkeypatch.setenv("OPENSEES_COLUMN_CORE_MODEL", law)
    with pytest.raises(ValueError, match="core"):
        built.frames(payload)
    built.ops.uniaxialMaterial.assert_not_called()


@pytest.mark.parametrize("peak,cutoff", [(0.011, 0.01), (0.01, 0.01), (0.0, 0.01),
                                          (float('nan'), 0.01), (0.005, float('inf'))])
def test_bad_cutoff_does_not_register_a_law(frame, monkeypatch, peak, cutoff):
    built, _ = frame
    monkeypatch.setattr(dr, "frame_core", lambda *a, **kw: dict(fcc=60., ecc=peak, ecu=cutoff))
    with pytest.raises(ValueError, match="Concrete04|finite"):
        built.section(*dr.column_section(built.design["columns"][0], 40.))
    assert not built.ops.mock_calls and not built.sections and not built.materials


def test_review57_mixed_legs_preserve_actual_positions(frame):
    built, _ = frame
    built.fy = 550.
    built.coefficient = .6
    row = dict(size_mm=1400., bars_per_side=15, bar_mm=40., fck_MPa=50.,
               hoops=dict(hoop_mm=16., spacing_mm=60., legs=8))
    section = dr.column_section(row, 40.)
    with pytest.raises(ValueError, match="crushing"):
        built.section(*section)
    assert not built.ops.mock_calls
    first = built.section(*section, cross_tie_mm=12.)
    data = built.rows[-1]
    assert data["cross_tie_mm"] == 12.
    assert data["core_law"][3] < data["core_law"][2] < 0
    assert data["fco_MPa"] == 40.
    assert data["cover_law"][1] == -40000.
    assert built.section(*section, cross_tie_mm=12.) == first
    assert built.section(*section, cross_tie_mm=10.) != first
    assert built.rows[-1]["fcc_MPa"] < data["fcc_MPa"]


def test_tie_diameter_flows_through_frame_rows(frame):
    built, payload = frame
    built.design["columns"][0]["hoops"]["cross_tie_mm"] = 12.
    built.frames(payload)
    assert "cross_tie_mm" not in built.rows[0]
    assert built.rows[1]["cross_tie_mm"] == 12.
    bad = dr.column_section(built.design["columns"][0], 40.)
    with pytest.raises(ValueError, match="Interior ties"):
        built.section(*bad, cross_tie_mm=0.)
