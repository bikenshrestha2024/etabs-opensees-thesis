"""Read only the archived Taper17 study, Gorkha histories, hashes and report index."""
import csv, gzip, json, hashlib, zipfile, math
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
repo=root.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_26'
previous=book.parent/'TAPER17_REVIEW_25'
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
                assert len(sheets)==50
                sizes={'Layout review':7,'Spectra':84,'Wall ends':12,'M4 bars':7,'M4 devices':20,'Taper methods':403,'NLTHA':906,'Pier comparison':12,'Layout changes':5,'Column yield':20,'Device levels':6,'Plate channels':24,'Apex forces':60,'Axial pair':39,'Axial flags':26,'Axial devices':4,'Axial plate':4,'Axial apex':40,'Axial runs':2,'Coupling yield':12,'M5 samples':376,'Taper bars':49}
                for idx,name in enumerate(sheets,1):
                    sheet=ET.fromstring(z.read(f'xl/worksheets/sheet{idx}.xml'))
                    if name in sizes:assert len(sheet.findall('.//{*}row'))==sizes[name]+5,name
                    assert not sheet.findall(".//{*}c[@t='e']")
                assert sizes.keys()<=set(sheets)
            if path.suffix=='.docx':
                for key in (b'1.000723',b'1.002576',b'1.051821',b'2.691470',b'4.206477',b'15,150.520'):assert key in z.read('word/document.xml')
    trial={r['layout']:r['model_sha256']for r in rows(book/'Frame.csv')}
    assert set(trial)=={'M'+str(i) for i in range(7)}
    assert not set(trial.values())&{w['model_sha256']for w in rows(book/'Windows.csv')}
    assert len(rows(book/'Stages.csv'))==91
    for layout,H in trial.items():
        assert len({r['stage']for r in rows(book/'Stages.csv')if r['layout']==layout and r['status']=='DONE'and r['model_sha256']==H})==13
    for p in previous.glob('*.csv'):
        if p.stem not in {'Windows','BeamWindows','MethodChecks','Response','Summary','ApexPeaks','DeviceLegs','DeviceLevels','LayoutChanges','MemberComparison','PierComparison','PlateSamples','Sources'}:
            assert sha(p)==sha(book/p.name),p.name
    for name in ('BeamWindows','LayoutChanges','PlateSamples','DeviceLegs','MemberComparison','Response',
                 'ApexPeaks','Windows','PierComparison','Sources','DeviceLevels','MethodChecks'):
        def counts(path):
            return Counter(tuple(r.items()) for r in rows(path/(name+'.csv')))
        assert counts(previous)<=counts(book),name
    checks=rows(book/'MethodChecks.csv')
    assert len(checks)==1397
    def values(r):return tuple((k,v)for k,v in r.items()if k!='source')
    assert set(map(values,rows(previous/'MethodChecks.csv')))<=set(map(values,checks))
    raw=rows(root/'P36/MethodChecks.csv')
    assert len(raw)==len(checks)
    for a,b in zip(raw,checks):
        diffs={k for k in a if a[k]!=b[k]}
        if diffs:
            assert a['run']==rows(book/'M5Pier.csv')[0]['run'] and diffs<={'check','remark'}
    dyn=[r for r in checks if r['method']=='NLTHA']
    assert Counter((r['role'],r['status'])for r in dyn)=={('Screen','WITHIN'):498,('Screen','OVER'):2,('Comparison','REVIEW'):278,('Comparison','WITHIN'):99,('Coverage','NO DATA'):6,('Coverage','N/A'):23}
    windows=rows(book/'Windows.csv')
    assert len(windows)==len({w['run']for w in windows})==26
    assert {w['run']for w in windows}=={d['run']for d in dyn}
    assert sum('Repeat last' in w['note']for w in rows(book/'Response.csv'))==8
    with gzip.open(root/'P36/BeamStrains.csv.gz','rt',encoding='utf-8-sig')as f:assert sum(1 for _ in csv.DictReader(f))==85800
    assert len(rows(root/'P36/BeamPeaks.csv'))==19500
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
    for key in ('02_M4_Gorkha_YX','02_M3_Gorkha_YX'):
        card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/('window_'+key[:5]+'.json'))
        reports=read(root/'Published'/(key+'_reports.json'))
        assert len(reports)==2
        for expected in [card['archive'],*reports]:
            name=expected['url'].split('/')[-1]
            got=read(root/'Readback'/(name+'.verified.json'))
            assert all(expected[k]==got[k]for k in ['sha256','bytes','url'])
    targets=rows(book/'PierComparison.csv')
    plates=rows(book/'PlateSamples.csv')
    assert len(targets)==12 and len(plates)==24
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
    assert len(legs)==len(set((d['run'],d['tag'])for d in legs))==120 and len(levels)==6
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
    coupling=rows(book/'CouplingYield.csv')
    assert len(coupling)==12 and set(q['run']for q in coupling)==set(q['run']for q in targets)
    for c in coupling:
        same(float(c['shear_kN'])/float(c['yield_kN']),c['yield_ref'])
        val=float(c['yield_ref'])
        same(1 if 1<val<=1.001 else val,c['plateau_screen'])
        same(float(c['rotation_rad'])/float(c['plateau_rad']),c['turn_ratio'])
        for key,ratio in [('coupling_turn','turn_ratio'),('coupling_shear','yield_ref')]:
            rec,=[r for r in dyn if r['run']==c['run'] and r['key']==key]
            assert abs(float(rec['ratio'])-float(c[ratio]))<1e-6
    # The held-beam run is outside the published 133-window campaign.
    base,held=rows(book/'AxialRuns.csv')
    identity=read(root/'Trial/Identity.json')
    assert identity['changed_parameters']==['beam_axial_stiffness_ratio']
    assert identity['ratios']==[1.e-5,1.] and not identity['preflight_only']
    assert base['run']==identity['source'] and held['run'] not in {w['run']for w in windows}
    assert all(base[k]==held[k]for k in ['model_sha256','design_sha256','start_s','length_s','direction','dt_s','tol'])
    assert base['config_sha256']==identity['baseline'] and held['config_sha256']==identity['trial']
    assert base['inputs_sha256']!=held['inputs_sha256'] and base['relaxed']==held['relaxed']=='False'
    src=rows(book/'AxialSources.csv')
    assert len(src)==642
    manifest=read(root/'Trial/Archive.json')
    assert manifest['gate']['accepted_states']==int(held['accepted_steps'])+1==2278
    assert manifest['plan']['beam_axial']==1.0 and manifest['model_sha256']==held['model_sha256']
    assert len(manifest['files'])==464
    for run in [base,held]:
        data={s['file']:s['sha256'] for s in src if s['run']==run['run']}
        assert data['Reinforcement_Design.json']==run['design_sha256']
        assert data['Inputs.json']==run['inputs_sha256']
        assert data['Nonlinear_RC_Config.json']==run['config_sha256']
        if run==held:
            for item in manifest['files']:
                key=Path(item['file']).name
                if key in data and not key.endswith('.json'):
                    assert data[key]==item['sha256'],key
        else:
            w,=[w for w in windows if w['run']==run['run']]
            assert w['inputs_sha256']==run['inputs_sha256']
            card=read(root.parent/'20261227_DEPTH650_4000/Build/Published'/Path(w['archive_url'].split('/')[-1]).with_suffix('.json'))
            assert card['member_sha256']==data['Member_History.f32']
    downloads=list((root/'Trial').glob('*.verified.json'))
    assert len(downloads)==3
    assert {p.name.split('.verified')[0].split('.')[-1]for p in downloads}=={'zip','xlsx','docx'}
    for f in downloads:
        r=read(f)
        assert r['run']==held['run'] and r['url'].endswith(f.name.split('.verified')[0])
        assert len(r['sha256'])==64 and r['bytes']>0
    metrics=rows(book/'AxialPair.csv')
    assert len(metrics)==39
    for q in metrics:
        a,b=float(q['EA_0_00001']),float(q['EA_1'])
        if a: same((b/a-1)*100,q['change_pct'])
        else: assert not q['change_pct']
    pair={r['metric']:r for r in metrics}
    flags=rows(book/'AxialFlags.csv')
    beams=[r for r in flags if r['category']=='BEAM']
    assert {r['member']for r in beams}=={'726','727','728','802','810'}
    assert len(beams)==5 and len([r for r in flags if r['category']=='COLUMN' and float(r['yield_ratio'])>=1])==21
    for r in beams:
        same(abs(float(r['core_compression']))/float(r['direct_core_limit']),r['actual_ratio'])
        assert r['core_flag']=='CORE_CRUSHED' and float(r['actual_ratio'])>1
    same(max(float(r['actual_ratio'])for r in beams),pair['Beam core fibre ratio']['EA_1'])
    for ea,field in [(1.e-5,'EA_0_00001'),(1.,'EA_1')]:
        levels=[q for q in rows(book/'AxialLevels.csv')if float(q['EA'])==ea]
        assert len(levels)==2 and sum(int(q['devices']) for q in levels)==40
        same(sum(float(q['terminal_kJ']) for q in levels),pair['FVD terminal work'][field])
        same(sum(float(q['input_pct']) for q in levels),pair['Terminal work / input'][field])
        same(float(pair['FVD terminal work'][field])*100/float(pair['Input energy'][field]),pair['Terminal work / input'][field])
        for name,key in [('Apex H','horizontal_kN'),('Apex V','vertical_kN')]:
            same(max(abs(float(q[key]))for q in rows(book/'AxialApex.csv')if float(q['EA'])==ea),pair[name][field])
    print('Verified 26 P36 windows, 1,397 rows, 12 Gorkha cuts, 120 device legs, the M6 XY axial pair, nine readbacks, 50 worksheets and',len(entries),'indexed reports.')
if __name__=='__main__':verify()
