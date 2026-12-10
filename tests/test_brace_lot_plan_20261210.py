"""Three-lot brace placement plan: roles from topology, literature placement, override binding. [REF L042 L116 L158 L012]"""
import json
from pathlib import Path

import pytest

from components.sections import brace_lot_plan as plan
from components.sections.mapping_audit import validate_device

REAL = Path(__file__).resolve().parents[1] / "Saved_Project_V156" / "OpenSees_Element_Connectivity.json"


def _node(tag, x, y, z):
    return {"opensees_node_tag": tag, "coordinates_m": [x, y, z]}


def _toy():
    nodes = [_node(1, 0, 0, 0), _node(2, 6, 0, 0), _node(3, 6, 6, 0), _node(4, 0, 0, 10), _node(5, 6, 0, 10),
             _node(6, 6, 6, 10), _node(7, 0, 0, 20), _node(8, 6, 0, 20)]
    el = [
        dict(etabs_object="W1", category="SHEAR WALL", storey_number=1, node_tags=[3, 6], dimension="shell"),
        dict(etabs_object="C1", category="COLUMN", storey_number=1, node_tags=[1, 4], dimension="line_2_node"),
        dict(etabs_object="C2", category="COLUMN", storey_number=1, node_tags=[2, 5], dimension="line_2_node"),
        dict(etabs_object="B1", category="BRACE", storey_number=1, node_tags=[4, 6], dimension="line_2_node"),
        dict(etabs_object="B2", category="BRACE", storey_number=1, node_tags=[4, 5], dimension="line_2_node"),
        dict(etabs_object="B3", category="BRACE", storey_number=2, node_tags=[7, 8], dimension="line_2_node"),
    ]
    return {"elements": el, "node_map": nodes}


def test_roles_from_topology_and_roof_cap_truss():
    roles = plan.classify_brace_roles(_toy())
    assert roles["B1"]["role"] == "CO" and roles["B2"]["role"] == "BT" and roles["B3"]["role"] == "CT"


def test_only_outrigger_diagonals_receive_devices():
    roles = plan.classify_brace_roles(_toy())
    lots = plan.build_lot_scenarios(roles)
    assert lots["CONVENTIONAL"]["assignments"] == {}
    for name, target in (("FVD", "FVD_MAXWELL"), ("BRB", "BRB_STEEL02")):
        assert list(lots[name]["assignments"]) == ["FRAME:B1"]
        assert lots[name]["assignments"]["FRAME:B1"]["target"] == target
        assert lots[name]["active"] is False


def test_fvd_values_come_from_literature_chain():
    roles = plan.classify_brace_roles(_toy())
    fvd = dict(alpha=0.5, L=95.0, m=1.0e6, EI=5.0e10, Ec=3.0e7, Ac=4.0, r=6.0, alpha_pos=0.7,
               omega=2.0, device_amplitude=0.02, brace_stiffness=1.0e6)
    lots = plan.build_lot_scenarios(roles, fvd_inputs=fvd)
    p = lots["FVD"]["assignments"]["FRAME:B1"]["parameters"]
    assert p["alpha"] == 0.5 and p["K"] > 0 and p["Cd"] > 0 and p["weight_reviewed"] is False


def test_pending_native_inputs_are_named_not_invented():
    lots = plan.build_lot_scenarios(plan.classify_brace_roles(_toy()))
    assert lots["FVD"]["assignments"]["FRAME:B1"]["parameters"] == {"weight_reviewed": False}
    brb = lots["BRB"]["assignments"]["FRAME:B1"]["parameters"]
    assert "core_area" not in brb and brb["R0"] == 25.0 and brb["weight_reviewed"] is False
    report = plan.readiness(lots)
    assert report["FVD"]["ready"] is False and "K" in report["FVD"]["missing"]
    assert "core_area" in report["BRB"]["missing"]


def test_activation_blocked_until_weight_review():
    roles = plan.classify_brace_roles(_toy())
    lots = plan.build_lot_scenarios(roles, brb_inputs=dict(core_area=0.005))
    sel = lots["BRB"]["assignments"]["FRAME:B1"]
    with pytest.raises(ValueError):
        validate_device(sel)


