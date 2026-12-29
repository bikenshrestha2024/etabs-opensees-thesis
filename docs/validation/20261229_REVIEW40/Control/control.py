"""Build M5 C36R40 (default) or L5R40 (--lower5) or L2R40 (--lower) by replaying the U55R39 geometry export. No analysis or motion setup."""
import csv, ctypes, hashlib, io, json, math, os, shutil, sys
from pathlib import Path
if not __debug__:raise RuntimeError('Assertions required')
sys.dont_write_bytecode=True
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
import psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
repo=Path.cwd()
out=repo.parent/'outputs'
import argparse
parser=argparse.ArgumentParser(description=__doc__)
flags=parser.add_mutually_exclusive_group()
flags.add_argument('--lower',action='store_true')
flags.add_argument('--lower5',action='store_true')
args=parser.parse_args()
lower=5 if args.lower5 else 2 if args.lower else 0
label=f'L{lower}R40' if lower else 'C36R40'
root=out/'Study40'/{0:'Control',2:'Lower',5:'Lower5'}[lower]
src=out/'Study39/U55'
engine=root/'Engine'
base=src/'Cases/M5'
dest=root/'Cases/M5'
lib=repo/'docs/validation/20261229_TAPER28/Study28/Preview50/Build'
tables=out/'Study40/Frames/Tables'
model='OpenSees_Complete_Model_Data_V118.json'
cfgfile='OpenSees_Complete_Model_Config_V118.json'
def resources():
    available=psutil.virtual_memory().available
    if os.name=='nt':
        class Mem(ctypes.Structure):
            _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ('phys','free','commit','commitFree','virt','freev','ext')]
        m=Mem(); m.size=ctypes.sizeof(m)
        assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        available=min(m.free,m.commitFree)
    if available<3*2**30 or shutil.disk_usage(out).free<3*2**30:raise SystemExit('Resource limit, retry later')
