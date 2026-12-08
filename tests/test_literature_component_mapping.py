"""Regression checks for specimen-specific, explicitly incomplete input mappings."""

import csv
import json

import pytest

from components.validation.literature_component_mapping import component_mappings, run_mapping


def test_reference_inputs_keep_specimens_and_model_units_separate():
    cards = component_mappings()
    beam = cards["beam"]
    assert beam["known"]["actuator_height"]["value"] == pytest.approx(2.58)
    assert beam["native_inputs"]["Concrete01.cover"] == pytest.approx(dict(fpc=-40900, epsc0=-0.0014))
    assert beam["native_inputs"]["Steel02.longitudinal"] == pytest.approx(dict(Fy=301000))
    assert cards["column"]["specimen"] == "PC01-N19"
    column = cards["column"]["known"]
    assert column["fy"]["value"] == pytest.approx(575600)
    assert column["longitudinal_count"]["value"] == 14
    assert column["fy"]["source"] == "L108"
    assert "Concrete01" in cards["column"]["open_inputs"]
    assert cards["column"]["native_inputs"]["Concrete01.cover"]["fpc"] == pytest.approx(-27920)
    assert cards["column"]["native_inputs"]["Steel02.rebar"]["E0"] == pytest.approx(195980000)

    brace = cards["brace"]["known"]
    assert brace["fatigue_E0"]["value"] == pytest.approx(0.19)
    assert brace["length"]["value"] == pytest.approx(1.1)
    assert "Steel02" in cards["brace"]["open_inputs"]
    assert cards["brace"]["native_inputs"]["Fatigue.g2_fiber"] == pytest.approx(dict(E0=0.19, m=-0.5))

    opening = cards["wall_opening"]["known"]
    assert opening["opening_width"]["value"] == pytest.approx(0.27)
    assert opening["safe_jamb_rho_vertical"]["value"] == pytest.approx(0.0078)
    assert cards["wall_opening"]["source"] != cards["wall_boundary"]["source"]
    assert "FSAM" in cards["wall_boundary"]["open_inputs"]
    assert "specimen_data" in cards["coupling_beam"]["open_inputs"]
    assert cards["wall_material_reference"]["parameters"]["web_concrete"]["fpcc"] == pytest.approx(-55778.5865)


def test_brb_story_groups_use_the_numerical_frame_only():
    cards = component_mappings(brb_story=11)
    assert cards["brb"]["parameters"]["core_area_m2"] == pytest.approx(0.00443)
    assert cards["brb"]["parameters"]["steel02"]["Fy"] == pytest.approx(300000)
    assert "yielding_length_m" not in cards["brb"]["parameters"]
    assert cards["fvd"]["parameters"] == pytest.approx(dict(K=525378, Cd=2639, alpha=0.4))
    with pytest.raises(ValueError, match="storey"):
        component_mappings(brb_story=16)


def test_native_checks_only_run_complete_reference_cases(tmp_path):
    pytest.importorskip("openseespy.opensees")
    out = tmp_path / "reference"
    results = run_mapping(out, brb_story=3, native=True)
    mapping = json.loads((out / "Component_Parameter_Mapping.json").read_text(encoding="utf-8"))
    assert mapping["components"]["wall_boundary"]["status"] == "PARTIAL_REFERENCE_INPUTS"
    assert results["wall"]["web_fsam_tag"] != results["wall"]["boundary_fsam_tag"]
    assert set(results) == {"OpenSees", "wall", "fvd", "brb"}
    for case in ("fvd", "brb"):
        with (out / results[case]["response"]).open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        forces = [float(row["force_kN"]) for row in rows]
        assert len(rows) == results[case]["samples"]
        assert min(forces) < 0 < max(forces)
    with pytest.raises(FileExistsError):
        run_mapping(out)
