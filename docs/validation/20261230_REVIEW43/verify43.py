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
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_43'
previous=report.parent/'REVIEW_42'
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
for name,n in [('Windows',47),('Sources',47),('ReviewChecks',2033),('Sizing',3285)]:
    f=report/(name+'.csv')
    before=rows(previous/f.name)
    after=rows(f)
    assert len(after)==n and before==after[:len(before)],name
    if name!='Sizing':assert f.read_bytes().startswith((previous/f.name).read_bytes())
w=rows(report/'Windows.csv')
assert len({(r['layout'],r['earthquake'],r['direction'],r['part'])for r in w})==47
assert all(len(r['archive_sha256'])==64 and r['archive_url'].startswith('https://github.com/bikenshrestha2024/')for r in w)
assert len(rows(report/'Receipts.csv'))==6
assert len(rows(report/'KocaeliDelta.csv'))==50
from collections import Counter
checks=rows(report/'NewChecks.csv')
assert len(checks)==63 and rows(report/'ReviewChecks.csv')[-63:]==checks
assert Counter((r['role'],r['status'])for r in checks)=={
    ('Screen','WITHIN'):40,('Comparison','REVIEW'):18,('Comparison','WITHIN'):2,
    ('Coverage','NO DATA'):2,('Coverage','N/A'):1}
for r in rows(report/'Governing.csv'):
    assert abs(float(r['total_kN'])-sum(float(r[k]) for k in ('plate_kN','rc_kN','link_kN')))<1e-6
    assert abs(float(r['plate_fraction'])-float(r['plate_kN'])/float(r['total_kN']))<1e-10
for r in rows(report/'Forces.csv'):
    assert abs(float(r['total_kN'])-sum(float(r[k]) for k in ('plate_kN','rc_kN','link_kN')))<1e-6
audit=rows(report/'RecorderCoverage.csv')
assert {r['layout'] for r in audit}=={'M3','M4'} and len(audit)==2
for r in audit:
    path=evidence/'Audit'/(r['layout']+'_Kocaeli_XY')
    cuts=rows(path/'Pier.csv')
    assert len(cuts)==len({c['pier'] for c in cuts})==375
    assert int(r['accepted_states'])=={'M3':3156,'M4':3118}[r['layout']]
    assert int(r['accepted_steps'])+1==int(r['accepted_states'])
    assert r['member_snapshots']=='376' and float(r['member_last_s'])==7.5
    assert r['unread_elements']==r['unavailable_responses']=='0'
    assert float(r['tolerance'])==1e-7 and r['energy_balance']=='PASS'
    assert r['sampled_plate_channels']=='6' and r['simultaneous_shear']=='375'
    for c in cuts:
        assert abs(float(c['V_total_kN'])-sum(float(c[k])for k in ('V_plate_kN','V_RC_kN','V_link_kN')))<1e-6
devices=rows(report/'DevicePairs.csv')
assert len(devices)==len({r['tag']for r in devices})==20
for r in devices:
    for channel in ['force_kN','travel_mm']:
        assert 0<float(r['M4_'+channel])<float(r['M2_'+channel])
models=rows(report/'Prerequisites.csv')
assert sorted(r['layout']for r in models)==['M'+str(i)for i in range(7)]
profiles={r['layout']:r for r in models}
for k,r in profiles.items():
    assert r['study']=='L5R40' and r['acceptance']=='NOT_VERIFIED'
    assert r['modes']==r['header_modes']=='96' and r['headers']=='100'
    assert all(.9<=float(r[c])<=1.00001 for c in ('mass_X','mass_Y','header_mass_X','header_mass_Y'))
    assert abs(float(r['gravity_kN'])-float(r['reaction_kN']))<1e-4
    assert 0<float(r['max_CQC_strength'])<.631 and float(r['T1_s'])>0
    assert int(r['CHS'])==[0,20,0,56,36,112,72][int(k[1])]
    assert int(r['FVD_13'])==(20 if k in ('M2','M4','M6') else 0)
    assert int(r['FVD_25'])==(20 if k=='M6' else 0)
    assert int(r['FVD'])==int(r['FVD_13'])+int(r['FVD_25'])
    if int(r['FVD']):assert (float(r['Cd']),float(r['alpha']))==(5200,.4)
