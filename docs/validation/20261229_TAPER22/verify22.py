"""Read-only verification of the frozen 19-window and five-layout Taper17 review."""
import csv,json,math,hashlib,gzip,zipfile
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parent
repo=root.parents[2]
books=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
book=books/'TAPER17_PROGRESS'
prev=root.parent/'20261228_TAPER20'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify():
    if not __debug__:raise RuntimeError('Assertions required')
    manifest=read(root/'Hashes.json')
    for f,v in manifest.items():assert sha(root/f)==v,f
    for f in root.glob('Actions/*.zip'):
        with zipfile.ZipFile(f) as z:assert z.testzip() is None
    index=[r for r in rows(repo/'REPORTS/INDEX.csv') if (repo/'REPORTS'/r['file']).parent==book]
    assert len(index)==len(list(book.iterdir()))==len(set(r['file']for r in index))
    assert all(sha(repo/'REPORTS'/r['file'])==r['sha256'] for r in index)
    for suffix in ('xlsx','docx'):
        with zipfile.ZipFile(book/('Depth650_Progress.'+suffix))as z:
            assert z.testzip() is None
            if suffix=='xlsx':
                names=[r.attrib['name']for r in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
                assert len(names)==25 and {'MRSM','ESM','NLTHA','M6 bars','M6 wall ends'}<=set(names)
    check=rows(book/'MethodChecks.csv')
    windows=rows(book/'Windows.csv')
    old=rows(prev/'Study20/MethodChecks17.csv')
    assert len(check)==1180 and len(old)==1121 and set(tuple(x.values())for x in old)<=set(tuple(x.values())for x in check)
    ids={r['layout']:r['model_sha256']for r in windows}
    assert len(windows)==len(set(w['run']for w in windows))==19 and len(ids)==7
    for w in windows:
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/(Path(w['archive_url']).stem+'.json'))
        assert card['archive']['sha256']==w['archive_sha256'] and card['archive']['model']==ids[w['layout']]
    nl=[r for r in check if r['method']=='NLTHA']
    assert Counter(r['role']+' '+r['status']for r in nl)=={'Screen WITHIN':361,'Comparison REVIEW':213,'Comparison WITHIN':90,'Coverage N/A':19,'Coverage NO DATA':6}
    assert set(r['run'] for r in nl)==set(r['run']for r in windows)
    for r in check:
        assert ids[r['layout']]==r['model_sha256']
        if r['ratio']:assert (float(r['ratio'])>1)==(r['status']=='REVIEW')
    assert sum(bool(r['note'])for r in rows(book/'Response.csv'))==8
    with gzip.open(root/'P36/BeamStrains.csv.gz','rt',encoding='utf-8-sig') as z:
        assert Counter(r['run']for r in csv.DictReader(z))=={w['run']:3300 for w in windows}
    assert len(rows(root/'P36/BeamPeaks.csv'))==14250
    h={r['layout']:r['model_sha256'] for r in rows(book/'Frame.csv')}
    assert set(h)=={'M0','M1','M3','M5','M6'} and set(h.values()).isdisjoint(ids.values())
    for m in h:
        assert len({r['stage']for r in rows(book/'Stages.csv') if r['layout']==m and r['model_sha256']==h[m] and r['status']=='DONE'})==13
    for r in rows(book/'Gravity.csv'):assert abs(float(r['reaction_kN'])-float(r['applied_kN']))<1.e-6
    for r in rows(book/'Periods.csv'):assert float(r['mass_pct'])>=90 and float(r['peak_MRSM_drift_pct'])<float(r['limit_pct'])
    for r in rows(book/'MRSM.csv'):
        m=r['layout']
        if m in ('M0','M1'):continue
        with zipfile.ZipFile(root/'Actions'/(m+'_'+r['state']+'_spectra.zip'))as z:a=json.loads(z.read('MRSM_Results_V132.json'))[r['case']]
        assert a['model_sha256']==h[m] and a['mass_participation_percent']>=90
        assert math.isclose(float(r['scaled_kN']),a['scaled_modal_base_shear_kN'])
        assert math.isclose(float(r['drift_pct']),max(x['design_drift_ratio']for x in a['stories'])*100)
    methods=rows(book/'Methods.csv')
    assert Counter(r['status']for r in methods)=={'Within screen':108,'Within reference':179,'Above reference':3}
    assert {(r['layout'],r['method'],int(r['above_one']))for r in methods if float(r['peak_use'])>1}=={('M0','ESM_ULS',2),('M5','ESM_ULS',4),('M6','ESM_SLS',4)}
    for r in methods:
        assert h[r['layout']]==r['model_sha256'] and (float(r['peak_use'])>1)==(r['status']=='Above reference')
    for r in rows(root/'M6/Models.csv')+rows(root/'Taper/Models.csv'):
        assert sha(root/'Cage'/r['layout']/'CandidateSections.json.gz')==r['sections_sha256'] and h[r['layout']]==r['model_sha256']
    assert len(rows(book/'Bars.csv'))==35 and len(rows(book/'Links.csv'))%2==0
    for r in rows(book/'Coupling.csv'):
        for pre in ('','bound_'):
            p,v,m=[abs(float(r[pre+q]))for q in ('P_kN','V_kN','M_kNm')]
            angle=math.radians(float(r['angle_deg']))
            area=(max(v,2*m/2.0)/math.sin(angle)+p/math.cos(angle))*1000/(1.74*550)
            assert math.isclose(area/float(r['steel_mm2']),float(r[(pre or 'signed_')+'ratio']),rel_tol=1e-10)
    end=root/'M6/Ends'
    signed=rows(end/'Signed.csv')
    assert len(signed)==64
    for r in signed:
        assert r['model_sha256']==h['M6']
        for k,factor in [('raw',1),('selector_1p005',1.005),('review_1p05',1.05)]:
            ratio=(abs(float(r['My_kNm']))*factor+abs(float(r['T_kNm']))*(1+1050/650)/1.7)/float(r['Mr_kNm'])
            assert math.isclose(ratio,float(r[k]),rel_tol=1e-11)
    assert sum(float(r['review_1p05'])>1 for r in rows(end/'Governing.csv'))==4
    assert len(rows(end/'Trial.csv'))==7 and len(rows(end/'Groups.csv'))==7*41
    print('Verified 19 P36 windows, 62,700 strain records, 1,180 P36 checks, 65 trial stages, 290 method rows, 64 M6 cuts, 42 bar options and',len(index),'reports.')
if __name__=='__main__':verify()
