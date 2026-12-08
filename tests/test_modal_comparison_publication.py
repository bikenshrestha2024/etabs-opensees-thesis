"""Saved modal views publish only on request and retain source identity."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

from PIL import Image
import pytest

from components.inputs.output_contract import inspect_case_manifest
from components.ui import results


def _legacy_result(root, state, period):
    path = root / 'OpenSees_Analysis_Results' / f'Modal_{state}' / f'NBC105_Modal_{state}_V127.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'limit_state': state, 'rows': [
        {'mode': 1, 'period_s': period, 'UX_cumulative_percent': 92, 'UY_cumulative_percent': 91}
    ]}), encoding='utf-8')
    return path


def _export_run(root, result):
    return root / '09_SOFTWARE_DIAGNOSTICS' / 'RUNS' / 'SOURCE_ONLY' / 'MODAL_COMPARISON' / result


def test_side_by_side_view_is_read_only_until_export(tmp_path, monkeypatch):
    uls = _legacy_result(tmp_path, 'ULS', 1.4)
    sls = _legacy_result(tmp_path, 'SLS', 1.2)
    button = Mock()
    showinfo = Mock()
    monkeypatch.setattr(results.tk, 'Toplevel', Mock())
    monkeypatch.setattr(results.ttk, 'Button', button)
    monkeypatch.setattr(results.messagebox, 'showinfo', showinfo, raising=False)
    monkeypatch.setattr('OpenSees_Research_UI_V123.embed_figures', Mock())
    results.modal_comparison(object(), uls.parent.parent)
    assert not (tmp_path / '04_MODAL').exists()
    assert not (tmp_path / '09_SOFTWARE_DIAGNOSTICS').exists()

    export = button.call_args.kwargs['command']
    export()
    export()
    paths = [Path(call.args[1]) for call in showinfo.call_args_list]
    assert len(set(paths)) == 2
    for path in paths:
        run = path.parent.parent
        assert run == _export_run(tmp_path.resolve(), run.name)
        assert path.name == 'Modal_ULS_SLS_Comparison_V143.png'
        with Image.open(path) as png:
            assert png.format == 'PNG'
            png.verify()
        manifest = inspect_case_manifest(run)
        assert manifest['valid'] and manifest['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
        report = json.loads((run / '02_RESULTS' / 'Modal_Comparison.json').read_text(encoding='utf-8'))
        assert report['missing_states'] == []
        assert report['sources'] == {
            'ULS': {'path': uls.relative_to(tmp_path).as_posix(), 'sha256': sha256(uls.read_bytes()).hexdigest()},
            'SLS': {'path': sls.relative_to(tmp_path).as_posix(), 'sha256': sha256(sls.read_bytes()).hexdigest()},
        }


def test_comparison_refuses_stale_source_and_records_render_failure(tmp_path):
    path = _legacy_result(tmp_path, 'ULS', 1.4)
    saved = {state: results._saved_modal_result_data(tmp_path, state) for state in ('ULS', 'SLS')}
    figure = Mock()
    original = path.read_bytes()
    path.write_bytes(original + b'\n')
    with pytest.raises(ValueError, match='Reopen the comparison'):
        results._export_modal_comparison(tmp_path, figure, saved, 'Modal_Comparison_V146.png')
    assert not (tmp_path / '09_SOFTWARE_DIAGNOSTICS').exists()
    figure.savefig.assert_not_called()

    path.write_bytes(original)
    figure.savefig.side_effect = OSError('render failed')
    with pytest.raises(OSError, match='render failed'):
        results._export_modal_comparison(tmp_path, figure, saved, 'Modal_Comparison_V146.png')
    run, = _export_run(tmp_path, '').iterdir()
    assert inspect_case_manifest(run)['solver_status'] == 'FAILED'
    assert not list((run / '02_RESULTS').iterdir())


def test_overlay_tab_publishes_only_available_state(tmp_path, monkeypatch):
    _legacy_result(tmp_path, 'ULS', 1.4)
    monkeypatch.setattr(results.tk, 'Toplevel', Mock())
    for widget in ('Notebook', 'Frame', 'Label', 'Treeview', 'Scrollbar'):
        monkeypatch.setattr(results.ttk, widget, MagicMock())
    button = Mock()
    showinfo = Mock()
    monkeypatch.setattr(results.ttk, 'Button', button)
    monkeypatch.setattr(results.messagebox, 'showinfo', showinfo, raising=False)
    monkeypatch.setitem(sys.modules, 'matplotlib.backends.backend_tkagg', SimpleNamespace(
        FigureCanvasTkAgg=Mock(), NavigationToolbar2Tk=Mock(),
    ))

    results.modal_results(object(), tmp_path)
    assert not (tmp_path / '09_SOFTWARE_DIAGNOSTICS').exists()
    export = next(call.kwargs['command'] for call in button.call_args_list
                  if call.kwargs['text'] == 'Export comparison PNG')
    export()
    path = Path(showinfo.call_args.args[1])
    assert path.name == 'Modal_Comparison_V146.png'
    report = json.loads((path.parent.parent / '02_RESULTS' / 'Modal_Comparison.json').read_text(encoding='utf-8'))
    assert set(report['sources']) == {'ULS'}
    assert report['missing_states'] == ['SLS']
    assert report['figure_sha256'] == sha256(path.read_bytes()).hexdigest()
