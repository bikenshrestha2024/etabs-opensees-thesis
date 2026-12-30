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
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_46'
previous=report.parent/'REVIEW_45'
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
from collections import Counter
def zrows(name):
    with gzip.open(evidence/'Pair'/name,'rt',encoding='utf8',newline='')as f:return list(csv.DictReader(f))
def peak(records,k):return max(float(r[k])for r in records)
for n,c in [('FrameLevels',8),('FrameOptions',7),('FrameGroups',63),('LegPair',112),('MemberPair',60),('Header',100),('ColumnFlags',67),('Receivers',168),('WallStoreys',25),('DeviceWindows',20),('SizingTrials',101),('ComparisonPlan',38)]:
    assert len(data(n))==c,n
coupled=data('MemberPair')
legs=data('LegPair')
assert len(set(q['brace']for q in legs))==112 and len(set(q['beam']for q in coupled))==60
assert Counter((q['storey'],q['receiver'])for q in coupled)=={(n,k):(28 if k=='1'else 2) for n in ('13','25')for k in ('0','1')}
assert {r['beam']for r in coupled if float(r['Base'])>1}=={'287','295','321','331'}
assert Counter((r['trial_mm'],r['depth_mm'])for r in coupled if r['receiver']=='1')=={('1375','1168'):4,('1375','1175'):36,('1400','1250'):16}
assert {r['beam']for r in coupled if r['width_mm']==r['trial_mm']}=={'269','341','516','524'}
base_order=None
for k,bad,brace_flags in [('Base',4,18),('A',0,18),('B',0,0),('C',48,0)]:
    assert sum(float(r[k])>1 for r in coupled)==bad
    assert sum(max(float(r[k+'_T']),float(r[k+'_C']))>1 for r in legs)==brace_flags
    t=zrows(k+'Beams.csv.gz')
    keys=[(r['beam'],r['zone'],r['method']) for r in t]
    assert len(t)==len(set(keys))==5334 and len({r['beam']for r in t})==750
    if base_order is None:base_order=keys
    assert keys==base_order
    maxima={}
    for v in t:
        near(v['governing'],max(float(v['tau_MPa'])/4,*(float(v[c])for c in ('moment_use','links','outer','pitch_use','mechanism'))))
        maxima[v['beam']]=max(float(v['governing']),maxima.get(v['beam'],0))
    for r in coupled:near(maxima[r['beam']],r[k])
    assert sum(v>1 for v in maxima.values())==bad
    for detail,r in zip(rows(evidence/'Pair'/(k+'Braces.csv')),legs,strict=True):
        assert detail['brace']==r['brace'] and detail['segment']==r['segment']
        for q,action in [('T','tension'),('C','compression')]:
            near(r[k+'_'+q],float(r[q+'_kN'])/float(detail['design_'+action+'_kN']))
            near(r[q+'_kN'],detail[action+'_history_kN'])
    for r in data('FrameLevels'):
        if r['trial']!=k:continue
        s=r['storey']
        near(r['beam_peak'],peak([v for v in coupled if v['storey']==s and v['receiver']=='1'],k))
        near(r['compression'],peak([v for v in legs if v['storey']==s],k+'_C'))
        near(r['tension'],peak([v for v in legs if v['storey']==s],k+'_T'))
assert len(zrows('ColumnFrames.csv.gz'))==450 and len(zrows('JointDetails.csv.gz'))==900
near(peak(legs,'B_C'),.9868639406744947)
for q in data('SizingTrials'):
    a=[float(q[k])for k in ('baseline','proposed')if q[k]]
    assert all(math.isfinite(v) and v>=0 for v in a)
    if q['status']=='WITHIN':assert a and a[-1]<=1
    if q['status']=='OVER':assert a and a[-1]>1
assert len({tuple(r.values())for r in data('SizingTrials')})==101
a,b=data('ColumnSummary')
assert int(a['samples'])==376*450*2 and int(a['missing_states'])==3161-376
assert int(a['above_one_samples'])==67 and len(set(f['column']for f in data('ColumnFlags')))==7
near(a['peak_PMM'],peak(data('ColumnFlags'),'PMM'))
assert b['retained_below_1pct']=='154' and b['flagged_columns']=='0'
h=single('HeaderSummary')
for c in ('rotation_ratio','shear_design_ratio','sampled_design_ratio','upper_design_ratio','candidate_upper_design_ratio'):
    near(h[c],peak(data('Header'),c))
    assert int(h[c+'_above'])==sum(float(v[c])>1 for v in data('Header'))
assert (h['sampled_design_ratio_above'],h['rotation_ratio_above'])==('83','0')
w=data('WallAlternatives')
for r in data('WallGoverning'):
    near(r['total_V_kN'],sum(float(r[t+'_V_kN'])for t in ('RC','link','plate')))
for n,c in [('baseline_RC','RC_max'),('baseline_NMV','NMV_max'),('candidate_RC','RC_max'),('candidate_NMV','NMV_max')]:
    near(peak(data('WallStoreys'),n),w[0 if n.startswith('base')else -1][c])
assert [r['RC_flags']for r in w[:4]]==['34','38','35','50']
assert sum(int(q['rows']) for q in data('DeviceLevels'))==1282460
assert sum(int(q['device_windows']) for q in data('DeviceLevels'))==520
for row in data('DeviceLevels'):
    near(row['force_ratio'],1.15*1.30**.4*float(row['raw_force_kN'])/3000)
    near(row['terminal_ratio'],(1.3*float(row['raw_terminal_mm'])+10)/125)
