"""Solver-free expansion checks; no native/OpenSees/Tk display required."""
import tempfile
import unittest
import json
from subprocess import CompletedProcess
from pathlib import Path
from unittest.mock import Mock, patch
from components.inputs.output_contract import inspect_case_manifest
from components.validation import expanded_workbench_tabs as workbench
from components.validation.expanded_workbench_tabs import (
    ALL_MODELS,EXTRA_MODELS,catalog_for,source_card,validate_measured_csv
)
class WorkbenchTests(unittest.TestCase):
    def test_models(self):
        self.assertEqual(len(ALL_MODELS),8)
        self.assertEqual(set(EXTRA_MODELS),{"Concrete02","ConcreteCM","SteelMPF","SFI_MVLEM_3D"})
    def test_catalog_models(self):
        for model in ALL_MODELS:
            for entry in catalog_for(model):
                self.assertEqual(entry["model"],model)
    def test_cards(self):
        for model in ALL_MODELS:
            with self.subTest(model=model):
                d=source_card(model)
                self.assertEqual(d["model"],model)
                self.assertIn("parameter_basis",d)
    def test_measurement(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            p.write_text("x,y\n0,1\n1,2\n0,-1\n",encoding="utf-8")
            self.assertEqual(validate_measured_csv(p),3)
            p.write_text("x,y\n0,1\n1,nan\n0,-1\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"Nonfinite"):
                validate_measured_csv(p)

    def test_selected_study_publishes_into_managed_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            model = 'Concrete02'
            card = source_card(model)
            run = workbench._create_tab_study(card, directory)

            def worker(command, **kwargs):
                snapshot, results = map(Path, command[-2:])
                self.assertEqual(snapshot, run / '00_INPUT_SOURCE/input.json')
                self.assertEqual(json.loads(snapshot.read_text(encoding='utf8')), card)
                self.assertEqual(results, run / '02_RESULTS')
                self.assertEqual(inspect_case_manifest(run)['solver_status'], 'RUNNING')
                kwargs['stdout'].write('worker evidence\n')
                (results / 'report.json').write_text(json.dumps({'input': {'model': model},
                    'status': 'NUMERICAL_PARAMETER_STUDY', 'project_transfer_approved': False}))
                for name in ('response.csv', 'response.png', 'Parameter_Study.xlsx', 'Native_Command_Trace.txt'):
                    (results / name).write_text(name)
                return CompletedProcess(command, 0)

            with patch.object(workbench.subprocess, 'run', side_effect=worker):
                self.assertEqual(workbench._run_tab_study(run, model), 0)
            self.assertEqual(inspect_case_manifest(run)['solver_status'], 'COMPLETED_SOLVER_ONLY')
            self.assertTrue((run / '03_EXCEL/Parameter_Study.xlsx').is_file())
            self.assertTrue((run / '04_FIGURES/response.png').is_file())
            self.assertTrue((run / '06_REVIEW/Native_Command_Trace.txt').is_file())
            self.assertFalse((run / '02_RESULTS/Parameter_Study.xlsx').exists())
            for selection in (run, run / '02_RESULTS'):
                results, log, case = workbench._tab_study_layout(selection, model)
                self.assertEqual(results, run / '02_RESULTS')
                self.assertEqual(log.read_text(encoding='utf8'), 'worker evidence\n')
                self.assertEqual(case['solver_status'], 'COMPLETED_SOLVER_ONLY')
            with self.assertRaisesRegex(ValueError, 'does not match'):
                workbench._tab_study_layout(run, 'SteelMPF')
            legacy = Path(directory) / 'legacy'
            self.assertEqual(workbench._tab_study_layout(legacy, model), (legacy, legacy / 'run.log', None))

    def test_exit_zero_without_complete_files_is_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            model = 'SFI_MVLEM_3D'
            run = workbench._create_tab_study(source_card(model), directory)
            results = run / '02_RESULTS'
            partial = results / 'partial_wall_response.csv'
            partial.write_text('step,x,y\n0,0,0\n')
            with patch.object(workbench.subprocess, 'run', return_value=CompletedProcess([], 0)):
                with self.assertRaises(FileNotFoundError):
                    workbench._run_tab_study(run, model)
            self.assertEqual(inspect_case_manifest(run)['solver_status'], 'FAILED')
            self.assertTrue(partial.is_file())
            self.assertFalse((results / 'response.csv').exists())

    def test_wall_tab_reopens_partial_history_without_enabling_playback(self):
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        from matplotlib.axes import Axes
        from matplotlib.backends import backend_tkagg
        from components.inputs.output_contract import record_case_status
        from components.validation import visual_workbench

        with tempfile.TemporaryDirectory() as directory:
            model = 'SFI_MVLEM_3D'
            run = workbench._create_tab_study(source_card(model), directory)
            (run / '02_RESULTS/partial_wall_response.csv').write_text('step,x,y\n0,0,0\n1,.001,1\n')
            record_case_status(run, 'FAILED')
            with patch.multiple(tk, StringVar=Mock(side_effect=lambda value: Mock(get=lambda: value)), Text=Mock()), \
                    patch.multiple(ttk, Frame=Mock(), Label=Mock(), Combobox=Mock(), Notebook=Mock(), Button=Mock()), \
                    patch.multiple(backend_tkagg, FigureCanvasTkAgg=Mock(), NavigationToolbar2Tk=Mock()), \
                    patch.object(filedialog, 'askdirectory', return_value=str(run / '02_RESULTS')), \
                    patch.object(messagebox, 'showerror') as error, \
                    patch.object(messagebox, 'showinfo') as notice, \
                    patch.object(visual_workbench, 'playback') as playback, \
                    patch.object(Axes, 'set', autospec=True, side_effect=Axes.set) as set_axes:
                state = workbench.add_material_tab(Mock(), {}, Mock(), model)
                actions = {call.kwargs['text']: call.kwargs['command'] for call in ttk.Button.call_args_list}
                actions['Open saved result']()
                error.assert_not_called()
                self.assertTrue(any(call.kwargs.get('title') == 'SFI_MVLEM_3D partial or unverified response'
                                    for call in set_axes.call_args_list))
                self.assertIsNone(state['curve'])
                actions['Playback / GIF']()
                notice.assert_called_once()
                playback.assert_not_called()

    def test_fvd_tool_leaves_fit_directory_for_cli_reservation(self):
        from tkinter import filedialog, ttk
        from components.inputs.output_contract import reserve_fresh_calibration_directory

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            source = parent / 'input.csv'
            source.write_text('time_s,displacement_m,force_kN\n', encoding='utf8')
            base = parent / 'results'
            base.mkdir()
            win = Mock(after=lambda _delay, callback: callback())
            status = Mock()

            def run(command, **kwargs):
                output = Path(command[command.index('--output') + 1])
                reserve_fresh_calibration_directory(output)
                kwargs['stdout'].write('fixture reserved\n')
                return CompletedProcess(command, 0)

            with patch.object(workbench, 'add_material_tab'), \
                    patch.object(workbench.subprocess, 'run', side_effect=run) as child, \
                    patch.object(workbench.threading, 'Thread',
                                 side_effect=lambda target, **_: Mock(start=target)), \
                    patch.object(filedialog, 'askopenfilename', return_value=str(source)), \
                    patch.object(filedialog, 'askdirectory', return_value=str(base)), \
                    patch.multiple(ttk, Frame=Mock(), Label=Mock(), Button=Mock()):
                workbench.install_extra_tabs(Mock(), {}, win, Mock(), status)
                callbacks = {call.kwargs['text']: call.kwargs['command']
                             for call in ttk.Button.call_args_list}
                fit = callbacks['Calibrate FVD against measured CSV']
                with patch('components.inputs.export_mirror.is_linked_path',
                           side_effect=lambda path: path == base):
                    fit()
                child.assert_not_called()
                self.assertIn('linked path', status.call_args.args[0])
                self.assertEqual(list(base.iterdir()), [])
                fit()

            command = child.call_args.args[0]
            output = Path(command[command.index('--output') + 1])
            self.assertIn('COMPLETED', status.call_args.args[0])
            self.assertEqual(output.parent, base)
            self.assertTrue((output / '.calibration_started').is_file())
            self.assertEqual((base / (output.name + '.log')).read_text(encoding='utf8'),
                             'fixture reserved\n')
if __name__=="__main__":unittest.main()
