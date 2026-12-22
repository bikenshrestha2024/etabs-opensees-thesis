"""[REF docs/source/tests/test_studio_device_workflow.py.md]"""
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.ui import studio_device_workflow as flow
from components.ui import opensees_studio_module as module
from components.ui import opensees_studio_native as native


@pytest.fixture
def case(tmp_path):
    return SimpleNamespace(root=tmp_path, model_sha256="a"*64, config_sha256="b"*64,
                           source_edb_sha256="c"*64, can_launch_analyses=True)


@pytest.mark.parametrize("action,label,tab", [(flow.ACTION, flow.LABEL, 0), (flow.RUN_ACTION, flow.RUN_LABEL, 3)])
@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_workflow_routes_through_studio_and_module(case, edition, action, label, tab, monkeypatch):
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    launch = Mock()
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    native._open_gui_stage(Mock(), case, Mock(current=lambda: True), action, edition=edition)
    assert launch.call_args.args[0][-4:] == ["--model-sha256", case.model_sha256, "--stage", action]
    assert native._ANALYSIS_ACTIONS[action] == label
    show = Mock()
    monkeypatch.setattr(flow, "open_workflow", show)
    parent = Mock()
    module._launch_analysis(parent, case, action)
    show.assert_called_once_with(parent, case, tab=tab)
    case.can_launch_analyses = False
    with pytest.raises(ValueError):
        module._launch_analysis(parent, case, action)


def test_saved_selection_is_bound_to_model_and_catalogue(case):
    pairs = [dict(pair_id=key, x_sha256="1", y_sha256="2") for key in ("Gorkha","Kobe")]
    choose = flow.inputs.motion_choice
    assert not choose(case, pairs)
    for bad in ([], ["Kobe","Kobe"], ["unknown"]):
        with pytest.raises(ValueError):
            choose(case, pairs, bad)
    choose(case, pairs, ["Kobe"])
    assert choose(case, pairs) == ["Kobe"]
    selector = Mock(rows=pairs)
    selector.manifest.get.return_value = ""
    flow.inputs.restore_motion_choice(SimpleNamespace(pair_selector=selector), case, pairs)
    selector.list.selection_set.assert_called_once_with(1)
    pairs[0]["y_sha256"] = "3"
    with pytest.raises(ValueError):
        choose(case, pairs)
    pairs[0]["y_sha256"] = "2"
    case.config_sha256 = "d"*64
    with pytest.raises(ValueError):
        choose(case, pairs)


def test_archived_grid_requires_exact_clocks_hashes_and_swaps():
    motions, records = [], []
    for i in range(8):
        a, b = str(i)+"A", str(i)+"B"
        motions.extend([dict(event=str(i), source_sha256=a, duration=1.0),
                        dict(event=str(i), source_sha256=b, duration=1.005)])
        for orientation in ("XY","YX"):
            records.append(dict(event=str(i), layout="M6", assignment=orientation, basis="ok",
                                x_sha256=a if orientation=="XY" else b,
                                y_sha256=b if orientation=="XY" else a, duration_s=1.,
                                ends=[1.,1.005] if orientation=="XY" else [1.005,1.]))
    flow._check_suite(dict(inputs=records), motions, "M6", "ok")
    for bad in [records[:-1], records+[records[0]], [dict(records[0],x_sha256="bad")]+records[1:],
                [dict(records[0],duration_s=.995)]+records[1:]]:
        with pytest.raises(ValueError):
            flow._check_suite(dict(inputs=bad), motions, "M6", "ok")


def test_legs_require_two_real_beam_arms_and_source_braces():
    rows = [dict(source_frame=str(i), tag=i, storey=13, axis="X", bay="A", kind="FVD", parameters={},
                 nodes=[i,i+2]) for i in (1,2)]
    nodes = {"1":[0,0,0], "2":[6,0,0], "3":[6,0,3.8], "4":[0,0,3.8], "5":[3,0,3.8]}
    payload = dict(nodes=nodes, frames=[dict(category="BRACE", object=r["source_frame"], nodes=r["nodes"])
                                       for r in rows]+[dict(category="BEAM",nodes=[5,j]) for j in (3,4)])
    points = [(1,5),(2,5)]
    assert len(flow._project_legs(payload, payload, rows, points, 5200)) == 2
    payload["frames"].pop()
    with pytest.raises(ValueError, match="apex"):
        flow._project_legs(payload, payload, rows, points, 5200)


def test_benchmark_rejects_mismatched_model_inputs(case):
    for method in ("Newton", "KrylovNewton"):
        folder = case.root/"07_NONLINEAR_TIME_HISTORY"/flow.kobe.STATE/method
        folder.mkdir(parents=True)
        record = dict(status="COMPLETE_PREFIX_ONLY", orientation="XY", model_sha256=case.model_sha256,
                      algorithm=[method] if method=="Newton" else [method,"-maxDim",5],
                      accepted_steps=10, accepted_s=.1, dt_s=.01)
        (folder/"Completed.json").write_text(json.dumps(record))
        (folder/"Inputs.json").write_text(json.dumps(dict(record, duration_s=.1, devices=[method])))
    with pytest.raises(ValueError, match="cards differ"):
        flow._benchmarks(case)


def test_readiness_rejects_layout_substitution(case, monkeypatch):
    from components.ui import opensees_studio_case as cases
    other = SimpleNamespace(**{**vars(case), "config_path":case.root/"cfg.json"})
    other.config_path.write_text(json.dumps({"outrigger_layout":{"variant":"M3"}}))
    monkeypatch.setattr(cases,"load_case",lambda _:other)
    link = dict(root=str(case.root),identity=flow.inputs._identity(case))
    with pytest.raises(ValueError,match="layout"):
        flow._layout_for_review("M6",link)
    other.model_sha256 = "f"*64
    with pytest.raises(ValueError,match="changed"):
        flow._layout_for_review("M3",link)


def test_preload_is_bound_to_layout_and_config(case):
    p = case.root/"02_GRAVITY"/"SLS_Edge_Check"/"100"/"Check.json"
    p.parent.mkdir(parents=True)
    row = dict(scope="ELASTIC_SLS_SEISMIC_PRELOAD_ONLY", model_sha256=case.model_sha256,
               config_sha256=case.config_sha256, status="FAILED")
    p.write_text(json.dumps(row))
    assert flow._preload_result(case) == row
    for k in ("scope","model_sha256","config_sha256"):
        p.write_text(json.dumps({**row,k:"changed"}))
        assert not flow._preload_result(case)
