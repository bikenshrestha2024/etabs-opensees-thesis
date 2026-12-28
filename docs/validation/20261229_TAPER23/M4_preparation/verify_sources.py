"""Verify M4 saved results without solver imports. Run from the local postprocessor directory."""
import csv, hashlib, math, json
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[1]
root=out/'Taper17'
def read(p):
    return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def verify(m):
    src=root/'Cases'/m
    done=read(root/'Build'/('Solved'+m+'.json'))
    assert len(done['jobs'])==13 and all(x['status']=='DONE' for x in done['jobs'])
    expected={'GRAVITY','LOAD_PATH','IS_INITIAL'}|{f'{step}_{state}' for state in ('ULS','SLS') for step in ('COMBINATIONS','RAYLEIGH','DRIFT','MODAL','MRSM')}
    assert {r['key'] for r in done['jobs']}==expected
    H,C=done['model_sha256'],done['config_sha256']
    assert m=='M4' and H=='a600ec848bc80d453dbf03534defa90966998408f982ced4c4839fcd7c9df850'
    assert C=='5418ee118c7023d132e03f3f35fa22b7a920e94290b41c626e95406a6ffe4e26'
    assert sha(src/'OpenSees_Complete_Model_Data_V118.json')==H
    assert sha(src/'OpenSees_Complete_Model_Config_V118.json')==C
    def group(k):
        rs=[x for x in rows(out/'Dual17/Taper17'/(k+'.csv')) if x['layout']==m]
        assert rs and all(x['model_sha256']==H and x['config_sha256']==C for x in rs)
        return rs
    stages=group('Stages')
    assert len(stages)==13 and {r['stage'] for r in stages if r['status']=='DONE'}==expected
    gravity,=group('Gravity')
    assert math.isclose(float(gravity['applied_kN']),float(read(root/'Build/BuiltM4.json')['full_D_L_kN']),abs_tol=1.e-6,rel_tol=0)
    assert abs(float(gravity['applied_kN'])-float(gravity['reaction_kN']))<1.e-6
    share=group('ESM_shares')
    assert len(share)==8 and all(abs(float(x['wall_kN'])+float(x['frame_kN'])-float(x['base_kN']))<1.e-5 for x in share)
    fem,=[r for r in rows(root/'Frame/Common/Inputs/Sources.csv') if r['layout']==m]
    assert int(fem['chs_count'])==36 and int(fem['omitted_damper_hosts'])==20
    assert fem['model_sha256']==H and fem['config_sha256']==C
    assert sha(root/'Frame/Common/Inputs'/(m+'_quarter.npz'))==fem['quarter_sha256']
    assert int(fem['groups'])==41 and float(fem['relative_error_bound'])<1.e-9
    periods=group('Periods')
    responses=group('MRSM')
    assert len(periods)==4 and len(responses)==12
    for state in ['ULS','SLS']:
        spectral,=(src/'05_MRSM/RUNS'/state).rglob('MRSM_Results_V132.json')
        modal,=(src/'04_MODAL/RUNS'/state).rglob('NBC105_Modal_V111.json')
        s,d=read(spectral),read(modal)
        assert d['model_sha256']==H and d['returned_modes']==48
        assert set(s)=={axis+'_E'+e for axis in 'XY' for e in ('0','plus','minus')}
        for axis in 'XY':
            p,=[x for x in periods if (x['axis'],x['state'])==(axis,state)]
            mass=d['cumulative_U'+axis+'_percent']
            assert mass==float(p['mass_pct'])>=90.
            checks=[x for x in responses if (x['axis'],x['state'])==(axis,state)]
            assert len(checks)==3
            for row in checks:
                case=s[row['case']]
                assert case['model_sha256']==H and len(case['modal_rows'])==48
                assert math.isclose(float(row['scaled_kN']),case['scaled_modal_base_shear_kN'])
                assert math.isclose(100*max(q['design_drift_ratio'] for q in case['stories']),float(row['drift_pct']))
                assert float(row['drift_pct'])<=float(p['limit_pct'])
            assert math.isclose(max(float(x['drift_pct']) for x in checks),float(p['peak_MRSM_drift_pct']))
            if state=='ULS':
                assert math.isclose(float(fem['quarter_'+axis.lower()+'_kN']),float(p['max_MRSM_kN'])*.25,rel_tol=1.e-7)
            print(m,state,axis,mass,p['peak_MRSM_drift_pct'])
    cage=out/'Cage17'/m
    summary,=rows(cage/'FrameChecks.csv')
    assert summary['model_sha256']==H and summary['section_sha256']==sha(cage/'CandidateSections.json.gz')
    joints=rows(cage/'Joints.csv')
    assert len(joints)==900 and sum(x['roof']=='True' for x in joints)==36
    nonroof=[x for x in joints if x['roof']=='False']
    assert all(float(x['ratio'])>float(x['required']) and float(x['link_use'])<=1. for x in nonroof)
    assert math.isclose(min(float(x['ratio']) for x in nonroof),float(summary['min_SCWB']))
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Requires assertions')
    for m in ('M4',):verify(m)
