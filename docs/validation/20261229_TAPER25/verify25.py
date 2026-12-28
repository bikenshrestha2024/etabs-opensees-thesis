"""Read only the archived Taper17 study, Gorkha histories, hashes and report index."""
import csv, gzip, json, hashlib, zipfile, math
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
repo=root.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_25'
previous=book.parent/'TAPER17_REVIEW_24'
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
    for path in list(book.glob('*.xlsx'))+list(book.glob('*.docx')):
        with zipfile.ZipFile(path)as z:
            assert z.testzip() is None
            if path.suffix=='.xlsx':
                sheets=[r.attrib['name'] for r in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
                assert len(sheets)==43
                sizes={'Layout review':7,'Spectra':84,'Wall ends':12,'M4 bars':7,'M4 devices':20,'Taper methods':403,'NLTHA':843,'Pier comparison':10,'Layout changes':4,'Column yield':20,'Device levels':5,'Plate channels':20,'Apex forces':50,'M5 samples':376,'Taper bars':49}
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
    for p in previous.glob('*.csv'):
        if p.stem not in {'Windows','BeamWindows','MethodChecks','Response','Summary'}:
            assert sha(p)==sha(book/p.name),p.name
    checks=rows(book/'MethodChecks.csv')
    assert len(checks)==1334
    def values(r):return tuple((k,v)for k,v in r.items()if k!='source')
    assert set(map(values,rows(previous/'MethodChecks.csv')))<=set(map(values,checks))
    raw=rows(root/'P36/MethodChecks.csv')
    assert len(raw)==len(checks)
    for a,b in zip(raw,checks):
        diffs={k for k in a if a[k]!=b[k]}
        if diffs:
            assert a['run']==rows(book/'M5Pier.csv')[0]['run'] and diffs<={'check','remark'}
    dyn=[r for r in checks if r['method']=='NLTHA']
    assert Counter((r['role'],r['status'])for r in dyn)=={('Screen','WITHIN'):458,('Screen','OVER'):2,('Comparison','REVIEW'):261,('Comparison','WITHIN'):94,('Coverage','NO DATA'):6,('Coverage','N/A'):22}
    windows=rows(book/'Windows.csv')
    assert len(windows)==len({w['run']for w in windows})==24
    assert {w['run']for w in windows}=={d['run']for d in dyn}
    assert sum('Repeat last' in w['note']for w in rows(book/'Response.csv'))==8
    with gzip.open(root/'P36/BeamStrains.csv.gz','rt',encoding='utf-8-sig')as f:assert sum(1 for _ in csv.DictReader(f))==79200
    assert len(rows(root/'P36/BeamPeaks.csv'))==18000
    for w in windows:
        f=w['archive_url'].split('/')[-1].replace('.zip','.json')
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/f)
        assert card['archive']['sha256']==w['archive_sha256'] and card['archive']['model']==w['model_sha256']
    assert len(list((root/'Readback').glob('*.json')))==9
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
    for key in ('02_M1_Gorkha_YX','03_M6_Gorkha_XY','02_M2_Gorkha_YX'):
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/('window_'+key[:5]+'.json'))
        reports=read(root/'Published'/(key+'_reports.json'))
        assert len(reports)==2
        for expected in [card['archive'],*reports]:
            name=expected['url'].split('/')[-1]
            got=read(root/'Readback'/(name+'.verified.json'))
            assert all(expected[k]==got[k]for k in ['sha256','bytes','url'])
    targets=rows(book/'PierComparison.csv')
    plates=rows(book/'PlateSamples.csv')
    assert len(targets)==10 and len(plates)==20
    assert {t['run'] for t in targets}=={w['run']for w in windows if w['earthquake']=='Gorkha'}
    for t in targets:
        assert t['storey']=='2' and t['pier']=='Y12_Z4-8_X6-12'
        assert t['required_mm2']=='' and t['RC_status']=='STRESS_ABOVE_LIMIT'
        same(1.3*abs(float(t['signed_kN']))/40240.8,t['screen'])
        same(abs(float(t['plate_peak_kN']))/40240.8,t['plate_ratio'])
        for scope,col in [('Storey 2 target','local_ref'),('Window maximum','peak_ref')]:
            cut,=[c for c in plates if c['run']==t['run'] and c['scope']==scope]
            same(t[col],cut['ratio'])
            same(float(cut['axial_term'])+float(cut['bending_term']),cut['ratio'])
    legs=rows(book/'DeviceLegs.csv')
    levels=rows(book/'DeviceLevels.csv')
    assert len(legs)==len(set((d['run'],d['tag'])for d in legs))==100 and len(levels)==5
    for c in levels:
        ds=[d for d in legs if d['run']==c['run']and d['storey']==c['storey']]
        assert len(ds)==int(c['devices'])==20
        same(sum(float(d['integrated_kJ'])for d in ds),c['terminal_kJ'])
        same(100*float(c['terminal_kJ'])/float(c['final_input_kJ']),c['input_pct'])
        for metric,col,key in [('stroke_mm','travel_mm','travel_tag'),('force_kN','peak_kN','force_tag')]:
            d=max(ds,key=lambda r:float(r[metric]))
            same(c[col],d[metric])
            assert c[key]==d['tag']
    assert max(levels,key=lambda d:float(d['peak_kN']))['force_tag']=='710034'
    assert max((d for d in levels if d['layout']=='M6'),key=lambda d:float(d['travel_mm']))['travel_tag']=='710013'
    for pair in rows(book/'LayoutChanges.csv'):
        a,b=[next(t for t in targets if t['run']==pair[k])for k in ['control_run','device_run']]
        assert a['direction']==b['direction']==pair['direction']
        same((float(b['screen'])/float(a['screen'])-1)*100,pair['pier_change'])
        same(sum(float(c['input_pct'])for c in levels if c['run']==b['run']),pair['input_pct'])
    print('Verified 24 P36 windows, 1,334 method rows, 10 Gorkha pier comparisons, 100 device legs, 9 readbacks, 43 sheets and',len(entries),'indexed reports.')
if __name__=='__main__':verify()
