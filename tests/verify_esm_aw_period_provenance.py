"""Regression checks for NBC 105 ESM area/workbook/period provenance.

No ETABS COM or native OpenSees solver required. Synthetic data only.
"""
import json
import math
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from components.inputs.project_workbooks import source_workbooks, _wall_aw_from_patches
from components.equivalent_static.calculation_and_gui import ESMGui, resolve_esm_state_periods


class Value:
    def __init__(self, value=""):
        self.value = value
    def get(self):
        return self.value
    def set(self, value):
        self.value = value


class ESMProvenanceTests(unittest.TestCase):
    def _workbook(self, path, edb):
        wb = Workbook()
        ws = wb.active
        ws.title = "SCALING SUMMARY"
        ws["B4"] = edb
        ws["B14"] = 3.6779
        ws["B15"] = 0.8019
        ws["C14"] = 1.2
        ws["C15"] = 2.1
        wb.save(path)

    def test_scaling_summary_one_bounded_read_preserves_coordinates(self):
        from unittest.mock import patch
        from openpyxl import load_workbook
        from components.inputs.project_workbooks import _scaling_summary
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "summary.xlsx"
            wb = Workbook()
            ws = wb.active
            ws["B4"] = "synthetic.edb"
            ws["A7"] = "Direction"
            ws["E7"] = "Target Base Shear (kN)"
            ws["A8"] = "Y"
            ws["E8"] = 2000
            ws["A9"] = "X"
            ws["E9"] = 1000
            ws["A16"] = "X"
            ws["B16"] = 2.0
            ws["C16"] = 1.8
            ws["A48"] = "Y"
            ws["B48"] = 3.0
            ws["C48"] = 1.9
            ws["A49"] = "Y"
            ws["B49"] = 999
            ws["C49"] = 999
            wb.save(path)
            wb.close()
            expected = ("synthetic.edb", {
                "reference_base_shear_Y": (2000, "E8"),
                "reference_base_shear_X": (1000, "E9"),
                "awx": (2, "B16"), "workbook_adopted_tx": (1.8, "C16"),
                "awy": (3, "B48"), "workbook_adopted_ty": (1.9, "C48"),
            })
            for read_only in (True, False):
                with self.subTest(read_only=read_only):
                    book = load_workbook(path, read_only=read_only, data_only=True)
                    try:
                        sheet = book.active
                        with patch.object(sheet, "iter_rows", wraps=sheet.iter_rows) as scan:
                            self.assertEqual(_scaling_summary(sheet), expected)
                            scan.assert_called_once_with(
                                min_row=1, max_row=48, min_col=1, max_col=10)
                    finally:
                        book.close()

    def test_scaling_summary_single_read_legacy_and_empty(self):
        from openpyxl import load_workbook
        from components.inputs.project_workbooks import _scaling_summary
        with tempfile.TemporaryDirectory() as td:
            for legacy in (False, True):
                with self.subTest(legacy=legacy):
                    path = Path(td) / "summary.xlsx"
                    book = Workbook()
                    if legacy:
                        sheet = book.active
                        sheet["B5"] = "legacy.edb"
                        sheet["B14"] = 2.5
                        sheet["C14"] = 1.5
                        sheet["B15"] = 3.5
                        sheet["C15"] = 1.7
                    book.save(path)
                    book.close()
                    book = load_workbook(path, read_only=True, data_only=True)
                    try:
                        expected = ("legacy.edb", {
                            "awx": (2.5, "B14"), "workbook_adopted_tx": (1.5, "C14"),
                            "awy": (3.5, "B15"), "workbook_adopted_ty": (1.7, "C15"),
                        }) if legacy else ("", {})
                        self.assertEqual(_scaling_summary(book.active), expected)
                    finally:
                        book.close()

    def test_shifted_scaling_summary_uses_labelled_rows(self):
        from components.inputs.project_workbooks import import_project_inputs
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            edb=r"D:\\Thesis\\NBC Ultimate\\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB"
            (folder/"OpenSees_Element_Connectivity.json").write_text(
                json.dumps({"source_edb":edb}),encoding="utf-8")
            from openpyxl import Workbook
            wb=Workbook();ws=wb.active;ws.title="SCALING SUMMARY"
            ws["A5"]="Source EDB";ws["B5"]=edb
            ws["B15"]="Aw (m²)";ws["C15"]="Adopted T1 (s)"
            ws["A16"]="X";ws["B16"]=1.9582936288;ws["C16"]=2.0385674001
            ws["A17"]="Y";ws["B17"]=2.2030803324;ws["C17"]=1.9219797767
            source=folder/"shifted.xlsx";wb.save(source)
            chosen=source_workbooks(folder,folder,"ULS")
            self.assertEqual(chosen[1],source)
            data=import_project_inputs(folder,folder,"ULS")
            for key,value in {"awx":1.9582936288,"awy":2.2030803324,
                              "workbook_adopted_tx":2.0385674001,
                              "workbook_adopted_ty":1.9219797767}.items():
                self.assertAlmostEqual(data["values"][key],value)
            self.assertEqual(next(x["cell"] for x in data["audit"]
                                  if x["field"]=="awy"),"B17")

    def test_directional_target_base_shear_uses_header_and_axis(self):
        from unittest.mock import patch
        from components.inputs.project_workbooks import import_project_inputs
        for header,axes in ((6,("X","Y")),(7,("X","Y")),(7,("Y","X"))):
            with self.subTest(header=header,axes=axes), tempfile.TemporaryDirectory() as td:
                folder=Path(td)
                book=folder/"scaling.xlsx"
                wb=Workbook()
                ws=wb.active
                ws.title="SCALING SUMMARY"
                ws["A5"]="Source EDB"
                ws["B5"]="synthetic.EDB"
                ws.cell(header,1,"Direction")
                ws.cell(header,3,"RS Base Shear")
                ws.cell(header,5,"Target Base Shear")
                expected={}
                for row,axis in enumerate(axes,header+1):
                    target={"X":1000.,"Y":2000.}[axis]
                    ws.cell(row,1,axis)
                    ws.cell(row,3,target+123.)
                    ws.cell(row,5,target)
                    expected["reference_base_shear_"+axis]=(target,f"E{row}")
                ws["A15"]="Direction";ws["B15"]="Aw (m²)";ws["C15"]="Adopted T1 (s)"
                ws["A16"]="X";ws["B16"]=2.;ws["C16"]=1.8
                ws["A17"]="Y";ws["B17"]=3.;ws["C17"]=1.9
                wb.save(book);wb.close()
                with patch("components.inputs.project_workbooks.source_workbooks",
                           return_value=[None,book]):
                    result=import_project_inputs(folder,folder,"ULS")
                for field,(value,cell) in expected.items():
                    self.assertEqual(result["values"][field],value)
                    self.assertEqual(next(a["cell"] for a in result["audit"]
                                          if a["field"]==field),cell)

    def test_unlabelled_or_duplicate_target_base_shears_are_not_guessed(self):
        from components.inputs.project_workbooks import _scaling_summary
        for header in (False,True):
            with self.subTest(header=header):
                wb=Workbook()
                ws=wb.active
                if header:
                    ws["A6"]="Direction";ws["E6"]="Target Base Shear"
                    ws["A7"]="X";ws["A8"]="X"
                ws["E7"]=1000.;ws["E8"]=2000.
                _,fields=_scaling_summary(ws)
                self.assertNotIn("reference_base_shear_X",fields)
                self.assertNotIn("reference_base_shear_Y",fields)
                wb.close()

    def test_wrong_copy_source_identity_blocks_shifted_aw(self):
        from components.inputs.project_workbooks import import_project_inputs
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            selected=r"D:\\Thesis\\NBC Ultimate\\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS - Copy.EDB"
            original=r"D:\\Thesis\\NBC Ultimate\\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB"
            (folder/"OpenSees_Element_Connectivity.json").write_text(
                json.dumps({"source_edb":selected}),encoding="utf-8")
            from openpyxl import Workbook
            wb=Workbook();ws=wb.active;ws.title="SCALING SUMMARY"
            ws["A5"]="Source EDB";ws["B5"]=original
            ws["B15"]="Aw (m²)";ws["C15"]="Adopted T1 (s)"
            ws["A16"]="X";ws["B16"]=1.9583;ws["C16"]=2.0385
            ws["A17"]="Y";ws["B17"]=2.2031;ws["C17"]=1.922
            wb.save(folder/"unmatched.xlsx")
            self.assertIsNone(source_workbooks(folder,folder,"ULS")[1])
            data=import_project_inputs(folder,folder,"ULS")
            self.assertNotIn("awx",data["values"])
            self.assertNotIn("awy",data["values"])

    def test_calculator_scaling_tab_cannot_bypass_edb_identity(self):
        from components.inputs.project_workbooks import import_project_inputs
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            selected=r"D:\\Models\\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS - Copy.EDB"
            original=r"D:\\Models\\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS.EDB"
            (folder/"OpenSees_Element_Connectivity.json").write_text(
                json.dumps({"source_edb":selected}),encoding="utf-8")
            from openpyxl import Workbook
            wb=Workbook();wb.active.title="NBC Calculator"
            wb.active["B9"]="C";wb.active["B10"]=.35;wb.active["B11"]=1
            ws=wb.create_sheet("SCALING SUMMARY")
            ws["A5"]="Source EDB";ws["B5"]=original
            ws["A16"]="X";ws["B16"]=4.3;ws["C16"]=2.1
            ws["A17"]="Y";ws["B17"]=3.8;ws["C17"]=2.2
            wb.save(folder/"calculator_with_wrong_scaling.xlsx")
            data=import_project_inputs(folder,folder,"ULS")
            self.assertNotIn("awx",data["values"])
            self.assertNotIn("awy",data["values"])
            self.assertEqual(data["values"].get("soil"),"C")

    def test_windows_edb_identity_selects_correct_scaling_workbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            edb = r"D:\Thesis\3 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB"
            (folder/"OpenSees_Element_Connectivity.json").write_text(
                json.dumps({"source_edb": edb}), encoding="utf-8")
            incorrect = folder/"other.xlsx"
            correct = folder/"correct.xlsx"
            self._workbook(incorrect, r"D:\Thesis\3 - BELT TRUSS, DIFFERENT.EDB")
            self._workbook(correct, edb)
            selected = source_workbooks(folder,folder,"ULS")[1]
            self.assertEqual(selected,correct)

    def test_wrong_floor_default_workbook_is_not_silently_selected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = r"D:\Thesis\3 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB"
            (folder/"OpenSees_Element_Connectivity.json").write_text(
                json.dumps({"source_edb": source}), encoding="utf-8")
            wrong = folder/"SERVICE LOAD  - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS_NBC105_RS_Scaling_2.xlsx"
            self._workbook(wrong, r"D:\Thesis\5 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB")
            self.assertIsNone(source_workbooks(folder,folder,"SLS")[1])

    def test_unverified_workbook_period_does_not_replace_rayleigh_by_default(self):
        gui=object.__new__(ESMGui)
        gui.awx=Value("3.6779")
        gui.awy=Value("0.8019")
        gui.period_factor=Value("1.25")
        gui.rayleigh_tx=Value("")
        gui.rayleigh_ty=Value("")
        gui.excel_tx=Value("1.2 s")
        gui.excel_ty=Value("2.1 s")
        gui.use_workbook_periods=Value(False)
        gui.period_sources={}
        gui.project_input_audit={"values":{"awx":3.6779, "awy":0.8019,
                                            "workbook_adopted_tx":1.2,
                                            "workbook_adopted_ty":2.1}}
        with self.assertRaisesRegex(ValueError,"Rayleigh"):
            gui._adopted_axis_period("X",95)

    def test_reference_rejected_if_aw_changed_after_workbook_import(self):
        gui=object.__new__(ESMGui)
        gui.awx=Value("4.0")
        gui.awy=Value("0.8019")
        gui.period_factor=Value("1.25")
        gui.rayleigh_tx=Value("")
        gui.rayleigh_ty=Value("")
        gui.excel_tx=Value("1.2 s")
        gui.excel_ty=Value("2.1 s")
        gui.use_workbook_periods=Value(True)
        gui.period_sources={}
        gui.project_input_audit={"values":{"awx":3.6779,"awy":0.8019,
                                            "workbook_adopted_tx":1.2,
                                            "workbook_adopted_ty":2.1}}
        with self.assertRaisesRegex(ValueError,"Aw"):
            gui._adopted_axis_period("X",95)

    def test_partial_height_wall_opening_does_not_overstate_aw(self):
        walls=[
            ("X",0.,.3,0.,2.,0.,1.5),
            ("X",0.,.3,0.,1.,1.5,3.),
            ("Y",5.,.2,0.,2.,0.,3.),
        ]
        with self.assertRaisesRegex(ValueError,"footprint changes"):
            _wall_aw_from_patches(95.,0.,3.,walls)

    def test_vertically_meshed_wall_preserves_consistent_aw(self):
        walls=[
            ("X",0.,.3,0.,2.,0.,1.5),
            ("X",0.,.3,0.,1.,1.5,3.),
            ("X",0.,.3,1.,2.,1.5,3.),
            ("Y",5.,.2,0.,2.,0.,3.),
        ]
        area,segments=_wall_aw_from_patches(95.,0.,3.,walls)
        expected_x=.3*2.*(.2+(2./95.)**2)
        self.assertAlmostEqual(area["X"],expected_x)
        self.assertEqual(len(segments),2)

    def test_uls_sls_periods_are_not_shared(self):
        periods=resolve_esm_state_periods(
            height_m=95,aw_by_axis={"X":3.6779,"Y":0.8019},
            factor=1.25,states=("ULS","SLS"),
            rayleigh_by_state={"ULS":{"X":1.0,"Y":2.4},
                               "SLS":{"X":2.2,"Y":3.3}})
        self.assertAlmostEqual(periods["ULS"]["X"],1.0)
        self.assertAlmostEqual(periods["SLS"]["X"],min(
            2.2,1.25*0.075*95**0.75/math.sqrt(3.6779)))
        self.assertNotEqual(periods["ULS"]["X"],periods["SLS"]["X"])

    def test_combined_state_missing_sls_rayleigh_is_blocked(self):
        with self.assertRaisesRegex(ValueError,"SLS"):
            resolve_esm_state_periods(
                height_m=95,aw_by_axis={"X":3.6779,"Y":0.8019},
                factor=1.25,states=("ULS","SLS"),
                rayleigh_by_state={"ULS":{"X":1.5,"Y":2.4}, "SLS":{}})



    def test_calculator_role_not_overwritten_by_scaling_book(self):
        from unittest.mock import patch
        from components.inputs.project_workbooks import import_project_inputs
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            calculator=root/'calculator.xlsx'
            scaling=root/'scaling.xlsx'
            for path, soil, z in ((calculator,'C',.35),(scaling,'D',.25)):
                wb=Workbook()
                ws=wb.active
                ws.title='NBC Calculator'
                ws['B9']=soil
                ws['B10']=z
                ws['B11']=1
                ws['B15']=True
                summary=wb.create_sheet('SCALING SUMMARY')
                summary['B14']=2.0
                summary['B15']=3.0
                wb.save(path)
                wb.close()
            with patch('components.inputs.project_workbooks.source_workbooks',
                       return_value=[calculator,scaling]):
                result=import_project_inputs(root,root,'ULS')
            self.assertEqual(result['values']['soil'],'C')
            self.assertEqual(result['values']['Z'],.35)
            self.assertEqual(result['values']['awx'],2.0)
            self.assertNotIn('period_factor',result['values'])
            self.assertEqual([row['source'] for row in result['audit']
                              if row['field']=='Z'],[str(calculator)])

    def test_combined_workbook_read_once_for_both_roles(self):
        from unittest.mock import patch
        from openpyxl import load_workbook
        from components.inputs.project_workbooks import import_project_inputs
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/'combined.xlsx'
            wb=Workbook()
            ws=wb.active
            ws.title='NBC Calculator'
            ws['B9']='C'
            ws['B10']=.35
            ws['B11']=1
            summary=wb.create_sheet('SCALING SUMMARY')
            summary['B14']=2.
            summary['B15']=3.
            wb.save(source)
            wb.close()
            with patch('components.inputs.project_workbooks.source_workbooks',
                       return_value=[source,source]), \
                 patch('openpyxl.load_workbook',wraps=load_workbook) as load:
                result=import_project_inputs(root,root,'ULS')
            load.assert_called_once_with(source,data_only=True,read_only=True)
            self.assertEqual(result['values']['awx'],2.)
            self.assertEqual(result['values']['soil'],'C')
            self.assertEqual(sum(row['field']=='Z' for row in result['audit']),1)


