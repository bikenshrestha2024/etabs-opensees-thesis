"""Review 40. Offline inspection only. Run in the repository, with sibling outputs."""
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

# Copy into a separate numerical study directory. Never modify the original proxy.
j=out/'Study40';src=j/'Header'
for name,tag,n in [('Lower5','L5R40',5),('Control','C36R40',0)]:
    root=j/name;dest=root/'Header';dest.mkdir(exist_ok=True)
    old=read(out/'Study39/U55/Build/BuiltM5.json')
    ref=read(root/'Build/BuiltM5.json')
    for filename in ['proxy96.py','header.py','TBI_ULS.json']:
        s=(src/filename).read_text('utf8')
        for k in ['model_sha256','config_sha256']:s=s.replace(old[k],ref[k])
        s=s.replace('2a8c92caab1e0c5dc8fad1ce1a2bd2ed393293712a36b398ecdc2f3ff95b623e',sha(root/'Engine/components/model/common_sections.py'))
        s=s.replace('U55R39',tag).replace('Study39/U55','Study40/'+name).replace('Study40/Header','Study40/'+name+'/Header').replace('Study40/Elastic','Study40/'+name+'/Elastic')
        s=s.replace("set(core['plate_by_object_mm'].values()) == {55}",f"set(core['plate_by_object_mm'].values()) == set(core['plate_schedule_mm']) and core['plate_schedule_mm'] == [55]*{n}+[36]*{25-n}")
        f=dest/filename
        if f.exists():assert f.read_text('utf8')==s
        else:f.write_text(s,encoding='utf8',newline='\n')
    schedule=read(root/'Cases/M5/OpenSees_Complete_Model_Config_V118.json')['core_trial']['plate_schedule_mm']
    assert schedule==[55]*n+[36]*(25-n)
    plans=root/'Inputs/M5'
    plans.mkdir(parents=True,exist_ok=True)
    for event in ['Gorkha','LomaPrieta']:
        plan=read(out/('Study39/U55/Inputs/M5/'+event+'.json'))
        match=plan['match']
        assert not plan['enable'] and not match['eligible'] and match['layout']=='M5'
        plan['scope']='Disabled. Hinge input comparison only. No motion links or scale validation.'
        match.update(model_sha256=ref['model_sha256'],config_sha256=ref['config_sha256'],study=tag)
        plan['plan']['modes']=96
        f=plans/(event+'.json')
        if f.exists():assert read(f)==plan
        else:f.write_text(json.dumps(plan,indent=2)+'\n',encoding='utf8',newline='\n')

