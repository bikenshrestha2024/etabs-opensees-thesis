"""Research component test and geometry guards. [REF docs/source/tools/screen_outrigger_fvd.py.md]"""
import math
from pathlib import Path

import pytest
from components.sections import fvd_placement as layout
from tools import screen_outrigger_fvd as screen


def _fixture(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    b = openpyxl.Workbook()
    ws = b.active
    ws["B2"] = "Opensees Tag"
    bays = [f"{y}- {x}" for x in ("AB", "GH") for y in (3, 4)]
    bays += [f"{x}- {y}" for x in "CDE" for y in ("23", "45")]
    for i, label in enumerate(bays):
        ws.append([None, 13401+2*i, None, label])
        ws.append([None, 13402+2*i])
    path = tmp_path/"input.xlsx"
    b.save(path)
    return path


def test_read_and_reject_duplicate(tmp_path):
    path = _fixture(tmp_path)
    rows = layout.read_pairs(path)
    assert len(rows) == 20 and sum(r["axis"] == "X" for r in rows) == 8
    import openpyxl
    b = openpyxl.load_workbook(path)
    b.active["B4"] = b.active["B3"].value
    b.save(path)
    with pytest.raises(ValueError, match="duplicate"):
        layout.read_pairs(path)


def test_cap_match_preserves_slope_and_rejects_duplicate():
    base = [(0, 0, 45.6), (6, 0, 49.4)]
    cap = [(6, 0, 95), (0, 0, 91.2)]
    assert layout.chord_key(cap) == layout.chord_key(base)
    assert layout.chord_key([(0, 0, 95), (6, 0, 91.2)]) != layout.chord_key(base)
    with pytest.raises(ValueError):
        layout.chord_key([(0, 1, 0), (0, 1, 3.8)])


def test_storey23_rejected(tmp_path):
    directory = Path(__file__).resolve().parents[1] / "Saved_Project_V156"
    with pytest.raises(ValueError, match=r"13.*23"):
        layout.bind_pairs(layout.read_pairs(_fixture(tmp_path)), directory)


def test_finite_spring_does_not_get_ideal_energy_credit():
    pytest.importorskip("scipy")
    result = screen.cycle_screen("X")
    assert result["prior_heat_fraction"] == pytest.approx(.2228, abs=.001)
    assert result["reference_units"] > 1
    assert result["reference_units"] == math.ceil(result["ideal_kNm"]/result["reference_heat_kNm"])


def test_signed_transient_force_and_refinement():
    pytest.importorskip("openseespy.opensees")
    records, audit = screen.kobe()
    assert audit["event"] == "Kobe"
    result = screen.axis_trial("X", records, "A")
    assert result["end_s"] == 3 and result["start_s"] == 2
    assert result["peak_kN"] > 0
    assert result["refinement_pct"] < 1
    assert result["independent_force_error_pct"] < 1


def test_bind_two_levels_by_geometry_and_verify_active_devices(tmp_path, monkeypatch):
    from components.nonlinear_time_history import device_recording
    import json
    path = _fixture(tmp_path)
    rows = layout.read_pairs(path)
    identity_case = dict(n_storeys=25, cap_truss_storeys=[25], outrigger_storeys=[13])
    monkeypatch.setattr(layout, "input_identity", lambda data: identity_case)
    config = tmp_path/"OpenSees_Complete_Model_Config_V118.json"
    config.write_text("{}")
    coords, nodes, items, frames = {}, [], [], []
    for i, r in enumerate(rows):
        for storey in (13, 25):
            tag = len(frames) + 1
            ends = [2*tag, 2*tag+1]
            for j, n in enumerate(ends):
                pt = [10*(i//2) + 6*((j+i)%2), 1, 3.8*(storey-1+j)]
                if r["axis"] == "Y":
                    pt[0], pt[1] = pt[1], pt[0]
                nodes.append(dict(opensees_node_tag=n, coordinates_m=pt))
                coords[str(n)] = pt
            items.append(dict(storey_number=storey, category="BRACE", node_tags=ends, etabs_object=str(tag),
                              opensees_element_tag=r["export_tag"] if storey == 13 else 25999-i))
            frames.append(dict(object=str(tag), nodes=ends, category="BRACE"))
    model = dict(frames=frames, nodes=coords, config_sha256=layout.sha256_file(config),
                 diaphragms=[dict(storey_number=i, master_xyz=[0,0,3.8*i]) for i in (12,13,24,25)])
    (tmp_path/"OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(model))
    (tmp_path/"OpenSees_Element_Connectivity.json").write_text(json.dumps(dict(node_map=nodes,elements=items)))
    bound = layout.bind_pairs(rows, tmp_path)
    assert bound["placement"][0]["cap25"]["export_tag"] == 25999
    tags = list(range(100001,100041))
    monkeypatch.setattr(device_recording, "active_device_catalog",
                        lambda *a, **kw: [dict(tag=t, kind="FVD") for t in tags])
    assert layout.require_active_layout(path, tmp_path, model)["solver_tags"] == tags
    tags.pop()
    with pytest.raises(ValueError, match="40"):
        layout.require_active_layout(path, tmp_path, model)
    items[-1]["opensees_element_tag"] = items[1]["opensees_element_tag"]
    (tmp_path/"OpenSees_Element_Connectivity.json").write_text(json.dumps(dict(node_map=nodes,elements=items)))
    with pytest.raises(ValueError, match="Duplicate"):
        layout.bind_pairs(rows, tmp_path)


def test_candidate_rejects_brace_at_wrong_elevation():
    model = dict(diaphragms=[dict(storey_number=i,master_xyz=[0,0,3.8*i]) for i in (12,13)],
                 nodes={"1":[0,0,3.8*22], "2":[6,0,3.8*23]})
    with pytest.raises(ValueError, match="elevation"):
        layout.verify_diagonal(model, [1, 2], 13, "X")
