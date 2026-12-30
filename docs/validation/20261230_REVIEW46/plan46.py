"""Offline A/B comparison list. These entries have no authority to start a worker."""
import json
from member_pair import read,save,sha,x,root
parent=root.parent/'outputs/Study42/Trials'
matrix=parent/'Matrix.json'
assert sha(matrix)=='067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea'
all_jobs=json.loads(matrix.read_bytes())
registered=read(parent/'TrialWindows.csv')
assert len({s['id'] for s in registered})==len(all_jobs)==133
mapping={r['id']:r for r in registered}
builds=read(x/'BuildPair/v1/Summary.csv')
designs=read(x/'IFC46.csv')
work=[]
for job in all_jobs:
    original=mapping[job['id']]
    plan=job['plan']
    assert job['model_sha256']==original['model_sha256']
    assert job['plate_schedule_mm']==[55]*5+[36]*20
    assert plan['event']==original['event'] and plan['orientation']==original['axis']
    assert (plan['tolerance'],plan['dt_s'],plan['scale'],plan['damping_percent'])==(1e-7,.0025,1.,2.5)
    if job['layout']!='M5':continue
    assert plan['cd'] is None and plan['alpha'] is None and plan['braces']=='BUCKLING'
    for a,i in zip(builds,designs,strict=True):
        n=a['variant']
        assert a['parent']==job['model_sha256']==i['parent_model_sha256'] and a['brace_sha256']==i['braces_sha256']
        work.append(dict(trial=n,comparison_id=job['id'].replace('L5R40','R46'+n),parent_id=job['id'],event=plan['event'],axis=plan['orientation'],part=plan['peak_part'],
            start_s=plan['start_s'],duration_s=plan['duration_s'],end_s=original['end_s'],parent_job_sha256=original['job_sha256'],motion_x_sha256=job['motion_x_sha256'],
            motion_y_sha256=job['motion_y_sha256'],model_sha256=a['model_sha256'],config_sha256=a['config_sha256'],ifc_sha256=i['sha256'],
            condition='PLAN ONLY - independent elastic, header, section, recorder and clock checks pending'))
assert len(work)==len({w['comparison_id'] for w in work})==38 and len({w['event'] for w in work})==8
save(x/'ComparisonPlan.csv',work)
