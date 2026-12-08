"""Solver-free tests for ordered measured-response comparisons."""
import math
import unittest

from components.validation.visual_workbench import reference_metrics


def test_native_runner_keeps_existing_evidence(tmp_path, monkeypatch):
    import pytest
    from components.validation import visual_materials

    saved = tmp_path / 'Validation_Report_V149.json'
    saved.write_bytes(b'{"historical": true}\n')
    calls = []
    for name in ('concrete', 'steel', 'fvd'):
        monkeypatch.setattr(visual_materials, name, lambda *args: calls.append(args))
    with pytest.raises(FileExistsError):
        visual_materials.run(tmp_path)
    assert not calls
    assert saved.read_bytes() == b'{"historical": true}\n'


def test_manifested_diagnostics_publish_compatible_report_and_failure_status(tmp_path, monkeypatch):
    import json
    from components.inputs.output_contract import inspect_case_manifest
    from components.validation import visual_materials

    def successful(output, *args):
        return dict(status='NUMERICAL_EXAMPLE', checks={}, files=[])

    def failed(output):
        raise ValueError('synthetic FVD failure')

    monkeypatch.setattr(visual_materials, 'concrete', successful)
    monkeypatch.setattr(visual_materials, 'steel', successful)
    monkeypatch.setattr(visual_materials, 'fvd', failed)
    monkeypatch.setattr(visual_materials, 'figure', lambda *args: type('Figure', (), {
        'savefig': lambda self, path, **kwargs: path.write_bytes(b'fixture'),
    })())
    run_dir = visual_materials.create_validation_run(tmp_path)
    report = visual_materials.run_validation_case(run_dir)
    status = inspect_case_manifest(run_dir, expected_stage='SOFTWARE_DIAGNOSTICS')
    assert status['valid'] and status['solver_status'] == 'FAILED'
    assert status['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['cases']['FVD']['status'] == 'FAILED'
    output = run_dir / '02_RESULTS'
    assert json.loads((output / 'Validation_Report_V149.json').read_bytes()) == report
    assert json.loads((output / 'Validation_V149.log').read_bytes()) == report


def test_wall_output_errors_keep_other_diagnostic_results(tmp_path, monkeypatch):
    import json
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from components.validation import visual_materials, wall_validation

    def fail_wall(*args, **kwargs):
        raise OSError('fixture missing wall figure')

    def crash_after_partial_result(args, **kwargs):
        (Path(args[-1]) / 'worker_result.json').write_text('{', encoding='utf-8')
        return SimpleNamespace(returncode=-3, stdout='fixture truncated result')

    for name in ('concrete', 'steel', 'fvd'):
        monkeypatch.setattr(visual_materials, name,
                            lambda *args: dict(status='NUMERICAL_EXAMPLE', checks={}))
    monkeypatch.setattr(visual_materials, 'figure', lambda *args: SimpleNamespace(savefig=lambda *a, **k: None))
    monkeypatch.setattr(wall_validation, 'run', fail_wall)
    monkeypatch.setattr(subprocess, 'run', crash_after_partial_result)
    report = visual_materials.run(tmp_path, wall=True)
    assert len(report['cases']) == 4
    assert report['diagnostic_status'] == 'FAILED_OR_PARTIAL'
    assert report['walls']['error'] == 'fixture missing wall figure'
    assert report['original_SFI_2021']['status'] == 'FAILED'
    assert report['original_SFI_2021']['native_exit_code'] == -3
    assert json.loads((tmp_path / 'Validation_Report_V149.json').read_bytes()) == report


def test_workbench_keeps_standalone_mode_without_a_selected_export(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    from components.ui.application import App

    placeholder = tmp_path / 'missing-placeholder'
    app = SimpleNamespace(root=object(), out=Mock(), _DEFAULT_EXPORT_FOLDER=str(placeholder),
                          _launch_selected_tool=Mock())
    app.out.get.return_value = str(placeholder)
    with patch('components.validation.visual_workbench.launch') as launch:
        App._open_material_device_validation(app)
        launch.assert_called_once_with(app.root)
    app._launch_selected_tool.assert_not_called()
    app.out.get.return_value = str(tmp_path / 'different-explicit-selection')
    App._open_material_device_validation(app)
    app._launch_selected_tool.assert_called_once_with('components.validation.visual_workbench')


def test_workbench_rejects_link_before_resolving_selected_export(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import pytest
    from components.ui.application import App

    real = tmp_path / 'real'
    real.mkdir()
    link = tmp_path / 'link'
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f'Cannot create test symlink: {exc}')
    app = SimpleNamespace(root=object(), out=Mock(), _DEFAULT_EXPORT_FOLDER='placeholder',
                          _launch_selected_tool=Mock())
    app.out.get.return_value = str(link)
    with patch('components.ui.application.messagebox.showerror') as error:
        assert App._open_material_device_validation(app) is None
        assert 'linked' in error.call_args.args[1]
    app._launch_selected_tool.assert_not_called()


class ReferenceMetricsTests(unittest.TestCase):
    def test_empty_histories_have_actionable_error(self):
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            reference_metrics([], [])

    def test_duplicate_or_reversed_steps_are_rejected(self):
        for steps in ((0, 0), (1, 0)):
            with self.subTest(steps=steps):
                rows = [dict(step=s, x=0., y=0.) for s in steps]
                with self.assertRaisesRegex(ValueError, 'strictly increasing'):
                    reference_metrics(rows, rows)

    def test_finite_large_residuals_have_finite_rms(self):
        sim = [dict(step=0, x=0., y=1e200), dict(step=1, x=1., y=0.)]
        ref = [dict(row, y=0.) for row in sim]
        result = reference_metrics(sim, ref)
        self.assertTrue(math.isfinite(result['y_RMSE']))
        self.assertTrue(math.isclose(result['y_RMSE'], 1e200 / math.sqrt(2)))

    def test_small_residuals_do_not_underflow(self):
        sim = [dict(step=0, x=0., y=1e-200)]
        ref = [dict(step=0, x=0., y=0.)]
        self.assertEqual(reference_metrics(sim, ref)['y_RMSE'], 1e-200)

    def test_unrepresentable_difference_is_rejected(self):
        sim = [dict(step=0, x=1e308, y=0.)]
        ref = [dict(step=0, x=-1e308, y=0.)]
        with self.assertRaisesRegex(ValueError, 'nonfinite residual'):
            reference_metrics(sim, ref)

    def test_cyclic_order_and_metrics_only_status(self):
        sim = [dict(step=i, x=x, y=y) for i, (x, y) in
               enumerate(((0., 0.), (1., 4.), (-1., -4.), (0., 0.)))]
        ref = [dict(row, y=row['y'] - 2.) for row in sim]
        result = reference_metrics(sim, ref)
        self.assertEqual(result['y_RMSE'], 2.)
        self.assertEqual(result['x_max_absolute_difference'], 0.)
        self.assertEqual(result['status'], 'METRICS_ONLY_NOT_VALIDATED')

    def test_mismatched_and_nonfinite_inputs_rejected(self):
        rows = [dict(step=0, x=0., y=0.)]
        for ref in ([], [dict(step=1, x=0., y=0.)],
                    [dict(step=0, x=0., y=math.nan)]):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                reference_metrics(rows, ref)


    def test_comparison_callback_reuses_input_snapshot(self):
        import ast
        import inspect
        import json
        import sys
        import tempfile
        import textwrap
        from pathlib import Path
        from types import ModuleType
        from unittest.mock import Mock, patch
        from components.validation.visual_workbench import launch, _publish_reference_comparison

        tree = ast.parse(textwrap.dedent(inspect.getsource(launch)))
        callbacks = [node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == 'reference']
        self.assertEqual(len(callbacks), 1)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'saved-run'
            out.mkdir()
            simfile = out / 'sim.csv'
            reffile = str(out / 'ref.csv')
            sim = [dict(step=0, x=0., y=1.), dict(step=1, x=1., y=3.)]
            ref = [dict(step=0, x=0., y=2.), dict(step=1, x=1., y=4.)]
            reader = Mock(side_effect=[sim, ref, RuntimeError('unexpected second read')])
            metric = Mock(wraps=reference_metrics)
            messagebox, fig = Mock(), Mock()
            fig.savefig.side_effect = lambda path, **kwargs: path.write_bytes(b'fixture PNG')
            modules = {}
            for name, attr, value in (
                ('tkinter.simpledialog', 'askstring', Mock(return_value='synthetic specimen')),
                ('matplotlib.figure', 'Figure', Mock(return_value=fig)),
                ('matplotlib.backends.backend_tkagg', 'FigureCanvasTkAgg', Mock()),
            ):
                module = ModuleType(name)
                setattr(module, attr, value)
                modules[name] = module
            scope = dict(file=simfile, case={'x_label':'Strain','y_label':'Stress (MPa)'},
                         name='Steel02', out=out, win=Mock(), json=json, read=reader,
                         filedialog=Mock(askopenfilename=Mock(return_value=reffile)),
                         reference_metrics=metric, tk=Mock(), messagebox=messagebox,
                         folder=Path(td), _publish_reference_comparison=_publish_reference_comparison)
            with patch.dict(sys.modules, modules):
                exec(compile(ast.Module(body=callbacks, type_ignores=[]),
                             '<production callback>', 'exec'), scope)
                scope['reference']()
            self.assertEqual(reader.call_count, 2)
            messagebox.showerror.assert_not_called()
            metric.assert_called_once_with(sim, ref)
            calls = fig.add_subplot.return_value.plot.call_args_list
            self.assertEqual(calls[0].args, ([0., 1.], [1., 3.]))
            self.assertEqual(calls[1].args, ([0., 1.], [2., 4.]))
            self.assertFalse(list(out.iterdir()))
            [comparison] = Path(td).glob('09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/'
                                        'MATERIAL_REFERENCE_COMPARISON/*/05_COMPARISONS')
            self.assertTrue((comparison / 'Steel02_Measured_Comparison.png').is_file())
            result = json.loads((comparison / 'Steel02_Measured_Comparison.json').read_text())
            self.assertEqual(result['y_RMSE'], 1.)
            self.assertEqual(result['status'], 'METRICS_ONLY_NOT_VALIDATED')


class SavedReportPreflightTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        self.report = self.out / 'Validation_Report_V149.json'

    @staticmethod
    def case():
        return dict(status='NUMERICAL_COUPON_RESPONSE', x_label='Strain',
                    y_label='Stress (MPa)', parameter_basis='Illustrative',
                    parameters={}, checks={}, files=['response.csv'])

    def write_report(self, case):
        import json
        self.report.write_text(json.dumps({'cases': {name: case for name in
            ('Concrete01', 'Steel02', 'FVD', 'BRB')}}), encoding='utf8')

    def test_invalid_report_keeps_previous_graphs(self):
        import ast
        import inspect
        import json
        import sys
        import textwrap
        from pathlib import Path
        from types import ModuleType
        from unittest.mock import Mock, patch
        from components.validation.visual_workbench import launch, _read_saved_report

        tree = ast.parse(textwrap.dedent(inspect.getsource(launch)))
        nodes = [node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == 'load']
        self.assertEqual(len(nodes), 1)
        fake_backend = ModuleType('matplotlib.backends.backend_tkagg')
        fake_backend.FigureCanvasTkAgg = Mock()
        fake_backend.NavigationToolbar2Tk = Mock()
        for value in (None, '{broken', '{}', '{"cases":{}}'):
            with self.subTest(value=value):
                if value is not None:
                    self.report.write_text(value, encoding='utf8')
                old = Mock()
                frames = {name: Mock(winfo_children=Mock(return_value=[old]))
                          for name in ('Concrete01', 'Steel02', 'FVD', 'BRB')}
                status = Mock()
                scope = dict(Path=Path, output=Mock(get=Mock(return_value=str(self.out))),
                             frames=frames, status=status, json=json,
                             _read_saved_report=_read_saved_report)
                with patch.dict(sys.modules, {fake_backend.__name__: fake_backend}):
                    exec(compile(ast.Module(body=nodes, type_ignores=[]),
                                 '<production load callback>', 'exec'), scope)
                    scope['load']()
                old.destroy.assert_not_called()
                self.assertIn('unchanged', status.set.call_args.args[0])

    def test_missing_response_file_rejected(self):
        from components.validation.visual_workbench import _read_saved_report
        self.write_report(self.case())
        with self.assertRaisesRegex(ValueError, 'missing or out-of-folder'):
            _read_saved_report(self.out)

    def test_corrupt_last_case_keeps_all_previous_graphs(self):
        import ast
        import inspect
        import json
        import textwrap
        from pathlib import Path
        from unittest.mock import Mock, patch
        from matplotlib.backends import backend_tkagg
        from components.validation.visual_materials import figure
        from components.validation.visual_workbench import launch, _read_saved_report

        tree = ast.parse(textwrap.dedent(inspect.getsource(launch)))
        load, = [node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == 'load']
        compiled = compile(ast.Module(body=[load], type_ignores=[]), '<production load callback>', 'exec')
        (self.out / 'response.csv').write_text('step,x,y\n0,0,0\n1,1,2\n', encoding='utf8')
        cases = {name: self.case() for name in ('Concrete01', 'Steel02', 'FVD', 'BRB')}
        cases['BRB']['files'] = ['BRB_cyclic.csv']
        self.report.write_text(json.dumps({'cases': cases}), encoding='utf8')

        for row in ('', '0,0,0,wrong\n', '0,0,0,nan\n', '0,0,0,1,extra\n'):
            with self.subTest(row=row):
                (self.out / 'BRB_cyclic.csv').write_text(
                    'step,x,y,native_corotTruss_force_kN\n' + row, encoding='utf8')
                old = {name: Mock() for name in cases}
                frames = {name: Mock(winfo_children=Mock(return_value=[old[name]]))
                          for name in cases}
                status = Mock()
                scope = dict(Path=Path, output=Mock(get=Mock(return_value=str(self.out))),
                             frames=frames, status=status, json=json,
                             _read_saved_report=_read_saved_report, figure=figure,
                             ttk=Mock(), win=Mock(), webbrowser=Mock(), SOURCES={},
                             append=Mock(), SCOPE='Numerical diagnostics')
                exec(compiled, scope)
                with patch.multiple(backend_tkagg, FigureCanvasTkAgg=Mock(),
                                    NavigationToolbar2Tk=Mock()):
                    scope['load']()
                for graph in old.values():
                    graph.destroy.assert_not_called()
                self.assertIn('BRB_cyclic.csv', status.set.call_args.args[0])
                self.assertIn('unchanged', status.set.call_args.args[0])

    def test_outside_response_file_rejected(self):
        import tempfile
        from pathlib import Path
        from components.validation.visual_workbench import _read_saved_report
        with tempfile.TemporaryDirectory() as other:
            path = Path(other) / 'outside.csv'
            path.write_text('step,x,y\n0,0,0\n', encoding='utf8')
            case = self.case()
            case['files'] = [str(path)]
            self.write_report(case)
            with self.assertRaisesRegex(ValueError, 'missing or out-of-folder'):
                _read_saved_report(self.out)

    def test_valid_report_and_failed_case_preserved(self):
        import json
        from components.validation.visual_workbench import _read_saved_report
        (self.out / 'response.csv').write_text('step,x,y\n0,0,0\n', encoding='utf8')
        report = {'cases': {name: self.case() for name in
                            ('Concrete01', 'Steel02', 'FVD')}}
        report['cases']['BRB'] = {'status': 'FAILED', 'error': 'native failure'}
        self.report.write_text(json.dumps(report), encoding='utf8')
        self.assertEqual(_read_saved_report(self.out), report)
