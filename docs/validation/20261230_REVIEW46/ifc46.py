"""M5 beam and brace assignment overlays A and B. Geometry only."""
import os, sys, json, math, csv, hashlib, io, collections, ctypes, shutil
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
sys.dont_write_bytecode=True
for name in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
repo=Path.cwd()
study=(repo.parent/'outputs/Study46').resolve()
def resources():
    if os.name=='nt':
        class Mem(ctypes.Structure):
            _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ('phys','free','commit','commitFree','virt','freev','ext')]
        m=Mem();m.size=ctypes.sizeof(m)
        assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        if min(m.free,m.commitFree)<3*2**30:raise SystemExit('Insufficient available RAM or commitment')
    if shutil.disk_usage(study).free<3*2**30:raise SystemExit('Insufficient disk')
resources()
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
cfgfile='OpenSees_Complete_Model_Config_V118.json'
model='OpenSees_Complete_Model_Data_V118.json'
def emit(f,content):
    f.parent.mkdir(exist_ok=True,parents=True)
    if isinstance(content,dict):content=json.dumps(content,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    b=content.encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:
        with f.open('xb') as fp:fp.write(b)
import re, runpy
from dataclasses import replace
sys.path.insert(0,str(repo))
from tools.preview50_wall import trial_ifc as old
def parse(f):
    parts=dict(re.findall(r'^#(\d+)=(.*?);$',f.read_text(),re.M))
    def refs(i):return re.findall(r'#(\d+)',parts[i])
    def solid(i):
        profile,pos,axis=refs(i)
        assert parts[i].startswith('IFCEXTRUDEDAREASOLID(')and parts[profile].startswith('IFCRECTANGLEPROFILEDEF(')
        origin,z,x=refs(pos)
        vector=lambda id:tuple(map(float,parts[id].split('((')[1].split('))')[0].split(',')))
        assert vector(z)==vector(axis)==(0,0,1)
        L,t=map(float,parts[profile][:-1].split(',')[-2:])
        if L<t:L,t,x=t,L,(-vector(x)[1],vector(x)[0],0)
        else:x=vector(x)
        return L,t,float(parts[i].split(',')[-1][:-1]),vector(origin),x
    pairs={}
    for i,desc in parts.items():
        if not desc.startswith(('IFCPLATE(','IFCWALL(')):continue
        a,b=desc.split("'")[1],desc.split("'")[-2]
        role,pier=b.split('-',1)
        assert len(a)==22 and role in ('W','P') and (role,pier)not in pairs
        _,place,shape=refs(i)
        rep,=refs(shape)
        level,local=refs(place)
        def position(i):
            o,z,x=refs(i)
            def vec(q):return tuple(map(float,parts[q].split('((')[1].split('))')[0].split(',')))
            assert vec(z)==(0,0,1) and vec(x)==(1,0,0)
            return vec(o)
        assert position(local)==(0,0,0)
        lv=position(refs(level)[1])
        assert lv[:2]==(0,0)
        pairs[role,pier]=a,[solid(k)for k in refs(rep)[1:]],lv[2]
    assert len(pairs)==450 and len({v[0]for v in pairs.values()})==450
    return pairs
assert sha(old.EXPORTER)=='99b28e374f0e26ee9d44f070613d52c62b3a92508d20a0d377ed180c843e6252'
lib=runpy.run_path(str(old.EXPORTER))
geo=lib['read_snapshot']()
outifc=study/'Coordination'
outifc.mkdir(exist_ok=True)
index=[];identities=set()
study_id='L5R40'
stack=[55]*5+[36]*20
name='M5'
for code,od,tw in [('A',406.4,20),('B',508,18)]:
    resources()
    tag='M5_Trial_'+code+'_46'
    root=study.parent/'Study40/Lower5'
    receipt=read(root/'Build'/f'Built{name}.json')
    base=root/'Cases'/name
    source=rows(study/'Pair/Sources.csv')[0]
    digest=source['model_sha256']
    assert source['config_sha256']==receipt['config_sha256']
    assert sha(base/model)==receipt['model_sha256']==digest
    assert sha(base/cfgfile)==receipt['config_sha256']
    cfg=read(base/cfgfile)
    assert cfg['member_scope']['study']==study_id and cfg['core_trial']['plate_schedule_mm']==stack
    assert receipt['FVD']=={'M2':20,'M4':20,'M6':40}.get(name,0)
    changes=rows(study/'Pair/Receivers.csv')
    braces={b['brace']:b for b in rows(study/'Pair'/(code+'Braces.csv'))}
    assert len(changes)==168 and len(braces)==112
    revised={b['beam']:(int(b['width_mm']),int(float(b['depth_mm']))) for b in changes}
    assert len(revised)==56
    for k,(w,d) in revised.items():
        assert cfg['beam_widths_mm'][k]<w and cfg['beam_depths_mm'][k]==d
        cfg['beam_widths_mm'][k]=w
    geom=read(base/model)
    shell_id=collections.defaultdict(list)
    for s in geom['shells']:
        if s['properties'].get('steel_plate_m'):
            shell_id[str(s['object'])].append(s)
            assert s['properties']['thickness']==.6
    assert len(shell_id)==275 and sum(map(len,shell_id.values()))==3200
    trial=old._model(lib,tag,1798567200)
    results={};plates=[]
    for part in lib['parts'](geo,name,stack,plates):
        if part.kind=='BEAM':
            k=part.key[5:]
            w,d=cfg['beam_widths_mm'][k],cfg['beam_depths_mm'][k]
            (body,)=part.bodies
            x,y,z=body.centre
            dx,dy,dz=body.size
            level=z+dz/2
            assert math.isclose(level,trial.level_z[part.level])
            assert max(dx,dy)==6
            size=(6.,w/1000,d/1000) if dx>dy else (w/1000,6.,d/1000)
            part=replace(part,section='x'.join(str(round(v*1000))for v in size)+' mm XYZ',bodies=(lib['r'].box((x,y,level-d/2000),size),))
            results[part.key]=dict(storey=part.level,level_m=level,b_mm=w,h_mm=d,global_id=trial.add(part))
        else:
            if part.kind=='BRACE':
                row=braces.pop(part.key[6:])
                assert row['section']==f'{od:g}*{tw:g} CHS'
                b,=part.bodies
                assert abs(float(row['length_m'])-b.size[2])<1e-8 and part.level in (13,25)
                b=replace(b,size=(od/1000,od/1000,b.size[2]),tube_wall=tw/1000)
                part=replace(part,section=f'CHS {od:g}x{tw:g} mm', bodies=(b,))
            if part.kind=='COUPLING':assert part.bodies[0].size[2]==1.5
            trial.add(part)
    expected=collections.Counter(lib['r'].FIXED_COUNTS)
    expected.update(BRACE=receipt['CHS'],FVD=receipt['FVD'])
    text=old._finish(trial).replace("'"+tag+"'","'"+tag+" COORDINATION ONLY'")
    assert len(results)==750 and len(plates)==225
    ids=old._verify(text,results,trial,expected)
    assert not braces
    traces=[line for line in text.splitlines() if '=IFCCIRCLEHOLLOWPROFILEDEF(' in line]
    assert len(traces)==112 and all([float(v) for v in s[:-2].split(',')[-2:]]==[od/2000,tw/1000] for s in traces)
    assert identities.isdisjoint(ids)
    identities.update(ids)
    target=outifc/(tag+'.ifc')
    emit(target,text)
    vol=concrete=0
    used=set()
    pairs=parse(target)
    for r in plates:
        _,[(L,t,H,orig,x)],lv=pairs['P',r['pier']]
        _,skins,lv2=pairs['W',r['pier']]
        assert lv==lv2 and t==stack[r['storey']-1]/1000 and len(skins)==2
        assert math.isclose(H,r['height_mm']/1000) and math.isclose(L,r['width_mm']/1000)
        assert math.isclose(lv,trial.level_z[r['storey']-1],abs_tol=1e-7)
        keys=r['source_objects'].split('/')
        assert len(keys)==len(set(keys)) and used.isdisjoint(keys)
        used.update(keys)
        cells=[s for k in keys for s in shell_id[k]]
        assert all(s['properties']['steel_plate_m']==t for s in cells)
        points=[geom['nodes'][str(i)]for s in cells for i in s['nodes']]
        extents=[(min(a),max(a))for a in zip(*points)]
        centre=tuple((a+b)/2 for a,b in extents)
        assert math.dist(centre,(orig[0],orig[1],lv+orig[2]+H/2))<1e-7
        assert all(abs(hi-lo-abs(axis)*L)<1e-7 for (lo,hi),axis in zip(extents[:2],x[:2]))
        assert abs(extents[2][1]-extents[2][0]-H)<1e-7 and abs(sum(s['area']for s in cells)-L*H)<1e-6
        offsets=[]
        for ll,tc,hh,pos,ax in skins:
            assert ll==L and H==hh and ax==x and abs(tc*2+t-.600)<1e-7
            dx,dy,dz=[a-b for a,b in zip(pos,orig)]
            assert dz==0 and abs(dx*x[0]+dy*x[1])<1e-7
            offsets.append(round(1000*(-dx*x[1]+dy*x[0]),5))
            concrete+=ll*tc*hh
        q=(600+1000*t)/4
        assert sorted(offsets)==[-q,q]
        vol+=L*t*H
    assert used==set(shell_id)
    assert math.isclose(vol,sum(s['area']*s['properties']['steel_plate_m']for cells in shell_id.values()for s in cells))
    assert math.isclose(vol,134.8304)
    assert math.isclose(vol+concrete,3386.4*.6)
    assert sha(base/model)==digest
    index.append(dict(layout=name,file=target.name,sha256=sha(target),trial=code,parent_model_sha256=digest,receiver_sha256=sha(study/"Pair/Receivers.csv"),braces_sha256=sha(study/"Pair"/(code+"Braces.csv")),diameter_mm=od,tube_wall_mm=tw,products=len(ids),piers=225,skins=450,headers_mm=1500,steel_m3=round(vol,4),FVD=receipt['FVD'],CHS=receipt['CHS'],status='COORDINATION ONLY'))
    print(tag,len(ids),round(vol,4),round(concrete,4),flush=True)
    del geom,shell_id,trial,pairs
save(study/'IFC46.csv',index)

