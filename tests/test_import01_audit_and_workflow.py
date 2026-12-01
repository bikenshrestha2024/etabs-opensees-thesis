"""Module 01 import review regression: no ETABS, no native OpenSees."""
import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]

class ImportOneTests(unittest.TestCase):
    def test_locked_excel_uses_unique_sibling_and_returns_actual_path(self):
        p=ROOT/"components/sections/mapping_audit.py"
        source=p.read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("except PermissionError as exc:",source)
        self.assertIn("_OPEN_WORKBOOK_",source)
        self.assertIn("wb.save(alternate)",source)
        self.assertIn("path=alternate",source)
        self.assertIn("return path",source)

    def test_mapping_styles_match_original_internal_workbook_xml(self):
        from io import BytesIO
        from zipfile import ZipFile
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from components.sections.mapping_audit import _style_mapping_sheet

        def make():
            book = Workbook()
            ws = book.active
            ws.append(['Tag', 'Coordinate', 'Flag', 'Note'])
            for i in range(120):
                ws.append([i, -i*.123456789012345, bool(i % 2),
                           'a'*80 if i == 100 else None if i % 3 else 'Note'])
            ws.freeze_panes = 'B2'
            ws.auto_filter.ref = ws.dimensions
            return book

        old, new = make(), make()
        ws = old.active
        for c in ws[1]:
            c.font = Font(bold=True, color='FFFFFF')
            c.fill = PatternFill('solid', fgColor='17365D')
        for column in ws.columns:
            ws.column_dimensions[column[0].column_letter].width = min(
                55, max(17, max(len(str(c.value or '')) for c in list(column)[:80])+2))
            for c in column:
                c.alignment = Alignment(vertical='top')
                c.number_format = '0.000000' if isinstance(c.value, float) else 'General'
        _style_mapping_sheet(new.active)
        self.assertEqual(list(old.active.values), list(new.active.values))
        a, b = BytesIO(), BytesIO()
        old.save(a)
        new.save(b)
        old.close()
        new.close()
        with ZipFile(a) as original, ZipFile(b) as optimized:
            members = [n for n in original.namelist() if n.startswith('xl/')]
            self.assertEqual(members, [n for n in optimized.namelist() if n.startswith('xl/')])
            for name in members:
                self.assertEqual(original.read(name), optimized.read(name), name)

    def test_workflow_detects_nested_result_but_does_not_claim_pass(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location(
            "standalone_workflow",ROOT/"OpenSees_Workflow_V144.py")
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            run=root/"OpenSees_Analysis_Results"/"ULS_25F"/"Modal_ULS"
            run.mkdir(parents=True)
            (run/"NBC105_Modal_V111.json").write_text(
                json.dumps({"status":"failed"}),encoding="utf-8")
            records=module.workflow_status(root)
            self.assertEqual(len(records),9)
            self.assertIn("CANDIDATE",records[3][0])
            self.assertIn("NOT checked",records[3][1])
            self.assertIn("NO FILE",records[5][0])
            self.assertIn("absence does not prove",records[5][1])
            self.assertIn("01_MAIN_GUI.py",str(module.STEPS))
            self.assertIn("16_NONLINEAR_REVIEWED_MODEL.py",str(module.STEPS))

if __name__=="__main__":
    unittest.main()