def test_placement_height_flags_low_storey():
    low = plan.placement_check(z_mid_m=9.5, height_m=95.0)
    high = plan.placement_check(z_mid_m=85.0, height_m=95.0)
    assert low["inside_damped_range"] is False and high["inside_damped_range"] is True
    assert low["eta"] == pytest.approx(0.1)


def test_write_three_override_files(tmp_path):
    lots = plan.build_lot_scenarios(plan.classify_brace_roles(_toy()))
    paths = plan.write_lot_scenarios(lots, tmp_path)
    assert {p.name for p in paths} == {"lot1_conventional.json", "lot2_fvd.json", "lot3_brb.json"}
    assert json.loads(paths[1].read_text())["assignments"]["FRAME:B1"]["target"] == "FVD_MAXWELL"


@pytest.mark.skipif(not REAL.exists(), reason="saved connectivity absent")
def test_real_export_gives_20_36_56():
    roles = plan.classify_brace_roles(json.loads(REAL.read_text()))
    counts = {}
    for r in roles.values():
        counts[r["role"]] = counts.get(r["role"], 0) + 1
    assert counts == {"CO": 20, "BT": 36, "CT": 56}


# ---- source-variant verification: the converted model must carry the braced storeys of the provided ETABS workbook ----
V138 = Path(__file__).resolve().parents[1] / "Worked_Example_V138/XY_StartUp/isolated_model/OpenSees_Complete_Model_Data_V118.json"
V156 = Path(__file__).resolve().parents[1] / "Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json"
WORKBOOK = (Path(__file__).resolve().parents[1] / "excel/source/Assignment ETABS Storey 3 Outrigger Belt Truss Cap Truss ULS Case.xlsx")


def _model_toy():
    return {"nodes": {"1": [0, 0, 0], "2": [6, 0, 0], "3": [6, 6, 0], "4": [0, 0, 10], "5": [6, 0, 10], "6": [6, 6, 10],
                      "7": [0, 0, 20], "8": [6, 0, 20]},
            "frames": [dict(object="B1", nodes=[4, 6], category="BRACE"), dict(object="B2", nodes=[4, 5], category="BRACE"),
                       dict(object="B3", nodes=[7, 8], category="BRACE"), dict(object="C1", nodes=[1, 4], category="COLUMN")],
            "shells": [dict(object="W1", nodes=[3, 6], category="SHEAR WALL")]}


def test_roles_from_model_data_use_elevation_for_roof():
    roles = plan.classify_model_brace_roles(_model_toy())
    assert {k: v["role"] for k, v in roles.items()} == {"B1": "CO", "B2": "BT", "B3": "CT"}


def test_levels_compare_ids_with_workbook_table():
    levels = plan.brace_ids_by_level(_model_toy())
    assert sorted(map(sorted, levels.values())) == [["B1", "B2"], ["B3"]]
    ok = plan.verify_brace_source(_model_toy(), {"Story3": {"B1", "B2"}, "Story25": {"B3"}})
    assert ok["matches"] is True
    bad = plan.verify_brace_source(_model_toy(), {"Story3": {"X"}, "Story25": {"B3"}})
    assert bad["matches"] is False and bad["missing_in_model"] == ["X"] and bad["extra_in_model"] == ["B1", "B2"]


@pytest.mark.skipif(not (V138.exists() and V156.exists() and WORKBOOK.exists()), reason="sources absent")
def test_storey3_workbook_matches_v138_model_not_v156():
    wb = plan.etabs_workbook_brace_ids(WORKBOOK)
    assert {k: len(v) for k, v in wb.items()} == {"Story3": 56, "Story25": 56}
    assert plan.verify_brace_source(json.loads(V138.read_text()), wb)["matches"] is True
    assert plan.verify_brace_source(json.loads(V156.read_text()), wb)["matches"] is False


@pytest.mark.skipif(not V138.exists(), reason="V138 model absent")
def test_v138_model_roles_are_20_36_56_with_storey3_heights():
    roles = plan.classify_model_brace_roles(json.loads(V138.read_text()))
    counts = {}
    for r in roles.values():
        counts[r["role"]] = counts.get(r["role"], 0) + 1
    assert counts == {"CO": 20, "BT": 36, "CT": 56}
    assert {round(r["z_mid_m"], 1) for r in roles.values() if r["role"] != "CT"} == {9.5}


