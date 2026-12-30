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
report=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_47'
previous=report.parent/'REVIEW_46'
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
import runpy
import os
os.chdir(root)
runpy.run_path(str(evidence/'Wall/check47.py'))['main']()
replay=runpy.run_path(str(evidence/'compare47.py'))['create']()
for name,rr in replay.items():
    assert data(name)==[{k:str(v)for k,v in r.items()}for r in rr],name
assert data('SizingTrials')[:101]==rows(previous/'SizingTrials.csv') and len(data('SizingTrials'))==143
assert len(data('Receivers'))==112 and len(data('Levels'))==4 and len(data('PlateReference'))==900
plan=rows(previous/'ComparisonPlan.csv')
pins=rows(evidence/'Response/PhaseSources.csv')
assert len(pins)==32
bars=rows(evidence/'BarsFull/WallBars.csv')
alt=load(evidence/'BarsFull/Alternative.json')
f=root/'docs/validation/20261229_REVIEW40/Frames/Tables/WallAndHeader.json'
assert alt['original']==digest(f)
orig={r['pier']:r for r in load(f)['walls']}
trial={r['pier']:r for r in alt['walls']}
assert len(bars)==len(orig)==225 and len(trial)==len(alt['walls'])==195
assert set(trial)=={r['pier']for r in bars if int(r['changed'])}
for w in bars:
    k=w['pier']
    a,b=orig[k],trial.get(k,orig[k])
    for par in a:
        if par not in ['horizontal_bars','horizontal_ratio','web_bars','web_ratio']:assert a[par]==b[par]
    for par in ('web','horizontal'):
        assert a[par+'_ratio']<=b[par+'_ratio']
        for q,prefix in [(a,''),(b,'trial_')]:
            dia,pitch=q[par+'_bars']
            assert w[prefix+par]=='D%g at %g'%(dia,pitch)
            near(q[par+'_ratio'],math.pi*dia**2/2/pitch/q['thickness_mm'])
for stack in {v['stack']for v in orig.values()}:
    by_floor=sorted([trial.get(k,v)for k,v in orig.items()if v['stack']==stack],key=lambda v:v['z_m'])
    assert len(by_floor)==25
    assert all(a['web_ratio']>=b['web_ratio'] for a,b in zip(by_floor,by_floor[1:]))