def test_synthetic_combined_workbook_benchmark(tmp_path):
    """Compare actual importer code with two roles pointing at one XLSX.

    [REF docs/source/components/inputs/project_workbooks.py.md]
    """
    import os
    import platform
    import statistics
    import subprocess
    import time
    import tracemalloc
    from unittest.mock import patch
    import pytest
    from components.inputs import project_workbooks as current

    if os.environ.get("RUN_NBC_SYNC_BENCHMARK") != "1":
        pytest.skip("Opt-in synthetic importer benchmark")
    baseline = "ab1503960231f232465db389072288b570b621f9"
    repo = Path(__file__).resolve().parents[1]
    raw = subprocess.check_output(
        ["git", "show", baseline + ":components/inputs/project_workbooks.py"],
        cwd=repo)
    namespace = {"__name__": "_nbc_input_baseline", "__file__": current.__file__}
    exec(compile(raw, "baseline/project_workbooks.py", "exec"), namespace)
    source = tmp_path / "combined.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "NBC Calculator"
    ws["B9"] = "C"
    ws["B10"] = .35
    ws["B11"] = 1
    ws["B15"] = 1.25
    summary = wb.create_sheet("SCALING SUMMARY")
    summary["B14"] = 2.0
    summary["B15"] = 3.0
    summary["C14"] = 1.8
    summary["C15"] = 1.9
    # A realistic extra table is present but is not part of the
    # bounded cell reads; this is not a native workbook benchmark.
    table = wb.create_sheet("Synthetic table")
    for i in range(1000):
        table.append([i, i + 1, i + 2, i + 3])
    wb.save(source)
    wb.close()
    roles = [source, source]
    namespace["source_workbooks"] = lambda *a, **kw: roles
    methods = {"before": namespace["import_project_inputs"],
               "after": current.import_project_inputs}

    def normalize(result):
        # Previous duplicate reads produced repeated identical audit rows.
        # Retain exact order of first occurrences.
        audit = []
        for row in result["audit"]:
            if row not in audit:
                audit.append(row)
        return {**result, "audit": audit}

    with patch.object(current, "source_workbooks", return_value=roles):
        reference = methods["before"](tmp_path, tmp_path, "ULS")
        candidate = methods["after"](tmp_path, tmp_path, "ULS")
        assert normalize(reference) == candidate
        assert candidate["values"]["awx"] == 2.0
        assert candidate["values"]["Z"] == .35
        assert len(reference["audit"]) > len(candidate["audit"])
        elapsed = {"before": [], "after": []}
        for i in range(7):
            for label in (("before", "after") if i % 2 == 0 else ("after", "before")):
                start = time.perf_counter()
                result = methods[label](tmp_path, tmp_path, "ULS")
                elapsed[label].append(time.perf_counter() - start)
                assert normalize(result) == candidate
        peaks = {}
        for label, method in methods.items():
            tracemalloc.start()
            try:
                result = method(tmp_path, tmp_path, "ULS")
                peaks[label] = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            assert normalize(result) == candidate

    medians = {label: statistics.median(values) for label, values in elapsed.items()}
    print("NBC_SYNC_BENCHMARK=" + json.dumps({
        "baseline": baseline,
        "candidate": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                             cwd=repo, text=True).strip(),
        "scope": "actual importer after source role selection; synthetic XLSX",
        "python": platform.python_version(), "platform": platform.platform(),
        "repetitions": 7, "median_seconds": medians,
        "python_allocation_peak_bytes": peaks,
        "before_audit_rows": len(reference["audit"]),
        "after_audit_rows": len(candidate["audit"]),
        "speedup_ratio": medians["before"] / medians["after"],
        "normalized_outputs_equal": True,
        "native_engineering_verification": "NOT_VERIFIED",
    }, sort_keys=True))


if __name__=="__main__":
    unittest.main(verbosity=2)
