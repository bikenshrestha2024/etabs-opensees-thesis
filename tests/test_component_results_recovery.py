"""Test the real nested viewer load callback with actual CSV files and mocked Tk."""
import ast
import inspect
import json
import textwrap
from unittest.mock import Mock, patch

import pytest

from components.validation import research_results_gui as viewer


def panel_load(root):
    source=ast.parse(textwrap.dedent(inspect.getsource(viewer.launch)))
    node=next(n for n in ast.walk(source) if isinstance(n,ast.FunctionDef) and n.name=='load')
    panels={m:dict(fig=Mock(),canvas=Mock(),text=Mock(),path=None,model=m)
            for m in ['Concrete01','FVD']}
    status=Mock()
    scope=dict(vars(viewer),panels=panels,selected=Mock(get=Mock(return_value=str(root))),status=status)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<production load>','exec'),scope)
    return scope['load'],panels,status


def save(root,model,report=None,csv='step,x,y\n0,0,1\n'):
    p=root/model;p.mkdir()
    (p/'report.json').write_text(json.dumps({'status':'NUMERICAL_PARAMETER_STUDY','input':{'model':model}})
                                 if report is None else report)
    (p/'response.csv').write_text(csv)
    return p


@pytest.mark.parametrize('report,csv',[
    ('{bad','step,x,y\n0,0,1\n'),('[]','step,x,y\n0,0,1\n'),
    (None,'step,x,y\n0,0,bad\n'),(None,'step,x,y\n0,0,nan\n'),
    (None,'step,x,y\n'),(None,'step,x,y\n0,0,1,2\n')])
def test_bad_first_panel_does_not_hide_valid_second(tmp_path,report,csv):
    save(tmp_path,'Concrete01',report,csv);save(tmp_path,'FVD')
    load,panels,status=panel_load(tmp_path)
    assert load()==1
    assert '1 failed' in status.set.call_args.args[0]
    panels['FVD']['canvas'].draw_idle.assert_called_once()
    assert 'INVALID' in str(panels['Concrete01']['text'].insert.call_args_list)


def test_time_only_history_is_supported(tmp_path):
    save(tmp_path,'Concrete01');save(tmp_path,'FVD',csv='time_s,x,y\n0,0,1\n.02,.001,2\n')
    load,panels,status=panel_load(tmp_path)
    assert load()==2
    assert any(call.args==([0.,.02],[1.,2.])
               for call in panels['FVD']['fig'].add_subplot.return_value.plot.call_args_list)


def test_failure_file_takes_precedence_over_report(tmp_path):
    p=save(tmp_path,'Concrete01');(p/'failure.json').write_text('{"status":"FAILED"}')
    save(tmp_path,'FVD')
    load,panels,status=panel_load(tmp_path)
    assert load()==1
    assert '1 failed' in status.set.call_args.args[0]


def test_viewer_loads_canonical_run_and_honors_failed_child_status(tmp_path):
    from components.validation.component_baselines import create_component_run

    run = create_component_run(tmp_path)
    base = run / '02_RESULTS'
    save(base, 'Concrete01');save(base, 'FVD')
    (base / 'Run_Summary.json').write_text(json.dumps({
        'FVD': {'exit_code': 7, 'status': 'FAILED', 'output': '/old/path'},
        'Concrete01': {'exit_code': 0, 'status': 'COMPLETED', 'output': '/old/path'},
    }))
    (run / '01_LOGS/FVD.log').write_text('managed log here')
    for selected in (run, base):
        load, panels, status = panel_load(selected)
        assert load() == 1
        assert panels['FVD']['path'] == base / 'FVD'
        assert 'managed log here' in str(panels['FVD']['text'].insert.call_args_list)
        assert '1 failed' in status.set.call_args.args[0]


def test_workbench_routes_component_results_to_selected_project(tmp_path):
    from components.ui.application import App

    app = Mock(out=Mock(get=Mock(return_value=str(tmp_path))), _DEFAULT_EXPORT_FOLDER='missing-placeholder')
    with patch.object(viewer, 'launch') as launch:
        App._open_component_results(app)
        launch.assert_called_once_with(app.root, project=tmp_path)
        launch.reset_mock()
        app.out.get.return_value = ''
        App._open_component_results(app)
        launch.assert_called_once_with(app.root, project=None)


@pytest.mark.parametrize('report', ['{}', '{"status":"RUNNING"}', '{"status":"NUMERICAL_PARAMETER_STUDY","input":{"model":"BRB"}}'])
def test_unqualified_report_is_never_counted_as_completed(tmp_path, report):
    save(tmp_path, 'Concrete01', report)
    save(tmp_path, 'FVD', '{"status":"EXPERIMENTAL_COMPARISON","input":{"model":"FVD"}}')
    load, panels, status = panel_load(tmp_path)
    assert load() == 1
    assert '1 failed or invalid' in status.set.call_args.args[0]
    assert 'INVALID' in str(panels['Concrete01']['text'].insert.call_args_list)