ifc_digests={}

for source in ['TAPER28/RevitIFC','REVIEW32/TrialF_IFC','REVIEW40/Plate40_IFC','REVIEW42/Plate42_IFC']:
    with ZipFile(evidence.parent/('20261229_'+source+'.zip')) as archive:
        for member in archive.namelist():
            if member.endswith('.ifc'):
                assert member not in ifc_digests
                ifc_digests[member]=hashlib.sha256(archive.read(member)).hexdigest()
with ZipFile(evidence/'Pair46_IFC.zip')as z:
    for q in data('IFC46'):
        raw=z.read(q['file'])
        assert raw.count(b'IFCCIRCLEHOLLOWPROFILEDEF(')==112 and raw.count(b'IFCBEAM(')>=750
        ifc_digests[q['file']]=hashlib.sha256(raw).hexdigest()
assert len(ifc_digests)==len(data('Coordination46'))==38
for q in data('Coordination46'):assert ifc_digests[Path(q['file']).name]==q['sha256']
builds=data('BuildPair')
with ZipFile(evidence/'Pair46_Models.zip')as z:
    assert z.testzip()is None and len(z.namelist())==4
    for r in rows(evidence/'Pair46_Files.csv'):
        block=z.read(r['file'])
        assert hashlib.sha256(block).hexdigest()==r['sha256'] and block.count(b'${WORKSPACE}')==int(r['substitutions'])
        pin,=[a for a in builds if a['variant']==r['variant']]
        assert pin[r['role']+'_sha256']==r['source_sha256']
        if r['role']=='model':
            m=json.loads(block)
            assert len(m['shells'])==10400 and m['config_sha256']==pin['config_sha256']
            braces=[v for v in m['frames']if v['category']=='BRACE']
            assert len(braces)==112
            for v in braces:
                d,t=v['properties']['round_m']
                near(d*1000,pin['OD_mm']);near(t*1000,pin['t_mm'])
            del m,braces
        else:
            cfg=json.loads(block)
            assert cfg['core_trial']['plate_schedule_mm']==[55]*5+[36]*20
            for q in coupled:
                near(q['trial_mm'],cfg['beam_widths_mm'][q['beam']]);near(q['depth_mm'],cfg['beam_depths_mm'][q['beam']])
near(float(builds[1]['dead_kN'])-float(builds[0]['dead_kN']),builds[1]['CHS_delta_kN'])
win={v['id']:v for v in rows(previous.parent/'REVIEW_42/TrialWindows.csv') if v['layout']=='M5'}
assert len(win)==19 and len({r['event']for r in win.values()})==8
plan=data('ComparisonPlan')
assert {(v['trial'],v['parent_id'])for v in plan}=={(k,j)for k in ['A','B']for j in win}
for r in plan:
    parent=win[r['parent_id']]
    assert parent['job_sha256']==r['parent_job_sha256'] and parent['axis']==r['axis'] and parent['event']==r['event']
    for k in ('start_s','duration_s','end_s'):near(parent[k],r[k])
    assert r['model_sha256']==next(v['model_sha256']for v in builds if v['variant']==r['trial'])
response=data('Response46')
assert [r['variant']for r in response]==['L5R40','A','B']
assert all(r['modes']=='96' and r['supports']=='32' and r['baseline']=='VERIFIED' and min(float(r['mass_'+k+'_pct'])for k in 'XY')>=90 and abs(float(r['residual_kN']))<1e-4 for r in response)
binding=rows(evidence/'Bindings/Summary.csv')
assert binding[0]['mechanical_frame_sha256']==binding[1]['mechanical_frame_sha256']
for r,b,v in zip(response[1:],builds,binding,strict=True):
    assert r['model_sha256']==b['model_sha256']==v['model_sha256'] and r['config_sha256']==b['config_sha256']==v['config_sha256']
    assert (v['total'],v['changed_segments'],v['steel_centroids_changed'])==('3750','248','0')
    near(r['applied_kN'],b['full_D_L_kN'])
    near(r['reaction_kN'],r['applied_kN'])
with ZipFile(report/'Depth650_Review_46.xlsx')as z:
    fx=0
    assert z.testzip()is None
    for i in range(1,12):
        cells={c.get('r'):c for c in ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml')).findall('.//{*}c')}
        def num(addr):return float(cells[addr].findtext('{*}v'))
        for pos,cell in cells.items():
            assert cell.get('t')!='e'
            if cell.find('{*}f')is None:continue
            fx+=1
            k,j=pos[0],pos[1:]
            if i==3:near(num(pos),num('I'+j)-num('H'+j))
            else:
                assert (i,k) in [(2,'L'),(4,'J'),(4,'K')]
                near(num(pos),max(num(c+j)for c in {'L':'EFG','J':'FG','K':'HI'}[k]))
    assert fx==292
with ZipFile(report/'Depth650_Review_46.docx')as z:
    assert z.testzip()is None
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==6 and '0.98734' in ''.join(doc.itertext())
print('Review 46 verified',len(items),'files, 2 assemblies, 38 paired windows planned, 60 beams, 112 braces, 38 IFCs, 292 formulas.')
