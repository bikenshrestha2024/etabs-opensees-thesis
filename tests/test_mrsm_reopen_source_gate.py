"""Saved MRSM run must match selected source, state and actual numeric files.

Synthetic temporary inputs only; no ETABS native EDB, OpenSees execution,
private model files or source workbook contents.
"""
import ast
import hashlib
import inspect
import textwrap
import json
import tempfile
import unittest
from pathlib import Path

from components.inputs.output_contract import RUN_SUBFOLDERS, SCHEMA
from components.shared.case_status import CaseLedger
import components.response_spectrum.model_analysis as mrsm

IDS = [state + " " + axis + "_" + ecc
       for state in ("ULS",) for axis in ("X", "Y")
       for ecc in ("E0", "Eplus", "Eminus")]


def selected_fields():
    return {
        "limit_state": "ULS", "soil": "C", "Z": "0.35", "I": "1.0",
        "rmu": "3.5", "omegau": "1.4", "omegas": "1.2",
        "T1_X": "1.9", "T1_Y": "2.0", "nmodes": "40",
        "damping": "0.05", "support_case": "PHYSICAL_32",
        "seismic_mass_policy": "SOURCE_DISTRIBUTED",
        "gravity_profile": "AS_CONFIGURED"
    }


def numeric_cases(model_sha):
    return {
        axis + "_" + ecc: {
            "axis": axis, "limit_state": "ULS", "model_sha256": model_sha,
            "support_case": "PHYSICAL_32",
            "seismic_mass_policy": "SOURCE_DISTRIBUTED",
            "support_case_evidence": {
                "selected_profile": "PHYSICAL_32", "actual_supports": 32,
            },
            "unscaled_modal_base_shear_kN": 100.,
            "reference_ESM_base_shear_kN": 120.,
            "force_scale": 1.2, "scaled_modal_base_shear_kN": 120.,
            "mass_participation_percent": 95.,
            "status": "ANALYSIS COMPLETE / DESIGN COMBINATIONS REQUIRE REVIEW",
            "stories": [{
                "story_number": 1, "height_m": 3.8,
                "design_displacement_m": .01,
                "scaled_story_shear_kN": 120.,
                "design_drift_ratio": .01,
            }]
        }
        for axis in ("X", "Y") for ecc in ("E0", "Eplus", "Eminus")
    }


