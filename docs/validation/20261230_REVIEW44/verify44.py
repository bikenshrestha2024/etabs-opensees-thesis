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
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_44'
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
def select(group,key,ea):return [r for r in group if float(r[key])==ea]
identity=json.loads((evidence/'Identity.json').read_bytes())
assert identity['changed_parameters']==['beam_axial_stiffness_ratio']
runs=data('AxialRunsYX')
assert [float(r['beam_EA'])for r in runs]==[1e-5,1.0]
assert runs[0]['run']==identity['source'] and runs[1]['run']!=runs[0]['run']
assert len({r['design_sha256']for r in runs})==1
assert [r['config_sha256']for r in runs]==[identity[k]for k in ('baseline','trial')]
frozen=rows(previous/'Windows.csv')
assert len(frozen)==47 and [w['run']for w in frozen if w['run'] in {r['run']for r in runs}]==[identity['source']]
prior={r['key']:r for r in rows(previous/'ReviewChecks.csv')if r['run']==identity['source']}
receipts=list((evidence/'Release').glob('*.verified.json'))
assert len(receipts)==3
for file in receipts:
    q=json.loads(file.read_bytes())
    assert q['run']==runs[1]['run'] and len(bytes.fromhex(q['sha256']))==32 and q['bytes']>0
    assert q['url']=='https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/'+file.name.removesuffix('.verified.json')
    if '.zip.' in file.name:
        assert q['bytes']==208368697 and q['sha256']=='ddcac24561e3c200cfce6c25559ff4094959de8f7fb9ab2635077693d68f4d6b'
sources={}
for file,n in [('Axial/AxialSourcesYX.csv',642),('Response/SourcesYX.csv',737),('Device/SourceDigests.csv',45)]:
    refs=rows(evidence/file)
    assert len(refs)==len({(r['run'],r['file'])for r in refs})==n
    for r in refs:
        key=r['run'],Path(r['file']).name
        assert len(bytes.fromhex(r['sha256']))==32
        assert sources.setdefault(key,r['sha256'])==r['sha256']
with gzip.open(evidence/'BeamSegmentsYX.csv.gz','rt',encoding='utf8') as fp:
    segments=list(csv.DictReader(fp))
