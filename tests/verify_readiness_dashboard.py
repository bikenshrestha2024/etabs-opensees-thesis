"""Solver-free, file-bound readiness dashboard regression tests."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.model.readiness_dashboard import (
    GROUPS, audit, discover_project_model, export_report, publish_readiness_audit,
)

class ReadinessTests(unittest.TestCase):
    def test_discover_unique_nonlin_builder_for_inspection_only(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d, "OpenSees_Complete_Nonlinear_Model.py")
            model.write_text("pass\\n")
            discovered, status = discover_project_model(d)
            self.assertEqual(discovered, model.resolve())
            self.assertIn("UNREVIEWED", status)
            result = audit(d, discovered)
            self.assertFalse(result["approved_for_nltha"])
            self.assertEqual(result["readiness_level"], "DIAGNOSTIC_ONLY")
            self.assertEqual(len(result["model_sha256"]), 64)

    def test_dependency_preflight_distinguishes_project_vs_reference_materials(self):
        from components.model.nonlinear_preflight import inventory
        with tempfile.TemporaryDirectory() as d:
            Path(d, "OpenSees_Complete_Model_Config_V118.json").write_text(
                json.dumps({"nonlinear_materials_file": None,
                            "nonlinear_wall_fsam_tags": {},
                            "nonlinear_parameters_reviewed": False}))
            report = inventory(d)
            self.assertEqual(report["production_material_status"],
                             "NOT_CONFIGURED_EXTERNAL_FILE")
            self.assertEqual(report["research_material_sources"]["assessment"],
                             "REFERENCE_ONLY_NOT_PROJECT_CALIBRATION")
            self.assertIn("Project nonlinear material definitions file",
                          report["blockers"])
            self.assertFalse(report["approval"])

    def test_gravity_builder_never_substitutes_for_nonlin_model(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "OpenSees_Complete_Gravity_Model.py").write_text("pass\\n")
            discovered, status = discover_project_model(d)
            self.assertIsNone(discovered)
            self.assertEqual(status, "NO_PROJECT_NONLINEAR_BUILDER_FOUND")

    def test_duplicate_evidence_is_hashed_once_per_audit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shared = root / "Accepted_History_Completion_Gate.json"
            shared.write_text('{"scope":"test_only"}', encoding="utf-8")
            from components.model import readiness_dashboard as module
            actual = module._sha256
            calls = []
            def tracked_hash(path):
                calls.append(Path(path).resolve())
                return actual(path)
            with patch.object(module, "_sha256", side_effect=tracked_hash):
                report = module.audit(root)
            self.assertEqual(calls.count(shared.resolve()), 1)
            self.assertFalse(report["approved_for_nltha"])
            self.assertEqual(
                next(x for x in report["groups"] if x["id"] == "transient")
                ["evidence"][0]["sha256"],
                next(x for x in report["groups"] if x["id"] == "motions")
                ["evidence"][0]["sha256"],
            )

    def test_missing_model_no_automatic_approval(self):
        with tempfile.TemporaryDirectory() as d:
            result = audit(d)
            self.assertEqual(result["readiness_level"], "DIAGNOSTIC_ONLY")
            self.assertFalse(result["approved_for_nltha"])
            self.assertEqual(len(result["groups"]), len(GROUPS))
            self.assertGreater(result["counts"]["MISSING_EVIDENCE"], 0)

    def test_file_presence_is_not_physical_pass(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "OpenSees_Complete_Model_Data_V118.json").write_text("{}")
            result = audit(d)
            group = next(g for g in result["groups"] if g["id"] == "model")
            self.assertEqual(group["status"], "EVIDENCE_FOUND_REVIEW_REQUIRED")
            self.assertFalse(group["review_claim_present"])
            self.assertEqual(len(group["evidence"][0]["sha256"]), 64)

    def test_signed_draft_cannot_override_different_model_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "model.py"
            model.write_text("print('original')\n")
            draft = root / "OpenSees_Model_Readiness_Draft_model_V134.json"
            draft.write_text(json.dumps(dict(
                model_script=str(model),
                model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                approved_for_nltha=True, checks={"key": True}, evidence={"key": "review"})))
            model.write_text("print('changed')\n")
            result = audit(root, model)
            self.assertEqual(result["draft_state"], "MODEL_SHA_MISMATCH")
            self.assertFalse(result["approved_for_nltha"])

    def test_subset_checklist_must_never_claim_full_readiness(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "model.py"
            model.write_text("pass\\n")
            draft = root / "OpenSees_Model_Readiness_Draft_model_V134.json"
            draft.write_text(json.dumps(dict(
                model_script=str(model),
                model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                approved_for_nltha=True,
                checks={"frame_concrete_and_rebar_materials_reviewed": True},
                evidence={"frame_concrete_and_rebar_materials_reviewed":
                          "Reviewed and signed material source"}
            )))
            result = audit(root, model)
            self.assertFalse(result["approved_for_nltha"])
            self.assertEqual(result["readiness_level"], "DIAGNOSTIC_ONLY")

    def test_external_model_cannot_bind_to_project_evidence(self):
        with tempfile.TemporaryDirectory() as project, tempfile.TemporaryDirectory() as external:
            external_model = Path(external, "model.py")
            external_model.write_text("pass\\n")
            result = audit(project, external_model)
            self.assertFalse(result["approved_for_nltha"])
            self.assertEqual(result["draft_state"], "MODEL_OUTSIDE_PROJECT_OR_MISSING")
            self.assertEqual(result["readiness_level"], "DIAGNOSTIC_ONLY")

    def test_signed_claim_is_not_experimental_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "model.py"
            model.write_text("pass\n")
            # This fixture deliberately includes a complete, source-bound
            # synthetic approval claim. A legacy unbound signature cannot
            # represent a current-source NLTHA review after this correction.
            from components.model.readiness import READINESS_CHECK_KEYS, record_binding
            materials = root / "synthetic_materials.json"
            materials.write_text('{"synthetic":true}', encoding="utf-8")
            (root / "OpenSees_Complete_Model_Config_V118.json").write_text(
                json.dumps({
                    "nonlinear_materials_file": materials.name,
                    "nonlinear_wall_fsam_tags": {"W1": {"tag": 1}},
                    "nonlinear_parameters_reviewed": True,
                }), encoding="utf-8")
            required = READINESS_CHECK_KEYS
            draft = root / "OpenSees_Model_Readiness_Draft_model_V134.json"
            data = dict(
                model_script=str(model),
                model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                approved_for_nltha=True, checks={k: True for k in required},
                evidence={k: "Reviewed source file/path by engineer" for k in required})
            record_binding(data, model)
            draft.write_text(json.dumps(data))
            result = audit(root, model)
            self.assertTrue(result["approved_for_nltha"])
            self.assertEqual(result["readiness_level"],
                "MODEL_BOUND_SIGNOFF_RECORDED_NOT_AUTOMATICALLY_VERIFIED")

            for group_id, key in (
                ("loads", "support_conditions_and_foundation_assumptions_reviewed"),
                ("devices", "brace_fvd_brb_case_matches_selected_scenario"),
                ("frames", "frame_concrete_and_rebar_materials_reviewed"),
            ):
                with self.subTest(key=key):
                    checks = dict(data["checks"])
                    evidence = dict(data["evidence"])
                    if group_id == "frames":
                        evidence[key] = "  Available for review only: discovered input"
                    else:
                        del checks[key]
                    draft.write_text(json.dumps(dict(data, checks=checks, evidence=evidence)))
                    result = audit(root, model)
                    group = next(group for group in result["groups"] if group["id"] == group_id)
                    self.assertFalse(result["approved_for_nltha"])
                    self.assertFalse(group["review_claim_present"])

    def test_checkbox_without_real_evidence_is_not_signoff(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "model.py"
            model.write_text("pass\\n")
            draft = root / "OpenSees_Model_Readiness_Draft_model_V134.json"
            draft.write_text(json.dumps(dict(
                model_script=str(model),
                model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                approved_for_nltha=True, checks={"frame_concrete_and_rebar_materials_reviewed": True},
                evidence={"frame_concrete_and_rebar_materials_reviewed":
                          "AVAILABLE FOR REVIEW: example material file"})))
            result = audit(root, model)
            self.assertFalse(result["approved_for_nltha"])
            self.assertEqual(result["readiness_level"], "DIAGNOSTIC_ONLY")

    def test_export_does_not_write_to_original_model(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = audit(root)
            paths = export_report(result, root / "output")
            self.assertTrue(all(path.is_file() for path in paths))
            loaded = json.loads(paths[0].read_text(encoding="utf-8"))
            self.assertFalse(loaded["approved_for_nltha"])
            self.assertIn("## Evidence detail", paths[1].read_text(encoding="utf-8"))

    def test_dashboard_exports_are_independent_diagnostic_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            model = root / "model.py"
            model.write_text("pass\n", encoding="utf-8")
            report = audit(root, model)
            first_json, first_md = publish_readiness_audit(report, root, model_script=model)
            first_bytes = (first_json.read_bytes(), first_md.read_bytes())
            refreshed = audit(root, model)
            refreshed["created_at_utc"] = "2026-12-07T01:00:00+00:00"
            second_json, second_md = publish_readiness_audit(refreshed, root, model_script=model)

            self.assertNotEqual(first_json.parent, second_json.parent)
            self.assertEqual((first_json.read_bytes(), first_md.read_bytes()), first_bytes)
            self.assertEqual(second_md.parent, second_json.parent)
            run = second_json.parent.parent
            owner = root / "09_SOFTWARE_DIAGNOSTICS" / "RUNS" / "SOURCE_ONLY" / "READINESS_AUDIT"
            self.assertEqual(run.parent, owner)
            self.assertEqual(second_json.parent.name, "02_RESULTS")
            manifest = json.loads((run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").read_text())
            self.assertEqual(manifest["source_script_sha256"], report["model_sha256"])
            self.assertEqual(manifest["solver_status"], "INCOMPLETE")
            self.assertEqual(manifest["structural_acceptance"], "NOT_VERIFIED")
            self.assertEqual(json.loads(second_json.read_text(encoding="utf-8")), refreshed)

    def test_dashboard_requires_an_assessment_for_the_selected_project(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            previous = root / "previous"
            selected = root / "selection"
            previous.mkdir()
            selected.mkdir()
            report = audit(previous)

            with self.assertRaisesRegex(ValueError, "Refresh and assess"):
                publish_readiness_audit(report, selected)

            self.assertEqual(list(selected.iterdir()), [])

    def test_dashboard_requires_an_assessment_for_the_selected_model(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model = root / "assessed.py"
            model.write_text("pass\n", encoding="utf-8")
            report = audit(root, model)

            with self.assertRaisesRegex(ValueError, "Refresh and assess"):
                publish_readiness_audit(report, root, model_script=root / "selection.py")

            self.assertFalse((root / "09_SOFTWARE_DIAGNOSTICS").exists())

    def test_dashboard_refuses_changed_builder_at_the_same_path(self):
        for change in ("edited", "deleted", "created"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                model = root / "model.py"
                if change != "created":
                    model.write_text("pass\n", encoding="utf-8")
                report = audit(root, model)
                if change == "deleted":
                    model.unlink()
                else:
                    model.write_text("changed = True\n", encoding="utf-8")

                with self.assertRaisesRegex(ValueError, "Refresh and assess.*model"):
                    publish_readiness_audit(report, root, model_script=model)
                self.assertFalse((root / "09_SOFTWARE_DIAGNOSTICS").exists())

                refreshed = audit(root, model)
                published, _ = publish_readiness_audit(refreshed, root, model_script=model)
                self.assertEqual(json.loads(published.read_text(encoding="utf-8")), refreshed)

    def test_builder_changed_during_staging_leaves_failed_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model = root / "model.py"
            model.write_text("pass\n", encoding="utf-8")
            report = audit(root, model)

            def render_and_change(payload, destination):
                result = export_report(payload, destination)
                model.write_text("changed = True\n", encoding="utf-8")
                return result

            module = "components.model.readiness_dashboard"
            with patch(module + ".export_report", side_effect=render_and_change):
                with self.assertRaisesRegex(ValueError, "Refresh and assess.*model"):
                    publish_readiness_audit(report, root, model_script=model)

            manifest_path, = root.rglob("CASE_MANIFEST.json")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["solver_status"], "FAILED")
            self.assertEqual(list((manifest_path.parent.parent / "02_RESULTS").iterdir()), [])

    def test_same_byte_builder_retarget_during_staging_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            project = root / "project"
            project.mkdir()
            model = project / "model.py"
            other = root / "other.py"
            model.write_bytes(b"pass\n")
            other.write_bytes(model.read_bytes())
            selected = project / "selected.py"
            try:
                selected.symlink_to(model)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic link creation unavailable")
            report = audit(project, selected)

            def render_and_retarget(payload, destination):
                result = export_report(payload, destination)
                selected.unlink()
                selected.symlink_to(other)
                return result

            with patch("components.model.readiness_dashboard.export_report",
                       side_effect=render_and_retarget):
                with self.assertRaisesRegex(ValueError, "Refresh and assess.*model"):
                    publish_readiness_audit(report, project, model_script=selected)

            manifest_path, = project.rglob("CASE_MANIFEST.json")
            self.assertEqual(json.loads(manifest_path.read_bytes())["solver_status"], "FAILED")
            self.assertEqual(list((manifest_path.parent.parent / "02_RESULTS").iterdir()), [])

    def test_model_digest_and_draft_share_one_assessment_fingerprint(self):
        from components.model import readiness_dashboard

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model = root / "model.py"
            model.write_bytes(b"pass\n")
            assessed_sha = hashlib.sha256(model.read_bytes()).hexdigest()
            draft = root / "OpenSees_Model_Readiness_Draft_model_V134.json"
            draft.write_text(json.dumps({
                "model_script": str(model),
                "model_script_sha256": assessed_sha,
            }), encoding="utf-8")
            actual = readiness_dashboard._sha256

            def hash_then_edit(path):
                digest = actual(path)
                model.write_bytes(b"changed = True\n")
                return digest

            with patch.object(readiness_dashboard, "_sha256", side_effect=hash_then_edit) as digest:
                report = audit(root, model)
            self.assertEqual(digest.call_count, 1)
            self.assertEqual(report["model_sha256"], assessed_sha)
            self.assertEqual(report["draft_state"], "MODEL_BOUND_DRAFT_LOADED")

    def test_failed_dashboard_export_has_no_completed_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            report = audit(root)
            original_write = Path.write_text

            def fail_markdown(path, content, *args, **kwargs):
                if path.name == "Nonlinear_Readiness_Audit.md":
                    raise OSError("simulated Markdown write failure")
                return original_write(path, content, *args, **kwargs)

            with patch.object(Path, "write_text", fail_markdown):
                with self.assertRaisesRegex(OSError, "simulated Markdown write failure"):
                    publish_readiness_audit(report, root)

            manifest_path, = root.rglob("CASE_MANIFEST.json")
            manifest = json.loads(manifest_path.read_text())
            self.assertEqual(manifest["solver_status"], "FAILED")
            self.assertEqual(manifest["structural_acceptance"], "NOT_VERIFIED")
            self.assertEqual(list((manifest_path.parent.parent / "02_RESULTS").iterdir()), [])

if __name__ == "__main__":
    unittest.main()
