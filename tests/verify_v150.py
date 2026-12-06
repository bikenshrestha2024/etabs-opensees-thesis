import json
import unittest,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from components.validation.nonlinear_performance import template,assess
class Performance(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent);self.file=Path(self.tmp.name)/'NBC105_Nonlinear_Time_History_Summary_V116.json'
  self.c=template();self.c.update(model_sha256='a'*64,performance_objective='ULS project objective',expected_pair_ids=['A','B','C']);self.c['criteria']=self.c['criteria'][:1];self.c['criteria'][0]['reviewed']=True
 def tearDown(self):self.tmp.cleanup()
 def rows(self):
  rows=[]
  records=[]
  for pair in self.c['expected_pair_ids']:
   for orientation in ['XY','YX']:
    filename=f'NBC105_NLTHA_{pair}_{orientation}_history.csv'
    history=self.file.with_name(filename)
    history.write_text('time_s,displacement_m\n0.005,0.0\n0.010,0.001\n0.015,0.002\n0.020,0.003\n',encoding='utf-8')
    history.with_name(filename+'.metadata.json').write_text(json.dumps({
        'status':'completed','limit_state':'ULS','model_data_sha256':'a'*64}),encoding='utf-8')
    records.append(dict(pair_id=pair,orientation=orientation,status='COMPLETED_FULL_RECORD',
        history_csv=filename,duration_s=.02,full_record_duration_s=.02,
        analysis_dt_max_s=.005,record_dt_min_s=.005,history_completion_gate=dict(
            status='FULL_DURATION_NUMERIC_SCREEN',initial_time_s=0.,
            first_time_s=.005,achieved_time_s=.02,requested_duration_s=.02,
            full_record_duration_s=.02,accepted_states=4,min_accepted_step_s=.005,
            max_accepted_step_s=.005,time_monotonic=True,accepted_channels_finite=True,
            full_record_completed=True,physical_validation='NOT_VERIFIED')))
    rows.append(dict(pair_id=pair,orientation=orientation,status='COMPLETED_FULL_RECORD',model_sha256='a'*64,
        metric='peak_edge_drift_X',demand=.01,unit='ratio',result_file=str(self.file)))
  self.file.write_text(json.dumps(dict(limit_state_context='ULS',records=records,
      T1_x_s=1.0,T1_y_s=1.0,Tn_x_s=.3,Tn_y_s=.3)),encoding='utf-8')
  return rows
 def test_existing_file_cannot_substitute_for_matching_full_record(self):
  rows=self.rows()
  self.c['limit_state']='SLS'
  self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
  self.c['limit_state']='ULS'
  history=self.file.with_name('NBC105_NLTHA_A_XY_history.csv')
  history.write_text('time_s,displacement_m\n0.005,0.0\n0.010,0.01\n',encoding='utf-8')
  self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_full_record_rejects_omitted_samples_and_inconsistent_gate(self):
  fixtures=(
      ('complete',None,{}, {},False,True),
      ('adaptive',[.0025,.005,.01,.015,.02],dict(first_time_s=.0025,min_accepted_step_s=.0025,accepted_states=5),{},False,True),
      ('missing interior',[.005,.015,.02],dict(accepted_states=3),{},False,False),
      ('late start',[.015,.02],dict(first_time_s=.015,accepted_states=2),{},False,False),
      ('wrong count',None,dict(accepted_states=99),{},False,False),
      ('boolean count',None,dict(accepted_states=True),{},False,False),
      ('wrong max step',None,dict(max_accepted_step_s=.006),{},False,False),
      ('wrong min step',None,dict(min_accepted_step_s=.004),{},False,False),
      ('wrong first time',None,dict(first_time_s=.004),{},False,False),
      ('wrong requested time',None,dict(requested_duration_s=.019),{},False,False),
      ('wrong achieved time',None,dict(achieved_time_s=.019),{},False,False),
      ('wrong initial time',None,dict(initial_time_s=.001),{},False,False),
      ('false finite flag',None,dict(accepted_channels_finite=False),{},False,False),
      ('missing gate',None,{}, {},True,False),
      ('invalid step bound',None,{},dict(analysis_dt_max_s=.011),False,False),
      ('boolean duration',None,{},dict(full_record_duration_s=True),False,False),
      ('short endpoint',[.005,.01,.015],{}, {},False,False),
      ('duplicate time',[.005,.01,.01,.02],{}, {},False,False),
      ('empty history',[],{}, {},False,False),
  )
  for label,times,gate_changes,record_changes,drop_gate,valid in fixtures:
   with self.subTest(label=label):
    rows=self.rows()
    summary=json.loads(self.file.read_text(encoding='utf-8'))
    record=summary['records'][0]
    record['history_completion_gate'].update(gate_changes)
    record.update(record_changes)
    if drop_gate:record.pop('history_completion_gate')
    self.file.write_text(json.dumps(summary),encoding='utf-8')
    if times is not None:
     history=self.file.with_name(record['history_csv'])
     history.write_text('time_s,displacement_m\n'+''.join(f'{t},0.001\n' for t in times),encoding='utf-8')
    report=assess(self.c,rows)
    self.assertEqual(report['overall'],'SUPPLIED CRITERIA PASS' if valid else 'INCOMPLETE')
 def test_invalid_scalar_evidence_is_not_a_performance_result(self):
  for invalid in (True,False,10**400):
   with self.subTest(invalid=str(invalid)[:20]):
    rows=self.rows()
    rows[0]['demand']=invalid
    self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_saved_history_must_respect_modal_bound_for_both_orientations(self):
  for axis in ('x','y'):
   with self.subTest(axis=axis):
    rows=self.rows()
    summary=json.loads(self.file.read_text(encoding='utf-8'))
    summary[f'T1_{axis}_s']='0.1'
    summary[f'Tn_{axis}_s']='0.05'
    self.file.write_text(json.dumps(summary),encoding='utf-8')
    self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_conflicting_saved_json_is_incomplete(self):
  for target,old,new in (
      (self.file,'"accepted_states": 4','"accepted_states": 99, "accepted_states": 4'),
      (self.file.with_name('NBC105_NLTHA_A_XY_history.csv.metadata.json'),
       '"status": "completed"','"status": "failed", "status": "completed"'),
  ):
   with self.subTest(file=target.name):
    rows=self.rows()
    original=target.read_text(encoding='utf-8')
    target.write_text(original.replace(old,new,1),encoding='utf-8')
    self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_malformed_history_csv_is_incomplete(self):
  for header in ('time_s,', 'time_s,'+'a'*200000):
   with self.subTest(header=header[:24]):
    rows=self.rows()
    history=self.file.with_name('NBC105_NLTHA_A_XY_history.csv')
    original=history.read_text(encoding='utf-8')
    history.write_text(original.replace('time_s,displacement_m',header,1),encoding='utf-8')
    self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_empty_criteria_are_incomplete(self):
  self.c['criteria']=[]
  self.assertEqual(assess(self.c,self.rows())['overall'],'INCOMPLETE')
 def test_orientation_and_missing(self):
  rows=self.rows();rows[-1]['demand']=.03;self.assertEqual(assess(self.c,rows)['overall'],'FAIL');self.assertEqual(assess(self.c,rows[:-1])['overall'],'INCOMPLETE')
 def test_truncated(self):
  rows=self.rows();rows[0]['status']='COMPLETED_TRUNCATED_TRIAL';self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_review_requires_boolean(self):
  self.c['criteria'][0]['reviewed']='false';self.assertEqual(assess(self.c,self.rows())['overall'],'INCOMPLETE')
 def test_mean_and_exact_seven(self):
  self.c['expected_pair_ids']=[str(i) for i in range(8)];rows=self.rows();rows[0]['demand']=.03
  r=assess(self.c,rows)['checks'][0];self.assertAlmostEqual(r['demand'],(.03+7*.01)/8)
  self.c['expected_pair_ids']=self.c['expected_pair_ids'][:7];self.assertEqual(assess(self.c,self.rows())['overall'],'INCOMPLETE')
 def test_units_and_fingerprint(self):
  rows=self.rows();rows[0]['unit']='percent';self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE');rows=self.rows();rows[0]['model_sha256']='b'*64;self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
 def test_small_trial_and_nan(self):
  self.c['expected_pair_ids']=['A'];self.assertEqual(assess(self.c,self.rows())['overall'],'INCOMPLETE');self.c['torsion_sensitive']=False;rows=self.rows();rows[0]['demand']='nan';self.assertEqual(assess(self.c,rows)['overall'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