def test_periphery_fvd_lot_covers_co_and_bt_only_and_stays_inactive(tmp_path):
    roles = plan.classify_brace_roles(_toy())
    lot = plan.build_periphery_fvd_lot(roles)
    assert lot["lot"] == "FVD_PERIPHERY" and lot["active"] is False
    assert sorted(k.split(":", 1)[1] for k in lot["assignments"]) == ["B1", "B2"]  # CO and BT, never the cap truss B3
    assert {a["study_role"] for a in lot["assignments"].values()} == {"CO", "BT"}
    assert all(a["target"] == "FVD_MAXWELL" and a["parameters"]["weight_reviewed"] is False for a in lot["assignments"].values())


def test_periphery_fvd_lot_does_not_invent_belt_truss_sizing():
    roles = plan.classify_brace_roles(_toy())
    lot = plan.build_periphery_fvd_lot(roles)
    bt = lot["assignments"]["FRAME:B2"]["parameters"]
    assert not {"K", "Cd", "alpha"} & set(bt)  # Tan 2014 sizing covers core-outrigger diagonals only; BT awaits re-screening
    assert plan.readiness({"FVD_PERIPHERY": lot})["FVD_PERIPHERY"]["ready"] is False


def test_periphery_lot_written_beside_the_three_lots(tmp_path):
    roles = plan.classify_brace_roles(_toy())
    lots = plan.build_lot_scenarios(roles)
    lots["FVD_PERIPHERY"] = plan.build_periphery_fvd_lot(roles)
    paths = plan.write_lot_scenarios(lots, tmp_path)
    assert [p.name for p in paths][-1] == "lot4_fvd_periphery.json"
    assert len(paths) == 4


def test_published_fvd_reference_preserves_activation_gate(monkeypatch):
    from components.sections.devices import fvd_card_from_literature
    monkeypatch.setenv("OPENSEES_REQUIRE_SINGLE_SOURCE", "1")
    lots = plan.build_lot_scenarios(plan.classify_brace_roles(_toy()), fvd_reference="ozkaya2026")
    sel = lots["FVD"]["assignments"]["FRAME:B1"]
    card = fvd_card_from_literature("ozkaya2026")
    assert sel["parameters"] == dict(card, weight_reviewed=False)
    assert lots["FVD"]["active"] is False
    assert sel["parameters"]["reference_only"] is True
    sel["parameters"]["weight_reviewed"] = True
    with pytest.raises(ValueError, match="reference-only"):
        validate_device(sel)
    result = plan.readiness(lots)["FVD"]
    assert result["ready"] is False
    assert "reference-only" in result["validation_errors"]["FRAME:B1"]


def test_reference_and_analytical_fvd_inputs_are_mutually_exclusive():
    with pytest.raises(ValueError, match="not both"):
        plan.build_lot_scenarios(plan.classify_brace_roles(_toy()),
                                 fvd_inputs={}, fvd_reference="ozkaya2026")


def test_storey3_fvd_candidate_matches_canonical_reference():
    path = Path(__file__).resolve().parents[1] / "engineering/lot_scenarios/storey3/lot2_fvd_l011_reference.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    expected = {str(i) for a, b in ((1370, 1373), (1378, 1381), (1384, 1391), (1420, 1423))
                for i in range(a, b + 1)}
    assert set(saved["assignments"]) == {"FRAME:" + i for i in expected}
    generated = plan.build_lot_scenarios({i: {"role": "CO"} for i in expected},
                                         fvd_reference="ozkaya2026")["FVD"]
    assert saved == generated
    assert plan.readiness({"FVD": saved})["FVD"]["ready"] is False


def test_readiness_rejects_nonfinite_device_inputs():
    lots = plan.build_lot_scenarios(plan.classify_brace_roles(_toy()), fvd_reference="ozkaya2026")
    p = lots["FVD"]["assignments"]["FRAME:B1"]["parameters"]
    p.update(reference_only=False, weight_reviewed=True, K=float("nan"))
    result = plan.readiness(lots)["FVD"]
    assert result["ready"] is False
    assert "K" in result["validation_errors"]["FRAME:B1"]
