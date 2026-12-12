"""Synthetic >Excel-row-limit slab path test (limit reduced in test).

No ETABS/OpenSees solver, source EDB or private workbook required.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class MeshExcelPagingTests(unittest.TestCase):
    def test_node_load_paths_are_paged_without_losing_rows(self):
        from openpyxl import Workbook
        from components.gravity.load_path_formulas import add_formula_audit

        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            cells=[]
            for i in range(7):
                cells.append({
                    "category":"FLOOR","object":str(i+1),"area":4.,
                    "nodes":[1,2,3,4],
                    "properties":{"thickness":0.15,"weight":25.}})
            data={"frames":[],"shells":cells,
                  "nodes":{str(i):[float(i),0.,3.] for i in (1,2,3,4)}}
            cfg={"floor_subdivisions":4,
                 "gravity_factors":{"Self Weight":1.0},
                 "mass_factors":{"Self Weight":1.0}}
            (folder/"OpenSees_Load_Conversion_Audit.json").write_text(
                json.dumps({"etabs_load_pattern_self_weight_multipliers":[
                    {"pattern":"Self Weight","multiplier":1.0}]}))
            wb=Workbook()
            # max_row scans every existing cell in a normal worksheet.
            # Paging must not trigger that scan once per appended node.
            from openpyxl.worksheet.worksheet import Worksheet
            max_row=Worksheet.max_row.fget
            scans=[]
            def measured_max_row(sheet):
                if sheet.title.startswith('Loaded node path'):
                    scans.append(sheet.title)
                return max_row(sheet)
            # Seven source cells produce 7 surface records and 28 node rows.
            # Force a test-only smaller limit (9 rows including header).
            with patch("openpyxl.xml.constants.MAX_ROW",9), patch.object(
                    Worksheet,'max_row',property(measured_max_row)):
                add_formula_audit(wb,folder,data=data,cfg=cfg)
            self.assertLessEqual(len(scans),12,
                                 'Node append must use O(1) paging, not repeated full-sheet scans')
            pages=[s for s in wb.worksheets if
                   s.title=="Loaded node path" or (s.title.startswith("Loaded node path ") and
                   s.title.removeprefix("Loaded node path ").isdecimal())]
            self.assertEqual(len(pages),4)
            self.assertEqual([x.max_row for x in pages],[9,9,9,5])
            self.assertEqual(sum(x.max_row-1 for x in pages),28)
            recorded=[row for sh in pages for row in sh.iter_rows(
                min_row=2,values_only=True)]
            self.assertEqual(len(recorded),28)
            self.assertEqual(
                [x.value for x in wb["Loaded node path index"]["B"][1:]],
                [8,8,8,4])
            for entry in recorded:
                self.assertTrue(str(entry[7]).startswith(
                    "='Surface load formulas'!L"))
            target=folder/"roundtrip.xlsx"
            wb.save(target)
            from openpyxl import load_workbook
            reopened=load_workbook(target,read_only=True)
            self.assertEqual(
                sum(reopened[x.title].max_row-1 for x in pages),28)
            reopened.close()


    def test_repeated_node_metadata_preserves_all_rows_and_refreshes_geometry(self):
        """[REF docs/source/components/gravity/load_path_formulas.py.md]"""
        import sys
        import types
        from openpyxl import Workbook
        from components.gravity.load_path_formulas import add_formula_audit

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            properties = {"thickness": .15, "weight": 25.}
            floor_tags = [1, "2", 3, "4"]
            data = {
                "nodes": {1: [1., 0., 3.], "1": [99., 0., 3.],
                          "2": [2., 0., 3.], "3": [3., 0., 3.], "4": [4., 0., 3.]},
                "frames": [
                    {"object": "B1", "category": "BEAM", "nodes": [1, 2],
                     "properties": {"A": .2, "weight": 25.}, "length": 1.},
                    {"object": "B2", "category": "BEAM", "nodes": [1, 2],
                     "properties": {"A": .2, "weight": 25.}, "length": 1.},
                    {"object": "C1", "category": "COLUMN", "nodes": [1, 4],
                     "properties": {"A": .2, "weight": 25.}, "length": 1.},
                    {"object": "D1", "category": "BRACE", "nodes": [3, 4],
                     "properties": {"A": .2, "weight": 25.}, "length": 1.}],
                "shells": [
                    {"object": str(i), "category": "FLOOR", "nodes": tags,
                     "area": 4., "properties": properties}
                    for i, tags in [(1, floor_tags), (2, ["1", 2, "3", 4])]]
            }
            data["shells"].append({"object": "W", "category": "SHEAR WALL",
                                   "nodes": [1, 3], "properties": properties})
            patterns = ("Dead", "Live", "Self Weight")
            cfg = {"gravity_factors": {"Dead": 1., "Live": .3, "Self Weight": 1.},
                   "mass_factors": {"Dead": 1., "Live": .3, "Self Weight": 1.}}
            (folder / "OpenSees_Load_Conversion_Audit.json").write_text(
                json.dumps({"applied_area_loads": [
                    {"object": obj, "pattern": p, "value": 4.,
                     "direction_code": 10} for obj in ("1", "2") for p in patterns[:2]],
                    "etabs_load_pattern_self_weight_multipliers": [
                        {"pattern": "Self Weight", "multiplier": 1.}]}),
                encoding="utf-8")
            stub = types.ModuleType("OpenSees_Mapping_Audit_V125")
            stub.parameter_sources = lambda: []
            stub.source_parameter_inventory = lambda *_: []
            for offset in (0., 10.):
                data["nodes"][1][0] = 1. + offset
                wb = Workbook()
                with patch.dict(sys.modules, {"OpenSees_Mapping_Audit_V125": stub}):
                    add_formula_audit(wb, folder, data=data, cfg=cfg)
                expected = []
                row = 1
                for cell in data["shells"][:2]:
                    for pattern in patterns:
                        row += 1
                        for node in cell["nodes"]:
                            xyz = data["nodes"].get(int(node), data["nodes"].get(str(node)))
                            beams = [100001, 100002] if int(node) in (1, 2) else []
                            wall = [100007] if int(node) in (1, 3) else []
                            column = [100003] if int(node) in (1, 4) else []
                            brace = [100004] if int(node) in (3, 4) else []
                            role = " + ".join(name for name, values in
                                              (("beam", beams), ("wall", wall),
                                               ("column", column), ("brace", brace)) if values)
                            expected.append((cell["object"], pattern, row, node, *xyz,
                                f"='Surface load formulas'!L{row}", ",".join(map(str, beams)),
                                ",".join(map(str, wall)), role or "slab-only joint",
                                ",".join(map(str, column)), ",".join(map(str, brace))))
                actual = list(wb["Loaded node path"].iter_rows(min_row=2, values_only=True))
                # Empty strings are retained in the in-memory workbook.
                self.assertEqual(actual, expected)
                self.assertEqual(wb["Surface load formulas"]["G3"].value, 1.)
                self.assertEqual(wb["Surface seismic preload"]["G3"].value, .3)
                self.assertEqual(wb["Surface load formulas"]["H3"].value, .3)
                self.assertEqual(wb["Surface load formulas"]["R3"].value, 100005)
                self.assertEqual(wb["Surface seismic preload"]["R6"].value, 100006)


if __name__=="__main__":
    unittest.main()
