"""Model-library Excel export: deterministic, no ETABS/OpenSees runtime required."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("library_excel", ROOT / "components" / "sections" / "library_excel.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class ModelSectionLibraryExcelTests(unittest.TestCase):
    def test_four_gui_tables_and_source_evidence(self):
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl absent in this Python environment")
        fake_tables = [
            ("Section formulations", [{"name": "RC_BEAM", "kind": "BEAM", "description": "UNVERIFIED"}]),
            ("Parameter values and citations", [
                {"family": "RC_BEAM", "parameter": "fy_rebar_mpa", "value": 550.0,
                 "unit": "MPa", "status": "Current editable template value; no project calibration evidence supplied",
                 "source": "https://opensees.github.io/OpenSeesDocumentation/"}
            ]),
            ("Current source parameters", [
                {"family": "Col 1100", "parameter": "E", "value": 33541019.9,
                 "unit": "kN/m2", "status": "CURRENT EXPORTED SOURCE VALUE; no nonlinear calibration"}
            ]),
            ("Validation and limits", [
                {"subsystem": "RC", "evidence": "illustrative", "validation": "NOT CALIBRATED"}
            ]),
        ]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "OpenSees_Complete_Model_Data_V118.json").write_text('{"frames":[]}', encoding="utf-8")
            path = Path(module.export_material_section_library(root, tables=fake_tables))
            self.assertTrue(path.is_file())
            self.assertEqual(path.parent, root / "02_MODEL" / "MATERIAL_SECTION_LIBRARY")
            self.assertIn("OpenSees_Material_Section_Library_", path.name)
            wb = load_workbook(path, read_only=True)
            self.assertEqual(wb.sheetnames, ["00_README_PROVENANCE",
                "Section formulations", "Parameter values and citations",
                "Current source parameters", "Validation and limits"])
            self.assertEqual(wb["Current source parameters"]["C2"].value, 33541019.9)
            self.assertIn("no project calibration", wb["Parameter values and citations"]["E2"].value)
            self.assertEqual(wb["Validation and limits"]["C2"].value, "NOT CALIBRATED")
            sha = module._fingerprint(root / "OpenSees_Complete_Model_Data_V118.json")
            self.assertEqual(wb["00_README_PROVENANCE"]["B5"].value, sha)
            with self.assertRaises(FileExistsError):
                module.export_material_section_library(root, path=path, tables=fake_tables)
            wb.close()

    def test_formula_strings_are_escaped(self):
        self.assertEqual(module._safe_excel_value("=HYPERLINK(\"http://bad\")"), "'=HYPERLINK(\"http://bad\")")
        self.assertEqual(module._safe_excel_value("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(module._safe_excel_value(-0.002), -0.002)
        self.assertEqual(module._safe_excel_value("ordinary label"), "ordinary label")

    def test_nonfinite_parameter_cannot_be_silently_exported_as_blank(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for index, value in enumerate(
                    [float('nan'), float('inf'), -float('inf'), {'modulus': float('nan')}]):
                with self.subTest(value=value):
                    path = root / f'library_{index}.xlsx'
                    with self.assertRaisesRegex(ValueError, '(?i)nonfinite material library value'):
                        module.export_material_section_library(root, path=path, tables=[('source', [{'E': value}])])
                    self.assertFalse(path.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows no-clobber publication')
    def test_windows_publishes_closed_workbook_without_hard_links(self):
        from openpyxl import load_workbook
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / 'library.xlsx'
            with patch.object(module.os, 'link', side_effect=PermissionError('hard links unavailable')):
                module.export_material_section_library(root, path=path, tables=[('source', [{'E': 1.25}])])
            workbook = load_workbook(path, read_only=True)
            try:
                self.assertEqual(workbook['source']['A2'].value, 1.25)
            finally:
                workbook.close()
            self.assertFalse(list(root.glob('.library_*.partial')))

    def test_cannot_export_to_unselected_missing_model(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                module.export_material_section_library(Path(d) / "does-not-exist", tables=[])


    def test_late_competing_writer_is_preserved(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "library.xlsx"
            original_fingerprint = module._fingerprint

            def competing_writer(path):
                if not target.exists():
                    target.write_bytes(b"prior evidence")
                return original_fingerprint(path)

            with patch.object(module, "_fingerprint", side_effect=competing_writer):
                with self.assertRaises(FileExistsError):
                    module.export_material_section_library(root, path=target, tables=[])
            self.assertEqual(target.read_bytes(), b"prior evidence")

    def test_failed_save_removes_incomplete_workbook(self):
        from unittest.mock import patch
        from openpyxl import Workbook

        def broken_save(self, target):
            if isinstance(target, Path):
                target.write_bytes(b"incomplete")
            else:
                target.write(b"incomplete")
            raise OSError("synthetic save failure")

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "library.xlsx"
            with patch.object(Workbook, "save", broken_save):
                with self.assertRaisesRegex(OSError, "synthetic save failure"):
                    module.export_material_section_library(root, path=target, tables=[])
            self.assertFalse(target.exists())

    def test_fingerprint_streams_exact_bytes_and_retains_missing_sentinel(self):
        import hashlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "source.json"
            payload = b'{"frames":[]}' * 2000
            path.write_bytes(payload)
            with patch.object(Path, "read_bytes", side_effect=AssertionError("whole-file allocation")):
                self.assertEqual(module._fingerprint(path), hashlib.sha256(payload).hexdigest())
                self.assertEqual(module._fingerprint(root / "missing.json"), "NOT_PRESENT")

    def test_source_rows_and_digest_share_bytes(self):
        import hashlib
        import json
        import sys
        from types import ModuleType
        from unittest.mock import patch
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "OpenSees_Complete_Model_Data_V118.json"
            config = root / "OpenSees_Complete_Model_Config_V118.json"
            config.write_bytes(b'{"floor_subdivisions":4}')
            built_with = hashlib.sha256(config.read_bytes()).hexdigest()
            raw = json.dumps({"frames": [], "marker": 17, "config_sha256": built_with}).encode()
            source.write_bytes(raw)
            mapping = ModuleType("OpenSees_Mapping_Audit_V125")
            mapping.library = mapping.parameter_sources = mapping.validation_inventory = lambda: []
            def inventory(folder, payload=None):
                data = json.loads(source.read_bytes()) if payload is None else payload
                source.write_bytes(b'{"frames":[],"marker":99}')
                return [{"value": data["marker"]}]
            mapping.source_parameter_inventory = inventory
            with patch.dict(sys.modules, {mapping.__name__: mapping}):
                output = module.export_material_section_library(root)
            wb = load_workbook(output, read_only=True)
            try:
                self.assertEqual(wb["Current source parameters"]["A2"].value, 17)
                self.assertEqual(wb["00_README_PROVENANCE"]["B5"].value, hashlib.sha256(raw).hexdigest())
                self.assertEqual(wb["00_README_PROVENANCE"]["B14"].value, "MODEL_DATA_ROWS_AND_DIGEST_SAME_BYTES")
                self.assertEqual(wb["00_README_PROVENANCE"]["B15"].value, built_with)
                self.assertEqual(wb["00_README_PROVENANCE"]["B16"].value, "MATCH")
            finally:
                wb.close()

    def test_workbook_distinguishes_config_changes_and_missing_evidence(self):
        import hashlib
        import json
        from unittest.mock import patch
        from openpyxl import load_workbook

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = root / "OpenSees_Complete_Model_Data_V118.json"
            config = root / "OpenSees_Complete_Model_Config_V118.json"
            original = b'{"floor_subdivisions":4}'
            current = b'{"floor_subdivisions":8}'
            built_with = hashlib.sha256(original).hexdigest()
            current_hash = hashlib.sha256(current).hexdigest()

            for name, payload, observed, status, recorded in (
                ("changed", {"config_sha256": built_with}, current_hash, "MISMATCH", built_with),
                ("legacy", {}, current_hash, "NOT_VERIFIED", "NOT_RECORDED"),
                ("invalid", {"config_sha256": "unavailable"}, current_hash, "NOT_VERIFIED", "NOT_RECORDED"),
                ("missing", {"config_sha256": built_with}, "NOT_PRESENT", "NOT_VERIFIED", built_with),
            ):
                with self.subTest(name=name):
                    model.write_text(json.dumps(payload), encoding="utf-8")
                    if observed == "NOT_PRESENT":
                        config.unlink(missing_ok=True)
                    else:
                        config.write_bytes(current)
                    with patch.object(module, "library_tables", return_value=[]):
                        path = module.export_material_section_library(root, path=root / f"{name}.xlsx")
                    book = load_workbook(path, read_only=True)
                    try:
                        provenance = book["00_README_PROVENANCE"]
                        self.assertEqual(provenance["B6"].value, observed)
                        self.assertEqual(provenance["B15"].value, recorded)
                        self.assertEqual(provenance["B16"].value, status)
                    finally:
                        book.close()

            model.write_text(json.dumps({"config_sha256": built_with}), encoding="utf-8")
            path = module.export_material_section_library(root, path=root / "supplied.xlsx", tables=[])
            book = load_workbook(path, read_only=True)
            try:
                provenance = book["00_README_PROVENANCE"]
                self.assertEqual(provenance["B14"].value, "CALLER_SUPPLIED_TABLES_NOT_SOURCE_BOUND")
                self.assertEqual(provenance["B15"].value, "NOT_RECORDED")
                self.assertEqual(provenance["B16"].value, "NOT_VERIFIED")
            finally:
                book.close()

    def test_destination_not_visible_while_serializing(self):
        from unittest.mock import patch
        from openpyxl import Workbook, load_workbook
        original = Workbook.save
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "library.xlsx"
            def observe(book, stream):
                self.assertFalse(target.exists())
                return original(book, stream)
            with patch.object(Workbook, "save", observe):
                module.export_material_section_library(root, path=target, tables=[("data", [{"v": 1.25}])])
            wb = load_workbook(target, read_only=True)
            try:
                self.assertEqual(wb["data"]["A2"].value, 1.25)
                self.assertEqual(wb["00_README_PROVENANCE"]["B14"].value, "CALLER_SUPPLIED_TABLES_NOT_SOURCE_BOUND")
            finally:
                wb.close()
            self.assertFalse(list(root.glob(".library_*.partial")))

    def test_parent_link_refused_before_writing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            outside = root / "outside"
            outside.mkdir()
            linked = root / "linked"
            try:
                linked.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory links unavailable")
            with self.assertRaisesRegex(ValueError, "linked path"):
                module.export_material_section_library(root, path=linked / "library.xlsx", tables=[])
            self.assertEqual(list(outside.iterdir()), [])

    def test_competing_destination_during_serialization_preserved(self):
        from unittest.mock import patch
        from openpyxl import Workbook
        original = Workbook.save
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "library.xlsx"
            def compete(book, stream):
                target.write_bytes(b"prior evidence")
                return original(book, stream)
            with patch.object(Workbook, "save", compete):
                with self.assertRaises(FileExistsError):
                    module.export_material_section_library(root, path=target, tables=[])
            self.assertEqual(target.read_bytes(), b"prior evidence")
            self.assertFalse(list(root.glob(".library_*.partial")))

    def test_sheet_names_casefold_and_reserve_provenance(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            names = ["A"*31, "a"*31, "00_readme_provenance"]
            output = module.export_material_section_library(root, tables=[
                (name, [{"v": i}]) for i, name in enumerate(names)])
            wb = load_workbook(output, read_only=True)
            try:
                self.assertEqual(wb.sheetnames, ["00_README_PROVENANCE", "A"*31,
                    "a"*29+"_2", "00_readme_provenance_2"])
                self.assertEqual([wb[name]["A2"].value for name in wb.sheetnames[1:]], [0, 1, 2])
            finally:
                wb.close()


if __name__ == "__main__":
    unittest.main()
