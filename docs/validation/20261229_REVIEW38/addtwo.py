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

extra=[]
for i in (5,6):
    a,=(p/f'Cases/M{i}/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER').glob('*Chi-Chi_YX_ULS_*')
    d=a/'NONLINEAR_RC/YX'
    inp=read(a/'Inputs.json')
    gate=read(d/'Case_Summary.json')['completion_gate']
    assert read(a/'Completed.json')['status']=='NONLINEAR_RC_PROCESS_FINISHED' and not(a/'Failed.json').exists()
    assert gate['status']=='TRUNCATED_DIAGNOSTIC' and math.isclose(gate['achieved_time_s'],4) and gate['accepted_channels_finite']
    ix=read(d/'Member_History_Index.json')
    g,=[g for g in ix['groups'] if g['category']=='PIER']
    sz=(d/'Member_History.f32').stat().st_size
    n,r=divmod(sz,4*ix['columns'])
    assert r==0
    start=inp['plan']['start_s']
    extra.append(dict(layout=f'M{i}',earthquake='Chi-Chi',direction='YX',part=1,run=a.name,model_sha256=inp['model_sha256'],inputs_sha256=sha(a/'Inputs.json'),archive_sha256='',member_sha256=sha(d/'Member_History.f32'),index_sha256=sha(d/'Member_History_Index.json'),clock_sha256=sha(d/'BaseShear_RoofDisplacement_YX.csv'),envelope_sha256=sha(d/'Wall_Pier_Section_Forces.json'),start_s=start,end_s=start+gate['achieved_time_s'],signed_states=n,accepted_states=gate['accepted_states'],plate_channels=len(g['channels'])-6))
save(h/'Extra.csv',extra)
