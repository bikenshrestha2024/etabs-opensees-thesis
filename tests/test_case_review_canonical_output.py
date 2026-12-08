"""V142 output location and response-source tests. No native solver required."""
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from components.inputs.output_contract import inspect_case_manifest
from components.validation import case_review
from components.validation.case_review import collect, export
from OpenSees_Case_Review_V142 import export as compatibility_export


class CaseReviewCanonicalOutputTests(unittest.TestCase):
    def test_plot_keeps_sources_edges_and_position_units_separate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            for run, values in (("first", (1, 2)), ("second", (3, 4))):
                result_dir = root / "03_ESM/RUNS/ULS" / run / "02_RESULTS"
                result_dir.mkdir(parents=True)
                body = "limit_state,story_number,axis,edge,design_drift_ratio,floor_displacement_m\n"
                for story, value in enumerate(values, 1):
                    body += f"ULS,{story},X,1,{value / 1000},{value / 1000}\n"
                    body += f"ULS,{story},X,2,{value / 1000},{value / 1000}\n"
                (result_dir / "Floor_Edge_Drift_X.csv").write_text(body, encoding="utf-8")
            (result_dir / "Deformation_ULS.json").write_text(json.dumps({
                "limit_state": "ULS", "nodes": {"1": [0, 0, -3]},
                "displacements": {"1": [0.005, 0]},
            }), encoding="utf-8")

            report, output = export(root)
            floor_rows = [row for row in report["deflection"] if row.get("position_basis") == "STOREY"]
            self.assertEqual(len(floor_rows), 8)
            self.assertEqual({row["edge"] for row in floor_rows}, {"1", "2"})
            book = load_workbook(output / case_review.WORKBOOK_NAME, read_only=True)
            try:
                headers, *rows = book["Saved deflection"].values
                self.assertEqual([row[headers.index("position_basis")] for row in rows].count("STOREY"), 8)
            finally:
                book.close()

            figure = case_review._review_figure(report)
            drift, _, floor, _, elevation, _ = figure.axes
            self.assertEqual(floor.get_ylabel(), "Storey")
            self.assertEqual(elevation.get_ylabel(), "Elevation (m)")
            self.assertEqual(sorted(tuple(line.get_xdata()) for line in floor.lines),
                             [(1.0, 2.0)] * 2 + [(3.0, 4.0)] * 2)
            drift_lines = [line for line in drift.lines if line.get_label() != "NBC 105 drift limit"]
            self.assertEqual(sorted(tuple(line.get_xdata()) for line in drift_lines),
                             [(0.001, 0.002)] * 2 + [(0.003, 0.004)] * 2)
            self.assertEqual([list(line.get_ydata()) for line in elevation.lines], [[-3.0], [-3.0]])
            self.assertTrue(all(line.get_marker() == "." for line in elevation.lines))
            figure.savefig(output.parent / "04_FIGURES" / case_review.FIGURE_NAME)
            self.assertGreater((output.parent / "04_FIGURES" / case_review.FIGURE_NAME).stat().st_size, 0)

    def test_export_and_nested_selection_publish_fresh_matching_reports(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            saved=root/"03_ESM"/"RUNS"/"ULS"/"X_E0"
            saved.mkdir(parents=True)
            drift=saved/"Drift_Check_ULS_X_E0.csv"
            with drift.open("w",encoding="utf-8",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=[
                    "limit_state","design_drift_ratio","story_number","axis"])
                writer.writeheader()
                writer.writerow({"limit_state":"ULS","design_drift_ratio":"0.01",
                                 "story_number":"1","axis":"X"})
            result=collect(root)
            self.assertEqual(len(result["drift"]),1)
            self.assertEqual(result["drift"][0]["status"],"PASS")
            self.assertEqual(result["deflection"],[])
            self.assertIn("NO_SAVED_LATERAL_DEFLECTION",
                          [x.get("status") for x in result["issues"]])
            profile = root / "Gravity_Profile_ULS_V142.json"
            profile.write_text('{"limit_state":"ULS","gravity_context":{"run_label":"sample"}}', encoding="utf-8")
            legacy = root / "09_SOFTWARE_DIAGNOSTICS/CASE_REVIEW_V142"
            legacy.mkdir(parents=True)
            previous = legacy / "All_Case_Review_V142.json"
            previous.write_bytes(b"previous report")
            first_report, first_output = export(root)
            second_report, second_output = compatibility_export(saved)
            self.assertEqual(first_report, second_report)
            self.assertEqual(len(first_report["preload_profiles"]), 1)
            self.assertEqual(previous.read_bytes(), b"previous report")
            self.assertNotEqual(first_output, second_output)
            parent = root / "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SAVED_CASE_REVIEW"
            source = Path(__file__).resolve().parents[1] / "components/validation/case_review.py"
            for output in (first_output, second_output):
                self.assertEqual(output.parent.parent, parent)
                self.assertEqual(output.name, "02_RESULTS")
                inspected = inspect_case_manifest(output.parent, expected_stage="SOFTWARE_DIAGNOSTICS")
                self.assertTrue(inspected["valid"], inspected["issues"])
                self.assertEqual(inspected["solver_status"], "INCOMPLETE")
                self.assertEqual(inspected["engineering_acceptance"], "NOT_VERIFIED")
                manifest = json.loads((output.parent / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["source_script_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
                report = json.loads((output / "All_Case_Review_V142.json").read_text(encoding="utf-8"))
                book = load_workbook(output / "All_Case_Review_V142.xlsx", read_only=True)
                try:
                    headers, row = book["Saved drift"].values
                    self.assertEqual(dict(zip(headers, row))["demand"], report["drift"][0]["demand"])
                    self.assertIn("Read errors", book.sheetnames)
                finally:
                    book.close()
            self.assertFalse((root/"OpenSees_Analysis_Results").exists())


    def test_corrupt_evidence_is_reported_and_not_plotted(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"Gravity_Profile_ULS_V142.json").write_text(
                '["not-a-gravity-profile"]',encoding="utf-8")
            stage=root/"03_ESM"/"RUNS"/"ULS"/"X"/"case"
            stage.mkdir(parents=True)
            (stage/"Floor_Edge_Drift_ULS.csv").write_text(
                "limit_state,story_number,axis,floor_displacement_m\n"
                "ULS,25,X,0.012\nULS,24,X,NaN\n",encoding="utf-8")
            (stage/"Deformation_ULS.json").write_text(
                json.dumps({"limit_state":"ULS",
                            "nodes":{"1":[0,0,95]},
                            "displacements":{"1":["NaN",0]}}))
            result=collect(root)
            statuses={r.get("status") for r in result["issues"]}
            self.assertIn("INVALID_GRAVITY_PROFILE",statuses)
            self.assertIn("INVALID_FLOOR_EDGE_DRIFT",statuses)
            self.assertIn("INVALID_DEFORMATION_RESULT",statuses)
            self.assertEqual(result["preload_profiles"],[])
            self.assertEqual(result["deflection"],[])

    def test_export_rejects_linked_diagnostics_without_external_writes(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"export"
            outside=Path(td)/"outside"
            root.mkdir()
            outside.mkdir()
            try:
                (root/"09_SOFTWARE_DIAGNOSTICS").symlink_to(
                    outside,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host has no directory symlink support")
            with self.assertRaisesRegex(ValueError,"linked"):
                export(root)
            self.assertEqual(list(outside.iterdir()),[])

    def test_failed_report_preserves_previous_workbook_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            _, output = export(root)
            def report_hashes():
                return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in output.iterdir()}

            original = report_hashes()
            profile = root / "Gravity_Profile_ULS_V142.json"
            profile.write_text('{"limit_state":"ULS","gravity_context":{"factor":NaN}}', encoding="utf-8")
            with self.assertRaises(ValueError):
                export(root)
            self.assertEqual(report_hashes(), original)
            failed = next(path for path in output.parent.parent.iterdir() if path != output.parent)
            inspected = inspect_case_manifest(failed, expected_stage="SOFTWARE_DIAGNOSTICS")
            self.assertTrue(inspected["valid"], inspected["issues"])
            self.assertEqual(inspected["solver_status"], "FAILED")
            self.assertEqual(list((failed / "02_RESULTS").iterdir()), [])

if __name__=="__main__":
    unittest.main()
