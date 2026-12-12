"""ESM combined export and GUI safety (synthetic files, no ETABS/solver)."""
import ast
import json
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from components.equivalent_static.organized_exports import build_combined_esm_export
from components.validation.etabs_direct_api import validate_mapping

ROOT = Path(__file__).resolve().parents[1]


class ESMCombinedExportTests(unittest.TestCase):
    def _make_case(self, root):
        filename="NBC105_ESM_Calculation_ULS_X+_E0_V111.json"
        payload={
            "response_case":"ULS_X+_E0","limit_state":"ULS",
            "period_s":1.98128089,"zoning_factor_Z":0.35,
            "soil_type":"C","period_exponent_k":1.7406,
            "site_subsoil_status":"NOT VERIFIED",
            "total_seismic_weight_kN":210000,
            "base_shear_kN":25659.046,
            "total_floor_force_kN":25659.046,
            "code_eligible":False,
            "esm_eligibility":"High-rise ULS comparison only",
            "period_selection":{"empirical_Aw_X_m2":"2.07317452"},
            "stories":[{"story_name":"1F","story_number":1,"height_m":3.8,
                        "seismic_weight_kN":9000,
                        "lateral_force_kN":200,"master_node_tag":1001}]
        }
        (root/filename).write_text(json.dumps(payload),encoding="utf-8")
        (root/"NBC105_ESM_Storey_Forces_ULS_X+_E0_V111.csv").write_text(
            "story_number,story_name,floor_force_kN\n1,1F,200\n",encoding="utf-8")
        (root/"OpenSees_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py").write_text(
            "# Synthetic runner; DO NOT EXECUTE\n",encoding="utf-8")
        etabs=root/"ETABS_Linked_ESM"
        etabs.mkdir()
        (etabs/"original_20261112_ETABS_LINKED_ESM.provenance.json").write_text(
            '{"source_edb":"C:/original.edb","assumptions_verified":false}',
            encoding="utf-8")
        return root/filename

    def test_review_workbook_styles_match_legacy_xml(self):
        from io import BytesIO
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from components.equivalent_static.organized_exports import _style_review_workbook

        def make():
            wb = Workbook()
            sheet = wb.active
            sheet.title = "Storey Forces"
            sheet.append(["case", "storey", "force", "weight", "note"])
            for i in range(100):
                sheet.append(["ULS_X_E0", i, (i - 50)*.123456789012345,
                              None if i % 3 else 1.23456789012345,
                              "a"*100 if i == 80 else ""])
            wb.create_sheet("No data").append(["No matching saved data; no results inferred"])
            return wb

        original, revised = make(), make()
        try:
            for sheet in original:
                sheet.freeze_panes = "A2"
                sheet.auto_filter.ref = sheet.dimensions
                for cell in sheet[1]:
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill("solid", fgColor="203A5F")
                for column in sheet.columns:
                    first = column[0]
                    max_width = max((len(str(c.value)) if c.value is not None else 0
                                     for c in column), default=12)
                    sheet.column_dimensions[first.column_letter].width = min(72, max(15, max_width + 2))
                for row in sheet.iter_rows():
                    for cell in row:
                        cell.alignment = Alignment(vertical="top", wrap_text=False)
            _style_review_workbook(revised)
            self.assertEqual(list(original.active.values), list(revised.active.values))
            a, b = BytesIO(), BytesIO()
            original.save(a)
            revised.save(b)
            with ZipFile(a) as za, ZipFile(b) as zb:
                names = [n for n in za.namelist() if n.startswith("xl/")]
                self.assertEqual(names, [n for n in zb.namelist() if n.startswith("xl/")])
                for name in names:
                    self.assertEqual(za.read(name), zb.read(name), name)
        finally:
            original.close()
            revised.close()

    def test_copy_only_separated_modules_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=self._make_case(root)
            original=source.read_bytes()
            for sign in ("+","-"):
                (root/f"NBC105_ESM_Force_Profile_ULS_X+_E{sign}_V111.png").write_bytes(b"same plot")
            result=build_combined_esm_export(root)
            self.assertEqual(source.read_bytes(),original)
            self.assertEqual(result["cases"],1)
            self.assertTrue(Path(result["folder"]).is_relative_to(root / "03_ESM" / "REVIEW_SNAPSHOTS"))
            self.assertEqual(result["solver_batch_status"], "NOT_RUN")
            index=json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
            self.assertEqual(index["acceptance"],
                             "COMPARISON_ONLY_NOT_NATIVE_ETABS_OR_NBC_CERTIFICATION")
            self.assertFalse(index["original_outputs_modified"])
            self.assertEqual(index["duplicate_source_entries"],1)
            categories={r["module"] for r in index["files"]}
            self.assertIn("ETABS_Linked_Equivalent_Static",categories)
            self.assertIn("OpenSees_Direct_Equivalent_Static",categories)
            self.assertTrue(any("/JSON/" in r["snapshot_path"] for r in index["files"]))
            self.assertTrue(any("/CSV/" in r["snapshot_path"] for r in index["files"]))
            from openpyxl import load_workbook
            wb=load_workbook(result["workbook"],read_only=True,data_only=True)
            try:
                self.assertIn("Case Summary",wb.sheetnames)
                self.assertIn("Storey Forces",wb.sheetnames)
                self.assertIn("Validation Gates",wb.sheetnames)
                self.assertIn("Solver Batch Status",wb.sheetnames)
                self.assertIn("REQUIRES",str(tuple(wb["Validation Gates"].values)))
            finally:
                wb.close()
            with ZipFile(result["zip"]) as archive:
                self.assertTrue(all(row["snapshot_path"] in archive.namelist()
                                    for row in index["files"]))
                report_name="ESM_Combined_Inspection.json"
                structured=json.loads(archive.read(report_name))
                self.assertEqual(archive.read(report_name),Path(result["json"]).read_bytes())
                self.assertEqual(len(structured["cases"]),1)
                self.assertEqual(structured["solver_batch"]["status"],"NOT_RUN")

    def test_combined_workbook_uses_the_archived_calculation_when_source_is_saved(self):
        from openpyxl import load_workbook
        from components.equivalent_static import organized_exports

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._make_case(root)
            updated = json.loads(source.read_text(encoding="utf-8"))
            updated["period_s"] = 2.25
            updated["stories"][0]["lateral_force_kN"] = 235
            original_batch_status = organized_exports._latest_batch_status

            def save_during_export(*args):
                result = original_batch_status(*args)
                source.write_text(json.dumps(updated), encoding="utf-8")
                return result

            with patch.object(organized_exports, "_latest_batch_status",
                              side_effect=save_during_export):
                result = build_combined_esm_export(root)

            manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["summary_input_basis"], "SHA256_VERIFIED_SNAPSHOT")
            entry, = [row for row in manifest["files"] if Path(row["source_path"]) == source]
            with ZipFile(result["zip"]) as archive:
                archived = archive.read(entry["snapshot_path"])
                self.assertEqual(hashlib.sha256(archived).hexdigest(), entry["sha256"])
                calculation = json.loads(archived)
                self.assertEqual(calculation, updated)
                workbook = load_workbook(BytesIO(archive.read(manifest["combined_workbook"])),
                                         read_only=True, data_only=True)
                try:
                    headings, row = workbook["Case Summary"].values
                    self.assertEqual(row[headings.index("Period T1 (s)")], calculation["period_s"])
                    headings, row = workbook["Storey Forces"].values
                    self.assertEqual(row[headings.index("Fi (kN)")],
                                     calculation["stories"][0]["lateral_force_kN"])
                finally:
                    workbook.close()
            self.assertTrue(build_combined_esm_export(root)["reused"])

    def test_failed_zip_write_preserves_prior_review_and_leaves_no_partial_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calculation = self._make_case(root)
            original = build_combined_esm_export(root)
            snapshot = Path(original["folder"])
            archive = Path(original["zip"])
            locator = snapshot.parent / "LATEST_ESM_COMBINED_EXPORT.txt"
            previous_locator = locator.read_bytes()
            previous_archive = archive.read_bytes()
            calculation.write_bytes(calculation.read_bytes() + b"\n")
            write = ZipFile.write

            def fail_archive_write(bundle, *args, **kwargs):
                if Path(bundle.filename).name.startswith("ESM_Combined_Inspection_"):
                    raise OSError("simulated ZIP write failure")
                return write(bundle, *args, **kwargs)

            with patch.object(ZipFile, "write", fail_archive_write):
                with self.assertRaisesRegex(OSError, "simulated ZIP write failure"):
                    build_combined_esm_export(root)

            self.assertEqual(set(snapshot.parent.iterdir()), {snapshot, locator})
            self.assertEqual(list(archive.parent.iterdir()), [archive])
            self.assertEqual(locator.read_bytes(), previous_locator)
            self.assertEqual(archive.read_bytes(), previous_archive)
            retried = build_combined_esm_export(root)
            self.assertNotEqual(retried["zip"], original["zip"])
            self.assertTrue(Path(retried["workbook"]).is_file())

    def test_combined_zip_integrity_failure_leaves_no_published_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_case(root)
            with patch.object(ZipFile, "testzip", return_value="ESM_Combined_Inspection.xlsx"):
                with self.assertRaisesRegex(OSError, "CRC"):
                    build_combined_esm_export(root)
            stage = root / "03_ESM"
            self.assertEqual(list((stage / "REVIEW_SNAPSHOTS").iterdir()), [])
            self.assertEqual(list((stage / "07_EXPORT_ZIP").iterdir()), [])

    def test_running_batch_not_misreported_as_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_case(root)
            status_dir = root / "ESM_Runner_Status" / "20261114_110851"
            status_dir.mkdir(parents=True)
            (status_dir / "CASE_STATUS.json").write_text(json.dumps([
                {"case":"OpenSees_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py",
                 "status":"RUNNING","return_code":None}]))
            result = build_combined_esm_export(root)
            self.assertEqual(result["solver_batch_status"], "PARTIAL_OR_FAILED")
            metadata = json.loads(Path(result["manifest"]).read_text())
            self.assertEqual(metadata["snapshot_status"], "PARTIAL_OR_UNVERIFIED")

    def test_exact_solver_identity_required_for_complete_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_case(root)
            run_name = "OpenSees_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py"
            status_dir = root / "ESM_Runner_Status" / "20261114_110851"
            status_dir.mkdir(parents=True)
            path = status_dir / "CASE_STATUS.json"
            def export_with(rows):
                path.write_text(json.dumps(rows), encoding="utf-8")
                return build_combined_esm_export(root)
            success = {"case": run_name, "status": "SUCCESS",
                       "runner_path": str(root/run_name),
                       "runner_sha256": hashlib.sha256(
                           (root/run_name).read_bytes()).hexdigest(),
                       "return_code": 0, "elapsed_s": 140.0}
            result = export_with([success])
            self.assertEqual(result["solver_batch_status"], "COMPLETE_SOLVER_ONLY")
            result = export_with([success, success])
            self.assertEqual(result["solver_batch_status"], "PARTIAL_OR_FAILED")
            manifest = json.loads(Path(result["manifest"]).read_text())
            self.assertEqual(manifest["solver_batch"]["duplicate_cases"], [run_name])
            result = export_with([{"case": "OTHER_CASE.py", "status": "SUCCESS",
                                   "return_code": 0}])
            self.assertEqual(result["solver_batch_status"], "PARTIAL_OR_FAILED")
            manifest = json.loads(Path(result["manifest"]).read_text())
            self.assertEqual(manifest["solver_batch"]["missing_cases"], [run_name])
            self.assertEqual(manifest["solver_batch"]["unexpected_cases"], ["OTHER_CASE.py"])

    def test_stale_success_cannot_cover_missing_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_case(root)
            second = "OpenSees_NBC105_ESM_Load_And_Static_Analysis_ULS_Y+_E0_V111.py"
            (root / second).write_text("# Synthetic", encoding="utf-8")
            status_dir = root / "ESM_Runner_Status" / "20261114_110851"
            status_dir.mkdir(parents=True)
            first = "OpenSees_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py"
            (status_dir / "CASE_STATUS.json").write_text(json.dumps([
                {"case": first, "status": "SUCCESS", "return_code": 0,
                 "runner_path": str(root/first),
                 "runner_sha256": hashlib.sha256((root/first).read_bytes()).hexdigest()}
            ]), encoding="utf-8")
            result = build_combined_esm_export(root)
            self.assertEqual(result["solver_batch_status"], "PARTIAL_OR_FAILED")
            overview = json.loads(Path(result["manifest"]).read_text())
            self.assertEqual(overview["solver_batch"]["missing_cases"], [second])

    def test_no_input_case_does_not_invent_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"NBC105_ESM_Storey_Forces_ULS_X+_E0_V111.csv").write_text(
                "story,force\n1,0\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"no calculation JSON"):
                build_combined_esm_export(root)

    def test_bad_json_is_reported_as_invalid_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"NBC105_ESM_Calculation_ULS_X+_E0_V111.json"
            file.write_text("[]",encoding="utf-8")
            result=build_combined_esm_export(root)
            from openpyxl import load_workbook
            wb=load_workbook(result["workbook"],read_only=True,data_only=True)
            try:
                rows=list(wb["Case Summary"].values)
                self.assertIn("INVALID SOURCE",str(rows))
                self.assertNotIn("VERIFIED NATIVE ETABS",str(rows))
            finally:
                wb.close()


class ESMGuiSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code=(ROOT/"components/equivalent_static/calculation_and_gui.py").read_text(
            encoding="utf-8")
        ast.parse(cls.code)

    def test_actions_grouped_and_export_visible(self):
        for text in ("ETABS comparison","Wall / period sources",
                     "Plots, reports and files","Export combined Excel + ZIP",
                     "Stop running batch","REVIEW_SNAPSHOTS"):
            if text == "REVIEW_SNAPSHOTS":
                # Canonical path literal is in the single shared source of truth,
                # not repeated in each stage exporter.
                self.assertIn(text, (ROOT/"components/inputs/output_layout.py").read_text())
                self.assertIn("review_snapshots_for",
                              (ROOT/"components/equivalent_static/organized_exports.py").read_text())
            else:
                self.assertIn(text,self.code)
        self.assertNotIn("for button in footer.winfo_children():button.pack_forget()",self.code)

    def test_color_coded_status_and_cancel(self):
        for state in ('"RUNNING"','"FINISHED"','"BLOCKED"','"CANCELLED"','"EXPORTED"'):
            self.assertIn(state,self.code)
        self.assertIn("PROCESS ONLY",self.code)
        self.assertIn("self._esm_cancel_requested",self.code)

    def test_shared_log_has_independent_scroll_actions(self):
        source=(ROOT/"components/ui/plot_utilities.py").read_text(encoding="utf-8")
        self.assertIn("Scroll to start",source)
        self.assertIn("Scroll to latest",source)
        self.assertIn("orient='vertical',command=text.yview",source)
        self.assertIn("orient='horizontal',command=text.xview",source)
        self.assertIn("current.winfo_class() in ('Text','Treeview','Listbox')",source)

    def test_wrong_json_type_explained(self):
        with self.assertRaisesRegex(ValueError,"not an ETABS case-and-story mapping"):
            validate_mapping([{"source_edb":"C:/source.EDB"}])


class ESMBothAxesArchiveTests(unittest.TestCase):
    def test_archive_starts_only_after_both_axes_complete(self):
        from unittest.mock import Mock
        from components.equivalent_static.calculation_and_gui import ESMGui

        for y_complete in (True, False):
            with self.subTest(y_complete=y_complete):
                gui = object.__new__(ESMGui)
                gui.esm_module = Mock()
                gui.esm_module.get.return_value = "OpenSees Direct Equivalent Static"
                gui.direction = Mock()
                gui.direction.get.side_effect = lambda: gui.direction.value
                gui.direction.set.side_effect = lambda value: setattr(gui.direction, "value", value)
                gui.direction.value = "Both X/Y"
                gui.rayleigh_tx = Mock()
                gui.rayleigh_ty = Mock()
                gui.rayleigh_tx.get.return_value = "1.66"
                gui.rayleigh_ty.get.return_value = "2.38"
                gui.awx = Mock()
                gui.awy = Mock()
                gui.awx.get.return_value = "2.07"
                gui.awy.get.return_value = "2.20"
                gui._apply_reviewed_wall_policy = Mock()
                gui.run_button = Mock()
                gui.status = Mock()
                events = []

                def calculate_axis(*, announce):
                    self.assertFalse(announce)
                    axis = gui.direction.get()
                    events.append(axis)
                    gui.last_runners = [f"{axis}.py"]
                    return axis == "X" or y_complete

                gui._calculate_axis = calculate_axis
                gui._auto_bundle_seismic_review = lambda: events.append(tuple(gui.last_runners))
                gui._calculate()
                self.assertEqual(gui.direction.get(), "Both X/Y")
                if y_complete:
                    self.assertEqual(events, ["X", "Y", ("X.py", "Y.py")])
                else:
                    self.assertEqual(events, ["X", "Y"])
                    self.assertEqual(gui.last_runners, [])
                    gui.run_button.configure.assert_called_with(state="disabled")


if __name__=="__main__":
    unittest.main()
