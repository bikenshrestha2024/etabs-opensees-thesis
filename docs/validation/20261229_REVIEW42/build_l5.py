"""Rebuild matched L5R40 plate assignments on a verified U55 parent. Export only."""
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
parser.add_argument('layout',choices=['M6','M2','M4','M1','M3','M0'])
parser.add_argument('output',type=Path)
args=parser.parse_args()
layout=args.layout
lower=5
label='L5R40'
root=args.output.resolve()
if root.exists() or not root.is_relative_to(out/'Study42'):
    raise ValueError('Use a new Study42 destination')
frozen=out/'Study40/Lower5'
src=out/'Study39/U55'
engine=frozen/'Engine'
base=src/'Cases'/layout
dest=root/'Cases'/layout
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
    if available<5*2**30 or shutil.disk_usage(out).free<18*2**30:raise SystemExit('Resource limit, retry later')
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
def config():
    rc=read(src/'Build'/f'Built{layout}.json')
    file=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_39/Assembled.csv'
    assert sha(file)=='a27adfa3ca4e95efa2be3a93631d8deb8c69d6748223ed1ecb65f8b639bcac38'
    with file.open(encoding='utf-8-sig') as stream:
        expected,=[r for r in csv.DictReader(stream) if r['layout']==layout]
    assert sha(base/model)==rc['model_sha256']==expected['model_sha256']
    assert sha(base/cfgfile)==rc['config_sha256']==expected['config_sha256']
    assert sha(engine/'components/model/common_sections.py')=='3dff13c1eec1cbe0ca08addbdd57e3600a217f6a6e737f97900d6f75c10c6bda'
    assert sha(frozen/'Build/gravity36.py')=='47b85fa3f26796f0c6b0aae94114f9d2c31ec242e0a16eda2a417ed168f38990'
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
    sys.path[:0]=list(map(str,(engine,frozen/'Build',lib,repo,tables.parent)))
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
    devices=g.verifydevices(base,dest,rc['model_sha256'],data,cfg,mi)
    assert len(devices)==rc['FVD']=={'M6':40,'M2':20,'M4':20}.get(layout,0)
    assert all(d['parameters']==dict(Cd=5200,K=362478.46104403114,alpha=.4) for d in devices)
    if devices:
        fl=g.dh.review_path(dest,mi)
        nom=read(fl);nom['scope']='L5R40 isolated comparison. Replace nominated hosts.'
        g.atomic_json(fl,nom)
    assert all(f['properties']['E']==200000000 for f in data['frames'] if f['category']=='BRACE' and f['properties'].get('round_m')==[.4064,.02])
    assert sorted(v[0] for v in g.wp.of_piers(data,mi).values())==([36.]*(225-9*lower)+[55.]*(9*lower) if lower else [36.]*225)
    g.CS._check_inventory(dest,data,[v['source_frame'] for v in devices],cfg)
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
    r.update(parent=rc['model_sha256'],config_sha256=sha(dest/cfgfile),CHS=rc['CHS'],FVD=len(devices),linked=0,delta_kN=r['dead_kN']-rc['dead_kN'],stage='ASSEMBLED ONLY')
    resources()
    import frame40 as f
    sys.path.insert(0,str(frozen))
    from lower5_inputs import arm_inputs
    s36,w36=arm_inputs(tables,dest/model,mi)
    s55,w55=f.arm_inputs(tables,base/model,rc['model_sha256'],55)
    assert s36==s55 and len(s36)==3750
    mech=f.digest({k:f.signature(v)for k,v in s36.items()})
    assert mech=='008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f'
    assert f.raw(dict(w36['boundaries'],model_sha256=rc['model_sha256']))==f.raw(w55['boundaries'])
    assert w36['coupling_beams']==w55['coupling_beams']
    assert len(w36['walls'])==len(w55['walls'])==225
    assert all(dict(w,plate_mm=55.,net_mm=545.)==z for w,z in zip(w36['walls'],w55['walls']))
    emit(root/'Build'/f'Built{layout}.json',r)
    emit(root/'Weights.csv',[dict(study=label,layout=layout,plate_mm=plate,net_rc_mm='545/564' if isinstance(plate,str) else 600-plate,**{k:v[k]for k in ('dead_kN','live_kN','capacity_D_halfL_kN','model_D_03L_kN','active_Table5_kN','removed_at_base_kN','model_sha256','config_sha256')}) for label,plate,v in [('U55R39',55,rc),(label,'55/36' if lower else 36,r)]])
    emit(root/'ModelDiff.csv',[dict(layout=layout,order='U55R39 minus '+label,piers=225,changed_shells=n,identical_shells=10400-n,area_m2=round(area,6),added_steel_m3=round(area*.019,6),geometric_delta_kN=delta,dead_delta_kN=rc['dead_kN']-r['dead_kN'],active_delta_kN=rc['active_Table5_kN']-r['active_Table5_kN'],same_frame_sections=len(s36),identical_headers=len(w36['coupling_beams']),same_boundaries_after_id=True,changes='|'.join(diff),geometry_sha256=geom,frame_sha256=mech)])
    print(r)
if __name__=='__main__':
    resources()
    cfg,rc=config()
    root.mkdir(parents=True)
    assemble(cfg,rc)

