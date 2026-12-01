"""Synthetic regression for unique authoritative MRSM case report loading.

No ETABS model, private source files or OpenSees numerical solve required.
[REF docs/source/components/response_spectrum/reports.py.md]
"""
import json
import tempfile
import unittest
from pathlib import Path

from components.response_spectrum.reports import saved_cases


class TestMRSMReports(unittest.TestCase):
    def test_fixed_widths_match_original_workbook_xml(self):
        from io import BytesIO
        from zipfile import ZipFile
        from unittest.mock import patch, PropertyMock
        from openpyxl import Workbook
        from openpyxl.worksheet.worksheet import Worksheet
        from components.response_spectrum.reports import _set_report_column_widths

        def make():
            book = Workbook()
            nodes = book.active
            nodes.title = 'Nodal 6DOF'
            nodes.append(['State', 'Case', 'Tag'] + ['value']*10)
            for i in range(100):
                nodes.append(['ULS', 'X_E0', i] + [i*.123456789012345]*7 +
                             [None, None, 'Scope'])
            summary = book.create_sheet('Case summary')
            for text in ('Title', 'Note 1', 'Note 2', 'Note 3'):
                summary.append([text])
            summary.append(['Header']*15)
            summary.append([1.23456789012345]*15)
            for ws in book:
                header = 5 if ws is summary else 1
                ws.freeze_panes = 'A'+str(header+1)
                ws.auto_filter.ref = f'A{header}:{ws.cell(ws.max_row,ws.max_column).coordinate}'
            return book

        old, new = make(), make()
        for ws in old:
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 22
            if ws.title == 'Case summary':
                ws.column_dimensions['M'].width = 65
        with patch.object(Worksheet, 'columns', new_callable=PropertyMock,
                          side_effect=AssertionError('full column traversal')):
            for ws in new:
                _set_report_column_widths(ws)
                if ws.title == 'Case summary':
                    ws.column_dimensions['M'].width = 65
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

    def test_authoritative_result_preferred_over_copied_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            authoritative=root/'MRSM_ULS'
            duplicate=root/'Organized_Results'/'snapshot'/'MRSM_ULS'
            authoritative.mkdir(parents=True)
            duplicate.mkdir(parents=True)
            source={'X_E0':{'limit_state':'ULS','model_sha256':'model123',
                            'axis':'X','marker':'NATIVE_WORKING_COPY'}}
            (authoritative/'MRSM_Results_V132.json').write_text(json.dumps(source))
            (duplicate/'MRSM_Results_V132.json').write_text(json.dumps(source))
            cases=saved_cases(root)
            self.assertEqual(len(cases),1)
            self.assertEqual(cases[0][0],authoritative/'MRSM_Results_V132.json')
            self.assertEqual(cases[0][2]['marker'],'NATIVE_WORKING_COPY')

    def test_same_state_disjoint_cases_cannot_mix_different_models_or_policies(self):
        for different in ('model_sha256','support_case','seismic_mass_policy','gravity_profile',
                          'modal_numeric_sha256','implementation_sha256','drift_basis'):
            with self.subTest(field=different), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                path=root/'MRSM_ULS'
                path.mkdir()
                source={'limit_state':'ULS','model_sha256':'modelA',
                        'support_case':'PHYSICAL_32','seismic_mass_policy':'SOURCE_DISTRIBUTED'}
                second=dict(source)
                second[different]='different'
                (path/'MRSM_Results_V132.json').write_text(json.dumps({
                    'X_E0':source,'Y_E0':second}))
                with self.assertRaisesRegex(ValueError,'incompatible MRSM'):
                    saved_cases(root)

    def test_missing_sls_panels_are_explicitly_labeled(self):
        from components.response_spectrum.reports import figures
        case={'limit_state':'ULS','axis':'X','stories':[{
            'height_m':3.0,'scaled_story_shear_kN':10.0,'design_drift_ratio':.001}]}
        with tempfile.TemporaryDirectory() as tmp:
            result=figures([(Path(tmp)/'MRSM_Results_V132.json','X_E0',case)])
            combined=result[-1][1]
            for ax in (combined.axes[1],combined.axes[3],combined.axes[5]):
                self.assertTrue(any('No saved SLS' in label.get_text() for label in ax.texts))
                self.assertEqual(len(ax.lines),0)

    def test_deformation_report_rejects_replaced_bound_file(self):
        from hashlib import sha256
        from components.response_spectrum.reports import figures
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            case={'limit_state':'ULS','axis':'X','model_sha256':'a'*64,
                  'stories':[{'height_m':3.,'scaled_story_shear_kN':10.,
                              'design_drift_ratio':.001}]}
            d={'limit_state':'ULS','response_case':'X_E0','model_sha256':'a'*64,
               'nodes':{'1':[0.,0.,3.]},'displacements':{'1':[.001,0.,0.,0.,0.,0.]}}
            path=root/'Deformation_MRSM_ULS_X_E0_V132.json'
            path.write_text(json.dumps(d),encoding='utf-8')
            case['deformation_sha256']=sha256(path.read_bytes()).hexdigest()
            rows=[(root/'MRSM_Results_V132.json','X_E0',case)]
            good=figures(rows)[-1][1].axes[4]
            self.assertEqual(len(good.lines),1)
            self.assertIn('SHA256',good.lines[0].get_label())
            d['displacements']['1'][0]=.02
            path.write_text(json.dumps(d),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'deformation.*SHA256|SHA256.*deformation'):
                figures(rows)
            path.unlink()
            with self.assertRaisesRegex(ValueError,'deformation.*missing|Missing.*deformation'):
                figures(rows)

    def test_legacy_deformation_is_labeled_not_bound(self):
        from components.response_spectrum.reports import figures
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            case={'limit_state':'ULS','axis':'X',
                  'stories':[{'height_m':3.,'scaled_story_shear_kN':10.,
                              'design_drift_ratio':.001}]}
            path=root/'Deformation_MRSM_ULS_X_E0_V132.json'
            path.write_text(json.dumps({'nodes':{'1':[0.,0.,3.]},
                    'displacements':{'1':[.001,0.,0.]}}),encoding='utf-8')
            rows=[(root/'MRSM_Results_V132.json','X_E0',case)]
            ax=figures(rows)[-1][1].axes[4]
            self.assertIn('UNBOUND',ax.lines[0].get_label())

    def test_unavailable_dof_not_plotted_as_displacement(self):
        from components.response_spectrum.reports import figures
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            case={'limit_state':'ULS','axis':'X',
                  'stories':[{'height_m':3.,'scaled_story_shear_kN':10.,
                              'design_drift_ratio':.001}]}
            path=root/'Deformation_MRSM_ULS_X_E0_V132.json'
            path.write_text(json.dumps({'nodes':{'1':[0.,0.,3.]},
                    'displacements':{'1':[.001,0.,0.]},
                    'dof_availability':[False,True,True,False,False,False]}),
                    encoding='utf-8')
            ax=figures([(root/'MRSM_Results_V132.json','X_E0',case)])[-1][1].axes[4]
            self.assertEqual(len(ax.lines),0)

    def test_source_different_state_is_not_silently_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for state in ('ULS','SLS'):
                path=root/('MRSM_'+state)
                path.mkdir()
                (path/'MRSM_Results_V132.json').write_text(json.dumps({
                    'X_E0':{'limit_state':state,'model_sha256':'state_'+state}}))
            cases=saved_cases(root)
            self.assertEqual(len(cases),2)
            self.assertEqual({case['limit_state'] for _,_,case in cases},
                             {'ULS','SLS'})


if __name__=='__main__':
    unittest.main()
