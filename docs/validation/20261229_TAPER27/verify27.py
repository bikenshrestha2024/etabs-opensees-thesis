"""Read only the archived Taper17 study, Gorkha histories, hashes and report index."""
import csv, gzip, json, hashlib, zipfile, math
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
repo=root.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_27'
previous=book.parent/'TAPER17_REVIEW_26'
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
    files=[book/('Depth650_Review_27.'+ext)for ext in ('xlsx','docx')]
    assert all(p.is_file() for p in files)
    for path in files:
        with zipfile.ZipFile(path)as z:
            assert z.testzip() is None
            if path.suffix=='.xlsx':
                sheets=[r.attrib['name'] for r in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
                assert len(sheets)==60
                sizes={'Plate alternatives':144,'Section changes':228,'Size register':19,'Next checks':7,'Literature':9,'Input audit':30,'Plate windows':30,'RC sensitivity':4,'Grade sensitivity':96,'Braces and FVD':14,'Layout review':7,'Spectra':84,'Wall ends':12,'M4 bars':7,'M4 devices':20,'Taper methods':403,'NLTHA':1027,'Pier comparison':14,'Layout changes':6,'Column yield':len(rows(book/'ColumnYield.csv')),'Device levels':8,'Plate channels':28,'Apex forces':80,'Axial pair':39,'Axial flags':26,'Axial devices':4,'Axial plate':4,'Axial apex':40,'Axial runs':2,'Coupling yield':14,'M5 samples':376,'Taper bars':49}
                for idx,name in enumerate(sheets,1):
                    sheet=ET.fromstring(z.read(f'xl/worksheets/sheet{idx}.xml'))
                    if name in sizes:assert len(sheet.findall('.//{*}row'))==sizes[name]+5,name
                    assert not sheet.findall(".//{*}c[@t='e']")
                assert sizes.keys()<=set(sheets)
            if path.suffix=='.docx':
                for key in (b'0.965318',b'1.012270',b'1.051821',b'2.691470',b'4.206477',b'0.986192'):assert key in z.read('word/document.xml')
    trial={r['layout']:r['model_sha256']for r in rows(book/'Frame.csv')}
    assert set(trial)=={'M'+str(i) for i in range(7)}
    assert not set(trial.values())&{w['model_sha256']for w in rows(book/'Windows.csv')}
    assert len(rows(book/'Stages.csv'))==91
    for layout,H in trial.items():
        assert len({r['stage']for r in rows(book/'Stages.csv')if r['layout']==layout and r['status']=='DONE'and r['model_sha256']==H})==13
    for p in previous.glob('*.csv'):
        if p.stem not in {'Windows','BeamWindows','MethodChecks','Response','Summary','ColumnYield','CouplingYield','ApexPeaks','DeviceLegs','DeviceLevels','LayoutChanges','MemberComparison','PierComparison','PlateSamples','Sources'}:
            assert sha(p)==sha(book/p.name),p.name
    checks=rows(book/'MethodChecks.csv')
    assert len(checks)==1518
    def values(r):return tuple((k,v)for k,v in r.items()if k!='source')
    assert set(map(values,rows(previous/'MethodChecks.csv')))<=set(map(values,checks))
    raw=rows(root/'P36/MethodChecks.csv')
    assert len(raw)==len(checks)
    for a,b in zip(raw,checks):
        diffs={k for k in a if a[k]!=b[k]}
        if diffs:
            assert a['run']==rows(book/'M5Pier.csv')[0]['run'] and diffs<={'check','remark'}
    dyn=[r for r in checks if r['method']=='NLTHA']
    assert Counter((r['role'],r['status'])for r in dyn)=={('Screen','WITHIN'):574,('Screen','OVER'):2,('Comparison','REVIEW'):313,('Comparison','WITHIN'):105,('Coverage','NO DATA'):6,('Coverage','N/A'):27}
    windows=rows(book/'Windows.csv')
    assert len(windows)==len({w['run']for w in windows})==30
    assert {w['run']for w in windows}=={d['run']for d in dyn}
    assert sum('Repeat last' in w['note']for w in rows(book/'Response.csv'))==8
    with gzip.open(root/'P36/BeamStrains.csv.gz','rt',encoding='utf-8-sig')as f:assert sum(1 for _ in csv.DictReader(f))==99000
    assert len(rows(root/'P36/BeamPeaks.csv'))==22500
    for w in windows:
        f=w['archive_url'].split('/')[-1].replace('.zip','.json')
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/f)
        assert card['archive']['sha256']==w['archive_sha256'] and card['archive']['model']==w['model_sha256']
    assert len(list((root/'Readback').glob('*.json')))==12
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
    for key in ('02_M5_Gorkha_YX','02_M6_Gorkha_YX','07_M0_Chi-Chi_XY','07_M1_Chi-Chi_XY'):
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/('window_'+key[:5]+'.json'))
        reports=read(root/'Published'/(key+'_reports.json'))
        assert len(reports)==2
        for expected in [card['archive'],*reports]:
            name=expected['url'].split('/')[-1]
            got=read(root/'Readback'/(name+'.verified.json'))
            assert all(expected[k]==got[k]for k in ['sha256','bytes','url'])
    targets=rows(book/'PierComparison.csv')
    plates=rows(book/'PlateSamples.csv')
    assert len(targets)==14 and len(plates)==28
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
    assert len(legs)==len(set((d['run'],d['tag'])for d in legs))==160 and len(levels)==8
    for c in levels:
        ds=[d for d in legs if d['run']==c['run']and d['storey']==c['storey']]
        assert len(ds)==int(c['devices'])==20
        same(sum(float(d['integrated_kJ'])for d in ds),c['terminal_kJ'])
        same(100*float(c['terminal_kJ'])/float(c['final_input_kJ']),c['input_pct'])
        for metric,col,key in [('stroke_mm','travel_mm','travel_tag'),('force_kN','peak_kN','force_tag')]:
            d=max(ds,key=lambda r:float(r[metric]))
            same(c[col],d[metric])
            assert c[key]==d['tag']
    assert max((c for c in levels if c['direction']=='XY'),key=lambda d:float(d['peak_kN']))['force_tag']=='710034'
    assert max((d for d in levels if d['layout']=='M6' and d['direction']=='XY'),key=lambda d:float(d['travel_mm']))['travel_tag']=='710013'
    for pair in rows(book/'LayoutChanges.csv'):
        a,b=[next(t for t in targets if t['run']==pair[k])for k in ['control_run','device_run']]
        assert a['direction']==b['direction']==pair['direction']
        same((float(b['screen'])/float(a['screen'])-1)*100,pair['pier_change'])
        same(sum(float(c['input_pct'])for c in levels if c['run']==b['run']),pair['input_pct'])
    coupling=rows(book/'CouplingYield.csv')
    assert len(coupling)==14 and set(q['run']for q in coupling)==set(q['run']for q in targets)
    for c in coupling:
        same(float(c['shear_kN'])/float(c['yield_kN']),c['yield_ref'])
        val=float(c['yield_ref'])
        same(1 if 1<val<=1.001 else val,c['plateau_screen'])
        same(float(c['rotation_rad'])/float(c['plateau_rad']),c['turn_ratio'])
        for key,ratio in [('coupling_turn','turn_ratio'),('coupling_shear','yield_ref')]:
            rec,=[r for r in dyn if r['run']==c['run'] and r['key']==key]
            assert abs(float(rec['ratio'])-float(c[ratio]))<1e-6
    for w in windows:
        m,=[r for r in rows(book/'Manifest.csv')if r['layout']==w['layout']]
        assert m['model_sha256']==w['model_sha256'] and m['trial_model_sha256']==trial[w['layout']]
    sec=rows(book/'SectionDetail.csv')
    assert len(sec)==2553
    assert Counter(r['component']for r in sec if r['rebar_changed']=='1')=={'Column':170,'Beam':22}
    assert sum(r['trial_plate_mm']!=r['applied_plate_mm'] for r in sec)==36
    assert all(float(r['width_or_thickness_mm'])<float(r['depth_or_length_mm'])for r in sec if r['component']=='Beam')
    legs=rows(book/'LayoutDevices.csv')
    for i,counts in enumerate([(0,0),(20,0),(0,20),(56,0),(36,20),(112,0),(72,40)]):
        pair=[v for v in legs if v['layout']==f'M{i}']
        assert {v['storey']for v in pair}=={'13','25'}
        assert tuple(sum(int(v[k])for v in pair)for k in ('CHS_legs','FVD_legs'))==counts
        for v in pair:
            if v['workpoint_m']:same(v['workpoint_m'],math.hypot(3,3.8))
    plate=rows(book/'WallTrial.csv')
    assert Counter(r['channels']for r in plate)=={'1':6,'3':2,'6':22}
    assert [sum(int(r[k])for r in plate if r[k]) for k in ('n36','n17','n40','n45')]==[327,6,0,0]
    for k,peak in zip(('p36','taper17','fifth40','fifth45'),(1.9023699260645,1.059985498559,0.96531837521167,0.96531837521167)):
        same(max(float(r[k])for r in plate if r[k]),peak)
    rc=rows(book/'WallRC.csv')
    assert Counter(r['RC_status']for r in rc)=={'WITHIN_SCREEN':3922,'STRESS_ABOVE_LIMIT':2824,'MORE_HORIZONTAL_STEEL':4}
    assert all(not r['required_mm2'] for r in rc if r['RC_status']=='STRESS_ABOVE_LIMIT')
    for r in rows(book/'WallBars.csv'):
        same(float(r['required_mm2'])/float(r['provided_mm2']),r['ratio'])
        same(float(r['ratio'])*float(r['trial_spacing_mm'])/float(r['spacing_mm']),r['trial_ratio'])
        assert float(r['stress_MPa'])*600/564>float(r['limit_MPa'])>float(r['stress_MPa'])
    cuts=rows(book/'WallCuts.csv')
    assert len(cuts)==399
    for r in cuts:
        n,m,v,t,l,fy=[float(r[k])for k in ('axial_kN','moment_kNm','shear_kN','plate_mm','width_mm','fy_MPa')]
        tau=abs(v)*1000/(t*l)
        f=math.sqrt((.9*fy)**2-3*tau**2)
        same(max((n*1000/(t*l*f))**2+4e6*abs(m)/(t*l*l*f),tau/(.54*fy)),r['interaction'])
    sensitivity=rows(book/'WallSensitivity.csv')
    assert len(sensitivity)==144
    for profile,fy,peak,count in [('fifth40',335,1.01226994985,3),('fifth40',345,.96531837521,0),('third50',335,.98797449218,0),('third50',345,.94362934578,0),('thirdFourth50',335,.98797449218,0),('thirdFourth50',345,.94362934578,0)]:
        runs=[r for r in sensitivity if r['profile']==profile and int(r['assumed_MPa'])==fy]
        assert len({r['run']for r in runs})==24 and sum(int(r['over_count'])for r in runs)==count
        same(max(float(r['peak'])for r in runs),peak)
        for r in runs:
            n,m,v,t,l=[float(r[k])for k in ('N_kN','M_kNm','V_kN','thickness_mm','width_mm')]
            tau=abs(v)*1000/(t*l)
            f=math.sqrt((.9*fy)**2-3*tau**2)
            same(max((n*1000/(t*l*f))**2+4e6*abs(m)/(t*l*l*f),tau/(.54*fy)),r['peak'])
    grades=rows(book/'WallGrade.csv')
    assert len(grades)==96
    g=max((r for r in grades if r['schedule']=='fifth40'),key=lambda r:float(r['interaction']))
    same(g['hypothetical_335_MPa'],1.01226994985)
    for key in ('WallTrial','ModalAudit'):
        assert {r['run']for r in rows(book/(key+'.csv'))}=={r['run'] for r in windows}
    for r in rows(book/'ModalAudit.csv'):
        same(r['accepted'],1.e-7)
        assert min(float(r[k])for k in ('mass_X_pct','mass_Y_pct'))>=90
    for k,total in [('brace_tension',14),('brace_compression',19),('brace_extension',0),('brace_shortening',0)]:
        data=[float(r['ratio'])for r in dyn if r['key']==k and r['ratio']]
        assert len(data)==21 and sum(v>1 for v in data)==total
    print('Verified 30 P36 windows, 1518 method rows, 14 Gorkha cuts, 160 legs, 12 readbacks, 60 worksheets, 2553 schedule entries and',len(entries),'reports.')
if __name__=='__main__':verify()
