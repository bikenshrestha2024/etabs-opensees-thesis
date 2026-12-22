import unittest,sys,json,math,tempfile
import importlib.util
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from OpenSees_Transient_Runtime_V133 import workload,CaseProfiler,HistoryStream
from OpenSees_History_Inspection_V133 import floor_snapshot,envelope_points
from OpenSees_Nonlinear_Time_History_NBC105_V116 import _advance_nonlinear_interval,_configure_nonlinear_transient

class V133Checks(unittest.TestCase):
    def test_numbered_history_defaults_to_pivoted_sparse_solver(self):
        from unittest.mock import Mock
        from components.linear_time_history.runner_and_gui import DEFAULT_LINEAR_TRANSIENT_SOLVER
        from components.nonlinear_time_history.runner_and_gui import _configure_nonlinear_transient
        self.assertEqual(DEFAULT_LINEAR_TRANSIENT_SOLVER, "SparseGeneral")
        ops = Mock()
        _configure_nonlinear_transient(ops)
        ops.system.assert_called_once_with("SparseGeneral", "-piv")
        ops.reset_mock()
        _configure_nonlinear_transient(ops, linear_solver="UmfPack")
        ops.system.assert_called_once_with("UmfPack")

    def test_model_workbook_normalizes_story_for_display_without_editing_source(self):
        from openpyxl import load_workbook
        from components.model.model_data_workbook import export_model_data_workbook
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source, result = folder / "model.json", folder / "model.xlsx"
            model = dict(base_z_m=0., nodes={"8": [0., 0., 94.99999999999999]}, frames=[], shells=[],
                diaphragms=[dict(storey_number=25, master_xyz=[0., 0., 94.99999999999999], master_tag=8)])
            text = json.dumps(model)
            source.write_text(text, encoding="utf-8")
            export_model_data_workbook(source, result)
            workbook = load_workbook(result, read_only=True)
            try:
                row = list(workbook["Storeys"].values)[1]
                self.assertEqual(row[6], 95)
                self.assertEqual(row[8], "94.99999999999999")
            finally:
                workbook.close()
            self.assertEqual(source.read_text(encoding="utf-8"), text)

    def test_required_fvd_rejects_inactive_layout_before_model_build(self):
        from components.nonlinear_time_history.runner_and_gui import _check_required_fvd
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "OpenSees_Complete_Model_Data_V118.json").write_text('{"frames":[]}', encoding="utf-8")
            (folder / "OpenSees_Element_Overrides_V125.json").write_text('{"active":false,"assignments":{}}', encoding="utf-8")
            config = {"model_script": str(folder / "builder.py"), "require_storey13_fvd": True}
            with self.assertRaisesRegex(ValueError, "20 active, reviewed Storey 13 FVDs"):
                _check_required_fvd(config)
    def test_legacy_solver_uses_canonical_implementation(self):
        import OpenSees_Analysis_Stack_V108 as old
        import OpenSees_Analysis_Stack_V110 as current
        self.assertIs(old.configure_nonlinear_transient,current.configure_nonlinear_transient)
    def test_accepted_samples_survive_stream_close(self):
        import csv
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as tmp:
            path=Path(tmp)/'history.csv';stream=HistoryStream(path);stream.append(dict(time_s=.1,u=.02));stream.flush();stream.close()
            with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
            self.assertEqual(float(rows[0]['u']),.02)
    def test_both_orientations_counted_without_changing_step(self):
        motion=dict(pair_id='a',x=[0.]*11,y=[0.]*21,dt_x=.005,dt_y=.0025)
        cfg=dict(T1_x_s=1.,T1_y_s=2.,Tn_x_s=.05,Tn_y_s=.06)
        r=workload([motion],cfg);self.assertEqual(r['total_cases'],2);self.assertEqual(r['total_requested_steps'],40);self.assertEqual(r['cases'][0]['dt_s'],.0025)
    def test_invalid_bound_rejected(self):
        m=dict(pair_id='a',x=[0.,0.],dt_x=.01,mode='X_ONLY')
        with self.assertRaises(ValueError):workload([m],dict(T1_x_s=0.,Tn_x_s=.1))
    def test_trial_workload_uses_requested_duration_and_keeps_full_record_count(self):
        motion = dict(pair_id='Kobe', x=[0.] * 101, y=[0.] * 101, dt_x=.005, dt_y=.005)
        config = dict(T1_x_s=1., T1_y_s=2., Tn_x_s=.05, Tn_y_s=.06, trial_duration_s=.025)
        report = workload([motion], config)
        self.assertEqual(report['total_requested_steps'], 10)
        self.assertEqual(report['total_full_record_steps'], 200)
        self.assertTrue(all(row['is_truncated_trial'] for row in report['cases']))
    def test_signed_static_cases_do_not_claim_history_initial_state_transfer(self):
        from components.model.analysis_basis import history_initial_state_evidence, initial_pdelta_combinations
        scope = {
            "MODEL_REPORT": {"stiffness_basis": "LEGACY_GROSS_SHELL"},
            "IS16700_INITIAL_PDELTA_RESULTS": {
                case: {"converged": True, "result_note": "static diagnostic only"}
                for case in initial_pdelta_combinations()
            },
        }
        report = history_initial_state_evidence(scope, linear=True)
        self.assertEqual(report["signed_case_detail"]["completed_cases"], 4)
        self.assertEqual(report["signed_pdelta_state_transfer"], "UNVERIFIED")
        self.assertEqual(report["elastic_wall_review"], "GROSS_WALL_EFFECTIVE_STIFFNESS_UNVERIFIED")
    def test_explicit_cracked_wall_is_not_overridden_by_the_legacy_builder_label(self):
        from components.model.analysis_basis import history_initial_state_evidence
        scope = {"MODEL_REPORT": {
            "stiffness_basis": "LEGACY_GROSS_SHELL",
            "wall_flexural_stiffness_basis": "NBC_TABLE_3_1_CRACKED",
            "wall_stiffness_factor": 0.7,
        }}
        evidence = history_initial_state_evidence(scope, linear=True)
        self.assertEqual(evidence["wall_flexural_stiffness_basis"], "NBC_TABLE_3_1_CRACKED")
        self.assertEqual(evidence["wall_stiffness_factor"], 0.7)
        self.assertNotEqual(evidence["elastic_wall_review"], "GROSS_WALL_EFFECTIVE_STIFFNESS_UNVERIFIED")

    def test_signed_static_fingerprint_changes_when_model_config_changes(self):
        from components.model.analysis_basis import history_initial_state_evidence, initial_pdelta_combinations
        from components.model.initial_pdelta import _initial_pdelta_fingerprint
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            runtime = folder / "OpenSees_Runtime_V118" / "components"
            inputs = [folder / name for name in (
                "OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json",
                "OpenSees_Initial_PDelta_Input_V124.json")]
            sources = [runtime / name for name in ("model/initial_pdelta.py",
                "model/assembly.py", "gravity/solver_stack.py", "model/load_case_purpose.py")]
            for path in inputs + sources:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("case data", encoding="utf-8")
            fingerprint = _initial_pdelta_fingerprint(inputs, sources, support_case="PHYSICAL_32",
                mass_policy="SOURCE_DISTRIBUTED", limit_state="ULS")
            scope = {"MODEL_REPORT": {}, "IS16700_INITIAL_PDELTA_RESULTS": {
                case: dict(converged=True, result_note="synthetic", input_sha256=fingerprint,
                           support_case="PHYSICAL_32", seismic_mass_policy="SOURCE_DISTRIBUTED",
                           limit_state="ULS") for case in initial_pdelta_combinations()
            }}
            report = history_initial_state_evidence(scope, linear=False, case_folder=folder)
            self.assertEqual(report["signed_case_artifacts"],
                             "FOUR_CONVERGED_MATCH_CURRENT_INPUTS_AND_SAVED_RUNTIME")
            self.assertEqual(report["signed_pdelta_state_transfer"], "UNVERIFIED")
            inputs[1].write_text("changed wall config", encoding="utf-8")
            report = history_initial_state_evidence(scope, linear=False, case_folder=folder)
            self.assertEqual(report["signed_case_artifacts"], "STALE_FOR_CURRENT_MODEL_INPUTS_OR_SAVED_RUNTIME")
            self.assertEqual(len(report["signed_case_detail"]["stale_cases"]), 4)
    def test_display_decimation_keeps_peak(self):
        x=np.arange(20000);y=np.zeros(20000);y[19876]=12.;y[3]=-20.
        xx,yy=envelope_points(x,y,200);self.assertLessEqual(len(xx),202);self.assertEqual(yy.min(),-20.);self.assertEqual(yy.max(),12.);self.assertTrue(np.all(np.diff(xx)>0))
    def test_snapshot_differing_floor_centers(self):
        d=dict(base_z_m=0.,nodes={'1':[4.,2.,4.5]},diaphragms=[dict(master_tag=10,master_xyz=[0.,0.,3.]),dict(master_tag=20,master_xyz=[1.,1.,6.])])
        stories=[dict(node=10,story_name='A'),dict(node=20,story_name='B')];row=dict(A_UX_m=1.,A_UY_m=2.,A_RZ_rad=.1,B_UX_m=3.,B_UY_m=4.,B_RZ_rad=.2)
        u=floor_snapshot(d,stories,row)['1'];self.assertAlmostEqual(u[0],(.8+2.8)/2);self.assertAlmostEqual(u[1],(2.4+4.6)/2)
    def test_snapshot_rejects_unmatched_masters(self):
        d=dict(base_z_m=0.,nodes={},diaphragms=[dict(master_tag=20,master_xyz=[0.,0.,3.])])
        with self.assertRaises(ValueError):floor_snapshot(d,[dict(node=1,story_name='A')],{})
    def test_every_adaptive_substep_recorded_without_wipe(self):
        class Fake:
            t=0.
            def test(self,*a):pass
            def algorithm(self,*a):pass
            def analyze(self,n,dt):
                if dt>.05:return -1
                self.t+=dt;return 0
            def getTime(self):return self.t
            def getNodeTags(self):return []
        ops=Fake();seen=[];diag={};count=_advance_nonlinear_interval(ops,.1,on_accept=lambda:seen.append(ops.t),diagnostics=diag)
        self.assertEqual(count,2);self.assertEqual(seen,[.05,.1]);self.assertEqual(diag['bisections'],1)
    def test_failed_step_stops_when_element_response_is_nonfinite(self):
        class Fake:
            def __init__(self):self.algorithms=[]
            def test(self,*a):pass
            def algorithm(self,name):self.algorithms.append(name)
            def analyze(self,*a):return -3
            def getTime(self):return 0.
            def getNodeTags(self):return []
            def getEleTags(self):return [17]
            def eleResponse(self,tag,response):
                return [float("nan")] if response=="basicDeformation" else [0.]
        ops=Fake()
        with self.assertRaisesRegex(RuntimeError,"basicDeformation.*element 17"):
            _advance_nonlinear_interval(ops,.005)
        self.assertEqual(ops.algorithms,["Newton"])
    @unittest.skipUnless(importlib.util.find_spec("openseespy"), "OpenSeesPy is not installed")
    def test_reused_solver_matches_rebuilt_on_cyclic_nonlinear_model(self):
        import openseespy.opensees as ops
        def calculate(rebuild):
            ops.wipe();ops.model('basic','-ndm',1,'-ndf',1);ops.node(1,0.);ops.node(2,0.);ops.fix(1,1);ops.mass(2,1.);ops.uniaxialMaterial('Steel01',1,2.,1000.,.01);ops.element('zeroLength',1,1,2,'-mat',1,'-dir',1)
            values=[6.*math.sin(i*.005*12.) for i in range(401)];ops.timeSeries('Path',1,'-dt',.005,'-values',*values);ops.pattern('Plain',1,1);ops.load(2,1.)
            _configure_nonlinear_transient(ops);out=[]
            for _ in range(400):
                if rebuild:_configure_nonlinear_transient(ops)
                _advance_nonlinear_interval(ops,.005,on_accept=lambda:out.append(ops.nodeDisp(2,1)))
            ops.wipe();return out
        a=calculate(True);b=calculate(False);self.assertGreater(max(abs(v) for v in a),.002);np.testing.assert_allclose(a,b,atol=1e-10,rtol=1e-9)
    def test_case_profile_persists_failure(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as t:
            p=CaseProfiler(t,'fixture','nonlinear');p.finish('failed','fixture');r=json.loads((Path(t)/'fixture_Performance_V133.json').read_text());self.assertEqual(r['status'],'failed');self.assertGreaterEqual(r['elapsed_seconds'],0)

if __name__=='__main__':unittest.main()
