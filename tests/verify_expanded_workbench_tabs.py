"""Solver-free expansion checks; no native/OpenSees/Tk display required."""
import tempfile
import unittest
from pathlib import Path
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

    def test_fvd_tool_leaves_fit_directory_for_cli_reservation(self):
        from subprocess import CompletedProcess
        from tkinter import filedialog, ttk
        from unittest.mock import Mock, patch
        from components.inputs.output_contract import reserve_fresh_calibration_directory
        from components.validation import expanded_workbench_tabs as workbench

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
