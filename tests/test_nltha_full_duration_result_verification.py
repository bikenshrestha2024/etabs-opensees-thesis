"""A complete native NLTHA requires independent XY and YX on-disk evidence.

Tests use fixed synthetic metadata to REJECT false completion. They do not
claim a full building analysis or calibrated E-SFI-MVLEM-3D behavior.
"""
import csv
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from components.nonlinear_time_history import direct_existing_model as native
from components.nonlinear_time_history.nbc105_horizontal_input import applied_motion_manifest

DIGEST_MODEL="a"*64
DIGEST_MOTION="b"*64
# Golden fingerprint from the existing native JSON format for b"A" / b"B".
REGISTERED_FIXTURE_DIGEST="8963dbdf900c1e200322833487d3ef9890f5779eb4095f5d7fe68dc86fd12620"


class CompletedExistingNLTHAEvidence(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.config={
            "pair_id":"Kobe","variant_id":"M0","limit_state":"ULS",
            "orientations":["XY","YX"],"diagnostic_excitation":"XY",
            "duration_s":0.,"dt_s":.005,"nonlinear_walls":True,
            "soil_c_primary_nltha":True,"source_records_already_scaled":True,
            "scale":1.0,
            "x_path":str(self.root/"Kobe_A_Matched.txt"),
            "y_path":str(self.root/"Kobe_B_Matched.txt")
        }
        self.cases=[]
        for orientation in ("XY","YX"):
            folder=self.root/orientation
            folder.mkdir()
            gate={
                "status":"FULL_DURATION_NUMERIC_SCREEN",
                "full_record_completed":True,
                "accepted_states":3,
                "achieved_time_s":0.01,
                "full_record_duration_s":0.01,
                "requested_duration_s":0.01,
                "first_time_s":0.0,
                "min_accepted_step_s":0.005,
                "max_accepted_step_s":0.005,
                "time_monotonic":True,
                "accepted_channels_finite":True,
            }
            summary={
                "orientation":orientation, "status":"COMPLETED_EXPLORATORY_RECORD",
                "variant_id":"M0","pair_id":"Kobe","limit_state":"ULS",
                "diagnostic_excitation":"XY",
                "model_sha256":DIGEST_MODEL,"record_sha256":DIGEST_MOTION,
                "physical_time_s":0.01,"full_record_duration_s":0.01,
                "completion_gate":gate
            }
            manifest=applied_motion_manifest(
                orientation=orientation,
                record_a=self.config["x_path"],record_b=self.config["y_path"],
                dt_s=.005,units_a="g",units_b="g",
                pair_scale=1.,already_scaled=True)
            (folder/"OpenSees_Bidirectional_Input_Commands.json").write_text(
                json.dumps(manifest),encoding="utf8")
            self.cases.append(summary)
            (folder/"Case_Summary.json").write_text(json.dumps(summary),encoding="utf8")
            (folder/"Accepted_History_Completion_Gate.json").write_text(json.dumps(gate),encoding="utf8")
            with (folder/"Building_Nonlinear_history.csv").open("w",newline="",encoding="utf-8") as h:
                w=csv.writer(h);w.writerow(["time_s","Storey_25_UX_m"])
                w.writerows(((0.,0.),(.005,.002),(.01,.003)))

    def _save_case_metadata(self, index):
        summary = self.cases[index]
        folder = self.root / summary["orientation"]
        (folder/"Case_Summary.json").write_text(json.dumps(summary), encoding="utf8")
        (folder/"Accepted_History_Completion_Gate.json").write_text(
            json.dumps(summary["completion_gate"]), encoding="utf8")

    def test_accepted_state_count_must_be_integer(self):
        for count in (3.5, 3.0, "3", True):
            with self.subTest(count=count):
                self.cases[0]["completion_gate"]["accepted_states"] = count
                self._save_case_metadata(0)
                with self.assertRaisesRegex(ValueError, "invalid full-duration gate numbers"):
                    native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_boolean_durations_are_not_physical_seconds(self):
        case = self.cases[0]
        case.update(physical_time_s=True,full_record_duration_s=True)
        case["completion_gate"].update(achieved_time_s=True,full_record_duration_s=True)
        self._save_case_metadata(0)
        (self.root/"XY"/"Building_Nonlinear_history.csv").write_text(
            "time_s,Storey_25_UX_m\n0,0\n0.5,0.002\n1,0.003\n",encoding="utf8")
        with self.assertRaisesRegex(ValueError, "invalid full-duration gate numbers"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_same_pair_cannot_complete_at_different_record_durations(self):
        case = self.cases[1]
        case.update(physical_time_s=.015,full_record_duration_s=.015)
        case["completion_gate"].update(accepted_states=4,achieved_time_s=.015,
                                       full_record_duration_s=.015,requested_duration_s=.015)
        self._save_case_metadata(1)
        (self.root/"YX"/"Building_Nonlinear_history.csv").write_text(
            "time_s,Storey_25_UX_m\n0,0\n0.005,0.001\n0.01,0.002\n0.015,0.003\n",encoding="utf8")
        with self.assertRaisesRegex(ValueError, "XY/YX full-record durations differ"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_source_duration_rejects_two_consistently_short_histories(self):
        source_pair={"runtime_duration_s":40.94,"runtime_dt_s":.005}
        with self.assertRaisesRegex(ValueError, "duration differs from verified input waveform"):
            native.verify_full_duration_pair_outputs(
                self.root,self.config,self.cases,source_pair=source_pair)

    def test_source_digitization_interval_must_match_applied_commands(self):
        source_pair={"runtime_duration_s":.01,"runtime_dt_s":.01}
        with self.assertRaisesRegex(ValueError, "digitization interval differs"):
            native.verify_full_duration_pair_outputs(
                self.root,self.config,self.cases,source_pair=source_pair)

    def _source_pair_fixture(self):
        import hashlib
        pair={"runtime_duration_s":.01,"runtime_dt_s":.005}
        for key,label in (("x_path","A"),("y_path","B")):
            path=Path(self.config[key])
            path.write_bytes(label.encode())
            pair["source_sha256_"+label]=hashlib.sha256(path.read_bytes()).hexdigest()
        return pair

    def test_source_bound_full_pair_and_postrun_hash_change(self):
        pair = self._source_pair_fixture()
        for index, case in enumerate(self.cases):
            case["record_sha256"] = REGISTERED_FIXTURE_DIGEST
            self._save_case_metadata(index)
        result=native.verify_full_duration_pair_outputs(
            self.root,self.config,self.cases,source_pair=pair)
        self.assertEqual(set(result),{"XY","YX"})
        self.assertEqual(result["YX"]["record_pair_sha256"], REGISTERED_FIXTURE_DIGEST)
        Path(self.config["x_path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"changed after source preflight"):
            native.verify_full_duration_pair_outputs(
                self.root,self.config,self.cases,source_pair=pair)

    def test_two_consistent_summaries_cannot_claim_an_unrelated_registered_pair(self):
        pair = self._source_pair_fixture()
        with self.assertRaisesRegex(ValueError, "fingerprint differs from verified input"):
            native.verify_full_duration_pair_outputs(
                self.root, self.config, self.cases, source_pair=pair)

    def test_short_pair_requires_the_requested_endpoint_in_each_saved_history(self):
        pair = self._source_pair_fixture()
        pair['runtime_duration_s'] = 40.94
        config = dict(self.config, duration_s=.01)
        for index, case in enumerate(self.cases):
            case.update(status='COMPLETED_TRUNCATED_TRIAL', full_record_duration_s=40.94,
                        record_sha256=REGISTERED_FIXTURE_DIGEST)
            case['completion_gate'].update(status='TRUNCATED_DIAGNOSTIC',
                                           full_record_completed=False, full_record_duration_s=40.94)
            self._save_case_metadata(index)
        evidence = native.verify_truncated_pair_outputs(self.root, config, self.cases, source_pair=pair)
        self.assertEqual({case['last_time_s'] for case in evidence.values()}, {.01})
        self.assertEqual({case['full_record_duration_s'] for case in evidence.values()}, {40.94})
        self.assertEqual(evidence['YX']['status'], 'TRUNCATED_PAIRED_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL')
        path = self.root / 'YX' / 'Building_Nonlinear_history.csv'
        path.write_text('time_s,Storey_25_UX_m\n0,0\n0.005,0.002\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'YX accepted states / recorded duration'):
            native.verify_truncated_pair_outputs(self.root, config, self.cases, source_pair=pair)

    def test_requested_run_mode_requires_both_orientations_to_match(self):
        trial = "COMPLETED_TRUNCATED_TRIAL"
        full = "COMPLETED_EXPLORATORY_RECORD"
        preflight = {"model_files_sha256": {
            "OpenSees_Complete_Model_Data_V118.json": DIGEST_MODEL,
        }}
        for index, (duration, statuses) in enumerate(((0., (trial, trial)),
                                                     (0., (full, trial)),
                                                     (.005, (trial, full)),
                                                     (.005, (trial, trial)))):
            with self.subTest(duration=duration, statuses=statuses):
                output = self.root / f"run-{index}"
                config = dict(self.config, model_folder=str(self.root / "export"),
                              output_dir=str(output), analysis_intent="RESEARCH_DIAGNOSTIC",
                              duration_s=duration)
                result = {"cases": [dict(orientation=orientation, status=status)
                                    for orientation, status in zip(("XY", "YX"), statuses)]}
                with patch.object(native, "preflight_existing_model", return_value=preflight):
                    if duration > 0 and statuses == (trial, trial):
                        with patch.object(native, 'verify_truncated_pair_outputs', return_value={
                                d: {'source_model_sha256': DIGEST_MODEL} for d in ('XY', 'YX')}) as verify:
                            status = native.run_existing_model_nltha(config, executor=lambda _: result)
                            verify.assert_called_once()
                        self.assertEqual(status["status"], "EXPLORATORY_TRUNCATED_TRIAL_ONLY")
                    else:
                        with self.assertRaisesRegex(RuntimeError, "expected.*COMPLETED_"):
                            native.run_existing_model_nltha(config, executor=lambda _: result)
                        status = json.loads((output / "DIRECT_EXISTING_NLTHA_STATUS.json")
                                            .read_text(encoding="utf-8"))
                        self.assertEqual(status["status"], "NATIVE_NLTHA_INCOMPLETE")

    def test_completed_manifest_follows_the_verified_pair_report(self):
        export = self.root / "export"
        export.mkdir()
        config = dict(self.config, model_folder=str(export), output_dir=str(export),
                      analysis_intent="RESEARCH_DIAGNOSTIC", soil_c_primary_nltha=False)
        preflight = {"model_files_sha256": {"OpenSees_Complete_Model_Data_V118.json": DIGEST_MODEL}}
        record_case_status = native.record_case_status

        def copy_saved_pair(settings):
            output = Path(settings["output_dir"])
            for orientation in ("XY", "YX"):
                shutil.copytree(self.root / orientation, output / orientation)
            return {"cases": self.cases}

        def check_completion(run, state, **kwargs):
            if state == "COMPLETED_SOLVER_ONLY":
                file = run / "02_RESULTS/DIRECT_EXISTING_NLTHA_STATUS.json"
                saved = json.loads(file.read_bytes())
                self.assertEqual(saved["status"], "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN")
                self.assertEqual(set(saved["independently_checked_case_histories"]), {"XY", "YX"})
            return record_case_status(run, state, **kwargs)

        with (patch.object(native, "preflight_existing_model", return_value=preflight),
              patch.object(native, "record_case_status", side_effect=check_completion)):
            report = native.run_existing_model_nltha(config, executor=copy_saved_pair)
        output = Path(report["output_dir"])
        manifest = json.loads((output.parent / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_bytes())
        self.assertEqual(manifest["solver_status"], "COMPLETED_SOLVER_ONLY")
        self.assertTrue((output.parent / "03_EXCEL/NLTHA_JSON_Review.xlsx").is_file())

    def test_managed_short_trial_manifest_records_verified_diagnostic(self):
        from components.inputs.output_contract import inspect_case_manifest

        export = self.root / "export"
        export.mkdir()
        config = dict(self.config, model_folder=str(export), output_dir=str(export),
                      analysis_intent="RESEARCH_DIAGNOSTIC", duration_s=.01)
        pair = self._source_pair_fixture()
        pair["runtime_duration_s"] = 40.94
        preflight = {"model_files_sha256": {"OpenSees_Complete_Model_Data_V118.json": DIGEST_MODEL},
                     "matched_component_pair_source": pair}
        for index, case in enumerate(self.cases):
            case.update(status="COMPLETED_TRUNCATED_TRIAL", full_record_duration_s=40.94,
                        record_sha256=REGISTERED_FIXTURE_DIGEST)
            case["completion_gate"].update(status="TRUNCATED_DIAGNOSTIC", full_record_completed=False,
                                           full_record_duration_s=40.94)
            self._save_case_metadata(index)

        def copy_saved_pair(settings):
            for orientation in ("XY", "YX"):
                shutil.copytree(self.root / orientation, Path(settings["output_dir"]) / orientation)
            return {"cases": self.cases}

        with patch.object(native, "preflight_existing_model", return_value=preflight):
            report = native.run_existing_model_nltha(config, executor=copy_saved_pair)

        self.assertEqual(report["status"], "EXPLORATORY_TRUNCATED_TRIAL_ONLY")
        self.assertEqual(set(report["independently_checked_case_histories"]), {"XY", "YX"})
        output = Path(report["output_dir"])
        manifest = inspect_case_manifest(output.parent, expected_stage="NLTHA")
        self.assertTrue(manifest["valid"], manifest["issues"])
        self.assertEqual(manifest["solver_status"], report["status"])
        self.assertEqual(manifest["engineering_acceptance"], "NOT_VERIFIED")

    def test_failed_status_publication_keeps_original_solver_error_and_marks_case_failed(self):
        export = self.root / "export"
        export.mkdir()
        config = dict(self.config, model_folder=str(export), output_dir=str(export),
                      analysis_intent="RESEARCH_DIAGNOSTIC")
        preflight = {"model_files_sha256": {"OpenSees_Complete_Model_Data_V118.json": DIGEST_MODEL}}
        status_name = "DIRECT_EXISTING_NLTHA_STATUS.json"
        write_text = Path.write_text
        replace = native.os.replace

        def deny_failure_status(path, content):
            if Path(path).name == status_name and json.loads(content)["status"] == "NATIVE_NLTHA_INCOMPLETE":
                raise OSError("simulated failure status publication error")

        def check_write(path, data, *args, **kwargs):
            deny_failure_status(path, data)
            return write_text(path, data, *args, **kwargs)

        def check_replace(source, target):
            if Path(target).name == status_name:
                deny_failure_status(target, Path(source).read_bytes())
            return replace(source, target)

        def fail_transient(_settings):
            raise RuntimeError("synthetic native transient failure")

        with (patch.object(native, "preflight_existing_model", return_value=preflight),
              patch.object(Path, "write_text", check_write),
              patch.object(native.os, "replace", check_replace)):
            with self.assertRaisesRegex(RuntimeError, "synthetic native transient failure") as caught:
                native.run_existing_model_nltha(config, executor=fail_transient)

        status_file, = export.rglob(status_name)
        self.assertEqual(json.loads(status_file.read_bytes())["status"], "NATIVE_NLTHA_STARTED")
        self.assertFalse(list(export.rglob("NLTHA_JSON_Review.xlsx")))
        manifest = status_file.parents[1] / "00_INPUT_SOURCE/CASE_MANIFEST.json"
        self.assertEqual(json.loads(manifest.read_bytes())["solver_status"], "FAILED")
        self.assertIn("simulated failure status publication error", " ".join(caught.exception.__notes__))

    def test_history_rejects_extra_and_missing_fields(self):
        path = self.root / "XY" / "Building_Nonlinear_history.csv"
        for row in ("0.005", "0.005,0.002,0.04"):
            with self.subTest(row=row):
                path.write_text(f"time_s,Storey_25_UX_m\n0,0\n{row}\n0.01,0.003\n",
                                encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "inconsistent|invalid numeric"):
                    native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)

    def test_history_accepts_reordered_columns_and_blank_lines(self):
        path = self.root / "XY" / "Building_Nonlinear_history.csv"
        path.write_text('"Storey_25_UX_m","time_s"\n0,0\n\n0.002,0.005\n0.003,0.01\n',
                        encoding="utf-8-sig")
        result = native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)
        self.assertEqual(result["XY"]["accepted_states"], 3)
        self.assertEqual(result["XY"]["last_time_s"], .01)

    def test_requested_duration_and_finite_monotonic_flags_required(self):
        gate = self.cases[0]["completion_gate"]
        original = dict(gate)
        for key, value in (("requested_duration_s", .005), ("requested_duration_s", True),
                           ("requested_duration_s", None), ("time_monotonic", False),
                           ("accepted_channels_finite", False), ("first_time_s", .005)):
            with self.subTest(key=key,value=value):
                gate.clear()
                gate.update(original)
                gate[key] = value
                self._save_case_metadata(0)
                with self.assertRaisesRegex(ValueError, "duration|gate|history"):
                    native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_step_bounds_must_match_actual_csv(self):
        gate = self.cases[0]["completion_gate"]
        gate.update(min_accepted_step_s=.0025, max_accepted_step_s=.0075)
        self._save_case_metadata(0)
        with self.assertRaisesRegex(ValueError, "step"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_oversized_step_cannot_count_even_with_matching_metadata(self):
        gate = self.cases[0]["completion_gate"]
        gate.update(min_accepted_step_s=.0025, max_accepted_step_s=.0075)
        self._save_case_metadata(0)
        (self.root/"XY"/"Building_Nonlinear_history.csv").write_text(
            "time_s,Storey_25_UX_m\n0,0\n0.0025,0.002\n0.01,0.003\n",encoding="utf8")
        with self.assertRaisesRegex(ValueError, "step"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_recovered_substeps_and_final_remainder_are_valid(self):
        gate = self.cases[0]["completion_gate"]
        gate.update(accepted_states=4, min_accepted_step_s=.0025, max_accepted_step_s=.005)
        self._save_case_metadata(0)
        (self.root/"XY"/"Building_Nonlinear_history.csv").write_text(
            "time_s,Storey_25_UX_m\n0,0\n0.0025,0.001\n0.0075,0.002\n0.01,0.003\n",encoding="utf8")
        result=native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)
        self.assertAlmostEqual(result["XY"]["min_accepted_step_s"], .0025)
        self.assertAlmostEqual(result["XY"]["max_accepted_step_s"], .005)

    def test_valid_full_record_has_two_independently_verified_history_files(self):
        result=native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)
        self.assertEqual(set(result),{"XY","YX"})
        self.assertTrue(all(len(result[orientation]["history_sha256"])==64 for orientation in result))
        self.assertEqual(result["XY"]["accepted_states"],3)

    def test_returned_summary_without_history_does_not_count_as_full(self):
        (self.root/"YX"/"Building_Nonlinear_history.csv").unlink()
        with self.assertRaisesRegex((FileNotFoundError,RuntimeError),"YX|history"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_missing_gate_must_not_be_accepted_on_status_string_alone(self):
        (self.root/"YX"/"Accepted_History_Completion_Gate.json").unlink()
        with self.assertRaisesRegex((FileNotFoundError,RuntimeError),"YX|Gate"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_failed_or_truncated_history_is_not_full(self):
        self.cases[0]["completion_gate"]["full_record_completed"]=False
        with self.assertRaisesRegex(ValueError,"full|FULL"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_shortened_last_accepted_state_is_rejected(self):
        path=self.root/"XY"/"Building_Nonlinear_history.csv"
        path.write_text("time_s,Storey_25_UX_m\n0,0\n0.005,0.002\n",encoding="utf8")
        with self.assertRaisesRegex(ValueError,"duration|states|end"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_nan_response_is_not_complete_even_with_successful_solver_status(self):
        path=self.root/"XY"/"Building_Nonlinear_history.csv"
        path.write_text("time_s,Storey_25_UX_m\n0,0\n0.005,nan\n0.01,0.003\n",encoding="utf8")
        with self.assertRaisesRegex(ValueError,"Nonfinite|nonfinite|finite"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_stale_or_mixed_case_model_sha_is_blocked(self):
        self.cases[1]["model_sha256"]="c"*64
        with self.assertRaisesRegex(ValueError,"model|SHA|identity"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_missing_applied_motion_commands_cannot_count_as_complete(self):
        (self.root/"YX"/"OpenSees_Bidirectional_Input_Commands.json").unlink()
        with self.assertRaisesRegex((FileNotFoundError,ValueError),"YX|commands|manifest"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_xy_yx_command_mapping_must_really_rotate_record_components(self):
        wrong=applied_motion_manifest(
            orientation="XY",
            record_a=self.config["x_path"],record_b=self.config["y_path"],
            dt_s=.005,units_a="g",units_b="g",
            pair_scale=1.,already_scaled=True)
        (self.root/"YX"/"OpenSees_Bidirectional_Input_Commands.json").write_text(
            json.dumps(wrong),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"YX|orientation|component|mapping"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_applied_motion_source_path_cannot_be_substituted(self):
        file=self.root/"XY"/"OpenSees_Bidirectional_Input_Commands.json"
        data=json.loads(file.read_text(encoding="utf8"))
        data["commands"][0]["source_path"]="/some/other/record.txt"
        file.write_text(json.dumps(data),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"source|component|manifest"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_matched_acceleration_unit_factor_must_remain_single_g_conversion(self):
        file=self.root/"XY"/"OpenSees_Bidirectional_Input_Commands.json"
        data=json.loads(file.read_text(encoding="utf8"))
        data["commands"][0]["path_factor_m_s2"]=0.981
        file.write_text(json.dumps(data),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"factor|unit|manifest"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_manifest_rejects_malformed_dimension_direction_and_numeric_evidence(self):
        for orientation in ("XY", "YX"):
            path = self.root / orientation / "OpenSees_Bidirectional_Input_Commands.json"
            original = path.read_text(encoding="utf-8")
            fixtures = (
                (None, "directions", [True, 2]),
                (None, "directions", [1.0, 2.0]),
                (None, "model_ndm", 2),
                (None, "model_ndm", 3.0),
                (None, "vertical_dof_3_used", True),
                (None, "vertical_dof_3_used", 0),
                (None, "common_pair_scale_dimensionless", True),
                (0, "dof", True),
                (0, "dof", 1.0),
                (0, "path_dt_s", True),
                (0, "path_factor_m_s2", True),
            )
            for index, key, value in fixtures:
                with self.subTest(orientation=orientation, field=key, value=value):
                    manifest = json.loads(original)
                    target = manifest if index is None else manifest["commands"][index]
                    target[key] = value
                    path.write_text(json.dumps(manifest), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "manifest|mapping"):
                        native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)
            path.write_text(original, encoding="utf-8")
        result = native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)
        self.assertEqual(set(result), {"XY", "YX"})

    def test_numeric_string_manifest_values_remain_compatible(self):
        path = self.root / "XY" / "OpenSees_Bidirectional_Input_Commands.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["common_pair_scale_dimensionless"] = "1.0"
        for command in manifest["commands"]:
            command["path_factor_m_s2"] = "9.81"
            command["path_dt_s"] = "0.005"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        result = native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)
        self.assertEqual(result["XY"]["applied_input_command_evidence"]["digitization_interval_s"], .005)

    def test_registered_motion_manifest_must_record_preprocessing(self):
        path = self.root / "YX" / "OpenSees_Bidirectional_Input_Commands.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["input_is_preprocessed_matched_record"] = False
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "registered Soil-C.*already matched"):
            native.verify_full_duration_pair_outputs(self.root, self.config, self.cases)

    def test_single_direction_probe_cannot_claim_bidirectional_full_record(self):
        self.config["diagnostic_excitation"]="X"
        with self.assertRaisesRegex(ValueError,"XY|excitation"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_record_hash_must_agree_in_both_fresh_orientations(self):
        self.cases[1]["record_sha256"]="d"*64
        with self.assertRaisesRegex(ValueError,"record|SHA"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)

    def test_nonempty_existing_output_folder_must_not_be_reused_for_native_run(self):
        old=self.root/"Old_Native_Result.json"
        old.write_text('{"status":"PREVIOUS_SOLVED_RUN"}',encoding="utf8")
        config=dict(self.config, model_folder=str(self.root/"export"),
                    output_dir=str(self.root),analysis_intent="RESEARCH_DIAGNOSTIC")
        with patch.object(native, "preflight_existing_model", return_value={
            "model_files_sha256":{"OpenSees_Complete_Model_Data_V118.json":DIGEST_MODEL}
        }):
            with self.assertRaisesRegex(FileExistsError,"existing|overwrite|output"):
                native.run_existing_model_nltha(config, check_only=True)
        self.assertEqual(old.read_text(encoding="utf8"),
                         '{"status":"PREVIOUS_SOLVED_RUN"}')

    def test_saved_summary_must_match_returned_solver_case(self):
        self.cases[0]["physical_time_s"]=0.02
        with self.assertRaisesRegex(ValueError,"summary|time|duration"):
            native.verify_full_duration_pair_outputs(self.root,self.config,self.cases)


def test_direct_companion_preserves_final_status_and_original_exception(tmp_path, caplog):
    import pytest
    from openpyxl import load_workbook

    config = dict(model_folder=str(tmp_path / 'source'), output_dir=str(tmp_path / 'check'),
                  variant_id='M0', limit_state='ULS', pair_id='Kobe', analysis_intent='RESEARCH_DIAGNOSTIC')
    preflight = {'model_files_sha256': {'OpenSees_Complete_Model_Data_V118.json': DIGEST_MODEL}}

    def fail(_):
        raise RuntimeError('solver failed')

    with patch.object(native, 'preflight_existing_model', return_value=preflight):
        native.run_existing_model_nltha(config, check_only=True)
        with pytest.raises(RuntimeError, match='solver failed'):
            native.run_existing_model_nltha(dict(config, output_dir=str(tmp_path / 'failed')), executor=fail)
        for folder, expected in [('check', 'PREFLIGHT_ONLY_NO_SOLVER_RUN'), ('failed', 'NATIVE_NLTHA_INCOMPLETE')]:
            book = load_workbook(tmp_path / folder / 'NLTHA_JSON_Review.xlsx')
            statuses = {row[1]: row[4] for row in book['Sources'].values}
            assert statuses['DIRECT_EXISTING_NLTHA_STATUS.json'] == expected
            book.close()

        with patch('components.model.case_review_workbook.export_nltha_review', side_effect=OSError('locked')):
            with pytest.raises(RuntimeError, match='solver failed'):
                native.run_existing_model_nltha(dict(config, output_dir=str(tmp_path / 'locked')), executor=fail)
            status = json.loads((tmp_path / 'locked' / 'DIRECT_EXISTING_NLTHA_STATUS.json').read_bytes())
            assert status['failed_reason'] == 'solver failed'
            assert 'Could not export NLTHA JSON review workbook: locked' in caplog.text


if __name__=="__main__":
    unittest.main()