def build_synthetic_workspace(tmp, *, compact=False):
    parent = Path(tmp)
    source = parent / "source"
    source.mkdir()
    model_file = source / "OpenSees_Complete_Model_Data_V118.json"
    model_file.write_text('{"nodes": {}, "model": "A"}', encoding="utf-8")
    model_sha = hashlib.sha256(model_file.read_bytes()).hexdigest()
    stage = parent / "analysis" / "05_MRSM"
    stage.mkdir(parents=True)
    state_root = stage / "RUNS" / "ULS"
    run = (state_root / "20261206T134444Z_a0123456" if compact
           else state_root / "MRSM_AS_CONFIGURED" / "synthetic_run_001")
    for sub in RUN_SUBFOLDERS:
        (run / sub).mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": SCHEMA, "stage": "05_MRSM", "state": "ULS",
        "case_id": "MRSM_AS_CONFIGURED", "run_id": run.name,
        "units": "kN-m-s", "model_sha256": model_sha,
        "source_edb_sha256": None,
        "solver_status": "COMPLETED_SOLVER_ONLY",
        "structural_acceptance": "NOT_VERIFIED",
        "files": [], "subfolders": list(RUN_SUBFOLDERS),
    }
    if compact:
        manifest["run_layout"] = "STATE_RUN"
    (run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    (run / "02_RESULTS" / "MRSM_Results_V132.json").write_text(
        json.dumps(numeric_cases(model_sha)), encoding="utf-8"
    )
    (run / "06_REVIEW" / "SAVED_CASE_COMPLETENESS.json").write_text(
        json.dumps({
            "status": "COMPLETE_SAVED_CASES_ONLY", "model_sha256": model_sha,
            "case_count": 6,
        }), encoding="utf-8"
    )
    return source, stage, run, model_sha


class MRSMReopenSourceGateTests(unittest.TestCase):
    def test_compact_saved_batch_is_validated_at_its_exact_state_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp, compact=True)
            fields = selected_fields()
            ledger = CaseLedger(
                stage / "MRSM_Batch_Status_V151.json", IDS,
                provenance={"model_sha256": digest, "state": "ULS",
                            "input_sha256": mrsm.mrsm_input_signature(fields), "run_dir": str(run)})
            for case in IDS:
                ledger.set(case, "COMPLETED", "Synthetic solver-only result")
            checked = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(checked["numerical_cases_verified"], 6, checked)
    def test_mixed_structural_systems_stop_before_solver_output(self):
        fields = dict(selected_fields(), structural_system_rows={"X": 9, "Y": 19})
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "unused-source"
            output = Path(tmp) / "results"
            with self.assertRaisesRegex(ValueError, r"5\.3\.4.*different.*X.*Y"):
                mrsm.run_model_spectrum(source, fields, output)
            self.assertFalse(output.exists())

    def test_equal_structural_system_rows_validate_scalar_factors_and_bind_identity(self):
        fields = selected_fields()
        legacy = mrsm.mrsm_input_signature(fields)
        self.assertEqual(legacy, "7383eac731aad09fd6031084dc08ec1c0f2bb39eeb169c86d979414410e3cd6d")
        declared = dict(fields, structural_system_rows={"X": 19, "Y": 19})
        self.assertNotEqual(mrsm.mrsm_input_signature(declared), legacy)
        with self.assertRaisesRegex(ValueError, r"Table 5-2.*row 19.*rmu"):
            mrsm.mrsm_input_signature(dict(declared, rmu="4.0"))

    def test_structural_system_declaration_requires_two_exact_table_rows(self):
        for rows in (None, {"X": 19}, {"X": 19, "Y": 99}, {"X": True, "Y": 19}):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "Table 5-2"):
                mrsm.mrsm_input_signature(dict(selected_fields(), structural_system_rows=rows))

    def test_saved_numeric_readback_does_not_block_tk_launch_thread(self):
        """Reviewing potentially large MRSM JSON is worker work, not Tk init."""
        syntax = ast.parse(textwrap.dedent(inspect.getsource(mrsm.launch)))
        root = syntax.body[0]
        parents = {}
        for node in ast.walk(root):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        calls = [node for node in ast.walk(root)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name)
                 and node.func.id == "review_saved_mrsm_batch"]
        self.assertTrue(calls, "MRSM saved-source status must be checked")
        synchronous = []
        for call in calls:
            cursor = parents[call]
            while cursor is not root and not isinstance(
                    cursor, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cursor = parents[cursor]
            if cursor is root:
                synchronous.append(call.lineno)
        self.assertEqual(synchronous, [],
                         "Saved numeric report parsing must not block Tk initialization")

    def test_legacy_completed_rows_are_not_current_numeric_completions(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            status = stage / "MRSM_Batch_Status_V151.json"
            status.write_text(json.dumps({
                "cases": [{"case": case, "status": "COMPLETED"} for case in IDS]
            }), encoding="utf-8")
            result = mrsm.review_saved_mrsm_batch(stage, source, selected_fields())
            self.assertEqual(result["status"], "LEGACY_UNVERIFIED")
            self.assertEqual(result["numerical_cases_verified"], 0)
            self.assertEqual(result["reported_completed"], 6)

    def test_matching_source_and_saved_numeric_reopens_six_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            ledger = CaseLedger(
                stage / "MRSM_Batch_Status_V151.json", IDS,
                provenance={
                    "model_sha256": digest,
                    "state": "ULS",
                    "input_sha256": mrsm.mrsm_input_signature(fields),
                }
            )
            ledger.set_provenance(run_dir=str(run))
            for case in IDS:
                ledger.set(case, "COMPLETED", "Synthetic solver-only result")
            result = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(result["status"],
                             "SAVED_NUMERICALLY_COMPLETE_SOURCE_MATCHED")
            self.assertEqual(result["numerical_cases_verified"], 6)
            self.assertEqual(result["reported_completed"], 6)
            self.assertEqual(result["engineering_acceptance"], "NOT_VERIFIED")

    def test_mixed_structural_system_declaration_cannot_reuse_scalar_saved_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            ledger = CaseLedger(
                stage / "MRSM_Batch_Status_V151.json", IDS,
                provenance={"model_sha256": digest, "state": "ULS",
                            "input_sha256": mrsm.mrsm_input_signature(fields), "run_dir": str(run)})
            for case in IDS:
                ledger.set(case, "COMPLETED", "Synthetic solver-only result")
            declared = dict(fields, structural_system_rows={"X": 9, "Y": 19})
            result = mrsm.review_saved_mrsm_batch(stage, source, declared)
            self.assertEqual(result["reported_completed"], 6)
            self.assertEqual(result["numerical_cases_verified"], 0)
            self.assertIn("5.3.4", result["reason"])

    def test_saved_results_must_carry_the_declared_system_rows_in_every_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            declaration = {"X": 19, "Y": 19}
            fields = dict(selected_fields(), structural_system_rows=declaration)
            ledger = CaseLedger(
                stage / "MRSM_Batch_Status_V151.json", IDS,
                provenance={"model_sha256": digest, "state": "ULS",
                            "input_sha256": mrsm.mrsm_input_signature(fields), "run_dir": str(run)})
            for case in IDS:
                ledger.set(case, "COMPLETED", "Synthetic solver-only result")
            result_file = run / "02_RESULTS" / "MRSM_Results_V132.json"
            rows = numeric_cases(digest)
            for case in rows.values():
                case["structural_system_rows"] = declaration
            result_file.write_text(json.dumps(rows), encoding="utf-8")
            self.assertEqual(mrsm.review_saved_mrsm_batch(stage, source, fields)["numerical_cases_verified"], 6)

            for invalid in ({"X": 9, "Y": 19}, {"X": 19.0, "Y": 19}, None):
                with self.subTest(rows=invalid):
                    rows["Y_Eplus"]["structural_system_rows"] = invalid
                    result_file.write_text(json.dumps(rows), encoding="utf-8")
                    result = mrsm.review_saved_mrsm_batch(stage, source, fields)
                    self.assertEqual(result["numerical_cases_verified"], 0)
                    self.assertIn("structural system", result["reason"])

    def test_changed_model_or_input_or_state_cannot_reuse_saved_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            ledger = CaseLedger(stage / "MRSM_Batch_Status_V151.json", IDS,
                                provenance={
                                    "model_sha256": digest, "state": "ULS",
                                    "input_sha256": mrsm.mrsm_input_signature(fields),
                                    "run_dir": str(run)
                                })
            for case in IDS:ledger.set(case, "COMPLETED", "Stored result")
            model_file = source / "OpenSees_Complete_Model_Data_V118.json"
            model_file.write_text('{"nodes": {}, "model": "B"}', encoding="utf-8")
            mismatch = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(mismatch["status"], "SOURCE_OR_INPUT_MISMATCH")
            self.assertEqual(mismatch["numerical_cases_verified"], 0)
            model_file.write_text('{"nodes": {}, "model": "A"}', encoding="utf-8")
            altered = dict(fields, support_case="SOURCE_76")
            mismatch = mrsm.review_saved_mrsm_batch(stage, source, altered)
            self.assertEqual(mismatch["status"], "SOURCE_OR_INPUT_MISMATCH")
            altered = dict(fields, limit_state="SLS")
            mismatch = mrsm.review_saved_mrsm_batch(stage, source, altered)
            self.assertEqual(mismatch["status"], "SOURCE_OR_INPUT_MISMATCH")

    def test_missing_numeric_response_or_run_manifest_does_not_certify(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            ledger = CaseLedger(stage / "MRSM_Batch_Status_V151.json", IDS,
                                provenance={
                                    "model_sha256": digest, "state": "ULS",
                                    "input_sha256": mrsm.mrsm_input_signature(fields),
                                    "run_dir": str(run)})
            for case in IDS:ledger.set(case, "COMPLETED", "Stored result")
            (run / "02_RESULTS" / "MRSM_Results_V132.json").unlink()
            result = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(result["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(result["numerical_cases_verified"], 0)
            (run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").unlink()
            result = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(result["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(result["numerical_cases_verified"], 0)

    def test_saved_numeric_case_must_match_executed_support_and_mass_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            ledger = CaseLedger(
                stage / "MRSM_Batch_Status_V151.json", IDS,
                provenance={
                    "model_sha256": digest, "state": "ULS",
                    "input_sha256": mrsm.mrsm_input_signature(fields),
                    "run_dir": str(run),
                })
            for case in IDS:
                ledger.set(case, "COMPLETED", "Stored process-only row")
            result_file = run / "02_RESULTS" / "MRSM_Results_V132.json"
            rows = numeric_cases(digest)
            rows["Y_Eplus"]["support_case"] = "SOURCE_76"
            result_file.write_text(json.dumps(rows), encoding="utf-8")
            wrong_support = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(wrong_support["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(wrong_support["numerical_cases_verified"], 0)

            rows = numeric_cases(digest)
            rows["Y_Eplus"]["seismic_mass_policy"] = "STORY_LUMPED_NBC"
            result_file.write_text(json.dumps(rows), encoding="utf-8")
            wrong_mass = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(wrong_mass["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(wrong_mass["numerical_cases_verified"], 0)

            rows = numeric_cases(digest)
            rows["Y_Eplus"]["support_case_evidence"]["selected_profile"] = "SOURCE_76"
            result_file.write_text(json.dumps(rows), encoding="utf-8")
            wrong_runtime = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(wrong_runtime["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(wrong_runtime["numerical_cases_verified"], 0)

    def test_foreign_run_dir_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, stage, run, digest = build_synthetic_workspace(tmp)
            fields = selected_fields()
            foreign = Path(tmp) / "other" / "05_MRSM" / "RUNS" / "ULS" / "MRSM_AS_CONFIGURED" / run.name
            foreign.parent.mkdir(parents=True)
            ledger = CaseLedger(stage / "MRSM_Batch_Status_V151.json", IDS,
                                provenance={"model_sha256": digest, "state": "ULS",
                                "input_sha256": mrsm.mrsm_input_signature(fields),
                                "run_dir": str(foreign)})
            for case in IDS:ledger.set(case, "COMPLETED", "Stored result")
            result = mrsm.review_saved_mrsm_batch(stage, source, fields)
            self.assertEqual(result["status"], "NUMERIC_EVIDENCE_INCOMPLETE")
            self.assertEqual(result["numerical_cases_verified"], 0)


if __name__ == "__main__":
    unittest.main()
