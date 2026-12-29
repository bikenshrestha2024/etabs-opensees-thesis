"""Offline M5 frame and wall ULS screens using frozen, completed matched models only.
Run with Python 3.12 from the repository root. All output is to a new folder.
"""
from pathlib import Path
import csv, gzip, hashlib, json, math, os, shutil, sys, collections, io, copy, ctypes
import psutil
if not __debug__:
    raise RuntimeError('Do not disable assertions')
if os.name == 'nt':
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
import numpy as np
repo=Path.cwd()
out=repo.parent/'outputs'
sys.path[:0]=[str(repo),str(repo/'docs/validation/20261228_TAPER17/Cage17'),str(out/'Study40/Frames')]
from components.ui import plate_batch as batch
from components.nonlinear_time_history import depth650_sections as dp
from tools.preview50_sizing import replay
import check as ck
import frame40
rd,rc=ck.rd,ck.rc
tables=out/'Study40/Frames/Tables'
def read(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as fd:return list(csv.DictReader(fd))
def save(dest,name,data):
    assert data
    with (dest/(name+'.csv')).open('x',encoding='utf8',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def guard():
    assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(out).free>18*2**30
    if os.name=='nt':
        class Mem(ctypes.Structure):
            _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ('phys','free','commit','commitFree','virt','vfree','extended')]
        m=Mem();m.size=ctypes.sizeof(m)
        assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        assert m.commitFree>5*2**30
def load(key):
    guard()
    study,logs,_=batch.paths(batch.locate(),key)
    m=study/'Cases/M5'
    assert batch.snapshot(batch.locate(),key)[1]=='Complete'
    assert not (study/'Build/Elastic.lock').exists()
    model=sha(ck.data(m));cfg=sha(ck.config(m));config=read(ck.config(m))
    build=read(study/'Build/BuiltM5.json')
    assert (build['layout'],build['model_sha256'],build['config_sha256'],build['FVD'],build['CHS'])==('M5',model,cfg,0,112)
    schedule={'C36R40':[36]*25,'L5R40':[55]*5+[36]*20,'U55R39':[55]*25}[key]
    assert config['core_trial']['plate_schedule_mm']==schedule and config['core_trial']['chs_basis']=='CHS_IS800_PIN_V1'
    for phase,count in [('baseline',3),('spectrum',5)]:
        receipt=read(logs/(phase+'Receipt.json'))
        assert (receipt['status'],receipt['model_sha256'],receipt['config_sha256'])==('FINISHED',model,cfg)
        assert len(receipt['jobs'])==count and all(q['status']=='DONE' for q in receipt['jobs'])
        assert Path(receipt['export']).resolve()==m.resolve()
    p=frame40.geom(ck.data(m))
    assert p['config_sha256']==cfg
    f=out/'Study33/Cages/M5/FrameSections.json.gz'
    target=next(t for t in rows(tables/'Sources.csv') if t['layout']=='M5')
    assert sha(f)==target['frame']
    detail=json.loads(gzip.decompress(f.read_bytes()))
    assert detail['layout']=='M5' and detail['trial']=='F' and detail['steel_fy_MPa']==550
    sections=frame40.read_sections(tables,p)
    folders={}; sources=[]
    for method,folder in [('ESM','03_ESM'),('MRSM','05_MRSM')]:
        for meta in sorted((m/folder/'RUNS/LINEAR_FOUNDATION_ULS').glob('*/*/02_RESULTS/Linear_Combination_Source.json')):
            name=meta.parents[2].name
            assert name not in folders
            folders[name]=meta.parent
            d=read(meta)
            assert d['model_sha256']==model and d['config_sha256']==cfg and d['wall_concrete']=='BESIDE_PLATE'
            assert d['coupling_beam_basis']=='TBI' and not d['damper_hosts_left_out'] and len(set(d['physical_supports']))==32
            if method=='MRSM':
                modal=d['modal']
                assert min(modal['mass_percent'].values())>=90 and modal['modes_recovered']==modal['modes']==96
            assert not any(t['eligible'] for t in d['esm_axes'].values())
            frame='Native_Member_Component_Envelopes.csv' if method=='MRSM' else 'Native_Member_Actions.csv'
            files=[meta,meta.with_name(frame),meta.with_name('Native_Wall_Section_Actions.csv')]
            if name=='ULS_GRAVITY':files.append(meta.with_name('Native_Member_Gravity_1.0D_0.5L.csv'))
            for src in files:
                sources.append(dict(model=key,layout='M5',model_sha256=model,config_sha256=cfg,combination=name,path=src.relative_to(m).as_posix(),bytes=src.stat().st_size,sha256=sha(src)))
    assert len(folders)==33 and len(sources)==100
    a=rd.Actions(folders)
    loc=rd.member_places(p,a)
    assert len(a.names)==17 and len(loc)==3862 and set(loc)==set(range(3862))
    assert all(np.isfinite(v).all() for v in [a.frame_g,a.frame_e,a.wall_g,a.wall_e,a.shear_gravity])
    a.pulls=rd.brace_pulls(p,loc)
    a.adjacent={}
    assert len(a.pulls)==56
    return p,a,loc,detail,sections,sources,schedule

def update(detail,sections):
    # Retain the original Trial F capacities for unchanged zones. Use the actual
    # shifted end bars and the short-beam coordinates of Review 37 for receivers.
    zones={(r['member'],r['zone']):r for r in rows(tables/'Map.csv') if r['kind']=='BEAM'}
    assert len(zones)==len(detail['beams'])==1778
    for r in detail['columns']:
        assert frame40.signature(dp._column(r,40))==frame40.signature(sections[r['segment']])
    assert len(detail['columns'])==450
    for r in detail['beams']:
        key=(r['beam'],r['zone'])
        source=zones[key]['source']
        assert json.loads(zones[key]['indices'])==r['segments']
        sec=sections[r['segments'][0]]
        assert all(sec==sections[t] for t in r['segments'])
        if source=='TrialF':
            assert frame40.signature(dp._beam(r,25.))==frame40.signature(sec)
            continue
        kind,b,h,fc,pts,cover,link,pitch,tie,nx,nz=sec
        assert b==h and link==16 and pitch==75 and nx==8 and tie==40
        main=[(x,z) for x,z,area in pts if math.isclose(area,rc.bar_area(40))]
        bottom,top=sorted(set(z for x,z in main))
        nt=sum(z==top for _,z in main);nb=len(main)-nt
        assert len(pts)==nt+nb+6
        r.update(top=[nt,40,1],bottom=[nb,40,1],top_outer=nt,bottom_outer=nb,
                 width_mm=b,depth_mm=h,top_effective_mm=h/2+top,bottom_effective_mm=h/2-bottom,
                 side=[3,20],hoops=dict(hoop_mm=link,spacing_mm=pitch,legs=nx))
        if source=='Shift55-middle':
            assert (nt,nb,h)==(5,13,1175)
            replay.change(rc,r,nt,nb,40,b,h)
            assert frame40.signature(dp._beam(r,25.))==frame40.signature(sec)
            continue
        if source=='R1168':
            assert h==1168 and top==-bottom==508
            r['inward_mm']=15
            r['sway_length_m']=4.675
        else:
            assert source=='Shift55-end' and h==1175
            r['_shift_yz']=(max(x for x,z in main)-min(x for x,z in main),top-bottom)
        for sign,label in [(1,'Mr_sagging_kNm'),(-1,'Mr_hogging_kNm')]:
            layers=[(h/2-sign*z,area) for x,z,area in pts]
            val=float(rc.moment_capacity(rc.interaction(b,h,layers,45.,550.),0.))
            assert math.isfinite(val) and val>0
            r[label]=val
    return zones

def offset_shear(u,r):
    if '_shift_yz' not in r:return
    V,T=u['V_kN'],u['T_kNm']
    b1,d1=r['_shift_yz']
    A=rc.bar_area(16)*8/75.
    stress=links=outer=0.
    for d in (r['top_effective_mm'],r['bottom_effective_mm']):
        tau=(V+1.6*T/1.175)*1000/(1175*d)
        tc=rc.table_19(100*5*rc.bar_area(40)/(1175*d),45)
        fs=rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT
        req=T*1e6/(b1*d1*fs) if tau>tc else 0.
        steel=max(req+V*1000/(2.5*d1*fs) if tau>tc else 0.,(tau-tc)*1175/fs,.4*1175/fs)
        stress=max(stress,tau);links=max(links,steel/A);outer=max(outer,req/(2*A/8))
    u.update(tau_MPa=stress,links=links,outer=outer,pitch_use=.75)
    u['strength_use']=max(u['moment_use'],u['mechanism'],stress/4,links,outer)

def split(a,method):
    idx=[i for i,name in enumerate(a.names) if name.startswith(method+'_ULS_') or (method=='Gravity' and name=='ULS_GRAVITY')]
    assert len(idx)==(1 if method=='Gravity' else 8)
    sub=copy.copy(a)
    for name in ('names','signed'):setattr(sub,name,[getattr(a,name)[j] for j in idx])
    for name in ('frame_e','frame_g','wall_e','wall_g'):setattr(sub,name,getattr(a,name)[idx])
    return sub,idx
def headers(a,method):
    file=tables/'WallAndHeader.json'
    assert sha(file)==read(tables/'Digest.json')[file.name]
    bars={r['beam']:r for r in read(file)['coupling_beams']}
    assert len(bars)==100
    out=[]
    def ratio(x):
        p,v,ov,t,m,om=x
        return (max(abs(v),2*abs(m)/2)/math.sin(angle)+abs(p)/math.cos(angle))*1000/(1.74*550*area)
    for i,w in enumerate(a.walls):
        if w['kind']!='COUPLING_BEAM':continue
        name=w['member']
        r=bars[name]
        angle=math.radians(r['diagonal_angle_deg'])
        area=r['diagonal_provided_mm2']
        n,d=r['diagonal_bars']
        assert math.isclose(n*rc.bar_area(d),area) and float(w['length_m'])==2 and float(w['thickness_m'])==.6
        for cut,side in enumerate(('LEFT','RIGHT')):
            g=a.wall_g[:,i,cut];e=a.wall_e[:,i,cut]
            hi=abs(g)+abs(e)
            env=[ratio(t)for t in hi]
            signed=[max(ratio(x+y),ratio(x-y))for x,y in zip(g,e)] if method!='MRSM' else None
            vals=env if signed is None else signed
            out.append(dict(member=name,face=side,base_m=w['z_low_m'],bars=n,dia_mm=d,capacity_kN=r['design_strength_kN'],
                            shear_kN=hi[:,1].max(),torsion_kNm=hi[:,3].max(),moment_kNm=hi[:,4].max(),
                            axial_kN=hi[:,0].max(),envelope=max(env),signed=''if signed is None else max(signed),
                            ratio=max(vals),combination=a.names[int(np.argmax(vals))]))
    assert len(out)==200 and len({r['member'] for r in out})==100
    return out
def beam_group(p,a,loc,d):
    b,u=ck.beams(p,a,loc,d)
    assert np.isfinite(u).all() and len(b)==1778 and len({r['beam'] for r in b})==750
    for r,q in zip(b,d['beams'],strict=True):
        assert (r['beam'],r['zone'])==(q['beam'],q['zone'])
        offset_shear(r,q)
        r['governing']=max(r['strength_use'],r['pitch_use'])
        r['shear_torsion']=r['tau_MPa']/4
        tg=[loc[k] for k in q['segments']]
        t=abs(a.frame_g[:,tg][:,:,:,3])+abs(a.frame_e[:,tg][:,:,:,3])
        assert math.isclose(t.max(),r['T_kNm'])
        r['critical_torsion']=a.names[int(np.unravel_index(t.argmax(),t.shape)[0])]
    return b
def col_group(a,idx,d,loc,c,v):
    # Use column P-M-M ordinates from the original checker. Rebuild direct
    # shear and torsion with the same formula on the method subset.
    at=[loc[r['segment']] for r in d['columns']]
    g,e=a.frame_g[:,at],a.frame_e[:,at]
    env=abs(g)+abs(e)
    direct=env[...,1:3].max(axis=(0,2,3))
    torque=env[...,3].max(axis=(0,2))
    low=(-g[...,0]-abs(e[...,0])).min(axis=(0,2))
    output=[]
    for i,(r,base) in enumerate(zip(d['columns'],c,strict=True)):
        assert r['column']==base['column']
        h=r['hoops'];legs=h['legs'];rate=rc.bar_area(h['hoop_mm'])*legs/h['spacing_mm']
        depth=1300-56-r['largest_bar_mm']/2
        b1=2*depth-1300
        V=max(base['V_capacity_kN'],direct[i]);T=torque[i]
        tau=V*1000/(1300*depth)
        tc=rc.table_19(50*r['steel_mm2']/(1300*depth),45)*min(1.5,1+3*max(0,low[i])*1000/(1300**2*45))
        links=max(.4,tau-tc)*1300/(.87*415)/rate
        tq=(V+1.6*T/1.3)*1000/(1300*depth)
        outer=T*1e6/(b1*b1*.87*415)
        alt=max(max(max(.40,tq-tc)*1300/(.87*415),outer+V*1000/(2.5*b1*.87*415))/rate,outer/(2.*rate/legs))
        pm=v[idx,i]; gov=max(pm.max(),tau/4,links,base['Ash'])
        assert gov<=base['strength_use']+1e-8 and max(tq/4,alt)<=base['supplemental']+1e-8
        output.append(dict(column=r['column'],storey=r['storey'],pmm=pm.max(),critical_pm=a.names[int(pm.argmax())],
                           V_direct_kN=direct[i],V_capacity_kN=base['V_capacity_kN'],V_kN=V,T_kNm=T,shear=tau/4,links=links,
                           confinement=base['Ash'],strength=gov,supplemental=max(tq/4,alt),governing=max(gov,tq/4,alt)))
    assert len(output)==450
    return output

def companion(a,loc,rec,w,h):
    # For static cases each station and sign is retained together. For CQC
    # bound each component at that station with both spectral signs.
    choices=[]
    for k,case in enumerate(a.names):
        for i in rec['segments']:
            for j,end in enumerate(['I+','J-']):
                g,e=[x[k,loc[i],j] for x in (a.frame_g,a.frame_e)]
                for sign in (-1,1) if case!='ULS_GRAVITY' else (1,):
                    for twist in [sign] if a.signed[k] else [-1,1]:
                        v,t=g[2]+sign*e[2],g[3]+twist*e[3]
                        ratio=(1.05*abs(v)+1.6*abs(t)*1e3/w)*1000/(4*w*(h/2+508))
                        choices.append((ratio,case,i,end,sign,twist,v,t))
    def info(x,prefix):
        use,case,i,end,s,t,v,q=x
        return {prefix+key:z for key,z in dict(case=case,segment=i,cut=end,V_sign=s,T_sign=t,V_kN=v,T_kNm=q,ratio=use).items()}
    return dict(**info(max(choices),'direct_'),**info(max(choices,key=lambda x:abs(x[-1])),'torsion_peak_'))

def trials(p,a,loc,d,sections,b):
    # Hold every existing bar coordinate relative to the centroid fixed.
    # A wider trial does not gain credit for a larger outer stirrup lever arm.
    out=[]
    for w,h in [(1168,1168),(1175,1175),(1175,1168),(1200,1168),(1225,1168),(1250,1168)]:
        sub={'beams':list(d['beams'])}
        selected=[]
        for idx,r in enumerate(d['beams']):
            if r['width_mm']!=1168:continue
            q=sub['beams'][idx]=copy.deepcopy(r)
            pts=sections[q['segments'][0]][4]
            q.update(width_mm=w,depth_mm=h,inward_mm=h/2-508-61)
            for sign,label in [(1,'Mr_sagging_kNm'),(-1,'Mr_hogging_kNm')]:
                layers=[(h/2-sign*z,area)for x,z,area in pts]
                q[label]=float(rc.moment_capacity(rc.interaction(w,h,layers,45.,550.),0.))
            selected.append(idx)
        assert len(selected)==12
        candidates=b if (w,h)==(1168,1168) else ck.beams(p,a,loc,sub)[0]
        for idx in selected:
            r=candidates[idx];q=sub['beams'][idx]
            width=1016.
            fs=rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT
            T,V=r['T_kNm'],r['V_kN']
            tau=(V+1.6*T*1000/w)*1000/(w*(h/2+508))
            assert math.isclose(tau,r['tau_MPa'])
            steel=V*1000/(2.5*width*fs)+T*1e6/(width*width*fs)
            links=max(r['links'],steel/(rc.bar_area(16)*8/75))
            outer=max(r['outer'],T*1e6/(width*width*fs)/(rc.bar_area(16)*2/75))
            upper=max(r['moment_use'],r['mechanism'],tau/4,links,outer,r['pitch_use'])
            if (w,h)==(1168,1168):assert math.isclose(upper,r['governing'])
            out.append(dict(beam=r['beam'],zone=r['zone'],width_mm=w,depth_mm=h,span_mm=4675,
                depth_use=h*4/4675,bar_arm_mm=width,gravity_plus_sway_kN=r['capacity_kN'],
                imbalance_kN=r['unbalance_kN'],gravity_plus_pull_kN=r['pull_shear_kN'],capacity_envelope_kN=V,
                torsion_kNm=T,stress_MPa=tau,limit_MPa=4,shear_torsion=tau/4,flex_torsion=r['moment_use'],
                mechanism=r['mechanism'],links=links,outer=outer,pitch=r['pitch_use'],governing=upper,
                **companion(a,loc,q,w,h)))
    return out

def wall_rows(folder,key,model,schedule):
    w=rows(folder/'WallLines.csv')
    src=rows(folder/'Sources.csv')
    assert len(src)==6 and {i['model_sha256'] for i in src}=={model}
    assert {i['case']for i in src}=={a+'_E'+b for a in ('X','Y') for b in ('0','minus','plus')}
    assert len({(r['storey'],r['cut'],r['line']) for r in w})==len(w)==450
    for r in w:
        assert r['scope']=='MRSM_INDEPENDENT_NONCONCURRENT'
        assert float(r['plate_mm'])==schedule[int(r['storey'])-1]
        assert math.isclose(float(r['gross_m2']),float(r['net_RC_m2'])+float(r['steel_m2']))
        r['plate_reference_kN']=.9*.6*345*1000*float(r['steel_m2'])
        r['whole_pier_reference']=1.3*abs(float(r['V_in_kN']))/r['plate_reference_kN']
    return w

def packed(dest,name,records):
    a=io.StringIO();w=csv.DictWriter(a,fieldnames=list(records[0]),lineterminator='\n')
    w.writeheader();w.writerows(records)
    with (dest/(name+'.csv.gz')).open('xb') as f:f.write(gzip.compress(a.getvalue().encode('utf8'),compresslevel=5,mtime=0))

def run(key,recovery,dest):
    assert not dest.exists()
    p,a,loc,d,sec,s,schedule=load(key)
    update(d,sec)
    c,j,v=ck.columns(p,a,loc,d)
    assert len(j)==900
    w=wall_rows(recovery,key,s[0]['model_sha256'],schedule)
    peaks=[];db=collections.defaultdict(list);tr=[]
    for method in ('ESM','MRSM','Gravity'):
        guard()
        sub,idx=split(a,method)
        b=beam_group(p,sub,loc,d)
        cc=col_group(sub,idx,d,loc,c,v)
        h=headers(sub,method)
        braces=rd.design_braces(p,sub,loc)
        assert len(braces)==112 and all(t['E_MPa']==200000 and t['K']==1 and t['nbc_klr_pass'] for t in braces)
        for r in braces:
            r['pull_use']=max(0,r['tension_kN'])/r['yield_kN']
            r['push_use']=max(0,r['compression_kN'])/r['buckling_kN']
        for k,data in [('Beams',b),('Columns',cc),('Braces',braces),('Headers',h)]:
            db[k].extend(dict(model=key,method=method,**r) for r in data)
        def peak(name,check,data,field,ident,zone='',note=''):
            winner=max(data,key=lambda r:float(r[field])) if data else {}
            u=float(winner[field]) if data else ''
            assert not data or math.isfinite(u)
            status='NA' if name=='FVD' else 'MISSING' if not data else 'OVER' if u>1 else 'WITHIN'
            if data and (check in ('Independent bound','Whole-pier reference') or method=='ESM'):
                status='ABOVE REFERENCE' if u>1 else 'WITHIN REFERENCE'
            peaks.append(dict(model=key,layout='M5',state='ULS',method=method,member=name,check=check,
                peak=u,status=status,object=winner.get(ident,''),location=winner.get(zone,'') if zone else '',
                count=len(data),above=sum(float(t[field])>1 for t in data) if data else '',basis=note))
        for title,field in [('Flexure and torsion','moment_use'),('Equivalent shear and torsion','shear_torsion'),
                          ('Apex mechanism','mechanism'),('Links','links'),('Outer legs','outer'),('Hoop spacing','pitch_use')]:
            peak('Beam',title,b,field,'beam','zone','Capacity-design envelope with brace imbalance and gravity' if field in ('shear_torsion','links','outer','mechanism') else 'Zone envelope')
        for title,field in [('P-M-M','pmm'),('Shear','shear'),('Links','links'),('Confinement','confinement'),('Shear and torsion sensitivity','supplemental')]:
            peak('Column',title,cc,field,'column','storey','Gravity and capacity terms retained')
        for title,field in [('Tension','pull_use'),('Compression','push_use')]:
            peak('Brace',title,braces,field,'brace','z_m','Pinned CHS 406.4 x 20, E 200 GPa')
        peak('Coupling beam','Diagonal group',h,'ratio','member','face','CQC component bound' if method=='MRSM' else 'Signed companion forces')
        if method=='ESM':peak('Coupling beam','Independent bound',h,'envelope','member','face','Nonconcurrent static maxima')
        peak('FVD','Response',[],'','','','M5 has no FVD')
        peak('Shear wall','Whole-pier reference',w if method=='MRSM' else [],'whole_pier_reference','line','storey',
             'Independent scaled spectra only, no gravity' if method=='MRSM' else 'Combination cuts withheld pending recovery')
        peak('Steel plate','Separate layer actions',[],'','','','Concurrent plate and net RC shares unavailable')
        if method!='Gravity':
            trial=trials(p,sub,loc,d,sec,b)
            for width,depth in sorted({(r['width_mm'],r['depth_mm']) for r in trial}):
                sel=[t for t in trial if (t['width_mm'],t['depth_mm'])==(width,depth)]
                winner=max(sel,key=lambda r:r['governing'])
                tr.append(dict(model=key,method=method,width_mm=width,depth_mm=depth,depth_use=winner['depth_use'],
                    peak=winner['governing'],above=sum(t['governing']>1 for t in sel),beam=winner['beam'],zone=winner['zone'],
                    peak_direct=max(t['direct_ratio'] for t in sel),shear_torsion=max(t['shear_torsion']for t in sel),
                    companion='Static signed' if method=='ESM' else 'CQC bound',basis='Assigned' if width==1168 else 'Fixed forces only'))
            db['TrialDetail'].extend(dict(model=key,method=method,**r) for r in trial)
    for field,count in [('Beams',5334),('Columns',1350),('Headers',600),('Braces',336),('TrialDetail',144)]:
        assert len(db[field])==count
    dest.mkdir(parents=True,exist_ok=False)
    for k,records in db.items():packed(dest,k,records)
    packed(dest,'WallReference',w)
    packed(dest,'Joints',j)
    save(dest,'Sources',s)
    save(dest,'Peaks',peaks)
    save(dest,'Width',tr)
    save(dest,'Hashes',[dict(file=f.name,bytes=f.stat().st_size,sha256=sha(f))for f in sorted(dest.iterdir())])
    print(key,len(peaks),'rows',[(t['method'],t['width_mm'],t['depth_mm'],round(t['peak'],6))for t in tr])

if __name__=='__main__':
    run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
