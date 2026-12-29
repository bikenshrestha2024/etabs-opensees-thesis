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
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_42'
previous=report.parent/'REVIEW_41'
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
for name,n in [('Windows',45),('Sources',45),('ReviewChecks',1970),('Sizing',3222)]:
    f=report/(name+'.csv')
    before=rows(previous/f.name)
    after=rows(f)
    assert len(after)==n and before==after[:len(before)],name
    if name!='Sizing':assert f.read_bytes().startswith((previous/f.name).read_bytes())
w=rows(report/'Windows.csv')
assert len({(r['layout'],r['earthquake'],r['direction'],r['part'])for r in w})==45
assert all(len(r['archive_sha256'])==64 and r['archive_url'].startswith('https://github.com/bikenshrestha2024/')for r in w)
assert len(rows(report/'Receipts.csv'))==6
assert len(rows(report/'KocaeliDelta.csv'))==50
assert len(rows(report/'TrialWindows.csv'))==133
checks=rows(report/'NewChecks.csv')
assert len(checks)==59 and sum(r['role']=='Screen' and r['status']=='WITHIN'for r in checks)==38
for r in rows(report/'Governing.csv'):
    assert abs(float(r['total_kN'])-sum(float(r[k]) for k in ('plate_kN','rc_kN','link_kN')))<1e-6
    assert abs(float(r['plate_fraction'])-float(r['plate_kN'])/float(r['total_kN']))<1e-10
matrix=gzip.decompress((evidence/'Trials/Matrix.json.gz').read_bytes())
assert hashlib.sha256(matrix).hexdigest()=='067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea'
cards=json.loads(matrix)
assert len(cards)==len({r['id']for r in cards})==133
for r,j in zip(rows(report/'TrialWindows.csv'),cards,strict=True):
    assert j['id']==r['id'] and j['enable'] is False and j['plate_schedule_mm']==[55]*5+[36]*20
    assert j['motion_x_sha256']!=j['motion_y_sha256']
    assert hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest()==r['job_sha256']
    if j['layout'] in ('M2','M4','M6'):assert j['plan']['cd']==5200 and j['plan']['alpha']==.4
def load(file):
    return json.loads(file.read_bytes())
m6=evidence/'Wide/Packs/M6'
header=load(evidence/'L5/M6/Elastic/headerReceipt.json')
baseline=load(evidence/'L5/M6/Elastic/Baseline.json')
proof=load(m6/'Evidence.json')
assert header['modes']==96 and header['count']==100 and min(header['mass'].values())>=.9
assert all(j['status']=='DONE' for j in baseline['jobs']) and len(baseline['jobs'])==3
assert proof['baseline_sha256']==baseline['baseline_sha256']
assert proof['header_receipt_sha256']==digest(evidence/'L5/M6/Elastic/headerReceipt.json')
assert proof['verified_sha256']==digest(m6/'Verified.json')
assert len(set(proof['damper_hosts']['frames']))==40
assert header['sha256']==proof['header_sha256']==load(m6/'Verified.json')['header_sha256']
assert len(rows(m6/'HeaderMap.csv'))==100
for card in cards:
    if card['layout']=='M6':
        assert card['model_sha256']==proof['model_sha256']==header['model_sha256']==baseline['model_sha256']
    if card['layout']=='M6' and card['plan']['event']=='Kocaeli':
        ident=load(evidence/'Trials/OtherInspected'/card['id']/'Identity.json')
        assert ident['job']==card and len(ident['omitted'])==40 and ident['braces']==72
        assert ident['script_sha256']==digest(evidence/'Trials/other.py')
        assert ident['audit_sha256']==digest(evidence/'Trials/audit_channels.py')
for table in ('ReceiverSections','ReceiverSegments','ReceiverWeights'):
    assert len({digest(evidence/'Wide/Trial'/f'M{i}'/(table+'.csv')) for i in range(7)})==1
impact=rows(report/'Impact.csv')
assert len(impact)==529
assert all(r['status'] in ('PENDING','NA')for r in impact if r['method']=='NLTHA' and r['study']!='P36')
assert {r['study'] for r in impact if r['status']=='OVER'}=={'L5R40','C36R40','U55R39'}
assert all(r['member']=='Beam'and r['method']=='MRSM' and 1<float(r['ratio'])<1.02 for r in impact if r['status']=='OVER')
for tag in ('C36R40','L5R40','U55R39'):
    key=evidence/'Components'/tag
    assert len(rows(evidence/'Elastic'/tag/'WallLines.csv'))==450
    for k,n in [('Beams',5334),('Braces',336),('Columns',1350),('Headers',600),('TrialDetail',144)]:
        with gzip.open(key/(k+'.csv.gz'),'rt',encoding='utf8')as fp:assert len(list(csv.DictReader(fp)))==n
    assert len(rows(key/'Peaks.csv'))==52
    assert all(float(t['peak'])<1 for t in rows(key/'Width.csv')if t['width_mm']=='1225')
with ZipFile(evidence/'Plate42_IFC.zip')as z:
    assert len(z.namelist())==6
    for r in rows(report/'IFC42.csv'):
        assert hashlib.sha256(z.read(r['file'])).hexdigest()==r['sha256']
        assert r['piers']=='225'and r['skins']=='450'
assert len(rows(report/'Impacts.csv'))==194
with ZipFile(report/'Depth650_Review_42.xlsx') as z:
    formulas=0
    for f in z.namelist():
        if not f.startswith('xl/worksheets/sheet') or not f.endswith('.xml'):continue
        for cell in ET.fromstring(z.read(f)).findall('.//{*}c'):
            assert cell.get('t')!='e'
            if cell.find('{*}f') is None:continue
            assert math.isfinite(float(cell.findtext('{*}v')))
            formulas+=1
    assert formulas==331,formulas
with ZipFile(report/'Depth650_Review_42.docx')as z:
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==3
    assert '1.051821' in ''.join(doc.itertext())
print('Verified',len(items),'files, 45 P36 intervals, 133 L5 plans, 194 matched effects and',formulas,'formulas.')
