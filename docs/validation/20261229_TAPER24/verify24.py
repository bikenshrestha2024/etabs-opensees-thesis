"""Read only the archived Taper17 study, Gorkha histories, hashes and report index."""
import csv, gzip, json, hashlib, zipfile, math
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
repo=root.parents[2]
old=root.parent/'20261229_TAPER22'
prior=root.parent/'20261229_TAPER23'
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_24'
previous=book.parent/'TAPER17_REVIEW_23'
frozen=book.parent/'TAPER17_PROGRESS'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def same(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-9),(a,b)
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
                assert len(sheets)==36
                sizes={'Layout review':7,'Spectra':84,'Wall ends':12,'M4 bars':7,'M4 devices':20,'Taper methods':403,'NLTHA':752,'M5 samples':376,'Taper bars':49}
                for idx,name in enumerate(sheets,1):
                    sheet=ET.fromstring(z.read(f'xl/worksheets/sheet{idx}.xml'))
                    if name in sizes:assert len(sheet.findall('.//{*}row'))==sizes[name]+5,name
                    assert not sheet.findall(".//{*}c[@t='e']")
                assert sizes.keys()<=set(sheets)
            if path.suffix=='.docx':
                for key in (b'1.000723',b'1.002576',b'1.051821',b'2.691470'):assert key in z.read('word/document.xml')
    trial={r['layout']:r['model_sha256']for r in rows(book/'Frame.csv')}
    assert set(trial)=={'M'+str(i) for i in range(7)}
    assert not set(trial.values())&{w['model_sha256']for w in rows(book/'Windows.csv')}
    assert len(rows(book/'Stages.csv'))==91
    for layout,H in trial.items():
        assert len({r['stage']for r in rows(book/'Stages.csv')if r['layout']==layout and r['status']=='DONE'and r['model_sha256']==H})==13
    m,=rows(root/'M4/Models.csv')
    assert m['model_sha256']==trial['M4']==read(root/'Models/SolvedM4.json')['model_sha256']
    assert m['sections_sha256']==sha(root/'Cage/M4/CandidateSections.json.gz')
    assert (m['braces'],m['dampers'],m['coupling_beams'],m['wall_piers'])==('36','20','100','225')
    assert sha(root/'Actions/M4_quarter.npz')==rows(root/'Cage/M4/FrameChecks.csv')[0]['quarter_sha256']
    sources=rows(root/'M4/Sources.csv')
    assert len(sources)==148
    for state,number in [('ULS',100),('SLS',48)]:
        with zipfile.ZipFile(root/'Actions'/('M4_'+state+'_actions.zip'))as z:
            assert len(z.namelist())==number
            for r in sources:
                if r['path'].split('/')[2]!='LINEAR_FOUNDATION_'+state:continue
                assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256'] and r['model_sha256']==trial['M4']
    for r in rows(book/'Gravity.csv'):assert abs(float(r['applied_kN'])-float(r['reaction_kN']))<1.e-6
    assert len(rows(book/'Periods.csv'))==28
    for r in rows(book/'Periods.csv'):
        assert float(r['mass_pct'])>=90 and float(r['peak_MRSM_drift_pct'])<=float(r['limit_pct'])
    assert len(rows(book/'MRSM.csv'))==84
    for r in rows(book/'MRSM.csv'):
        if r['layout']!='M4':continue
        with zipfile.ZipFile(root/'Actions'/('M4_'+r['state']+'_spectra.zip'))as z:s=json.loads(z.read('MRSM_Results_V132.json'))[r['case']]
        assert s['model_sha256']==r['model_sha256']==trial['M4'] and s['mass_participation_percent']>=90
        same(r['scaled_kN'],s['scaled_modal_base_shear_kN'])
        same(r['drift_pct'],max(t['design_drift_ratio']for t in s['stories'])*100)
    methods=rows(book/'Methods.csv')
    assert Counter(r['status']for r in methods)=={'Within screen':150,'Within reference':248,'Above reference':5}
    assert [r for r in methods if r['layout']!='M4']==rows(previous/'Methods.csv')
    assert {(r['layout'],r['method'],int(r['above_one'])) for r in methods if float(r['peak_use'])>1}=={('M0','ESM_ULS',2),('M2','ESM_ULS',2),('M4','ESM_SLS',4),('M5','ESM_ULS',4),('M6','ESM_SLS',4)}
    assert all(r['model_sha256']==trial[r['layout']]for r in methods)
    for r in rows(book/'LayoutReview.csv'):
        for k,field in [('ESM_ULS','ESM_ULS_ref'),('ESM_SLS','ESM_SLS_ref'),('MRSM_ULS','MRSM_ULS_screen')]:
            same(r[field],max(float(t['peak_use']) for t in methods if t['layout']==r['layout'] and t['method']==k and (t['basis']=='Strength screen')==(k=='MRSM_ULS')))
    assert len(rows(book/'Bars.csv'))==49 and all(r['approved']=='False'for r in rows(book/'Bars.csv'))
    ends=rows(book/'WallEnds.csv')
    assert len(ends)==12 and sum(int(r['signed_cuts'])for r in ends)==256
    for path in [prior/'M0Ends',prior/'M2/Ends',root/'M4/Ends',old/'M6/Ends']:
        signed=rows(path/'Signed.csv')
        assert len(signed)==64
        for s in signed:
            assert s['model_sha256']==trial[s['layout']]
            moment,tor,res=[abs(float(s[k]))for k in ('My_kNm','T_kNm','Mr_kNm')]
            for k,factor in [('raw',1),('selector_1p005',1.005),('review_1p05',1.05)]:
                same(s[k],(moment*factor+tor*(1+1050/650)/1.7)/res)
        for r in (a for a in ends if a['layout']==signed[0]['layout']):
            group=[s for s in signed if s['beam']==r['beam'] and s['zone']==r['zone']]
            assert float(r['review'])==max(float(s['review_1p05'])for s in group)>1
            assert float(r['raw'])<float(r['selector'])<1
            assert 1.005<float(r['factor_at_unity'])<1.05
    for path in [root/'M4/Ends',old/'M6/Ends']:
        options=rows(path/'Trial.csv')
        assert len(options)==7 and len(rows(path/'Groups.csv'))==287
        t,=[a for a in options if a['trial']=='7D32-end75-mid175']
        assert t['approved']=='False' and int(t['beam_over'])==0 and float(t['local_links'])<1
    m5=[r for r in rows(book/'Coupling.csv')if r['layout']=='M5']
    assert round(max(float(r['signed_ratio'])for r in m5),6)==0.986192
    assert round(max(float(r['bound_ratio'])for r in m5),6)==1.002185
    checks=rows(book/'MethodChecks.csv')
    assert len(checks)==1243
    def values(r):return tuple((k,v)for k,v in r.items()if k!='source')
    assert set(map(values,rows(frozen/'MethodChecks.csv')))<=set(map(values,checks))
    raw=rows(root/'P36/MethodChecks.csv')
    assert len(raw)==len(checks)
    for a,b in zip(raw,checks):
        diffs={k for k in a if a[k]!=b[k]}
        if diffs:
            assert a['run']==rows(book/'M5Pier.csv')[0]['run'] and diffs<={'check','remark'}
    dyn=[r for r in checks if r['method']=='NLTHA']
    assert Counter((r['role'],r['status'])for r in dyn)=={('Screen','WITHIN'):399,('Screen','OVER'):2,('Comparison','REVIEW'):233,('Comparison','WITHIN'):92,('Coverage','NO DATA'):6,('Coverage','N/A'):20}
    windows=rows(book/'Windows.csv')
    assert len(windows)==len({w['run']for w in windows})==21
    assert {w['run']for w in windows}=={d['run']for d in dyn}
    assert sum('Repeat last' in w['note']for w in rows(book/'Response.csv'))==8
    with gzip.open(root/'P36/BeamStrains.csv.gz','rt',encoding='utf-8-sig')as f:assert sum(1 for _ in csv.DictReader(f))==69300
    assert len(rows(root/'P36/BeamPeaks.csv'))==15750
    for w in windows:
        f=w['archive_url'].split('/')[-1].replace('.zip','.json')
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/f)
        assert card['archive']['sha256']==w['archive_sha256'] and card['archive']['model']==w['model_sha256']
    assert len(list((root/'Readback').glob('*.json')))==6
    for f in (root/'Readback').glob('*.json'):
        r=read(f)
        assert r['bytes']>0 and len(r['sha256'])==64 and r['url'].endswith(f.name.split('.verified')[0])
    pier,=rows(book/'M5Pier.csv')
    flags={r['key']:r for r in dyn if r['status']=='OVER'}
    assert set(flags)=={'wall_bars','wall_shear_pier'} and all(t['run']==pier['run'] and t['object'].startswith(pier['pier'])for t in flags.values())
    assert pier['required_mm2']=='' and pier['native_status']=='STRESS_ABOVE_LIMIT'
    same(flags['wall_bars']['ratio'],float(pier['fallback_mm2'])/float(pier['provided_mm2']))
    same(flags['wall_shear_pier']['ratio'],1.3*float(pier['wall_kN'])/float(pier['plate_capacity_kN']))
    for s in rows(book/'PlateTrial.csv'):
        same(s['phiV_kN'],.9*.6*float(s['fy_MPa'])*float(s['plate_mm'])*6000/1000)
        same(s['use'],1.3*float(pier['wall_kN'])/float(s['phiV_kN']))
    series=rows(book/'M5Samples.csv')
    assert len(series)==376 and len([a for a in series[0] if 'PLATE' in a])==6
    assert max(abs(float(a['V_kN']))for a in series)<float(pier['wall_kN'])
    assert not any(math.isclose(float(a['record_s']),float(pier['record_s'])) for a in series)
    work,=rows(book/'M4Work.csv')
    legs=rows(book/'M4Devices.csv')
    assert len(legs)==20 and all(float(a['energy_kJ'])>0 for a in legs)
    same(sum(float(a['energy_kJ']) for a in legs),work['work_kJ'])
    same(float(work['work_kJ'])*100/float(work['final_input_kJ']),work['fraction_pct'])
    print('Verified 91 stages, 403 trial rows, 256 signed cuts, 21 P36 windows, 1,243 P36 checks, 36 sheets and',len(entries),'indexed reports.')
if __name__=='__main__':verify()
