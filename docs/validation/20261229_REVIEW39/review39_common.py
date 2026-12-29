"""Review 39. Offline inspection only. Run in the repository, with sibling outputs."""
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

import psutil, shutil
repo=Path.cwd()
study=(out/'Study39').resolve()
src=(out/'Study33/TrialF').resolve()
root=study/'U55'
ref=rev/'REVIEW_38'
rel=study/'Office/Release'
rel.mkdir(exist_ok=True,parents=True)
manifest=src.parent/'Matched/HeldManifest.json'
assert sha(manifest)=='5155e5541f925dfe5a3c3978c058bb9763a92fc179ddf38399a94c95657f27a6'
jobs=read(manifest)['jobs']
names=[f'M{i}'for i in range(7)]
design=dict(Cd=5200,K=362478.46104403114,alpha=0.4)
cfgfile='OpenSees_Complete_Model_Config_V118.json'
model='OpenSees_Complete_Model_Data_V118.json'
def emit(f,content):
    f.parent.mkdir(exist_ok=True,parents=True)
    if isinstance(content,dict):content=json.dumps(content,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    b=content.encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:
        with f.open('xb') as fp:fp.write(b)
def config(name):
    base=src/'Cases'/name
    old=src/'Build'/('Built'+name+'.json')
    rc=read(old)
    job,other=[j for j in jobs if j['layout']==name]
    for j in job,other:
        assert sha(old)==j['build_sha256'] and sha(base/cfgfile)==rc['config']==j['config_sha256']
        assert rc['model_sha256']==j['model_sha256'] and j['state']=='HELD'
    assert sha(base/model)==rc['model_sha256']
    assert sha(ref/'Receivers.csv')=='10212205e9475d71760fe383dcaab9cab7eee1d61df3e5aed37e3902279e8faa'
    schedule={r['beam']:int(r['width_mm'])for r in rows(ref/'Receivers.csv')if r['layout']==name and r['depth_mm']==r['width_mm']}
    assert len(schedule)==40 and {k for k,v in schedule.items() if v==1168}=={'287','295','321','331'}
    assert set(schedule.values())=={1168,1175}
    cfg=read(base/cfgfile)
    for key,mm in schedule.items():
        for dim in ['beam_widths_mm','beam_depths_mm']:
            assert cfg[dim][key]==1250
            cfg[dim][key]=mm
        cfg['frame_property_overrides'][key]=dict(assigned_section=f'Beam {mm}*{mm}',width_m=mm/1000,depth_m=mm/1000)
    assert len(cfg['beam_widths_mm'])==750 and list(cfg['beam_widths_mm'].values()).count(1250)==16
    core=cfg['core_trial']
    assert core['plate_schedule_mm']==[55,55,50,45,40]+[36]*20
    assert core['plate_by_object_mm']=={r['object']:float(r['taper_mm']) for r in rows(pub/'PlateObjects.csv')}
    assert len(core['beam_shell_objects'])==100 and set(core['beam_shell_objects']).isdisjoint(core['plate_by_object_mm'])
    assert core['chs_basis']=='CHS_IS800_PIN_V1' and core['columns_mm']==[1300,1300]
    core.update(plate_schedule_mm=[55]*25,wall_plate_mm=55,plate_by_object_mm=dict.fromkeys(core['plate_by_object_mm'],55))
    cfg['member_scope'].update(study='U55R39',parent=rc['model_sha256'],receiver_sha256=sha(ref/'Receivers.csv'))
    cfg['roof_trial']['scope']='Isolated uniform plate geometry only. No local receiver seat, anchors, cage or hardware weight approval.'
    return cfg,rc
