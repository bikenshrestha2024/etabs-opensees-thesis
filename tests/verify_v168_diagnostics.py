import importlib.util
import csv
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history.building_exploratory import (
    diagnostic_record_inputs,
    recover_saved_report,
    run,
    validate_output_separation,
)
from components.nonlinear_time_history import building_exploratory

SPEC = importlib.util.spec_from_file_location(
    "trace_failed_element", ROOT / "25_TRACE_FAILED_ELEMENT.py"
)
trace_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trace_module)


class V168DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            (np.array([1.0, 2.0]), 0.01, "g"),
            (np.array([3.0, 4.0]), 0.01, "m/s2"),
        ]

    def test_trial_recorder_bundle_preserves_archived_final_frame_actions(self):
        from components.nonlinear_time_history.full_record_gate import verify_accepted_history

        archive = ROOT / "Regression_Trial_V140"
        case = json.loads((archive / "XY/Case_Summary.json").read_text())
        self.assertEqual(json.loads((archive / "Exploratory_Summary.json").read_text())["cases"], [case])
        filename = "Concurrent_Final_Frame_Actions.csv"
        with (archive / "XY" / filename).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with (archive / "XY/Building_Nonlinear_history.csv").open(encoding="utf-8-sig", newline="") as stream:
            history = list(csv.DictReader(stream))
        case["completion_gate"] = verify_accepted_history(history, case["full_record_duration_s"], case["physical_time_s"])
        self.assertEqual(case["completion_gate"]["status"], "TRUNCATED_DIAGNOSTIC")
        self.assertEqual(case["completion_gate"]["accepted_states"], 3)
        for axis in "XY":
            self.assertEqual(case[f"peak_roof_U{axis}_m"],
                             max(abs(float(row[f"Storey_25_U{axis}_m"])) for row in history))
        components = ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")
        by_tag = {}
        for row in rows:
            self.assertEqual(float(row["time_s"]), case["physical_time_s"])
            self.assertEqual(row["scope"], case["scope"])
            tag = int(row["element_tag"])
            actions = by_tag.setdefault(tag, {})
            self.assertNotIn(row["end"], actions)
            actions[row["end"]] = [float(row[key]) for key in components]
        self.assertEqual(len(by_tag), 1500)
        self.assertTrue(all(set(ends) == {"I", "J"} for ends in by_tag.values()))
        ops = SimpleNamespace(getTime=lambda: case["physical_time_s"],
                              eleResponse=lambda tag, query: by_tag[tag]["I"] + by_tag[tag]["J"])
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            building_exploratory._publish_trial_case_recorders(output, case, [], ops, len(by_tag))
            written = (output / filename).read_bytes()
            self.assertEqual(written.replace(b"\r\n", b"\n"), (archive / "XY" / filename).read_bytes().replace(b"\r\n", b"\n"))
            index = json.loads((output / "Response_Recorder_Index.json").read_bytes())
            self.assertEqual([row["name"] for row in index["files"]], [filename])
            published = json.loads((output / "Case_Summary.json").read_bytes())
            self.assertEqual(published["response_artifacts_sha256"][filename], hashlib.sha256(written).hexdigest())
            self.assertEqual(published["final_frame_actions"]["recorded_frame_count"], 1500)
            with self.assertRaises(FileExistsError):
                building_exploratory._publish_trial_case_recorders(output, case, [], ops, len(by_tag))
            self.assertEqual((output / filename).read_bytes(), written)

    def test_trial_recorder_bundle_omits_unavailable_frame_actions(self):
        case = {"scope": "TEST_ONLY", "completion_gate": {"achieved_time_s": 0.01}}
        ops = SimpleNamespace(getTime=lambda: 0.01, eleResponse=lambda tag, query: None)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            building_exploratory._publish_trial_case_recorders(output, case, [], ops, 1)
            self.assertFalse((output / "Concurrent_Final_Frame_Actions.csv").exists())
            index = json.loads((output / "Response_Recorder_Index.json").read_bytes())
            self.assertEqual(index["files"], [])
            summary = json.loads((output / "Case_Summary.json").read_bytes())
            self.assertEqual(summary["final_frame_actions"]["unavailable_frame_tags"], [100001])
            self.assertEqual(summary["response_artifacts_sha256"], {})

    def test_trial_recorder_bundle_withholds_summary_on_invalid_snapshot(self):
        case = {"scope": "TEST_ONLY", "completion_gate": {"achieved_time_s": 0.01}}
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            good = [0.0] * 12
            bad = [0.0] * 11 + [float("nan")]
            for time_s, response, expected in ((0.01, bad, "Nonfinite final frame actions.*100002"),
                                              (0.015, good, "final frame-action clock")):
                ops = SimpleNamespace(getTime=lambda: time_s,
                                      eleResponse=lambda tag, query: good if tag == 100001 else response)
                with self.subTest(time_s=time_s), self.assertRaisesRegex(ValueError, expected):
                    building_exploratory._publish_trial_case_recorders(output, case, [], ops, 2)
                self.assertEqual(list(output.iterdir()), [])

    def test_trial_recorder_bundle_withholds_summary_when_publication_fails(self):
        case = {"scope": "TEST_ONLY", "completion_gate": {"achieved_time_s": 0.01}}
        ops = SimpleNamespace(getTime=lambda: 0.01, eleResponse=lambda tag, query: [0.0] * 12)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            with self.assertRaisesRegex(FileNotFoundError, "missing trial recorder"):
                building_exploratory._publish_trial_case_recorders(output, case, [("missing.csv", [])], ops, 1)
            with patch("components.inputs.output_contract.atomic_json", side_effect=OSError("write failed")):
                with self.assertRaisesRegex(OSError, "write failed"):
                    building_exploratory._publish_trial_case_recorders(output, case, [], ops, 1)
            self.assertEqual(list(output.iterdir()), [])

    def saved_trial(self, root, orientations=("XY",)):
        source = root / "original"
        model = source / "isolated_model"
        model.mkdir(parents=True)
        (source / "RunConfig.json").write_text(json.dumps({
            "orientations": orientations, "duration_s": 1.0}), encoding="utf-8")
        (source / "ASSUMPTIONS_NOT_DESIGN.json").write_text(json.dumps({
            "scope": "TEST_ONLY"}), encoding="utf-8")
        (model / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps({
            "diaphragms": [{"master_xyz": [0, 0, 95], "storey_number": 25}]}),
            encoding="utf-8")
        return source

    def test_recovery_publishes_archived_xy_history_to_new_diagnostics_case(self):
        from PIL import Image

        archive = ROOT / "Recovered_1s_Trial_V140"
        archived_case = json.loads((archive / "XY" / "Case_Summary.json").read_text())
        filename = "Building_Nonlinear_history.csv"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.saved_trial(root, ("XY", "YX"))
            (source / "XY").mkdir()
            history = source / "XY" / filename
            shutil.copyfile(archive / "XY" / filename, history)
            original = history.read_bytes()
            report = recover_saved_report(source, project=root)
            results = Path(report["result_directory"])
            self.assertEqual(results.parent.parent, root / (
                "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SAVED_TRIAL_RECOVERY"))
            self.assertEqual(report["missing_orientations"], ["YX"])
            case = report["cases"][0]
            for key in ("accepted_rows", "recorded_time_s", "peak_roof_UX_m", "peak_roof_UY_m"):
                self.assertEqual(case[key], archived_case[key])
            self.assertEqual(case["source_history_sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual((results / "XY" / filename).read_bytes(), original)
            self.assertEqual(history.read_bytes(), original)
            manifest = json.loads((results.parent / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_text())
            self.assertEqual(manifest["solver_status"], "PREFLIGHT_ONLY_NO_SOLVER_RUN")
            self.assertEqual(manifest["structural_acceptance"], "NOT_VERIFIED")
            with Image.open(results.parent / "04_FIGURES/XY/Recovered_Roof_History.png") as image:
                image.verify()

    def test_recovery_does_not_overwrite_destination_or_publish_a_failed_bundle(self):
        history_name = "Building_Nonlinear_history.csv"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.saved_trial(root, ("XY", "YX"))
            for orientation in ("XY", "YX"):
                (source / orientation).mkdir()
                (source / orientation / history_name).write_text(
                    "time_s,Storey_25_UX_m,Storey_25_UY_m\n0,0,0\n1,0.1,0.2\n")
            reused = root / "reused"
            reused.mkdir()
            old = reused / "Recovered_Summary.json"
            old.write_text("previous bundle")
            with self.assertRaises(FileExistsError):
                recover_saved_report(source, reused)
            self.assertEqual(old.read_text(), "previous bundle")
            for destination in ({"output_dir": root / "new"}, {"project": root}):
                with patch("OpenSees_Building_Response_V144.plot_response",
                           side_effect=[None, RuntimeError("second orientation failed")]):
                    with self.assertRaisesRegex(RuntimeError, "second orientation failed"):
                        recover_saved_report(source, **destination)
            self.assertEqual(list((root / "new").iterdir()), [])
            diagnostics = root / "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SAVED_TRIAL_RECOVERY"
            case, = diagnostics.iterdir()
            manifest = json.loads((case / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_text())
            self.assertEqual(manifest["solver_status"], "FAILED")
            self.assertEqual(list((case / "02_RESULTS").iterdir()), [])
            self.assertEqual(list((case / "04_FIGURES").iterdir()), [])

    def test_recovery_rejects_missing_and_ambiguous_csv_before_publishing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.saved_trial(root)
            with self.assertRaisesRegex(ValueError, "No configured orientation"):
                recover_saved_report(source, root / "missing")
            (source / "XY").mkdir()
            history = source / "XY" / "Building_Nonlinear_history.csv"
            history.write_text("time_s,Storey_25_UX_m,Storey_25_UX_m,Storey_25_UY_m\n0,0,1,0\n")
            with self.assertRaisesRegex(ValueError, "duplicate.*columns"):
                recover_saved_report(source, root / "ambiguous")
            self.assertFalse((root / "ambiguous" / "Recovered_Summary.json").exists())

    def test_saved_response_viewer_opens_without_an_implicit_export(self):
        from OpenSees_Building_Response_V144 import launch

        root = ROOT / "Recovered_1s_Trial_V140"
        history = root / "XY" / "Building_Nonlinear_history.csv"
        widgets = SimpleNamespace(Frame=MagicMock(), Combobox=MagicMock(),
                                  Button=MagicMock(), Label=MagicMock())
        tk = SimpleNamespace(Toplevel=MagicMock(), StringVar=MagicMock(), ttk=widgets,
                             filedialog=MagicMock(), messagebox=MagicMock())
        tk.StringVar.return_value.get.return_value = str(history)
        ui = SimpleNamespace(embed_figures=MagicMock())
        with patch.dict(sys.modules, {"tkinter": tk, "OpenSees_Research_UI_V123": ui}):
            with patch("OpenSees_Building_Response_V144.figure") as figure:
                with patch("OpenSees_Building_Response_V144.plot_response") as export:
                    launch(None, root)
        figure.assert_called_once_with(str(history))
        ui.embed_figures.assert_called_once()
        export.assert_not_called()
        figure.return_value.savefig.assert_not_called()

    def test_probe_axis_and_orientation_preserve_only_selected_motion(self):
        xy = diagnostic_record_inputs(self.records, "XY", "X")
        self.assertEqual(xy[0][0].tolist(), [1.0, 2.0])
        self.assertEqual(xy[1][0].tolist(), [0.0, 0.0])
        yx = diagnostic_record_inputs(self.records, "YX", "X")
        self.assertEqual(yx[0][0].tolist(), [3.0, 4.0])
        self.assertEqual(yx[1][0].tolist(), [0.0, 0.0])
        zero = diagnostic_record_inputs(self.records, "XY", "ZERO")
        self.assertTrue(all(not values.any() for values, _, _ in zero))
        self.assertEqual(self.records[0][0].tolist(), [1.0, 2.0])

    def test_invalid_probe_settings_fail_clearly(self):
        with self.assertRaisesRegex(ValueError, "diagnostic_excitation"):
            diagnostic_record_inputs(self.records, "XY", "Z")
        with self.assertRaisesRegex(ValueError, "orientation"):
            diagnostic_record_inputs(self.records, "XX", "XY")

    def test_invalid_run_writes_traceback_and_selected_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "transient_system"):
                run({
                    "output_dir": folder,
                    "nonlinear_walls": True,
                    "transient_system": "UnknownSolver",
                })
            report = json.loads(
                (Path(folder) / "INCOMPLETE.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["profile"], "LITERATURE_BUILDING_NL_V161")
            self.assertEqual(report["stage"], "configuration_validation")
            self.assertEqual(report["error_type"], "ValueError")
            self.assertIn("transient_system", report["traceback"])

    def test_same_source_and_output_folder_is_rejected_without_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "separate output folder"):
                run({
                    "model_folder": folder,
                    "output_dir": folder,
                    "nonlinear_walls": True,
                })
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_output_may_be_a_separate_subfolder_of_model_export(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"export"
            source.mkdir()
            nested=source/"OpenSees_Analysis_Results"
            resolved_source,resolved_output=validate_output_separation(source,nested)
            self.assertEqual(resolved_source,source.resolve())
            self.assertEqual(resolved_output,nested.resolve())


    def test_recovered_history_rejects_nonfinite_response_before_publication(self):
        for invalid in ("nan", "inf", "-inf"):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                source = root / "original"
                model = source / "isolated_model"
                model.mkdir(parents=True)
                (source / "RunConfig.json").write_text(json.dumps({
                    "orientations": ["XY"], "duration_s": 0.005}), encoding="utf-8")
                (source / "ASSUMPTIONS_NOT_DESIGN.json").write_text(json.dumps({
                    "scope": "TEST_ONLY"}), encoding="utf-8")
                (model / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps({
                    "diaphragms": [{"master_xyz": [0, 0, 3.8], "storey_number": 1}]}),
                    encoding="utf-8")
                history = source / "XY" / "Building_Nonlinear_history.csv"
                history.parent.mkdir()
                history.write_text(
                    "time_s,Storey_1_UX_m,Storey_1_UY_m,extra_response\n"
                    f"0,0,0,0\n0.005,0.1,0.2,{invalid}\n", encoding="utf-8")
                before = history.read_bytes()
                output = root / "recovery"
                with self.assertRaisesRegex(ValueError, "Nonfinite accepted response extra_response"):
                    recover_saved_report(source, output)
                self.assertEqual(history.read_bytes(), before)
                self.assertFalse((output / "XY").exists())
                self.assertFalse((output / "Recovered_Summary.json").exists())

    def test_conflicting_damping_probes_are_logged_as_invalid_config(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "only one diagnostic damping"):
                run({
                    "output_dir": folder,
                    "diagnostic_zero_damping": True,
                    "diagnostic_mass_damping": True,
                })
            report = json.loads(
                (Path(folder) / "INCOMPLETE.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["stage"], "configuration_validation")
            self.assertIn("only one diagnostic damping", report["error"])

    def test_failed_element_trace_maps_solver_tag_to_source_area(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "isolated_model"
            model.mkdir()
            (model / trace_module.MAP_FILE).write_text(
                json.dumps({"AREA:wall-7": [111508]}), encoding="utf-8"
            )
            (model / trace_module.DATA_FILE).write_text(json.dumps({
                "nodes": {"1": [0.0, 0.0, 0.0], "2": [1.0, 0.0, 0.0]},
                "shells": [{
                    "object": "wall-7", "category": "SHEAR WALL",
                    "nodes": [1, 2], "properties": {"property": "Wall 600"},
                }],
            }), encoding="utf-8")
            report = trace_module.trace(model, 111508)
            self.assertEqual(len(report["matches"]), 1)
            self.assertEqual(report["matches"][0]["category"], "SHEAR WALL")
            self.assertEqual(
                report["matches"][0]["properties"]["property"], "Wall 600"
            )
            self.assertEqual(report["matches"][0]["node_coordinates"]["1"], [0.0, 0.0, 0.0])

    def test_failed_element_trace_rejects_duplicate_source_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder)
            mapping = model / trace_module.MAP_FILE
            data = model / trace_module.DATA_FILE
            mapping.write_text(
                '{"AREA:wall-7":[110280],"AREA:wall-7":[112778]}',
                encoding="utf-8-sig")
            before = mapping.read_bytes()
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                trace_module.trace(model, 110280)
            self.assertEqual(mapping.read_bytes(), before)
            mapping.write_text('{"AREA:wall-7":[110280]}', encoding="utf-8-sig")
            data.write_text(
                '{"nodes":{"1":[0,0,0],"1":[1,0,0]},'
                '"shells":[{"object":"wall-7","nodes":[1]}]}',
                encoding="utf-8-sig")
            before = data.read_bytes()
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                trace_module.trace(model, 110280)
            self.assertEqual(data.read_bytes(), before)
            data.write_text(
                '{"nodes":{"1":[0,0,0]},'
                '"shells":[{"object":"wall-7","nodes":[1]}]}',
                encoding="utf-8-sig")
            result = trace_module.trace(model, 110280)
            self.assertEqual(result["matches"][0]["node_coordinates"]["1"], [0, 0, 0])

    def test_failed_element_trace_returns_empty_for_unknown_tag(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder)
            (model / trace_module.MAP_FILE).write_text(
                json.dumps({"FRAME:beam-1": [100001]}), encoding="utf-8"
            )
            result = trace_module.trace(model, 999999)
            self.assertEqual(result["matches"], [])

    def test_failed_element_trace_uses_tag_ranges_when_map_was_not_written(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder)
            (model / trace_module.DATA_FILE).write_text(json.dumps({
                "nodes": {"1": [0.0, 0.0, 0.0]},
                "frames": [{"object": "beam-1", "category": "BEAM", "nodes": [1]}],
                "shells": [{
                    "object": "wall-7", "category": "SHEAR WALL",
                    "nodes": [1], "properties": {"property": "Wall 600"},
                }],
            }), encoding="utf-8")
            result = trace_module.trace(model, 100002)
            self.assertFalse(result["element_map_found"])
            self.assertEqual(result["mapping_method"], "deterministic_tag_range_fallback")
            self.assertEqual(result["matches"][0]["source_key"], "AREA:wall-7")


if __name__ == "__main__":
    unittest.main()
