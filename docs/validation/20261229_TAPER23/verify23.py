"""Offline validation of six Taper17 layouts and the separate M4 ULS spectra."""
import csv, json, hashlib, zipfile, math
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
repo=root.parents[2]
old=root.parent/'20261229_TAPER22'
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_23'
previous=book.parent/'TAPER17_PROGRESS'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify():
    if not __debug__:raise RuntimeError('Assertions required')
    for f,digest in read(root/'Hashes.json').items():assert sha(root/f)==digest,f
    entries=[r for r in rows(repo/'REPORTS/INDEX.csv') if (repo/'REPORTS'/r['file']).parent==book]
    assert len(entries)==len(list(book.iterdir()))==len(set(r['file']for r in entries))
    assert all(sha(repo/'REPORTS'/r['file'])==r['sha256'] for r in entries)
    for path in list((root/'Actions').glob('*.zip'))+list(book.glob('*.xlsx'))+list(book.glob('*.docx')):
        with zipfile.ZipFile(path)as z:
            assert z.testzip() is None
            if path.suffix=='.xlsx':
                sheets=[r.attrib['name'] for r in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
                assert len(sheets)==30
                for name,size in [('Layout review',6),('M4 ULS',6),('Wall ends',8),('M2 ends',7),('Taper methods',344),('NLTHA',689)]:
                    sheet=ET.fromstring(z.read('xl/worksheets/sheet'+str(sheets.index(name)+1)+'.xml'))
                    assert len(sheet.findall('.//{*}row'))==size+5
                    assert not sheet.findall(".//{*}c[@t='e']")
            if path.suffix=='.docx':assert b'1.000723' in z.read('word/document.xml')
    assert len(rows(previous/'Windows.csv'))==19
    trial={r['layout']:r['model_sha256']for r in rows(book/'Frame.csv')}
    assert set(trial)=={'M0','M1','M2','M3','M5','M6'}
    assert not set(trial.values())&{w['model_sha256']for w in rows(previous/'Windows.csv')}
    assert len(rows(book/'Stages.csv'))==78
    for layout,H in trial.items():
        assert len({r['stage']for r in rows(book/'Stages.csv')if r['layout']==layout and r['status']=='DONE'and r['model_sha256']==H})==13
    m,=rows(root/'M2/Models.csv')
    assert m['model_sha256']==trial['M2']==read(root/'Models/SolvedM2.json')['model_sha256']
    assert m['sections_sha256']==sha(root/'Cage/M2/CandidateSections.json.gz')
    assert (m['braces'],m['dampers'],m['coupling_beams'],m['wall_piers'])==('0','20','100','225')
    assert sha(root/'Actions/M2_quarter.npz')==rows(root/'Actions/Sources.csv')[0]['quarter_sha256']
    for r in rows(book/'Gravity.csv'):assert abs(float(r['applied_kN'])-float(r['reaction_kN']))<1.e-6
    assert len(rows(book/'Periods.csv'))==24
    for r in rows(book/'Periods.csv'):
        assert float(r['mass_pct'])>=90 and float(r['peak_MRSM_drift_pct'])<=float(r['limit_pct'])
    processed=0
    for r in rows(book/'MRSM.csv')+rows(book/'M4_ULS.csv'):
        if r['layout']not in ('M2','M4'):continue
        m4=r['layout']=='M4'
        with zipfile.ZipFile(root/'Actions'/(r['layout']+'_'+r['state']+'_spectra.zip')) as z:s=json.loads(z.read('MRSM_Results_V132.json'))[r['case']]
        assert s['model_sha256']==r['model_sha256'] and s['mass_participation_percent']>=90
        if m4:assert r['state']=='ULS' and r['model_sha256']==read(root/'Models/BuiltM4.json')['model_sha256']
        else:assert r['model_sha256']==trial['M2']
        assert math.isclose(float(r['scaled_MRSM_kN' if m4 else 'scaled_kN']),s['scaled_modal_base_shear_kN'])
        assert math.isclose(float(r['peak_drift_pct' if m4 else 'drift_pct']),max(t['design_drift_ratio']for t in s['stories'])*100)
        processed+=1
    assert processed==18
    methods=rows(book/'Methods.csv')
    assert Counter(r['status']for r in methods)=={'Within screen':128,'Within reference':212,'Above reference':4}
    assert [r for r in methods if r['layout']!='M2']==rows(previous/'Methods.csv')
    assert {(r['layout'],r['method'],int(r['above_one'])) for r in methods if float(r['peak_use'])>1}=={('M0','ESM_ULS',2),('M2','ESM_ULS',2),('M5','ESM_ULS',4),('M6','ESM_SLS',4)}
    assert all(r['model_sha256']==trial[r['layout']]for r in methods)
    for r in rows(book/'LayoutReview.csv'):
        for key,field in [('ESM_ULS','ESM_ULS_ref'),('ESM_SLS','ESM_SLS_ref'),('MRSM_ULS','MRSM_ULS_screen')]:
            group=[float(t['peak_use']) for t in methods if t['layout']==r['layout'] and t['method']==key and (t['basis']=='Strength screen')==(key=='MRSM_ULS')]
            assert float(r[field])==max(group)
    assert len(rows(book/'Bars.csv'))==42 and all(r['approved']=='False'for r in rows(book/'Bars.csv'))
    ends=rows(book/'WallEnds.csv')
    assert len(ends)==8 and sum(int(r['signed_cuts'])for r in ends)==192
    for path in [root/'M0Ends',root/'M2/Ends',old/'M6/Ends']:
        signed=rows(path/'Signed.csv')
        assert len(signed)==64
        for s in signed:
            assert s['model_sha256']==trial[s['layout']]
            moment,tor,res=[abs(float(s[k]))for k in ('My_kNm','T_kNm','Mr_kNm')]
            for k,factor in [('raw',1),('selector_1p005',1.005),('review_1p05',1.05)]:
                assert math.isclose(float(s[k]),(moment*factor+tor*(1+1050/650)/1.7)/res,rel_tol=1e-11)
        for r in (a for a in ends if a['layout']==signed[0]['layout']):
            group=[s for s in signed if s['beam']==r['beam'] and s['zone']==r['zone']]
            assert float(r['review'])==max(float(s['review_1p05'])for s in group)>1
            assert float(r['raw'])<float(r['selector'])<1
            assert 1.005<float(r['factor_at_unity'])<1.05
    print('Verified 78 trial stages, 344 method rows, 192 signed cuts, 42 bar trials, 18 new spectra, 30 sheets and',len(entries),'indexed reports.')
if __name__=='__main__':verify()