headers=rows(evidence/'Header/Verified/HeaderEnvelope.csv')
assert len(headers)==300 and len(rows(evidence/'Header/Verified/HeaderSources.csv'))==63
for m in 'AB':
    profile=load(evidence/f'Adapter/Preflight{m}.json')
    assert profile['adapter_sha256']==digest(evidence/'Adapter/pair47.py')
    assert not any(profile[k] for k in ['runtime_verified','approved','solver_run','enable'])
    assert len(profile['handoff'])==19 and set(profile['handoff'])=={r['comparison_id']for r in plan if r['trial']==m}
    assert profile['recorder_bytes_per_state']==93616 and profile['piers']==225
    phase,=[v for v in data('Response47') if v['variant']==m]
    assert phase['baseline']==phase['spectrum']=='VERIFIED' and int(phase['supports'])==32 and int(phase['modes'])==96
    assert phase['model_sha256']==profile['model_sha256'] and phase['config_sha256']==profile['config_sha256']
    assert (int(phase['baseline_jobs']),int(phase['spectrum_jobs']))==(3,5)
    near(phase['applied_kN'],phase['reaction_kN'])
    for k in 'XY':
        assert float(phase['mass_'+k+'_pct'])>=90
        assert float(phase['MRSM_peak_drift_pct_'+k])<=float(phase['drift_limit_pct_'+k])
        near(float(phase['MRSM_E0_raw_kN_'+k])*float(phase['MRSM_E0_force_scale_'+k]),phase['MRSM_E0_V_kN_'+k])
    for f in (evidence/'Response'/m).glob('*.json'):
        p,=[v for v in pins if v['variant']==m and v['kind']==f.stem]
        assert digest(f)==p['sha256']
    src=rows(evidence/'Response'/('Frame_'+m)/'Sources.csv')
    assert len(src)==len({r['path'] for r in src})==100 and len({r['combination'] for r in src})==33
    assert {r['model']for r in src}=={phase['model_sha256']}
    levels=[r for r in data('Levels') if r['model']==m]
    assert len(levels)==2 and all(float(r['receiver'])<=1 for r in levels)
    assert {r['beam'] for r in data('Receivers')if r['original_flag']=='YES'and r['model']==m}=={'287','295','321','331'}
    for r in data('PlateReference'):
        near(float(r['plate_reference_kN']),.54*345000*float(r['steel_m2']))
        near(float(r['reference_only']),abs(float(r['whole_line_kN']))/float(r['plate_reference_kN']))
    hdr=[a for a in headers if a['variant']==m]
    assert len({r['object'] for r in hdr})==len(hdr)==100
    for r in hdr:near(r['ratio'],float(r['peak_kN'])/float(r['design_kN']))
    stats,=[r for r in data('Matched')if r['model']==m]
    near(max(float(r['ratio'])for r in hdr),stats['mrsm_shear'])
    assert (float(stats['DT_use'])>1)==(m=='B')
    conditional=[r for r in data('ColumnSensitivity')if r['model']==m]
    assert Counter(r['status']for r in conditional)=={'WITHIN':40,'OVER':12,'OUTSIDE_CURVE':20}
    for r in conditional:
        outside=not (float(r['curve_min_kN'])<=float(r['N_kN'])<=float(r['curve_max_kN']))
        assert (r['status']=='OUTSIDE_CURVE')==outside==(not r['conditional_PM'])
        if not outside:assert (float(r['conditional_PM'])>1)==(r['status']=='OVER')
    for key in ['assigned','common']:
        prefix=m+'_'+key+'_'
        for r in bars:
            use=float(r[prefix+'governing'])
            assert (use>1)==bool(r[prefix+'reason'])
            assert use>=max(float(r[prefix+k+'_use']) for k in ['joint','bending','shear','horizontal','out_of_plane'])
        assert sum(bool(r[prefix+'reason']) for r in bars)==(0 if key=='common' else 46 if m=='A' else 47)
with ZipFile(report/'Depth650_Review_47.xlsx')as z:
    assert z.testzip() is None
    fx=0
    for i in range(1,11):
        cells={c.get('r'):c for c in ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml')).findall('.//{*}c')}
        def num(addr):return float(cells[addr].findtext('{*}v'))
        for pos,cell in cells.items():
            assert cell.get('t')!='e'
            if cell.find('{*}f')is None:continue
            fx+=1
            k,j=pos[0],pos[1:]
            if i==4:near(num(pos),num('I'+j)-num('H'+j))
            elif i==6:near(num(pos),num('I'+j)/num('J'+j)-1)
            elif i==7:near(num(pos),num('I'+j)/num('J'+j))
            elif i==8:near(num(pos),num('G'+j)/num('H'+j))
            elif i==9:near(num(pos),num('D'+j)/num('E'+j))
            else:raise ValueError((i,pos))
        if i==10:
            for n,r in enumerate(bars,6):
                for col,key in zip('HIJK',['A_assigned','A_common','B_assigned','B_common']):
                    near(num(col+str(n)),r[key+'_governing'])
    assert fx==1053,fx
with ZipFile(report/'Depth650_Review_47.docx')as z:
    assert z.testzip() is None
    doc=ET.fromstring(z.read('word/document.xml'))
    assert len(doc.findall('.//{*}tbl'))==6 and '0.98133' in ''.join(doc.itertext())
print('Review 47 verified',len(items),'files. 112 matched receivers, 900 wall cuts, 450 wall-bar checks, 38 held jobs, 1053 workbook formulas.')