assert len(segments)==6600
assert len(data('MemberYX'))==64 and len(data('CutsYX'))==750 and len(data('Devices'))==80
assert len(data('ReceiversYX'))==120 and len(data('ChannelsYX'))==64
for idx,(run,cov) in enumerate(zip(runs,data('CoverageYX'),strict=True)):
    ea=float(run['beam_EA'])
    assert cov['run']==run['run'] and cov['model_sha256']==identity['model_sha256']==run['model_sha256']
    assert sources[(run['run'],'Inputs.json')]==run['inputs_sha256']
    assert [int(cov[k])for k in ('beam_segments','column_segments','wall_shells','cuts','signed_plate_channels','coupling_beams','brace_segments','FVD_legs')]==[3300,450,3200,375,6,100,72,40]
    assert cov['Cd']=='5200' and float(cov['alpha'])==.4
    assert cov['gate']=='TRUNCATED_DIAGNOSTIC' and cov['recorder_status']=='COMPLETE'
    assert cov['steps']==run['accepted_steps']==('3230','3255')[idx]
    assert cov['bisections']==run['bisections']==('230','255')[idx]
    assert float(cov['tolerance'])==1e-7 and cov['relaxed']=='False' and cov['history_rows']=='376'
    motion=select(data('MotionYX'),'beam_EA',ea)
    assert {(r['axis'],r['component'])for r in motion}=={('X','B'),('Y','A')}
    assert len(motion)==2 and max(float(r['max_abs_error_m_s2']) for r in motion)<1e-10
    checks=select(data('MemberYX'),'EA',ea)
    assert len(checks)==len({r['key']for r in checks})==32 and len({r['member']for r in checks})==7
    assert all(r['run']==run['run'] and r['direction']=='YX' and r['layout']=='M6' for r in checks)
    assert {r['key']for r in checks if r['status']=='OVER'}==(set() if idx==0 else {'beam_shear','beam_shear_torsion'})
    assert sum(r['role']=='Screen'for r in checks)==21
    assert sum(r['status']=='REVIEW'for r in checks)==(8,7)[idx]
    assert sum(r['status']=='NO DATA'for r in checks)==1
    if idx==0:
        for r in checks:
            if r['ratio']:near(r['ratio'],prior[r['key']]['ratio'],2e-5)
    beams=select(segments,'EA',ea)
    assert len(beams)==len({r['tag']for r in beams})==3300 and len({r['beam']for r in beams})==750
    for b in beams:
        shear=math.hypot(float(b['Vy_kN']),float(b['Vz_kN']))
        applied=shear+1600*min(abs(float(b['torque_kNm'])),float(b['cap_kNm']))/float(b['width_mm'])
        near(applied,b['combined_kN'])
        near(applied/float(b['limit_kN']),b['combined_ratio'])
    for key,ch,n,objs in [('combined_ratio','beam_shear_torsion',155,76),('bound_ratio','beam_shear',117,64)]:
        above=[b for b in beams if float(b[key])>1]
        assert len(above)==idx*n and len({r['beam']for r in above})==idx*objs
        near(max(float(r[key])for r in beams),next(c['ratio']for c in checks if c['key']==ch))
    assert all(float(b['combined_ratio'])>1 for b in beams if float(b['bound_ratio'])>1)
    controls=select(data('Devices'),'beam_EA_factor',ea)
    assert len({r['tag']for r in controls})==40 and Counter(c['storey']for c in controls)=={'13':20,'25':20}
    agg,=select(data('Aggregate'),'beam_EA_factor',ea)
    assert agg['unexplained_missing_tags']=='0' and agg['replaced_host_tags']=='40' and agg['terminal_ends']=='7644'
    assert float(agg['all_step_balance_max_diff_kJ'])<1e-8 and agg['sign']=='UNVERIFIED'
    near(sum(float(r['Fdu_kJ'])for r in controls),agg['Fdu_kJ'])
    near(agg['Fdu_kJ'],next(v[('EA_0_00001','EA_1')[idx]]for v in data('AxialPairYX')if v['metric']=='FVD terminal work'))
    cuts=select(data('CutsYX'),'beam_EA',ea)
    assert len(cuts)==len({c['cut']for c in cuts})==375
    assert sum(float(c['sampled_NMV_reference'])>1 for c in cuts)==(13,4)[idx]
    assert sum(c['RC_sample_status']=='AT_OR_ABOVE_STRESS_REFERENCE' for c in cuts)==(19,25)[idx]
    assert sum(c['RC_sample_status']=='LINK_UNRESOLVED' for c in cuts)==150
    for c in cuts:
        assert float(c['plate_mm'])==36 and float(c['net_RC_mm'])==564
        if c['link_kN']=='':
            assert c['RC_at_total_sample_kN']=='' and c['RC_sample_status']=='LINK_UNRESOLVED'
        else:
            near(c['sampled_total_kN'],sum(float(c[k])for k in ('plate_at_total_sample_kN','link_kN','RC_at_total_sample_kN')))
assert len(data('BeamFlagsYX'))==155
assert {(r['storey'],r['member']) for r in data('FlagsYX')}=={('4','784'),('5','810')}
assert all(float(r['native_cover_min'])<=-float(r['loss_limit_abs']) and float(r['native_core_ratio'])<1 for r in data('FlagsYX'))
with ZipFile(report/'Depth650_Review_44.xlsx')as book:
    fx=0
    for i in range(1,8):
        for cell in ET.fromstring(book.read(f'xl/worksheets/sheet{i}.xml')).findall('.//{*}c'):
            assert cell.get('t')!='e'
            if cell.find('{*}f')is None:continue
            fx+=1
            v=cell.findtext('{*}v')
            if v=='n.a.':assert i==2 and cell.get('r')in ('F23','F31','F32','F33')
            else:assert math.isfinite(float(v))
    assert fx==239
with ZipFile(report/'Depth650_Review_44.docx')as z:
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==4 and '1.20697' in ''.join(doc.itertext())
print('Review 44 verified',len(items),'files, 2 EA cases, 6600 segments, 750 sampled cuts, 80 device records, 64 governing checks and 239 formulas.')