matrix=gzip.decompress((evidence.parent/'20261229_REVIEW42/Trials/Matrix.json.gz').read_bytes())
assert hashlib.sha256(matrix).hexdigest()=='067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea'
cards=json.loads(matrix)
assert len(cards)==len({r['id']for r in cards})==133
for r,j in zip(rows(previous/'TrialWindows.csv'),cards,strict=True):
    assert j['id']==r['id'] and j['enable'] is False and j['plate_schedule_mm']==[55]*5+[36]*20
    assert j['motion_x_sha256']!=j['motion_y_sha256']
    assert hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest()==r['job_sha256']
    if j['layout'] in ('M2','M4','M6'):assert j['plan']['cd']==5200 and j['plan']['alpha']==.4
    for key in ['model_sha256','config_sha256','frame_sha256']:
        assert profiles[j['layout']][key]==j[key]
tickets=rows(report/'Inspections.csv')
assert len(tickets)==len({r['id'] for r in tickets})==114
lookup={j['id']:j for j in cards if j['layout']!='M5'}
assert set(lookup)=={r['id']for r in tickets}
for r in tickets:
    j=lookup[r['id']]
    assert r['status']=='INSPECTED' and r['model_sha256']==j['model_sha256']
    assert hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest()==r['job_sha256']
    assert r['CHS']==profiles[j['layout']]['CHS'] and r['replaced']==profiles[j['layout']]['FVD']
    assert all(len(bytes.fromhex(r[k]))==32 for k in ('inputs_sha256','receipt_sha256'))
prior=evidence.parent/'20261229_REVIEW42/Trials'
with ZipFile(evidence/'Inspections.zip')as z:
    assert len(z.namelist())==len(set(z.namelist()))==112
    used=set()
    for r in tickets:
        key=r['id']+'/Identity.json'
        path=prior/'OtherInspected'/key
        if path.exists():
            raw=path.read_bytes()
        else:
            raw=z.read(key)
            used.add(key)
        assert hashlib.sha256(raw).hexdigest()==r['receipt_sha256']
        a=json.loads(raw)
        assert a['job']==lookup[r['id']] and a['matrix_sha256']==hashlib.sha256(matrix).hexdigest()
        assert a['cuts']==375 and a['actions_per_cut']==24
        assert a['binding']['inputs_sha256']==r['inputs_sha256']
        assert a['binding']['job_sha256']==r['job_sha256']
        assert a['binding']['model_sha256']==r['model_sha256']
        assert a['script_sha256']==digest(prior/'other.py')
        assert a['audit_sha256']==digest(prior/'audit_channels.py')
        assert str(a['braces'])==r['CHS'] and len(a['omitted'])==int(r['replaced'])
    assert used==set(z.namelist())
impact=rows(report/'Impact.csv')
assert len(impact)==578
assert all(r['status'] in ('PENDING','NA')for r in impact if r['method']=='NLTHA' and r['study']!='P36')
assert {r['study'] for r in impact if r['status']=='OVER'}=={'L5R40','C36R40','U55R39'}
assert all(r['member']=='Beam'and r['method']=='MRSM' and 1<float(r['ratio'])<1.02 for r in impact if r['status']=='OVER')
with ZipFile(report/'Depth650_Review_43.xlsx') as z:
    formulas=0
    for f in z.namelist():
        if not f.startswith('xl/worksheets/sheet') or not f.endswith('.xml'):continue
        for cell in ET.fromstring(z.read(f)).findall('.//{*}c'):
            assert cell.get('t')!='e'
            if cell.find('{*}f') is None:continue
            assert math.isfinite(float(cell.findtext('{*}v')))
            formulas+=1
    assert formulas==74,formulas
with ZipFile(report/'Depth650_Review_43.docx')as z:
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==4
    assert '1.051821' in ''.join(doc.itertext())
print('Verified',len(items),'files, 47 P36 intervals, 133 L5 plans, seven models, 114 input inspections and',formulas,'formulas.')

