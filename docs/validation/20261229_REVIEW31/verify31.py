"""Offline validation of Review 31. Python 3.11+, no solver or network."""
from pathlib import Path
import csv,json,hashlib,gzip,math,zipfile
from xml.etree import ElementTree as ET

if not __debug__:raise RuntimeError('Enable assertions')
here=Path(__file__).resolve().parent
repo=here.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_31'
def sha(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig',newline='')as s:return list(csv.DictReader(s))
def tab(n):return rows(book/(n+'.csv'))
def same(a,b):assert math.isclose(float(a),float(b),rel_tol=1.e-8,abs_tol=1.e-8),(a,b)
def key(r):return r['layout'],r['state'],r['case']
for file,digest in json.loads((here/'Hashes.json').read_bytes()).items():assert sha(here/file)==digest,file
ix=[r for r in rows(repo/'REPORTS/INDEX.csv')if (repo/'REPORTS'/r['file']).parent==book]
assert len(ix)==len(set(r['file'] for r in ix))==len(list(book.iterdir()))
assert all(sha(repo/'REPORTS'/r['file'])==r['sha256'] for r in ix)
proof=json.loads((here/'PreviewStatus.json').read_bytes())
assert [r['layout'] for r in proof]==['M0','M1','M5']
for p in proof:
    assert p['complete']==len(p['stages'])==13 and set(p['stages'].values())=={'DONE'} and p['design_acceptance']=='NOT_VERIFIED'
gravity,=tab('M6Gravity')
assert gravity['design']=='NOT_VERIFIED' and len(tab('M6Supports'))==len({r['node_tag']for r in tab('M6Supports')})==32
same(math.fsum(float(r['rz_kN'])for r in tab('M6Supports')),gravity['gravity_kN'])
assert len(tab('M6LoadPath'))==6 and all(r['status']=='PASS'for r in tab('M6LoadPath'))
same(math.fsum(float(r['applied_kN'])for r in tab('M6LoadPath')),gravity['gravity_kN'])
assert len(tab('M6SupportTerms'))==6 and abs(sum(float(r['Fz_kN']) for r in tab('M6SupportTerms')))<.02
assert len(tab('PreviewMRSM'))==36 and len(tab('PreviewModal'))==12 and len(tab('PreviewESM'))==12
for r in tab('PreviewModal'):assert float(r['mass_percent'])>=90 and int(r['modes'])==96
for r in tab('PreviewESM')+tab('PreviewMRSM'):
    same(float(r['drift'])/float(r['limit']),r['use'])
    assert 0<float(r['use'])<1
for r in tab('PreviewMRSM')+tab('PreviewCombinationScale'):
    same(max(1,float(r['ESM_kN'])/float(r['raw_kN'])),r['force_scale'])
    same(float(r['raw_kN'])*float(r['force_scale']),r['scaled_kN'])
    if 'mass_percent'in r:assert float(r['mass_percent'])>=90
    else:
        same(r['displacement_scale'],1)
        if r['layout']=='M5':
            a=[v for v in tab('M5Stories') if key(v)==key(r)]
            assert {int(t['story_number']) for t in a}==set(range(1,26))
            same(max(float(i['design_drift_ratio'])for i in a),r['drift'])
for state,num in [('ULS',16),('SLS',8)]:
    with zipfile.ZipFile(here/f'M5_{state}_Forces.zip')as z:
        assert len(z.namelist())==1+3*num and z.testzip()is None
        assert len(tab('M5'+state))==num
        for r in tab('M5'+state):
            assert hashlib.sha256(z.read('Source.json')).hexdigest()==r['source_sha256']==proof[-1]['hashes']['MRSM_combos_'+state]
            for f,k,n in [('Supports','support',33),('Native_Wall_Section_Actions','walls',950),('Native_Member_Component_Envelopes','frames',7724)]:
                a=z.read(r['combination']+'/'+f+'.csv')
                assert hashlib.sha256(a).hexdigest()==r[k+'_sha256']and len(a.splitlines())==n+1
with gzip.open(here/'Y12Modes.json.gz','rt')as f:d=json.load(f)
assert len(d['modes'])==18 and len(d['correlations'])==6
assert len(tab('CentrePier'))==len(set(key(r) for r in tab('CentrePier')))==18 and len(tab('Membrane'))==144
for r in tab('CentrePier'):
    row,=[m for m in d['modes']if key(m)==key(r)]
    v=row['mode_Fy_kN']
    rho=d['correlations'][row['rho_id']]
    assert len(v)==len(rho)==96 and all(len(a)==96 for a in rho)
    raw=math.sqrt(math.fsum(v[i]*v[j]*rho[i][j] for i in range(96) for j in range(96)))
    same(raw,r['raw_Fy_kN'])
    same(raw*float(r['scale']),r['recovered_Fy_kN'])
    assert abs(float(r['recovered_Fy_kN'])-float(r['reported_family_Fy_kN']))<.001
    assert float(r['modal_balance_kN'])<1.e-7
    spectral,=[s for s in tab('PreviewMRSM') if key(s)==key(r)]
    same(spectral['force_scale'],r['scale'])
    group=[g for g in tab('Geometry') if g['layout']==r['layout']]
    assert len(group)==len(set(g['nodes'] for g in group))==8
    same(sum(float(g['y_end_m'])-float(g['y_start_m'])for g in group),6.)
    pairs=[m for m in tab('Membrane') if key(m)==key(r)]
    assert len(pairs)==8
    assert {(i['rc_tag'],i['plate_tag']) for i in pairs}=={(g['rc_tag'],g['plate_tag']) for g in group}
    for i in pairs:
        rc,steel=float(i['rc_kN_m']),float(i['plate_kN_m'])
        same(steel/(rc+steel),i['membrane_fraction'])
        same(i['membrane_fraction'],.526275787 if r['state']=='ULS' else .442438294)
with zipfile.ZipFile(book/'Depth650_Review_31.xlsx') as z:
    assert z.testzip()is None and len(ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'))==6
    for i,name,field in [(2,'PreviewMRSM','use'),(3,'PreviewESM','use'),(4,'CentrePier','recovered_Fy_kN'),(5,'Membrane','membrane_fraction')]:
        doc=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
        assert not doc.findall('.//{*}c[@t="e"]')
        a=[c for c in doc.findall('.//{*}c') if c.find('{*}f') is not None]
        assert len(a)==len(tab(name))
        for c,r in zip(a,tab(name)):same(c.find('{*}v').text,r[field])
with zipfile.ZipFile(book/'Depth650_Review_31.docx')as z:
    assert z.testzip() is None and len(ET.fromstring(z.read('word/document.xml')).findall('.//{*}tbl'))==2
print('Verified 39 stages, 36 spectra, 24 M5 combinations, 300 storey rows, 18 signed modal combinations, 144 shell pairs and both Office reports.')
