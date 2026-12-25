"""TDD contract: NLTHA retains source topology, literature assignments and real 32-support reactions.

These tests are deliberately solver-free: native E-SFI wall time histories remain separate
from source/step orchestration and require the user's local OpenSeesPy/XARA.
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.inputs.project_output_layout import IMPORT_COMPLETION, IMPORT_INCOMPLETE, LEGACY_IMPORT_INCOMPLETE
from components.nonlinear_time_history.source_model_handoff import (
    stage_existing_model_sources, solver_reaction_support_tags, literature_section_inventory
)
from components.nonlinear_time_history.direct_existing_model import (
    main, make_research_nltha_config, load_stage36_research_config,
    preflight_existing_model, run_existing_model_nltha,
)
from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32

REQUIRED = (
    "OpenSees_Complete_Model_Data_V118.json",
    "OpenSees_Complete_Model_Config_V118.json",
    "OpenSees_Complete_Export_Report_V118.json",
    "OpenSees_Load_Conversion_Audit.json",
    "OpenSees_Source_Model_Metadata_V118.json",
    "OpenSees_Element_Connectivity.json",
)


class ExistingModelNLTHATests(unittest.TestCase):
    def _source(self,root):
        root.mkdir(parents=True,exist_ok=True)
        for p in REQUIRED:
            (root/p).write_bytes(("EXACT SOURCE "+p+"\\n").encode())
        return root

    def test_stage_retains_connectivity_and_bytewise_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=self._source(p/"source");dst=p/"run"/"isolated_model"
            fingerprints=stage_existing_model_sources(src,dst)
            self.assertEqual(set(fingerprints),set(REQUIRED))
            for filename in REQUIRED:
                self.assertEqual((src/filename).read_bytes(),(dst/filename).read_bytes())
                self.assertEqual(fingerprints[filename],hashlib.sha256((src/filename).read_bytes()).hexdigest())

    def test_missing_connectivity_fails_before_running_any_solver(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=self._source(p/"source")
            (src/"OpenSees_Element_Connectivity.json").unlink()
            with self.assertRaisesRegex(FileNotFoundError,"OpenSees_Element_Connectivity"):
                stage_existing_model_sources(src,p/"out")
            self.assertFalse((p/"out").exists())

    def test_preflight_rejects_interrupted_transfer_with_stale_model_files(self):
        for marker_name in (IMPORT_INCOMPLETE, LEGACY_IMPORT_INCOMPLETE):
            with self.subTest(marker=marker_name), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                source = self._source(root / "export")
                marker = source / marker_name
                marker.parent.mkdir(parents=True)
                marker.write_text('{"status": "IMPORT_INCOMPLETE"}', encoding="utf-8")
                config = make_research_nltha_config(model_folder=source, output_dir=root / "results",
                                                   x_path=root / "a.txt", y_path=root / "b.txt",
                                                   event="Kocaeli", variant_id="STOREY3_CAP25")
                with self.assertRaisesRegex(RuntimeError, "model transfer is incomplete"):
                    preflight_existing_model(config)
                self.assertFalse((root / "results").exists())

    def test_worker_completion_binds_stage38_preflight_and_managed_case(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self._source(root / "export")
            source_config = source / REQUIRED[1]
            source_config.write_text("{}", encoding="utf-8")
            (source / REQUIRED[0]).write_text(json.dumps({
                "config_sha256": hashlib.sha256(source_config.read_bytes()).hexdigest(),
                "supports": {tag: True for tag in PROJECT_PRIMARY_32},
            }), encoding="utf-8")
            report = source / REQUIRED[2]
            report.write_text('{"assembly_errors": [], "elastic_assembled": true}', encoding="utf-8")
            marker = source / IMPORT_COMPLETION
            marker.parent.mkdir(parents=True)
            receipt = {
                "status": "EXPORT_COMPLETED_REVIEW_REQUIRED",
                "source_edb_sha256": "a" * 64,
                "assembly_report": report.name,
                "assembly_report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
                "elastic_assembled": True,
            }
            marker.write_text(json.dumps(receipt), encoding="utf-8")
            a, b = root / "A.txt", root / "B.txt"
            a.write_bytes(b"A")
            b.write_bytes(b"B")
            config = make_research_nltha_config(model_folder=source, output_dir=source,
                                               x_path=a, y_path=b, event="Kobe", variant_id="STOREY3_CAP25")
            with patch("components.nonlinear_time_history.soil_c_nltha_suite.verify_runner_pair",
                       return_value={"runtime_dt_s": 0.010, "runtime_duration_s": 40.940}):
                status = run_existing_model_nltha(config, check_only=True)
                results = Path(status["output_dir"])
                manifest = json.loads((results.parent / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").read_bytes())
                self.assertEqual(manifest["source_edb_sha256"], receipt["source_edb_sha256"])
                handoff = status["etabs_import_completion"]
                self.assertEqual(handoff["receipt_sha256"], hashlib.sha256(marker.read_bytes()).hexdigest())
                self.assertEqual(handoff["assembly_report_sha256"], receipt["assembly_report_sha256"])
                plan = json.loads((results / "DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json").read_bytes())
                self.assertEqual(plan["etabs_import_completion"], handoff)
                self.assertEqual(status["status"], "PREFLIGHT_ONLY_NO_SOLVER_RUN")

                report.write_bytes(report.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "assembly report SHA-256"):
                    run_existing_model_nltha(dict(config, output_dir=root / "new_run"),
                                             executor=lambda _: self.fail("Stale transfer started the solver"))
                self.assertFalse((root / "new_run").exists())
                marker.write_text("malformed JSON", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Unreadable ETABS import completion receipt"):
                    preflight_existing_model(config)
                marker.unlink()
                self.assertIsNone(preflight_existing_model(config)["etabs_import_completion"])

    def test_real_reaction_set_is_from_live_solver_not_76_source_rows(self):
        primary=sorted(PROJECT_PRIMARY_32)
        report={"gravity_base_support_tags":primary,
                "support_case_evidence":{"profile":"PHYSICAL_32"}}
        source=[*primary,*range(200,244)]
        self.assertEqual(len(source),76)
        got=solver_reaction_support_tags(report,"PHYSICAL_32")
        self.assertEqual(got,primary)
        self.assertEqual(len(got),32)

    def test_wrong_solver_support_case_is_rejected_before_reaction_recording(self):
        report={"gravity_base_support_tags":[*PROJECT_PRIMARY_32,*range(200,244)],
                "support_case_evidence":{"profile":"SOURCE_76"}}
        with self.assertRaisesRegex(ValueError,"PHYSICAL_32"):
            solver_reaction_support_tags(report,"PHYSICAL_32")

    def test_section_inventory_reports_actual_geometry_and_noncalibrated_literature(self):
        data={"frames":[
            {"category":"BEAM","properties":{"section":"Beam 600*800"}},
            {"category":"COLUMN","properties":{"section":"Col 1100*1100"}}],
            "shells":[{"category":"SHEAR WALL","properties":{
                "property":"Wall 600","material":"M45","thickness":0.6}}]}
        cfg={"frame_section_mapping":{
            "Beam 600*800":"RC_BEAM_600x800_FIBER",
            "Col 1100*1100":"RC_COLUMN_1100x1100_FIBER"},
            "nonlinear_parameters_reviewed":False,
            "nonlinear_materials_file":"",
            "nonlinear_wall_fsam_tags":{}}
        result=literature_section_inventory(data,cfg)
        self.assertEqual(result["status"],"RESEARCH_TEMPLATE_UNCALIBRATED")
        self.assertEqual(result["frame_sections"]["Beam 600*800"]["member_count"],1)
        self.assertEqual(result["wall_properties"]["Wall 600"]["thickness_m"],0.6)
        self.assertFalse(result["project_materials_calibrated"])

    def test_nonexistent_source_frame_mapping_fails_closed(self):
        data={"frames":[{"category":"BEAM","properties":{"section":"UNKNOWN RC"}}],"shells":[]}
        with self.assertRaisesRegex(ValueError,"UNKNOWN RC"):
            literature_section_inventory(data,{"frame_section_mapping":{}})

    def test_a_resized_section_is_listed_without_a_template(self):
        data={"frames":[{"category":"BEAM","properties":{"section":"Beam 480*1000"}}],"shells":[]}
        cfg={"frame_section_mapping":{"Beam 600*800":"RC_BEAM_600x800_FIBER"},
             "section_overrides":{"Beam 600*800":{"assigned_section":"Beam 480*1000","width_m":.48,"depth_m":1.}}}
        row=literature_section_inventory(data,cfg)["frame_sections"]["Beam 480*1000"]
        self.assertEqual((row["resized_from"],row["member_count"]),("Beam 600*800",1))
        self.assertIsNone(row["solver_section_name"])
        self.assertIsNone(row["research_template"])
        cfg["section_overrides"]={}
        with self.assertRaisesRegex(ValueError,"Beam 480"):
            literature_section_inventory(data,cfg)

    def test_a_steel_brace_is_listed_by_its_own_tube_and_a_wrong_name_is_refused(self):
        def brace(name,**more):
            return {"category":"BRACE","hinged_brace":True,"properties":{"section":name,"A":.024576,"Iy":.000605028352,"Iz":.000605028352},**more}
        cfg={"frame_section_mapping":{"350*350*16 SHS":"SHS_350x350x16_STEEL_FIBER"},
             "section_overrides":{"350*350*16 SHS":{"assigned_section":"400*400*20 SHS"}}}
        row=literature_section_inventory({"frames":[brace("400*400*16 SHS")]*2,"shells":[]},cfg)["frame_sections"]["400*400*16 SHS"]
        self.assertEqual((row["member_count"],row["solver_section_name"]),(2,None))
        self.assertAlmostEqual(row["tube_m"]["width"],.4)
        self.assertAlmostEqual(row["tube_m"]["wall"],.016)
        for wrong in (brace("400*400*25 SHS"),brace("450*450*16 SHS"),brace("400*400*16 SHS",hinged_brace=False)):
            with self.assertRaisesRegex(ValueError,"Unmapped source frame section"):
                literature_section_inventory({"frames":[brace("400*400*16 SHS"),wrong],"shells":[]},cfg)

    def test_a_ribbed_brace_is_listed_by_its_tube_when_name_and_ribs_agree(self):
        from components.nonlinear_time_history.buckling_braces import rib_section
        area,inertia=rib_section(.4,(.1,.012))
        def brace(name,ribs):
            return {"category":"BRACE","hinged_brace":True,"physical_width_m":.4,"properties":{
                "section":name,"A":.024576+area,"Iy":.000605028352+inertia,"Iz":.000605028352+inertia,"ribs_m":ribs}}
        name="400*400*16 SHS ribs 100*12"
        row=literature_section_inventory({"frames":[brace(name,[.1,.012])],"shells":[]},{"frame_section_mapping":{}})["frame_sections"][name]
        self.assertAlmostEqual(row["tube_m"]["wall"],.016)
        for wrong in (brace(name,[.1,.010]),brace("400*400*16 SHS",[.1,.012])):
            with self.assertRaisesRegex(ValueError,"Unmapped source frame section"):
                literature_section_inventory({"frames":[wrong],"shells":[]},{"frame_section_mapping":{}})

    def test_direct_config_is_xy_yx_nonlinear_walls_source_supports_and_full_record(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=p/"model";out=p/"output"
            cfg=make_research_nltha_config(
                model_folder=src,x_path=p/"Kobe_A.txt",
                y_path=p/"Kobe_B.txt",output_dir=out,
                event="Kobe",variant_id="M4")
            self.assertEqual(cfg["orientations"],["XY","YX"])
            self.assertTrue(cfg["nonlinear_walls"])
            self.assertEqual(cfg["material_basis"],"PEER_2015_12_SINGLE_SOURCE")
            self.assertEqual(cfg["support_case"],"PHYSICAL_32")
            self.assertEqual(cfg["diagnostic_excitation"],"XY")
            self.assertEqual(cfg["analysis_intent"],"RESEARCH_DIAGNOSTIC")
            self.assertEqual(cfg["duration_s"],0.)
            self.assertEqual(cfg["scale"],1.)
            self.assertTrue(cfg["soil_c_primary_nltha"], "Direct primary thesis run must verify registered Soil-C pair by SHA256")
            self.assertFalse(cfg.get("approved_for_thesis",False))

    def _matrix_fixture(self, root):
        from components.nonlinear_time_history.soil_c_run_matrix import create_configs, VARIANTS
        from components.nonlinear_time_history.soil_c_nltha_suite import EVENT_ORDER
        models, sources, rows = {}, {}, {}
        for variant in VARIANTS:
            folder = root / "models" / variant
            folder.mkdir(parents=True)
            models[variant] = str(folder)
        model_map = root / "models.json"
        model_map.write_text(json.dumps(models), encoding="utf-8")
        for event in EVENT_ORDER:
            for component in ("A", "B"):
                key = event, component
                path = root / (event + "_" + component + ".txt")
                raw = repr(key).encode()
                path.write_bytes(raw)
                sources[key] = str(path)
                rows[key] = {"matched_sha256": hashlib.sha256(raw).hexdigest()}
        dest = root / "matrix"
        with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                   return_value=rows):
            result = create_configs(models_json=model_map, matched_dir=root,
                                    output_dir=dest, source_map=sources)
        self.assertEqual(result["configs_generated"], 112)
        return dest / "configs" / "M0" / "ULS" / "Kobe.json"

    def test_actual_stage36_plan_maps_to_canonical_stage38_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            path = self._matrix_fixture(root)
            all_plans = sorted((root / "matrix" / "configs").rglob("*.json"))
            self.assertEqual(len(all_plans), 112)
            destinations = set()
            for candidate in all_plans:
                with self.subTest(candidate=candidate.name, parent=candidate.parent):
                    plan = json.loads(candidate.read_text(encoding="utf-8"))
                    config = load_stage36_research_config(candidate)
                    for key in ("model_folder", "output_dir", "x_path", "y_path", "variant_id",
                                "pair_id", "earthquake_event", "limit_state", "dt_s",
                                "orientations", "scale", "target_workbook_sha256"):
                        self.assertEqual(config[key], plan[key])
                    self.assertEqual(config["duration_s"], 0.)
                    self.assertEqual(config["support_case"], "PHYSICAL_32")
                    self.assertEqual(config["material_basis"], "PEER_2015_12_SINGLE_SOURCE")
                    self.assertTrue(config["source_evidence_not_yet_complete"])
                    self.assertFalse(config["gorkha_processing_reviewed"])
                    self.assertEqual(config["loma_end_policy"], "reject")
                    self.assertEqual(config["matrix_config_sha256"],
                                     hashlib.sha256(candidate.read_bytes()).hexdigest())
                    self.assertFalse(Path(config["output_dir"]).exists())
                    destinations.add(config["output_dir"])
            self.assertEqual(len(destinations), 112)
            # Retain explicitly supplied review metadata; do not infer review
            # or native qualification merely because the fields are present.
            for event, policy in (("Gorkha", {"gorkha_processing_reviewed": True}),
                                  ("Loma_Prieta", {"loma_end_policy": "append_zero_reviewed"})):
                candidate = path.with_name(event + ".json")
                original = json.loads(candidate.read_text(encoding="utf-8"))
                candidate.write_text(json.dumps(dict(original, engineering_reviewer="synthetic reviewer",
                                                    **policy)), encoding="utf-8")
                reviewed = load_stage36_research_config(candidate)
                for key, value in policy.items():
                    self.assertEqual(reviewed[key], value)
                self.assertTrue(reviewed["source_evidence_not_yet_complete"])
            # CLI dispatch only: no fake or actual solver result is asserted.
            with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                       return_value={}) as execute:
                main(["--matrix-config", str(path), "--check-only",
                      "--output-dir", str(root / "check")])
                execute.assert_called_once()
                self.assertTrue(execute.call_args.kwargs["check_only"])
                self.assertEqual(execute.call_args.args[0]["output_dir"], str(root / "check"))
                execute.reset_mock()
                with self.assertRaises(SystemExit):
                    main(["--matrix-config", str(path), "--check-only"])
                with self.assertRaises(SystemExit):
                    main(["--matrix-config", str(path), "--dt-s", ".002"])
                execute.assert_not_called()

    def test_matrix_plan_rejects_ambiguous_and_changed_settings(self):
        with tempfile.TemporaryDirectory() as td:
            path = self._matrix_fixture(Path(td).resolve())
            original = path.read_text(encoding="utf-8")
            plan = json.loads(original)
            for change in ({"scale": 2.0}, {"scale": True}, {"duration_s": 1.},
                           {"orientations": ["XY"]}, {"variant_id": "UNKNOWN"},
                           {"pair_id": "Gorkha"}, {"support_case": "SOURCE_76"},
                           {"analysis_intent": "THESIS_NLTHA"}, {"dt_s": .01},
                           {"gorkha_processing_reviewed": True},
                           {"loma_end_policy": "append_zero_reviewed"},
                           {"engineering_reviewer": " "}):
                with self.subTest(change=change):
                    path.write_text(json.dumps(dict(plan, **change)), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_stage36_research_config(path)
            path.write_text(original.rstrip()[:-1] + ', "variant_id": "M4"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate matrix"):
                load_stage36_research_config(path)
            path.write_text(json.dumps(dict(plan, dt_s=float("nan"))), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Nonfinite matrix"):
                load_stage36_research_config(path)

    def test_stage38_cli_defaults_to_relaxed_and_can_opt_into_strict(self):
        argv = ["--model-folder", "model", "--x-path", "Kobe_A.txt", "--y-path", "Kobe_B.txt",
                "--output-dir", "output", "--event", "Kobe", "--variant-id", "UNVERIFIED"]
        for flags, expected in (([], 1e-6), (["--strict-tolerance"], 1e-7)):
            with self.subTest(flags=flags), patch(
                "components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                return_value={},
            ) as execute:
                main(argv + flags)
                config = execute.call_args.args[0]
                self.assertEqual(config["convergence_tolerance"], expected)
                self.assertIsNone(config["final_relaxed_tolerance"])

    def test_stage38_cli_can_select_bisection_first_for_the_full_pair(self):
        argv = ["--model-folder", "model", "--x-path", "Kobe_A.txt", "--y-path", "Kobe_B.txt",
                "--output-dir", "output", "--event", "Kobe", "--variant-id", "UNVERIFIED"]
        with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                   return_value={}) as execute:
            main(argv + ["--recovery-strategy", "BISECTION_FIRST"])
            configuration = execute.call_args.args[0]
            self.assertEqual(configuration["recovery_strategy"], "BISECTION_FIRST")
            self.assertEqual(configuration["orientations"], ["XY", "YX"])
            self.assertEqual(configuration["duration_s"], 0.)
            self.assertIsNone(configuration["final_relaxed_tolerance"])

    def test_stage38_cli_can_select_krylov_first(self):
        argv = ["--model-folder", "model", "--x-path", "Kobe_A.txt", "--y-path", "Kobe_B.txt",
                "--output-dir", "output", "--event", "Kobe", "--variant-id", "UNVERIFIED"]
        with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                   return_value={}) as execute:
            main(argv + ["--recovery-strategy", "KRYLOV_FIRST"])
            self.assertEqual(execute.call_args.args[0]["recovery_strategy"], "KRYLOV_FIRST")

    def test_stage38_cli_focus_is_explicit_and_preserves_exact_tags(self):
        argv = ["--model-folder", "model", "--x-path", "Kobe_A.txt", "--y-path", "Kobe_B.txt",
                "--output-dir", "output", "--event", "Kobe", "--variant-id", "UNVERIFIED"]
        with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                   return_value={}) as execute:
            main(argv)
            self.assertFalse(execute.call_args.args[0].get("diagnostic_first_step_wall", False))
            main(argv + ["--first-step-focus-tags", "112778", "110280", "110280"])
            config=execute.call_args.args[0]
            self.assertTrue(config["diagnostic_first_step_wall"])
            self.assertEqual(config["first_step_focus_tags"], [110280,112778])
            self.assertEqual(config["duration_s"],0.)
            self.assertEqual(config["support_case"],"PHYSICAL_32")
            execute.reset_mock()
            with self.assertRaises(ValueError):
                main(argv + ["--first-step-focus-tags", "0"])
            execute.assert_not_called()

    def test_missing_waveforms_cannot_be_reported_as_run_completion(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=self._source(p/"source")
            cfg=make_research_nltha_config(model_folder=src,
                x_path=p/"missingA.txt",y_path=p/"missingB.txt",
                output_dir=p/"results",event="Kobe",variant_id="UNVERIFIED")
            with self.assertRaisesRegex(FileNotFoundError,"missingA"):
                preflight_existing_model(cfg)

    def test_check_only_output_uses_the_selected_case_stage_owner(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            source=root/"export"
            source.mkdir()
            canonical_stage=source/"07_NONLINEAR_TIME_HISTORY"
            wrong_stage=source/"04_MODAL"/"wrong"
            has_valid_owner=(canonical_stage/"RUNS"/"explicit", root/"custom")
            cases=((wrong_stage, None), *((path,path) for path in has_valid_owner))
            preflight={"model_files_sha256":{
                "OpenSees_Complete_Model_Data_V118.json":"a"*64,
            }}
            for requested,expected in cases:
                with self.subTest(requested=requested), patch(
                    "components.nonlinear_time_history.direct_existing_model.preflight_existing_model",
                    return_value=preflight,
                ):
                    config=make_research_nltha_config(
                        model_folder=source,x_path=root/"A.txt",y_path=root/"B.txt",
                        output_dir=requested,event="Loma Prieta",variant_id="M0",
                    )
                    status=run_existing_model_nltha(config,check_only=True)
                    self.assertEqual(status["status"],"PREFLIGHT_ONLY_NO_SOLVER_RUN")
                    if expected is None:
                        self.assertFalse(requested.exists())
                        self.assertEqual(len(list((canonical_stage/"RUNS").rglob(
                            "DIRECT_EXISTING_NLTHA_STATUS.json"))),1)
                        results=Path(status["output_dir"])
                        self.assertEqual(results.name,"02_RESULTS")
                        self.assertEqual(results.parents[1],canonical_stage/"RUNS"/"ULS")
                        manifest=json.loads((results.parent/"00_INPUT_SOURCE"/
                                             "CASE_MANIFEST.json").read_text(encoding="utf-8"))
                        self.assertEqual(manifest["solver_status"],status["status"])
                        self.assertEqual(manifest["structural_acceptance"],"NOT_VERIFIED")
                        self.assertEqual(manifest["model_sha256"],"a"*64)
                        self.assertEqual(manifest["run_layout"],"STATE_RUN")
                    else:
                        self.assertTrue((expected/"DIRECT_EXISTING_NLTHA_STATUS.json").is_file())

    def test_invalid_preflight_does_not_leave_partial_output_or_block_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "results"
            config = make_research_nltha_config(
                model_folder=root / "export", x_path=root / "A.txt", y_path=root / "B.txt",
                output_dir=output, event="Kobe", variant_id="M0")
            preflight = {"model_files_sha256": {"OpenSees_Complete_Model_Data_V118.json": "a" * 64}}
            target = "components.nonlinear_time_history.direct_existing_model.preflight_existing_model"
            with patch(target, return_value=dict(preflight, invalid=float("nan"))):
                with self.assertRaisesRegex(ValueError, "Out of range float"):
                    run_existing_model_nltha(config, check_only=True)
            self.assertEqual(list(output.iterdir()), [])

            with patch(target, return_value=preflight):
                status = run_existing_model_nltha(config, check_only=True)
            self.assertEqual(status["status"], "PREFLIGHT_ONLY_NO_SOLVER_RUN")
            self.assertEqual(json.loads((output / "DIRECT_EXISTING_NLTHA_STATUS.json").read_bytes()),
                             status)


    def test_cli_explicit_literature_profile_and_reviewed_motion_policy(self):
        argv=["--model-folder","model","--x-path","A.txt","--y-path","B.txt",
              "--output-dir","out","--event","Loma Prieta","--variant-id","M0"]
        with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                   return_value={}) as execute:
            main(argv+["--material-basis","PUBLISHED_REFERENCE","--column-core-confinement",
                       "LITERATURE_CODE_MINIMUM","--engineering-reviewer","Test reviewer",
                       "--loma-end-policy","append_zero_reviewed"])
            cfg=execute.call_args.args[0]
            self.assertEqual(cfg["material_basis"],"PUBLISHED_REFERENCE")
            self.assertEqual(cfg["column_core_confinement"],"LITERATURE_CODE_MINIMUM")
            self.assertEqual(cfg["loma_end_policy"],"append_zero_reviewed")
            self.assertEqual(cfg["engineering_reviewer"],"Test reviewer")
            self.assertEqual(cfg["support_case"],"PHYSICAL_32")
            self.assertEqual(cfg["analysis_intent"],"RESEARCH_DIAGNOSTIC")

    def test_preflight_rejects_oversized_step_before_reading_model(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=self._source(root/"source")
            a=root/"A.txt";b=root/"B.txt"
            a.write_text("A");b.write_text("B")
            cfg=make_research_nltha_config(model_folder=source,x_path=a,y_path=b,
                output_dir=root/"out",event="Kobe",variant_id="M0",dt_s=.01)
            with patch("components.nonlinear_time_history.soil_c_nltha_suite.verify_runner_pair",
                       return_value=dict(runtime_dt_s=.005,runtime_duration_s=10.)):
                with self.assertRaisesRegex(ValueError,"sampling interval"):
                    preflight_existing_model(cfg)

    def test_trial_at_registered_endpoint_is_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self._source(root / "source")
            a, b = root / "A.txt", root / "B.txt"
            a.write_bytes(b"A")
            b.write_bytes(b"B")
            def unexpected_execution(_):
                self.fail("The native executor must not run for an invalid trial duration")

            for event, requested, endpoint in (("Kobe", 10., 10.),
                                                 ("Kocaeli", 29.99, 5998 * .005),
                                                 ("Loma Prieta", 39.98, 7996 * .005)):
                with self.subTest(event=event), patch(
                    "components.nonlinear_time_history.soil_c_nltha_suite.verify_runner_pair",
                    return_value=dict(runtime_dt_s=.005, runtime_duration_s=endpoint),
                ):
                    config = make_research_nltha_config(
                        model_folder=source, x_path=a, y_path=b, output_dir=root / "out",
                        event=event, variant_id="M0", trial_duration_s=requested,
                    )
                    with self.assertRaisesRegex(ValueError, "trial.*shorter than"):
                        run_existing_model_nltha(config, executor=unexpected_execution)
            self.assertFalse((root / "out").exists())

    def test_exploratory_environment_restored_even_on_failure(self):
        import os
        from components.nonlinear_time_history import building_exploratory as engine
        keys=("OPENSEES_COLUMN_CORE_CONFINEMENT","OPENSEES_SUPPORT_CASE")
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{keys[0]:"UNCONFINED"}):
            os.environ.pop(keys[1],None)
            def fake(config):
                os.environ[keys[0]]="LITERATURE_CODE_MINIMUM"
                os.environ[keys[1]]="PHYSICAL_32"
                raise RuntimeError("native test failure")
            with patch.object(engine,"_run",side_effect=fake):
                with self.assertRaisesRegex(RuntimeError,"native test failure"):
                    engine.run(dict(output_dir=folder))
            self.assertEqual(os.environ[keys[0]],"UNCONFINED")
            self.assertNotIn(keys[1],os.environ)


    def test_research_modal_step_refines_without_coarsening_or_claiming_code_acceptance(self):
        from components.nonlinear_time_history.thesis_quality import resolve_research_transient_step
        modes=dict(model_period_T1_s=.4,Tn90_X_s=.002,Tn90_Y_s=.003)
        a=resolve_research_transient_step(.005,.005,modes,refine=True)
        self.assertEqual(a["applied_dt_s"],.002)
        self.assertTrue(a["refined"])
        self.assertFalse(a["code_acceptance"])
        self.assertFalse(a["source_waveform_changed"])
        self.assertEqual(resolve_research_transient_step(.001,.005,modes,refine=True)["applied_dt_s"],.001)
        with self.assertRaisesRegex(ValueError,"first-mode screen"):
            resolve_research_transient_step(.005,.005,modes)
        missing=resolve_research_transient_step(.005,.005,dict(model_period_T1_s=1.,Tn90_X_s=None),refine=True)
        self.assertFalse(missing["both_directional_90_percent_periods_available"])
        with self.assertRaises(ValueError):
            resolve_research_transient_step(.01,.005,modes,refine=True)
        with self.assertRaises(ValueError):
            resolve_research_transient_step(.005,.005,dict(model_period_T1_s=float("nan")),refine=True)

    def test_direct_cli_opts_into_modal_refinement(self):
        argv=["--model-folder","model","--x-path","A.txt","--y-path","B.txt",
              "--output-dir","out","--event","Kobe","--variant-id","M0"]
        with patch("components.nonlinear_time_history.direct_existing_model.run_existing_model_nltha",
                   return_value={}) as execute:
            main(argv)
            self.assertFalse(execute.call_args.args[0]["refine_research_dt"])
            main(argv+["--refine-research-dt"])
            self.assertTrue(execute.call_args.args[0]["refine_research_dt"])
            self.assertEqual(execute.call_args.args[0]["duration_s"],0.)


if __name__=="__main__":
    unittest.main()
