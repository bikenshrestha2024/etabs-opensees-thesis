import unittest,sys,tempfile,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from OpenSees_View_Controls_V134 import node_readout,apply_view
from OpenSees_Case_Selection_V134 import label_case
from OpenSees_Transient_Runtime_V133 import acceleration_conversion
from OpenSees_Irregularity_Review_V134 import plan_checks

class V134Checks(unittest.TestCase):
    def test_separate_scale_and_units(self):
        self.assertAlmostEqual(acceleration_conversion('g','m',1.)['total_path_factor'],9.81)
        self.assertAlmostEqual(acceleration_conversion('g','mm',2.)['total_path_factor'],19620.0)
        self.assertAlmostEqual(acceleration_conversion('m/s2','m',1.)['total_path_factor'],1.)
    def test_case_meaning(self):
        self.assertEqual(label_case('SLS_X+_E-_V111'),('SLS','+X','eccentricity -5% b'))
        self.assertEqual(label_case('ULS_Y-_E0_V111'),('ULS','-Y','centered e=0'))
    def test_missing_rotations_not_zeros(self):
        text=node_readout('6',[0.,0.,-.01]);self.assertIn('Rx=N/A',text);self.assertIn('Uz=-0.01 m',text)
    def test_common_camera(self):
        from matplotlib.figure import Figure
        a=Figure().add_subplot(projection='3d');apply_view(a);self.assertAlmostEqual(a.elev,27.5);self.assertAlmostEqual(a.azim,45.)
    def test_l_plan_reentrant_projection(self):
        coords=[(0,0),(10,0),(10,4),(0,4),(4,4),(4,10),(0,10)];data=dict(nodes={str(i+1):[x,y,3.] for i,(x,y) in enumerate(coords)},shells=[dict(category='FLOOR',nodes=[1,2,3,4]),dict(category='FLOOR',nodes=[4,5,6,7])],diaphragms=[dict(master_xyz=[0.,0.,3.],storey_number=1)])
        rows,geometry=plan_checks(data);self.assertEqual(len(rows),2);self.assertAlmostEqual(rows[0]['value'],.6);self.assertTrue(all(r['status']=='IRREGULAR' for r in rows))
    def test_relative_model_binding(self):
        from OpenSees_Readiness_GUI_V134 import prepare
        from OpenSees_Nonlinear_Time_History_NBC105_V116 import _require_nonlinear_readiness
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as t:
            f = Path(t)
            model = f / 'model.py'
            model.write_text('# fixture', encoding='utf-8')
            (f / 'materials.py').write_text('# fixture materials', encoding='utf-8')
            model_config = dict(nonlinear_materials_file='materials.py',
                                nonlinear_wall_fsam_tags={'wall': 1},
                                nonlinear_parameters_reviewed=True)
            (f / 'OpenSees_Complete_Model_Config_V118.json').write_text(
                json.dumps(model_config), encoding='utf-8')
            path = prepare(model)
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertFalse(data['approved_for_nltha'])
            self.assertTrue(all(value is False for value in data['checks'].values()))
            data.update(model_script='model.py', approved_for_nltha=True,
                        checks=dict.fromkeys(data['checks'], True))
            path.write_text(json.dumps(data), encoding='utf-8')
            result = _require_nonlinear_readiness(
                dict(model_script=str(model), model_readiness_json=str(path)))
            self.assertEqual(result['model_script'], str(model.resolve()))
    def test_nonlinear_trial_duration_is_capped_and_labeled(self):
        from OpenSees_Nonlinear_Time_History_NBC105_V116 import _analysis_duration_s
        motion={"x":[0.0]*101,"dt_x":0.01,"y":[0.0]*81,"dt_y":0.01}
        self.assertEqual(_analysis_duration_s(motion,"XY",0.1),(0.1,1.0,"COMPLETED_TRUNCATED_TRIAL"))
        self.assertEqual(_analysis_duration_s(motion,"YX",0.0),(1.0,1.0,"COMPLETED_FULL_RECORD"))
        self.assertEqual(_analysis_duration_s(motion,"XY",5.0),(1.0,1.0,"COMPLETED_FULL_RECORD"))
        self.assertEqual(_analysis_duration_s(motion,"X_ONLY",0.25),(0.25,1.0,"COMPLETED_TRUNCATED_TRIAL"))
        self.assertEqual(_analysis_duration_s(motion,"XY","0.1"),(0.1,1.0,"COMPLETED_TRUNCATED_TRIAL"))
        for invalid in (-0.1,float("nan"),float("inf"),"bad",True,False,10**400):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                _analysis_duration_s(motion,"XY",invalid)

if __name__=='__main__':unittest.main()
