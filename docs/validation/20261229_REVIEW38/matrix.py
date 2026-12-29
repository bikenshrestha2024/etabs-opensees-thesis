"""Review 38. Offline inspection only. Run in the repository, with sibling outputs."""
import os, sys, json, math, csv, gzip, hashlib, io, collections
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
for name in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
out=Path('../outputs')
p=out/'Depth650_4000'
h=out/'Study38'
rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050')
pub=rev/'U55_AUDIT'
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig', newline='')as s:return list(csv.DictReader(s))
def save(f,items):
    f.parent.mkdir(exist_ok=True,parents=True)
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows(items)
    b=o.getvalue().encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:f.write_bytes(b)
def folder(r):return p/'Cases'/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
dest=h/'Office/Release'
checks=rows(dest/'ReviewChecks.csv')
matrix=rows(pub/'MethodStatus.csv')
counts=[]
for r in matrix:
    if r['method']!='NLTHA':continue
    data=[c for c in checks if c['layout']==r['layout']and c['method']=='NLTHA' and c['member']==r['member']]
    assert len({c['run']for c in data})==6
    status=collections.Counter((c['role'],c['status'])for c in data)
    active=[v for v in data if v['role']=='Screen' and v['ratio']]
    if active:
        worst=max(active,key=lambda c:float(c['ratio']))
        r.update(source_ratio=worst['ratio'],source_check=worst['key'],source_location=' '.join(worst[k]for k in ('earthquake','direction','storey','object')),source_status='OVER'if float(worst['ratio'])>1 else 'WITHIN SCREEN')
    else:assert r['source_status']=='ABSENT'
    counts.append(dict(**r,within=status['Screen','WITHIN'],exceeded=status['Screen','OVER'],above_ref=status['Comparison','REVIEW'],missing=status['Coverage','NO DATA'],absent=status['Coverage','N/A']))
assert len(counts)==49 and len(matrix)==294
save(dest/'AllMembers.csv',counts)
save(dest/'MethodStatus.csv',matrix)
rebar=rows(dest/'Stability.csv')
for m in range(7):
    base=next(r for r in rows(dest/'PanelAudit.csv')if r['layout']==f'M{m}' and 'Gorkha_XY_'in r['run'])
    f=folder(dict(**base,direction='XY')).parent.parent/'Reinforcement_Design.json'
    assert sha(f)==base['design_sha256']
    sections={c['pier']:c for c in read(f)['walls']}
    for v in rebar:
        a=sections[v['pier']]
        assert math.isclose(float(v['rhoV_gross']),a['web_ratio'],abs_tol=1e-9)
        assert math.isclose(float(v['rhoH_gross']),a['horizontal_ratio'],abs_tol=1e-9)
print('Verified web area ratios for all 1,575 pier assignments. Decision summary',collections.Counter(r['source_status']for r in counts))
