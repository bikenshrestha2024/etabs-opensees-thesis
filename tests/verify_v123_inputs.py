"""Workbook mapping must not manufacture modal/Rayleigh results."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from openpyxl import Workbook

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from OpenSees_Project_Inputs_V123 import CALCULATOR, import_project_inputs


class InputMappingTests(unittest.TestCase):
    def test_formula_blanks_and_ambiguous_periods_are_not_modal_results(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests',prefix='input_fixture_') as tmp:
            root=Path(tmp);books=root/'Project_Input_Workbooks';books.mkdir()
            wb=Workbook();ws=wb.active;ws.title='NBC Calculator'
            for cell,value in {'B9':'C','B10':.35,'B11':1,'B12':'=1+2.5','B15':1.25,'B16':2.0,'B17':1.9,'E10':'RC Shear wall — Dual System'}.items():ws[cell]=value
            factors=wb.create_sheet('NBC Parameters');factors.append(['unused'])
            for cell,value in {'A34':'RC Shear wall — Dual System','B34':3.5,'C34':1.4,'D34':1.2}.items():factors[cell]=value
            wb.save(books/CALCULATOR)
            # Explicit source selection prevents external project fallbacks.
            (root/'NBC105_Workbook_Source.json').write_text(json.dumps({'workbooks':[str(books/CALCULATOR)]}),encoding='utf-8')
            result=import_project_inputs(root,root)
            self.assertEqual(result['values']['rmu'],3.5)
            self.assertEqual(result['values']['soil'],'C')
            self.assertNotIn('rayleigh_tx',result['values'])
            self.assertNotIn('etabs_tx',result['values'])
            self.assertTrue(any('B16/B17' in note for note in result['notes']))
            row=next(row for row in result['audit'] if row['field']=='rmu')
            self.assertEqual((row['sheet'],row['cell']),('NBC Parameters','B34'))

    def test_new_story_ledger_includes_interfloor_weights(self):
        # Guard against returning to the old diaphragm-slave-only accounting.
        text=(ROOT/'components/model/assembly.py').read_text(encoding='utf-8')
        self.assertIn('story_ledger_mass_error_percent',text)
        self.assertIn('for node,vec in values.items()',text)
        self.assertIn('fixed-base masses excluded',text)

    def test_thesis_selection_replaces_wall_only_values_and_preserves_cell_evidence(self):
        from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_ROW

        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            books=root/'Project_Input_Workbooks'
            books.mkdir()
            path=books/CALCULATOR
            wb=Workbook()
            calc=wb.active
            calc.title='NBC Calculator'
            calc['E10']='RC Shear wall'
            factors=wb.create_sheet('NBC Parameters')
            for cell,value in {'A24':'RC Shear wall','B24':3,'C24':1.3,'D24':1.15}.items():
                factors[cell]=value
            wb.save(path)
            wb.close()
            (root/'NBC105_Workbook_Source.json').write_text(
                json.dumps({'workbooks':[str(path)]}),encoding='utf-8')
            before=path.read_bytes()
            data=import_project_inputs(root,root,structural_system_row=RC_DUAL_SHEAR_WALL_ROW)
            v=data['values']
            self.assertEqual((v['rmu'],v['omegau'],v['omegas']),(3.5,1.4,1.2))
            self.assertEqual((v['workbook_rmu'],v['workbook_omegau'],v['workbook_omegas']),(3,1.3,1.15))
            self.assertEqual(v['structural_system_rows'],{'X':19,'Y':19})
            self.assertEqual(v['structural_system_basis']['Rs'],1)
            self.assertEqual(next(row for row in data['audit'] if row['field']=='workbook_rmu')['cell'],'B24')
            self.assertEqual(path.read_bytes(),before)


if __name__=='__main__':unittest.main(verbosity=2)
