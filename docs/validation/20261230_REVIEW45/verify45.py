"""Offline verification, from the repository or Downloads. No solver and no network."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError('Enable assertions')
evidence=Path(__file__).resolve().parent
root=evidence.parents[2]
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_45'
previous=report.parent/'REVIEW_43'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as fp:return list(csv.DictReader(fp,strict=True))
def digest(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
items=rows(evidence/'Evidence.csv')
assert len(items)==len({v['path'] for v in items})
for r in items:
    f=root/r['path']
    assert f.resolve().is_relative_to(root)
    assert f.stat().st_size==int(r['bytes']) and digest(f)==r['sha256'],f
index=rows(root/'REPORTS/INDEX.csv')
for f in report.iterdir():
    if f.is_file():
        assert [r['sha256'] for r in index if r['file']==f.relative_to(root/'REPORTS').as_posix()]==[digest(f)],f
from collections import Counter
def near(a,b,rtol=1e-8):
    assert math.isclose(float(a),float(b),rel_tol=rtol,abs_tol=1.e-8),(a,b)
def data(name):return rows(report/(name+'.csv'))
def single(name):
    row,=data(name)
    return row
def load(f):return json.loads(f.read_bytes())
for name,count in [('Windows',48),('Sources',48),('Sizing',3316),('ReviewChecks',2064)]:
    new=data(name)
    prior=rows(previous/(name+'.csv'))
    assert len(new)==count and prior==new[:len(prior)]
for name in ['Windows','Sources']:
    assert len({(v['layout'],v['earthquake'],v['direction'],v['part']) for v in data(name)})==48
flag,=[row for row in data('ReviewChecks') if row['status']=='OVER']
assert (flag['layout'],flag['earthquake'],flag['direction'])==('M5','Gorkha','XY')
near(flag['ratio'],1.0518206367956968)
assert Counter((v['role'],v['status']) for v in data('NewChecks'))=={
    ('Screen','WITHIN'):19,('Comparison','REVIEW'):9,('Comparison','WITHIN'):1,
    ('Coverage','NO DATA'):1,('Coverage','N/A'):1}
assert len(data('Receipts'))==3
assert len(data('KocaeliDelta'))==25
p,l=data('Response45')
assert [p['study'],l['study']]==['P36','L5R40']
assert p['model_sha256']!=l['model_sha256']
assert p['inputs_sha256']==data('Windows')[-1]['inputs_sha256']==single('Solver')['inputs_sha256']
for k in ['source_x','source_y','motion_scale','tolerance','relaxed']:
    assert p[k]==l[k]
for model,states,cuts in [(p,3173,172),(l,3161,160)]:
    assert int(model['states'])==states and int(model['bisections'])==cuts and int(model['relaxed'])==0
    assert int(model['modal_count'])==40 and min(float(model[c]) for c in ['x_mass_pct','y_mass_pct'])>=90
    near(model['tolerance'],1e-7)
    near(model['motion_scale'],1)
ifc_digests={}
for source in ['TAPER28/RevitIFC','REVIEW32/TrialF_IFC','REVIEW40/Plate40_IFC','REVIEW42/Plate42_IFC']:
    with ZipFile(evidence.parent/('20261229_'+source+'.zip')) as archive:
        for member in archive.namelist():
            if member.endswith('.ifc'):
                assert member not in ifc_digests
                ifc_digests[member]=hashlib.sha256(archive.read(member)).hexdigest()
for file,folder,count in [('IFC.csv','',28),('../REVIEW_40/IFC40.csv','Plate40',2),('../REVIEW_42/IFC42.csv','Plate42',6)]:
    assignments=rows(report/file)
    assert len(assignments)==count
    for a in assignments:assert ifc_digests[a['file']]==a['sha256']
for coord,model in zip(data('Coordination45'),[p,l],strict=True):
    assert ifc_digests[Path(coord['file']).name]==coord['sha256'] and coord['model_sha256']==model['model_sha256']
jobs=rows(report.parent/'REVIEW_42/TrialWindows.csv')
assert len(jobs)==len({j['id'] for j in jobs})==133 and len({j['event'] for j in jobs})==8
pub=single('L5Published')
audit=single('L5Audit')
summary=single('L5CutSummary')
job=jobs[0]
assert job['id']==pub['id']==summary['job']=='L5R40_M5_Kocaeli_XY_ULS_1'
assert job['model_sha256']==audit['model_sha256']==summary['model_sha256']==pub['model_sha256']==l['model_sha256']
trial=evidence/'Trial'
identity=load(trial/'Identity.json')
finished=load(trial/'Finished.json')
capture=load(trial/'Capture.json')
receipt=load(trial/'Receipt.json')
asset,=(evidence/'Archive'/job['id']).glob('*.verified.json')
release=load(asset)
assert release['url']==pub['archive_url'] and release['sha256']==pub['archive_sha256'] and int(pub['bytes'])==release['bytes']
assert release['finished_sha256']==digest(trial/'Finished.json')
assert digest(trial/'Identity.json')==finished['identity_sha256']
assert finished['completed_sha256']==l['completed_sha256']==pub['completed_sha256']
assert job['job_sha256']==pub['job_sha256']==identity['binding']['job_sha256']
assert digest(trial/'Receipt.json')==capture['receipt_sha256']
assert receipt['data_sha256']==pub['signed_sha256']==finished['signed']['data_sha256']
assert len(set(receipt['channels']))==24 and len(receipt['cuts'])==375
assert receipt['states']==3161==int(pub['states'])==int(audit['accepted_states'])
assert audit['gate']==pub['status']=='TRUNCATED_DIAGNOSTIC' and audit['energy_balance']=='PASS'
assert audit['design_release']=='NO' and audit['unread_elements']==audit['unavailable_responses']=='0'
assert [int(audit[k])for k in ['beam','column','brace','coupling_beam','wall','plate','fvd','member_snapshots']]==[3300,450,112,100,3200,3200,0,376]
assert len(data('L5Channels'))==641 and len(data('L5Braces'))==112
assert int(summary['state_cut_pairs'])==3161*375
cuts=data('L5Cuts')
assert len(cuts)==len({c['cut'] for c in cuts})==375
assert {(c['pier'],float(c['z_m'])) for c in cuts}=={tuple(v) for v in receipt['cuts']}
for c in cuts:
    assert float(c['plate_mm'])==(55 if int(c['storey'])<=5 else 36)
    near(float(c['plate_mm'])+float(c['net_mm']),600)
    assert 2.125<=float(c['total_record_s'])<=9.625001
    for act in receipt['channels'][:6]:
        near(c['total_'+act],sum(float(c[k+'_'+act])for k in ('rc','plate','link')),1e-11)
        assert float(summary['max_'+act.rsplit('_',1)[0]+'_residual_'+act.rsplit('_',1)[1]])<1e-7
    near(c['pier_screen'],1.3*abs(float(c['total_V_kN']))/float(c['capacity_kN']))
for field,key in [('pier_screen','pier_cut'),('plate_screen','plate_cut'),('NMV_reference','NMV_cut'),('RC_stress_reference','RC_cut')]:
    peak=max(cuts,key=lambda c:float(c[field]))
    near(peak[field],summary[field])
    assert peak['cut']==summary[key]
assert sum(float(c['NMV_reference'])>1 for c in cuts)==11
assert sum(float(c['RC_stress_reference'])>=1 for c in cuts)==34
with gzip.open(evidence/'Members'/pub['id']/'Details.csv.gz','rt',encoding='utf-8-sig',newline='')as fp:
    detail=list(csv.DictReader(fp,strict=True))
assert len(detail)==len({(r['key'],r['storey'],r['object'])for r in detail})==39409
assert {r['model_sha256'] for r in detail}=={l['model_sha256']}
for item in data('L5Inventory'):
    values=[float(d['ratio']) for d in detail if d['key']==item['key']]
    assert len(values)==int(item['entries'])==int(item['expected'] or audit['wall'])
    assert all(map(math.isfinite,values)) and sum(v>1 for v in values)==int(item['above_one'])
    near(max(values),item['peak'])
impact=data('Impact')
assert len(impact)==len({tuple(r[k] for k in ('study','layout','method','axis','member','check')) for r in impact})
result=[r for r in impact if (r['study'],r['layout'],r['method'],r['axis'])==('L5R40','M5','NLTHA','XY')]
assert Counter(r['status'] for r in result)==dict(WITHIN=18,REFERENCE=4,REVIEW=11,NA=1)
with ZipFile(report/'Depth650_Review_45.xlsx')as book:
    fx=0
    assert book.testzip() is None
    for i in range(1,9):
        cells={c.get('r'):c for c in ET.fromstring(book.read(f'xl/worksheets/sheet{i}.xml')).findall('.//{*}c')}
        def number(addr):return float(cells[addr].findtext('{*}v'))
        for addr,cell in cells.items():
            assert cell.get('t')!='e'
            if cell.find('{*}f')is None:continue
            fx+=1
            col,num=addr[0],addr[1:]
            if i==2:
                assert col=='F'
                near(number(addr),number('E'+num)/number('D'+num)-1)
            else:
                assert i==3 and col in 'KLMN'
                total=number('G'+num)
                if col=='K':near(number(addr),total-sum(number(c+num) for c in 'HIJ'))
                else:near(number(addr),number(dict(L='H',M='I',N='J')[col]+num)/total)
    assert fx==1511
with ZipFile(report/'Depth650_Review_45.docx')as z:
    assert z.testzip() is None
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==5 and '1.64333' in ''.join(doc.itertext())
print('Review 45 verified',len(items),'files, 48 P36 windows, 1 revised trial, 375 signed cuts, 39409 checks, 36 IFCs and 1511 formulas.')
