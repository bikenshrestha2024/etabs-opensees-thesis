"""Offline checks for the 16-window snapshot. No Studio or solver calls."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import csv, hashlib, json, math
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
R=ROOT/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_CHECKS'
def read(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def verify():
    assert __debug__
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    by_hash={json.loads(p.read_bytes())['archive']['sha256']:json.loads(p.read_bytes())
             for p in (HERE.parent/'20261227_DEPTH650_4000/QuickResults/Runs').glob('*/Values.json')}
    windows=read(R/'Windows.csv')
    assert len(windows)==16 and len(set(i['run']for i in windows))==16
    checks=read(R/'MemberChecks.csv')
    assert len(checks)==542
    for w in windows:
        v=by_hash[w['archive_sha256']]
        assert w['archive_url']==v['archive']['url'] and not v['full_record']
        assert [w[x]for x in ('layout','earthquake','direction','part','model_sha256')]==[str(v[x])for x in ('layout','event','direction','part','model_sha256')]
        rows=[r for r in checks if r['run']==w['run']]
        assert {r['member']for r in rows}=={'Beam','Column','Shear wall','Coupling beam','Steel plate','Brace','FVD'}
        for r in rows:
            assert all(w[k]==r[k]for k in ('layout','earthquake','direction','part','model_sha256'))
            if r['time_s']:
                assert v['start_s']-.001<=float(r['time_s'])<=v['start_s']+v['length_s']+.001
            if r['role']=='Coverage':
                assert not r['ratio']and r['status']in ('N/A','NO DATA')
            else:
                assert math.isfinite(float(r['ratio'])) and (float(r['ratio'])>1)==(r['status']=='REVIEW')
    assert Counter((r['role'],r['status'])for r in checks)=={('Screen','WITHIN'):304,('Comparison','REVIEW'):132,('Comparison','WITHIN'):84,('Coverage','N/A'):16,('Coverage','NO DATA'):6}
    legs=read(R/'FVD_legs.csv')
    assert len(legs)==160 and all(float(t['terminal_kJ'])>0 for t in legs)
    for w in read(R/'FVD_windows.csv'):
        nearby=[d for d in legs if (d['layout'],d['direction'])==(w['layout'],w['direction'])]
        assert len(nearby)==int(w['devices'])
        for col in ('terminal_kJ','dashpot_implied_kJ'):
            assert math.isclose(float(w[col]),sum(float(t[col]) for t in nearby),abs_tol=.001)
        for k,c in [('damper_force','force_peak_kN'),('damper_stroke','terminal_peak_mm')] if nearby else []:
            row,=[r for r in checks if r['key']==k and all(r[q]==w[q]for q in ('earthquake','layout','direction'))]
            device=max(nearby,key=lambda j:float(j[c]))
            assert row['object'].split()[0]==device['tag'] and row['storey']==device['level']
    A=read(R/'M6_Loma_Prieta_Axial_replay.csv')
    assert len(A)==80
    with np.load(HERE/'Axial18/M6_Loma_Prieta_Axial_samples.npz',allow_pickle=False)as z:
        for di,count in [('XY',11040),('YX',15040)]:
            a=z[di]
            assert a.shape==(count,36) and np.isfinite(a).all()
            rows=[q for q in A if q['direction']==di]
            assert {int(q['element'])for q in rows}==set(a[:,0]) and len(rows)==40
            assert all(float(q['width_mm'])<=float(q['depth_mm'])for q in rows)
            for r in read(R/'M6_Loma_Prieta_Axial_summary.csv'):
                if r['direction']!=di or r['storey']!='Both':continue
                for k in ('Vz_kN','My_kNm'):
                    ratio=np.median([float(q['held_'+k])/float(q['soft_'+k]) for q in rows])
                    assert abs(ratio-float(r['median_held_over_soft_'+k]))<1e-7
            identity=json.loads((HERE/f'Study18/{di}_identity.json').read_bytes())
            assert identity['changed_parameters']==['beam_axial_stiffness_ratio']and identity['preflight_only']
    with ZipFile(HERE/'Taper17/M0_SLS_actions.zip') as z:
        manifest=json.loads(z.read('Manifest.json'))
        for name,h in manifest['sha256'].items():assert hashlib.sha256(z.read(name)).hexdigest()==h
    with ZipFile(HERE/'Taper17/M0_ULS_modal96.zip') as z:
        assert z.testzip() is None
        modal=json.loads(z.read('NBC105_Modal_V111.json'))
        assert modal['returned_modes']==96 and modal['story_mode_shapes_csv'] in z.namelist()
        for axis,first in [('X',8),('Y',61)]:
            cumulative=np.cumsum([r['U'+axis+'_participation_percent']for r in modal['rows']])
            assert np.argmax(cumulative>=90)+1==first
            r,=[v for v in read(R/'Taper17_M0_modal.csv') if v['modes']=='96' and v['axis']==axis and v['state']=='ULS']
            assert math.isclose(cumulative[-1],float(r['mass_pct'])) and r['model_sha256']==modal['model_sha256']
    with ZipFile(HERE/'Taper17/M0_SLS_spectra.zip') as z:
        assert len(z.namelist())==13 and z.testzip() is None
        data=json.loads(z.read('MRSM_Results_V132.json'))
        rows=[r for r in read(R/'Taper17_M0_MRSM.csv') if r['state']=='SLS']
        assert len(rows)==6 and set(data)=={r['case']for r in rows}
        for row in rows:
            result=data[row['case']]
            assert result['model_sha256']==row['model_sha256']
            assert len(result['modal_rows'])==48 and result['mass_participation_percent']>=90
            assert math.isclose(float(row['raw_kN'])*float(row['force_factor']),float(row['scaled_kN']),rel_tol=1e-6)
            assert abs(float(row['support_kN'])/float(row['scaled_kN'])-1)<.0001
            peak=max(result['stories'],key=lambda s:s['design_drift_ratio'])
            assert int(row['floor'])==peak['story_number']
            assert float(row['peak_drift'])==peak['design_drift_ratio']<float(row['limit'])==.006
    idx=read(ROOT/'REPORTS/INDEX.csv')
    for ext in ('xlsx','docx'):
        p,=R.glob('*.'+ext)
        with ZipFile(p)as z:assert z.testzip() is None
        assert digest(p) in {i['sha256']for i in idx}
    print('Verified 16 published identities, 542 rows, 160 device histories, 80 beam replays, M0 SLS archive and both Office files.')
if __name__=='__main__': verify()
