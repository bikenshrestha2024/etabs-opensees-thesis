"""Verify archived Taper17 M1 results without a solver or network connection."""
from pathlib import Path
from collections import Counter
import csv, json, zipfile, hashlib, math, xml.etree.ElementTree as tree
root=Path(__file__).resolve().parent
repo=root.parents[3]
reports=repo/'REPORTS'
book=reports/'STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_M0_FVD'
def rows(f):
    with f.open(encoding='utf-8-sig') as src:return list(csv.DictReader(src))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def verify():
    if not __debug__: raise RuntimeError('Requires assertions')
    models={r['layout']:r for r in rows(root/'Elastic/Models.csv')}
    assert set(models)=={'M0','M1'}
    m=models['M1']
    assert sha(root/'Cage/CandidateSections.json.gz')==m['sections_sha256']
    assert sha(root/'M1_quarter.npz')==next(x['quarter_sha256'] for x in rows(root/'Sources.csv') if x['layout']=='M1')
    assert len({x['stage'] for x in rows(root/'Dual/Stages.csv') if x['layout']=='M1' and x['status']=='DONE' and x['model_sha256']==m['model_sha256']})==13
    for g in rows(root/'Dual/Gravity.csv'):
        assert abs(float(g['reaction_kN'])-float(g['applied_kN']))<1.e-6
    assert len(rows(root/'Elastic/Sources.csv'))==296
    data=rows(book/'Taper17_Methods.csv')
    assert sorted(data,key=str)==sorted(rows(root/'FrameMethods.csv')+rows(root/'Elastic/ByMethod.csv'),key=str)
    assert Counter(x['status'] for x in data)=={'Within screen':42,'Within reference':70,'Above reference':1}
    for x in data:
        assert x['model_sha256']==models[x['layout']]['model_sha256']
        high=float(x['peak_use'])>1
        assert high==bool(int(x['above_one']))==(x['status']=='Above reference')
        if high:assert (x['layout'],x['method'],x['above_one'])==('M0','ESM_ULS','2')
    periods=rows(book/'Taper17_Periods.csv')
    assert periods==rows(root/'Dual/Periods.csv') and len(periods)==8
    for state,p in [('ULS',root.parent/'Taper17'),('SLS',root)]:
        with zipfile.ZipFile(p/f'M1_{state}_modal48.zip') as z:
            assert z.testzip() is None
            modal=json.loads(z.read('NBC105_Modal_V111.json'))
            assert modal['model_sha256']==m['model_sha256'] and modal['returned_modes']==48
        with zipfile.ZipFile(p/f'M1_{state}_spectra.zip') as z:
            assert z.testzip() is None
            spectra=json.loads(z.read('MRSM_Results_V132.json'))
            assert len(spectra)==6
        for rec in [r for r in periods if r['layout']=='M1' and r['state']==state]:
            d=rec['axis']
            cases=[v for k,v in spectra.items() if k.startswith(d+'_')]
            assert len(cases)==3
            assert all(v['model_sha256']==m['model_sha256'] and len(v['modal_rows'])==48 for v in cases)
            assert float(rec['mass_pct'])==modal['cumulative_U'+d+'_percent']>=90.
            assert math.isclose(100*max(t['design_drift_ratio'] for v in cases for t in v['stories']),float(rec['peak_MRSM_drift_pct']))
            assert float(rec['peak_MRSM_drift_pct'])<float(rec['limit_pct'])
    trials=rows(root/'BarTrials/Trial.csv')
    assert trials==rows(book/'Taper17_M1_Trial.csv') and [int(t['beam_over']) for t in trials]==[0,0,0,2,0,0,0]
    links=rows(book/'Taper17_Links.csv')
    assert links==rows(root/'LinkSensitivity.csv') and len(links)%2==0
    for x,y in zip(links[::2],links[1::2]):
        assert all(x[k]==y[k] for k in ['beam','layout','zone','V_kN','T_kNm','diameter_mm','legs'])
        assert math.isclose(float(x['links'])*float(y['pitch_mm'])/float(x['pitch_mm']),float(y['links']))
    for axis in ('XY','YX'):
        baseline=json.loads((root.parent/'Axial'/(axis+'.json')).read_bytes())
        current=json.loads((root/'Axial'/(axis+'.json')).read_bytes())
        assert {k for k in baseline if baseline[k]!=current[k]}<={'trial'}
        assert current['changed_parameters']==['beam_axial_stiffness_ratio'] and current['ratios']==[.00001,1.]
    index=[r for r in rows(reports/'INDEX.csv') if (reports/r['file']).parent==book]
    assert len(index)==26 and all(sha(reports/r['file'])==r['sha256'] for r in index)
    with zipfile.ZipFile(next(book.glob('*.xlsx'))) as z:
        assert z.testzip() is None
        sheets=[t.attrib['name'] for t in tree.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
        assert len(sheets)==23 and sheets[-5:]==['M1','Taper methods','Taper drift','M1 bars','Taper links']
        assert len(tree.fromstring(z.read('xl/worksheets/sheet20.xml')).findall('.//{*}row'))==118
    print('Verified 13 M1 stages, 12 loaded spectrum cases, 113 method rows, 7 M1 trials,',len(links)//2,'link pairs, 2 axial identities, 23 sheets and 26 indexed reports.')
if __name__=='__main__':verify()