def read(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
def emit(f,obj):
    f.parent.mkdir(exist_ok=True,parents=True)
    if isinstance(obj,dict):obj=json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    if isinstance(obj,list):
        stream=io.StringIO()
        w=csv.DictWriter(stream,list(obj[0]),lineterminator='\n')
        w.writeheader();w.writerows(obj);obj=stream.getvalue()
    b=obj.encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:
        with f.open('xb')as s:s.write(b)
def prepare():
    orig=src/'Engine';path=Path('components/model/common_sections.py')
    assert sha(orig/path)=='2a8c92caab1e0c5dc8fad1ce1a2bd2ed393293712a36b398ecdc2f3ff95b623e'
    text=(orig/path).read_text('utf8')
    changes=[('CURRENT_STUDY = "U55R39"',f'CURRENT_STUDY = "{label}"'),('PLATE = .055','PLATE = .036'),('"wall_plate_mm") != 55.', '"wall_plate_mm") != 36.'),('[55]*25',f'[55]*{lower}+[36]*{25-lower}' if lower else '[36]*25')]
    if lower:changes.append(('("SHEAR WALL", PLATE): 3200',f'("SHEAR WALL", PLATE): {3200-128*lower}, ("SHEAR WALL", .055): {128*lower}'))
    for a,b in changes:
        assert text.count(a)==1
        text=text.replace(a,b)
    if not engine.exists():
        shutil.copytree(orig,engine,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.pytest_cache'))
        (engine/path).write_text(text,'utf8',newline='\n')
    assert (engine/path).read_text('utf8')==text
    for f in orig.rglob('*.py'):
        if f.relative_to(orig)!=path:assert sha(engine/f.relative_to(orig))==sha(f)
    grav=(src/'Build/gravity39.py').read_text('utf8')
    assert grav.count('{55.}')==1
    emit(root/'Build/gravity36.py',grav.replace('{55.}','{36.,55.}' if lower else '{36.}'))
def config():
    rc=read(src/'Build/BuiltM5.json')
    assert sha(base/model)==rc['model_sha256']=='80165bc0a07cc0f4de0f85a740d4a1e6b9da0a1bfb23152896c235996cef07fe'
    assert sha(base/cfgfile)==rc['config_sha256']=='2b8f7e36b87756d56908a8b6d278d8f901593339f25f51adaf58f0a4c381b670'
    cfg=read(base/cfgfile);core=cfg['core_trial']
    assert core['plate_schedule_mm']==[55]*25 and core['wall_plate_mm']==55
    assert len(core['plate_by_object_mm'])==275 and set(core['plate_by_object_mm'].values())=={55}
    assert cfg['member_scope']['study']=='U55R39'
    core.update(plate_schedule_mm=[36]*25,wall_plate_mm=36,plate_by_object_mm=dict.fromkeys(core['plate_by_object_mm'],36))
    if lower:
        path=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/U55_AUDIT/PlateObjects.csv'
        with path.open(encoding='utf-8-sig')as fp:
            objects={r['object']:55 if int(r['storey'])<=lower else 36 for r in csv.DictReader(fp)}
        assert set(objects)==set(core['plate_by_object_mm']) and list(objects.values()).count(55)==11*lower
        core.update(plate_schedule_mm=[55]*lower+[36]*(25-lower),plate_by_object_mm=objects)
        cfg['roof_trial']['scope']=cfg['roof_trial']['scope'].replace('uniform plate',f'lower {"two" if lower==2 else "five"} storeys at 55 mm, remaining at 36 mm plate')
    cfg['member_scope'].update(study=label,parent=rc['model_sha256'])
    return cfg,rc
def assemble(cfg,rc):
    os.chdir(engine)
    sys.path[:0]=list(map(str,(engine,root/'Build',lib,repo,tables.parent)))
    import generate as g,gravity36
    assert Path(g.CS.__file__).resolve().is_relative_to(engine)
    g.CS._widths(cfg)
    L=g.L
    if not dest.exists():
        resources()
        dest.mkdir(exist_ok=False,parents=True)
        for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS,L.TOPOLOGY,L.LOADS):
            if (base/fn).is_file():shutil.copyfile(base/fn,dest/fn)
        emit(dest/cfgfile,cfg)
        _,rep=g.prepare_complete_export(dest)
        if not rep.get('elastic_assembled'):raise ValueError(str(rep.get('assembly_errors'))[:1000])
    assert read(dest/cfgfile)==cfg
    for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS,L.TOPOLOGY,L.LOADS):
        if (base/fn).is_file():assert sha(base/fn)==sha(dest/fn),fn
    mi=sha(dest/model)
    data=read(dest/model)
    assert mi!=rc['model_sha256'] and data['config_sha256']==sha(dest/cfgfile)
    assert not g.verifydevices(base,dest,rc['model_sha256'],data,cfg,mi)
    assert sorted(v[0] for v in g.wp.of_piers(data,mi).values())==([36.]*(225-9*lower)+[55.]*(9*lower) if lower else [36.]*225)
    g.CS._check_inventory(dest,data,[],cfg)
    receipt=read(base/L.RECEIPT)
    receipt.update(model_sha256=mi,trial_parent=rc['model_sha256'])
    for path,obj in ((dest/L.RECEIPT,receipt),(dest/g.FOLDER/g.SITE,g.study_site_values(base))):
        if path.exists():assert read(path)==obj
        else:
            path.parent.mkdir(exist_ok=True,parents=True)
            g.atomic_json(path,obj)
    resources()
    u=read(base/model);geom=g.geometry_sha256(u)
    assert geom==g.geometry_sha256(data)
    diff=[k for k in u if u[k]!=data[k]]
    print(mi,diff,flush=True)
    assert u.keys()==data.keys()
    for key in ('nodes','frames','supports','diaphragms','added_wall_mesh_support_tags'):assert key not in diff,key
    assert len(u['shells'])==len(data['shells'])==10400
    area=delta=n=0
    for s55,s36 in zip(u['shells'],data['shells']):
        props=s55['properties']
        if 'steel_plate_m' not in props:
            assert s55==s36
            continue
        assert props['steel_plate_m']==.055 and props['thickness']==.6
        if lower and cfg['core_trial']['plate_by_object_mm'][str(s55['object'])]==55:
            assert s55==s36
            continue
        assert dict(s55,properties=dict(props,steel_plate_m=.036))==s36
        a,b,c,d=[u['nodes'][str(k)] for k in s55['nodes']]
        A=math.dist(a,b)*math.dist(a,d)
        assert math.isclose(A,s55['area'],abs_tol=1e-8)
        area+=A;n+=1
        delta+=A*.019*(g.wp.WEIGHT-props['weight'])
    assert n==3200-128*lower
    del data,u
    case=g.load_case(dest)
    r=gravity36.inspect(case);del case
    print('area, geometric delta, export delta',area,delta,rc['dead_kN']-r['dead_kN'],flush=True)
    assert abs(rc['dead_kN']-r['dead_kN']-delta)<1e-6
    assert rc['live_kN']==r['live_kN']
    r.update(parent=rc['model_sha256'],config_sha256=sha(dest/cfgfile),CHS=rc['CHS'],FVD=0,linked=0,delta_kN=r['dead_kN']-rc['dead_kN'],stage='ASSEMBLED ONLY')
    resources()
    import frame40 as f
    if lower:
        sys.path.insert(0,str(root))
        if lower==5:from lower5_inputs import arm_inputs
        else:from lower_inputs import arm_inputs
        s36,w36=arm_inputs(tables,dest/model,mi)
    else:s36,w36=f.arm_inputs(tables,dest/model,mi,36)
    s55,w55=f.arm_inputs(tables,base/model,rc['model_sha256'],55)
    assert s36==s55 and len(s36)==3750
    mech=f.digest({k:f.signature(v)for k,v in s36.items()})
    assert mech=='008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f'
    assert f.raw(dict(w36['boundaries'],model_sha256=rc['model_sha256']))==f.raw(w55['boundaries'])
    assert w36['coupling_beams']==w55['coupling_beams']
    assert len(w36['walls'])==len(w55['walls'])==225
    assert all(dict(w,plate_mm=55.,net_mm=545.)==z for w,z in zip(w36['walls'],w55['walls']))
    emit(root/'Build/BuiltM5.json',r)
    emit(root/'Weights.csv',[dict(study=label,layout='M5',plate_mm=plate,net_rc_mm='545/564' if isinstance(plate,str) else 600-plate,**{k:v[k]for k in ('dead_kN','live_kN','capacity_D_halfL_kN','model_D_03L_kN','active_Table5_kN','removed_at_base_kN','model_sha256','config_sha256')}) for label,plate,v in [('U55R39',55,rc),(label,'55/36' if lower else 36,r)]])
    emit(root/'ModelDiff.csv',[dict(layout='M5',order='U55R39 minus '+label,piers=225,changed_shells=n,identical_shells=10400-n,area_m2=round(area,6),added_steel_m3=round(area*.019,6),geometric_delta_kN=delta,dead_delta_kN=rc['dead_kN']-r['dead_kN'],active_delta_kN=rc['active_Table5_kN']-r['active_Table5_kN'],same_frame_sections=len(s36),identical_headers=len(w36['coupling_beams']),same_boundaries_after_id=True,changes='|'.join(diff),geometry_sha256=geom,frame_sha256=mech)])
    print(r)
if __name__=='__main__':
    resources()
    cfg,rc=config()
    prepare()
    assemble(cfg,rc)

