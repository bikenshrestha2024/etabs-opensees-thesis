"""Cross-module modal → Linear TH reference policy identity regression.

Synthetic saved files only: no private EDB, Tk display or OpenSees solver.
[REF docs/source/components/inputs/analysis_autofill.py.md]
"""
import hashlib
import json
import os
import tempfile
import unittest
from functools import wraps
from pathlib import Path
from unittest.mock import patch

from components.inputs.analysis_autofill import _modal_history_periods, matching_modal_reference
from components.inputs.output_contract import create_case_run, record_case_status
from components.model.load_and_diaphragm_audit import modal_builder_digest, modal_numeric_digest


class ModalToHistoryPolicyTests(unittest.TestCase):
    def _fixture(self, root, *, support="PHYSICAL_32", mass="SOURCE_DISTRIBUTED"):
        model_sha=hashlib.sha256(b"source-matched-model").hexdigest()
        folder=root/"04_MODAL"/"RUNS"/"ULS"/"synthetic_case"/"01_RESULTS"
        folder.mkdir(parents=True)
        output=folder/"NBC105_Modal_V111.json"
        output.write_text(json.dumps({
            "model_sha256": model_sha, "limit_state":"ULS",
            "selected_support_case_verification":{
                "status":"MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT",
                "selected_profile": support, "actual_supports": 32 if support=="PHYSICAL_32" else 76,
            },
            "seismic_mass_policy": mass,
            "rows":[{"mode":1,"period_s":2.4,"UX_cumulative_percent":42.0,
                     "UY_cumulative_percent":33.0}],
        }),encoding="utf-8")
        return model_sha,output

    def test_selected_support_and_mass_must_both_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sha,path=self._fixture(root,support="SOURCE_76",mass="STORY_LUMPED_NBC")
            with patch("components.inputs.output_layout.result_roots",return_value=[root/"04_MODAL"]):
                self.assertIsNone(matching_modal_reference(
                    root,"ULS",sha,support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))
                self.assertEqual(path,matching_modal_reference(
                    root,"ULS",sha,support_case="SOURCE_76",
                    seismic_mass_policy="STORY_LUMPED_NBC"))

    def test_support_mismatch_rejected_when_mass_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sha,_=self._fixture(root,support="SOURCE_76",
                                                mass="SOURCE_DISTRIBUTED")
            with patch("components.inputs.output_layout.result_roots",return_value=[root/"04_MODAL"]):
                self.assertIsNone(matching_modal_reference(
                    root,"ULS",sha,support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))

    def test_mass_mismatch_rejected_when_support_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sha,_=self._fixture(root,support="PHYSICAL_32",
                                                mass="STORY_LUMPED_NBC")
            with patch("components.inputs.output_layout.result_roots",return_value=[root/"04_MODAL"]):
                self.assertIsNone(matching_modal_reference(
                    root,"ULS",sha,support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))

    def test_missing_policy_metadata_is_not_trusted_as_matching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sha,path=self._fixture(root)
            payload=json.loads(path.read_text())
            payload.pop("selected_support_case_verification")
            path.write_text(json.dumps(payload))
            with patch("components.inputs.output_layout.result_roots",return_value=[root/"04_MODAL"]):
                self.assertIsNone(matching_modal_reference(
                    root,"ULS",sha,support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))

    def test_wrong_limit_state_or_model_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sha,_=self._fixture(root)
            with patch("components.inputs.output_layout.result_roots",return_value=[root/"04_MODAL"]):
                self.assertIsNone(matching_modal_reference(
                    root,"SLS",sha,support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))
                self.assertIsNone(matching_modal_reference(
                    root,"ULS","wrong-model",support_case="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED"))

    def test_canonical_mrsm_cache_requires_all_modal_bindings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_sha = "a" * 64
            config_sha = "b" * 64
            numeric_sha = "c" * 64
            run = create_case_run(root, "MRSM", "SEISMIC_SOURCE", state="ULS")
            record_case_status(run, "COMPLETED_SOLVER_ONLY")
            cache = run / "02_RESULTS" / "Modal_Reference" / "ULS" / "SEISMIC_SOURCE"
            cache.mkdir(parents=True)
            result = cache / "NBC105_Modal_V111.json"
            payload = {
                "model_sha256": model_sha,
                "model_config_sha256": config_sha,
                "modal_numeric_sha256": numeric_sha,
                "limit_state": "ULS",
                "gravity_profile": "SEISMIC_SOURCE",
                "seismic_mass_policy": "SOURCE_DISTRIBUTED",
                "selected_support_case_verification": {
                    "status": "MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT",
                    "selected_profile": "PHYSICAL_32",
                },
                "modal_model_basis_audit": {"case_stiffness_basis": "LEGACY_GROSS_SHELL"},
                "rows": [{"mode": 1, "period_s": 2.4}],
            }
            binding = dict(support_case="PHYSICAL_32", seismic_mass_policy="SOURCE_DISTRIBUTED",
                           config_sha=config_sha, stiffness_basis="LEGACY_GROSS_SHELL",
                           compatible_fingerprints={numeric_sha})
            result.write_text(json.dumps(payload))
            self.assertEqual(matching_modal_reference(root, "ULS", model_sha, **binding), result)
            for field, changed in (
                ("model_config_sha256", "d" * 64),
                ("modal_numeric_sha256", "e" * 64),
                ("modal_builder_sha256", "f" * 64),
                ("gravity_profile", "GRAVITY_1.0D_1.0L"),
                ("modal_model_basis_audit", {"case_stiffness_basis": "ETABS_ELASTIC_COMPARISON"}),
            ):
                with self.subTest(field=field):
                    result.write_text(json.dumps({**payload, field: changed}))
                    self.assertIsNone(matching_modal_reference(root, "ULS", model_sha, **binding))
            result.write_text(json.dumps(payload))
            record_case_status(run, "FAILED")
            self.assertIsNone(matching_modal_reference(root, "ULS", model_sha, **binding))

    def test_newer_review_snapshot_cannot_shadow_owned_modal_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_sha, result = self._fixture(root)
            snapshot = root / "04_MODAL" / "06_REVIEW" / "NBC105_Modal_V111.json"
            snapshot.parent.mkdir()
            snapshot.write_bytes(result.read_bytes())
            os.utime(snapshot, ns=(result.stat().st_atime_ns, result.stat().st_mtime_ns + 1_000_000))
            self.assertEqual(matching_modal_reference(root, "ULS", model_sha), result)

    def test_modal_runtime_digest_ignores_line_endings_but_detects_code_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lf, crlf = root / "lf", root / "crlf"
            files = (
                "model/assembly.py", "gravity/solver_stack.py", "sections/definitions.py",
                "modal/analysis.py", "model/analysis_basis.py",
            )
            for relative in files:
                for folder, eol in ((lf, b"\n"), (crlf, b"\r\n")):
                    path = folder / "components" / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(eol.join((b"def solve():", b"    return 1", b"")))
            self.assertNotEqual(modal_numeric_digest(lf), modal_numeric_digest(crlf))
            self.assertEqual(modal_numeric_digest(lf, source_line_ending=b'\n'),
                             modal_numeric_digest(crlf, source_line_ending=b'\n'))
            self.assertEqual(modal_numeric_digest(lf, source_line_ending=b'\r\n'),
                             modal_numeric_digest(crlf))
            source = crlf / "components/model/assembly.py"
            namespace = {}
            exec(compile(source.read_bytes(), str(source), "exec"), namespace)
            builder = namespace["solve"]

            @wraps(builder)
            def timed_builder():
                return builder()

            self.assertEqual(modal_builder_digest(timed_builder),
                             modal_numeric_digest(crlf, source_line_ending=b'\n'))
            (crlf / "components" / "modal" / "analysis.py").write_bytes(b"def solve():\r\n    return 2\r\n")
            self.assertNotEqual(modal_numeric_digest(lf, source_line_ending=b'\n'),
                                modal_numeric_digest(crlf, source_line_ending=b'\n'))
            self.assertNotEqual(modal_numeric_digest(lf, source_line_ending=b'\r\n'),
                                modal_numeric_digest(crlf))

    def test_directional_mass_crossings_and_damping_range_use_saved_modes(self):
        payload = {"rows": [
            {"mode": 3, "period_s": 0.2, "UX_cumulative_percent": 95, "UY_cumulative_percent": 91},
            {"mode": 1, "period_s": 2.4, "UX_cumulative_percent": 42, "UY_cumulative_percent": 49},
            {"mode": 2, "period_s": 0.4, "UX_cumulative_percent": 90, "UY_cumulative_percent": 72},
        ]}
        self.assertEqual(_modal_history_periods(payload, "2", []),
                         {"tnx": "0.4", "tny": "0.2", "p1": "2.4", "p2": "0.4"})
        self.assertEqual(_modal_history_periods(payload, "4", []), {"tnx": "0.4", "tny": "0.2"})


if __name__=="__main__":
    unittest.main()
