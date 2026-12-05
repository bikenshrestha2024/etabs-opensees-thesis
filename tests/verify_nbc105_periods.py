import hashlib
import json
import math
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from components.inputs.project_workbooks import (
    _wall_aw_from_lines, analysis_output_folder, import_project_inputs, populate,
)
from components.modal.analysis import nbc105_period_estimate
from components.nbc105.constants import GRAVITY_M_S2
from components.modal.rayleigh import RAYLEIGH_METHOD_VERSION, empirical_esm_reference


class NBC105PeriodTests(unittest.TestCase):
    def test_analysis_output_folder_identifies_source_state_and_floor(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests',prefix='output_folder_fixture_') as tmp:
            folder=Path(tmp)/'OpenSees_Export'
            folder.mkdir()
            (folder/'OpenSees_Element_Connectivity.json').write_text(json.dumps({
                'source_edb':r'D:\Thesis\ETABS\ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS.EDB'
            }),encoding='utf-8')
            self.assertEqual(
                analysis_output_folder(folder,'ULS'),
                folder/'OpenSees_Analysis_Results'/'ULS_Floor_3_ULTIMATE_LOAD_NEPAL_3_BELT_TRUSS_OUTRIGGER_CAP_TRUSS',
            )
            self.assertIn('SLS_Floor_3_',str(analysis_output_folder(folder,'SLS')))

    def test_both_state_populates_shared_inputs_from_uls_workbook(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests',prefix='both_workbook_fixture_') as tmp:
            folder=Path(tmp)
            workbook_path=folder/'scaling.xlsx'
            workbook=Workbook()
            workbook.active.title='SCALING SUMMARY'
            workbook['SCALING SUMMARY']['B14']=1.25
            workbook['SCALING SUMMARY']['B15']=1.5
            workbook.save(workbook_path)
            (folder/'NBC105_Workbook_Source.json').write_text(
                json.dumps({'workbooks':[str(workbook_path)]}),encoding='utf-8')

            class Variable:
                def __init__(self,value):self.value=value
                def get(self):return self.value
                def set(self,value):self.value=value

            gui=types.SimpleNamespace(state=Variable('Both'),direction=Variable('X'))
            result=populate(gui,ROOT,folder)
            self.assertEqual(result['values']['awx'],1.25)
            self.assertEqual(result['values']['awy'],1.5)
            self.assertTrue(any('shared project/workbook inputs are sourced from the ULS case' in note
                                for note in result['notes']))

    def test_wall_aw_uses_each_contiguous_net_segment_length(self):
        area,segments=_wall_aw_from_lines(10.,{
            ('X',2.,.3):[(0.,1.),(1.,2.),(4.,7.)],
            ('Y',5.,.2):[(0.,1.)],
        })
        self.assertAlmostEqual(area['X'],.405)
        self.assertAlmostEqual(area['Y'],.042)
        self.assertEqual([row['wall_length_m'] for row in segments],[2.,3.,1.])

    def test_wall_aw_rejects_invalid_geometry(self):
        for height,lines in (
            (0.,{}),
            (10.,{('X',0.,.3):[(2.,1.)]}),
            (10.,{('Z',0.,.3):[(0.,2.)]}),
        ):
            with self.subTest(height=height,lines=lines),self.assertRaises(ValueError):
                _wall_aw_from_lines(height,lines)

    def test_importer_uses_full_first_story_and_splits_wall_openings(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests',prefix='wall_geometry_fixture_') as tmp:
            folder=Path(tmp)
            workbook_path=folder/'scaling.xlsx'
            workbook=Workbook()
            workbook.active.title='SCALING SUMMARY'
            workbook['SCALING SUMMARY']['B14']=1.
            workbook['SCALING SUMMARY']['B15']=1.
            workbook.save(workbook_path)
            (folder/'NBC105_Workbook_Source.json').write_text(
                json.dumps({'workbooks':[str(workbook_path)]}),encoding='utf-8')
            nodes=[];elements=[];area_assignments=[];tag=1

            def add_wall(axis,plane,intervals,thickness,object_id):
                nonlocal tag
                area_assignments.append({'etabs_area_object':object_id,'thickness':thickness})
                for start,end in intervals:
                    for z0,z1 in ((0.,1.5),(1.5,3.)):
                        if axis=='X':
                            quad=((start,plane,z0),(end,plane,z0),(end,plane,z1),(start,plane,z1))
                        else:
                            quad=((plane,start,z0),(plane,end,z0),(plane,end,z1),(plane,start,z1))
                        tags=[]
                        for xyz in quad:
                            tags.append(tag)
                            nodes.append({'opensees_node_tag':tag,'coordinates_m':list(xyz)})
                            tag+=1
                        elements.append({'category':'SHEAR WALL','etabs_object':object_id,'node_tags':tags})

            add_wall('X',0.,((0.,1.),(1.,2.),(4.,5.5),(5.5,7.)),.3,'wall-x')
            add_wall('Y',5.,((0.,1.),(1.,2.),(4.,5.5),(5.5,7.)),.2,'wall-y')
            nodes.append({'opensees_node_tag':tag,'coordinates_m':[0.,0.,10.]})
            topology={
                'node_map':nodes,'elements':elements,
                'rigid_diaphragm_groups':[
                    {'master_xyz':[0.,0.,3.]},{'master_xyz':[0.,0.,10.]},
                ],
            }
            (folder/'OpenSees_Element_Connectivity.json').write_text(
                json.dumps(topology),encoding='utf-8')
            (folder/'OpenSees_Section_Assignment_Audit.json').write_text(
                json.dumps({'area_assignments':area_assignments}),encoding='utf-8')
            exporter=types.ModuleType('OpenSees_Complete_Export_V118')
            exporter._area_property=lambda assignment,_defaults:{'thickness':assignment['thickness']}
            with patch.dict(sys.modules,{'OpenSees_Complete_Export_V118':exporter}):
                result=import_project_inputs(ROOT,folder,'ULS')
            self.assertAlmostEqual(result['values']['awx'],1.)
            self.assertAlmostEqual(result['values']['awy'],1.)
            self.assertAlmostEqual(result['values']['geometry_aw_x'],.405)
            self.assertAlmostEqual(result['values']['geometry_aw_y'],.27)
            self.assertTrue(any('reviewed workbook input is preserved' in note for note in result['notes']))
            self.assertEqual(len(result['values']['wall_geometry_segments']),4)

    def test_nbc_period_equations_and_adopted_period(self):
        result=nbc105_period_estimate(
            height_m=95.,system_type='concrete shear-wall building',
            wall_aw_x_m2=1.9582936288,wall_aw_y_m2=2.2030803324,
            rayleigh_x_s=3.8935194478,rayleigh_y_s=2.0)
        expected_x=.075*95.**.75/(1.9582936288**.5)
        self.assertAlmostEqual(result['empirical_X_s'],expected_x)
        self.assertAlmostEqual(result['amplified_empirical_X_s'],1.25*expected_x)
        self.assertAlmostEqual(result['adopted_design_period_X_s'],1.25*expected_x)
        self.assertEqual(result['adopted_period_status_Y'],
                         'READY: adopted period is lesser of Rayleigh and amplified empirical')
        self.assertEqual(nbc105_period_estimate(
            height_m=95.,system_type='steel moment-resisting frame')['empirical_X_s'],
            .085*95.**.75)

    def test_period_inputs_reject_nonfinite_and_nonpositive_values(self):
        invalid_cases=(
            {'height_m':float('nan'),'system_type':'other structural system'},
            {'height_m':95.,'system_type':'concrete shear-wall building','wall_aw_x_m2':float('inf')},
            {'height_m':95.,'system_type':'other structural system','rayleigh_x_s':0.},
        )
        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                nbc105_period_estimate(**kwargs)

    def test_rayleigh_cache_is_case_and_aw_specific(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests',prefix='period_fixture_') as tmp:
            folder=Path(tmp)
            workbook_path=folder/'scaling.xlsx'
            workbook=Workbook()
            workbook.active.title='SCALING SUMMARY'
            workbook['SCALING SUMMARY']['B14']=2.
            workbook['SCALING SUMMARY']['B15']=3.
            workbook.save(workbook_path)
            (folder/'NBC105_Workbook_Source.json').write_text(
                json.dumps({'workbooks':[str(workbook_path)]}),encoding='utf-8')
            model=folder/'OpenSees_Complete_Model_Data_V118.json'
            model.write_text('{"model":"fixture"}',encoding='utf-8')
            ledger=folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
            ledger.write_text(
                'story,height_m,master_node_tag,dead_load_kN,storage_live_load_kN,other_live_load_kN\n'
                '1,3,101,100,0,0\n',encoding='utf-8')
            config=folder/'OpenSees_Complete_Model_Config_V118.json'
            config.write_text('{"synthetic":true}',encoding='utf-8')
            config_hash=hashlib.sha256(config.read_bytes()).hexdigest()
            model_hash=hashlib.sha256(model.read_bytes()).hexdigest()
            ledger_hash=hashlib.sha256(ledger.read_bytes()).hexdigest()
            settings=dict(soil_type='C',zoning_factor_z=.35,importance_factor_i=1.)
            def save(state,period,aw_x=2.,aw_y=3.,version=RAYLEIGH_METHOD_VERSION,
                     tamper_force=False):
                def evidence(target,aw):
                    w=100.
                    empirical, seed, (f,)=empirical_esm_reference(
                        [{'height_m':3.,'dead_load_kN':w}],height_m=3.,aw_m2=aw,
                        state=state,settings=settings)
                    if tamper_force:
                        f *= 1.01
                    d=(target/(2*math.pi))**2 * GRAVITY_M_S2*f/w
                    rows=[{'master_node':101,'height_m':3.,'constrained_floor_node_count':3,
                           'weight_kN':w,'force_kN':f,'displacement_m':d}]
                    return {'period_s':target,'Aw_m2':aw,'rows':rows,
                            'empirical_period_s':empirical,
                            'amplified_empirical_s':seed['period_s'],
                            'adopted_period_s':min(target,seed['period_s']),
                            'reference_force_exponent_k':seed['period_exponent_k'],
                            'empirical_esm_reference':seed,
                            'rayleigh_numerator_kN_m2':w*d*d,
                            'rayleigh_denominator_gFiDi_kN_m2_s2':GRAVITY_M_S2*f*d,
                            'reference_force_total_kN':f,
                            'kinematic_audit':{
                                'status':'VERIFIED_FLOOR_TRANSLATIONS',
                                'steps':1,'pattern_factor':1.,
                                'incremental_base_reaction_kN':-f,
                                'relative_reaction_error':0.,
                                'max_floor_translation_spread_m':0.}}
                payload={
                    'method_version':version,'limit_state':state,
                    'displacement_basis':'TORSION_SUPPRESSED_CONSTRAINED_FLOOR_NODES',
                    'model_sha256':model_hash,'story_weights_sha256':ledger_hash,
                    'model_config_sha256':config_hash,
                    'height_m':3.,'empirical_esm_settings':settings,
                    'X':evidence(period,aw_x),
                    'Y':evidence(period+1.,aw_y),
                }
                name=f'NBC105_Rayleigh_Preliminary_V{123 if version==125 else version}'+('_SLS' if state=='SLS' else '')+'.json'
                output=analysis_output_folder(folder,state)
                output.mkdir(parents=True,exist_ok=True)
                (output/name).write_text(json.dumps(payload),encoding='utf-8')
            save('ULS',3.89,version=125)
            archived=import_project_inputs(ROOT,folder,'ULS')
            self.assertNotIn('rayleigh_tx',archived['values'])
            self.assertTrue(any('retained-node displacements' in note for note in archived['notes']))
            save('ULS',1.1)
            save('SLS',2.2)
            uls=import_project_inputs(ROOT,folder,'ULS')
            sls=import_project_inputs(ROOT,folder,'SLS')
            self.assertAlmostEqual(uls['values']['rayleigh_tx'],1.1)
            self.assertAlmostEqual(sls['values']['rayleigh_tx'],2.2)
            self.assertIn('rayleigh_empirical_reference',uls['values'])

            # A self-consistent saved Rayleigh result does not establish
            # the missing current-model Aw. Both axes stay unfilled.
            from unittest.mock import patch
            with patch('components.inputs.project_workbooks.source_workbooks',
                       return_value=[None, None]):
                missing_aw=import_project_inputs(ROOT,folder,'ULS')
            self.assertNotIn('rayleigh_tx',missing_aw['values'])
            self.assertNotIn('rayleigh_ty',missing_aw['values'])

            save('ULS',1.1,tamper_force=True)
            tampered=import_project_inputs(ROOT,folder,'ULS')
            self.assertNotIn('rayleigh_tx',tampered['values'])

            save('SLS',2.2,aw_x=2.1)
            stale=import_project_inputs(ROOT,folder,'SLS')
            self.assertNotIn('rayleigh_tx',stale['values'])
            self.assertTrue(any('wall Aw' in note for note in stale['notes']))


if __name__=='__main__':
    unittest.main(verbosity=2)
