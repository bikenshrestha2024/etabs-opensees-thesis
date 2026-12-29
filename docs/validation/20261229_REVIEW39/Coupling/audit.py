"""Offline comparison. Run from repository root as python <this-file> ../outputs DEST."""
import os,sys,json,csv,io,hashlib,math,gzip,struct,collections
from pathlib import Path
if not __debug__: raise RuntimeError("Do not disable assertions")
for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
import numpy as np
out,dest=map(Path,sys.argv[1:3])
s38=out/'Study38'
c=s38/'Coupling'
dest.mkdir(parents=True,exist_ok=True)
base=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/U55_AUDIT')
def rows(p):
    with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig',newline='')as stream:return list(csv.DictReader(stream))
def sha(p):
    with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def save(name,data):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
    payload=buf.getvalue().encode()
    if name.endswith('.gz'):payload=gzip.compress(payload,mtime=0)
    f=dest/name
    if f.exists():assert f.read_bytes()==payload,f
    else:
        with f.open('xb')as t:t.write(payload)
def read(p):return json.loads(p.read_bytes())
sources=rows(base/'Sources40.csv')+rows(s38/'Extra.csv')
assert len({s['run']for s in sources})==len(sources)==42
hinges=rows(c/'Hinges42.csv.gz')
by={(r['run'],r['object']):r for r in hinges}
assert len(hinges)==len(by)==4200
def history(s):
    root=out/'Depth650_4000/Cases'/s['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/s['run']/'NONLINEAR_RC'/s['direction']
    index=root/'Member_History_Index.json';clock=root/('BaseShear_RoofDisplacement_'+s['direction']+'.csv')
    assert sha(index)==s['index_sha256'] and sha(clock)==s['clock_sha256']
    ix=read(index)
    g,=[g for g in ix['groups']if g['category']=='COUPLING BEAM']
    assert g['channels']==['V_kN','N_kN','V_OUT_kN','T_kNm','M_kNm','M_OUT_kNm','slip_m']
    assert g['length_m']==[2.]*100 and len(set(g['members']))==100 and ix['step_s']==.02
    assert read(root/'Wall_Coupling_Targets.json')['hinges']==g['members']
    time=[float(z['time_s'])for z in rows(clock)]
    stamps={struct.pack('<f',t):t for t in time}
    assert len(stamps)==len(time)==int(s['accepted_states'])
    tt=[];a=np.empty((int(s['signed_states']),100,7),dtype=float)
    digest=hashlib.sha256()
    with (root/'Member_History.f32').open('rb')as f:
        for j in range(len(a)):
            row=f.read(ix['columns']*4)
            digest.update(row);tt.append(stamps[row[:4]])
            a[j]=np.frombuffer(row,'<f4',700,offset=4*(1+g['first'])).reshape(100,7)
        assert not f.read(1)
    assert digest.hexdigest()==s['member_sha256'] and np.isfinite(a).all()
    assert tt[0]==0 and all(b>a for a,b in zip(tt,tt[1:]))
    for i,obj in enumerate(g['members']):
        r=by[s['run'],obj]
        pk=np.array([float(r[k])for k in 'V_kN axial_kN OOP_V_kN T_kNm M_mid_kNm OOP_M_kNm'.split()]+[2*float(r['rotation_rad'])])
        assert all(np.max(np.abs(a[:,i,:]),axis=0)<=pk*1.00001+.00001),(s['run'],obj,np.max(np.abs(a[:,i,:]),axis=0),pk)
    return g['members'],tt,a
# Different dimensions are sensitivity variables only. Geometry here concerns one diagonal.
groups=[(1,10),(11,17),(18,24),(25,25)]
models={
    'P36_archive':[(1500,10,36,27.1),(1500,8,36,math.degrees(math.atan(.5))),(1500,6,36,29),(1500,10,32,9.6)],
    'D1500':[(1500,12,36,24.5),(1500,12,36,24.5),(1500,8,36,28.),(1500,12,36,9.1)],
    'D1700_test':[(1700,16,36,24.8),(1600,12,36,26.5),(1500,8,36,28.),(1500,12,36,9.1)],
    'D1500_d40_low':[(1500,16,40,19.5),None,None,None],
    'D1500_d32_roof':[None,None,None,(1500,12,32,10.)]}
roof='--roof' in sys.argv
deeper='--deeper' in sys.argv or roof
if deeper:models={'D1800_test':[(1800,20,36,23.2),(1700,16,36,24.8),(1500,12,36,24.5),(1500,12,36,9.1)]}
if roof:models={'D1800_R1600':[*models['D1800_test'][:3],(1600,12,36,10.)]}
def band(floor):return next(i for i,(lo,hi) in enumerate(groups)if lo<=floor<=hi)
def strength(model,i):
    d,n,bar,ang=models[model][i]
    fy=550 if model=='P36_archive'else 500
    angles=[ang]if fy==550 else [ang-.1,ang,ang+.1]
    A=math.pi*bar**2*n/4
    return [(a,2*fy*A*math.sin(math.radians(a))/1000,2*fy*A*math.cos(math.radians(a))/1000)for a in angles]
def geo(model,i,t=12,pitch=32):
    d,n,bar,ang=models[model][i]
    # Assumed 4t mandrel. Inner bend radius 2t should clear the outer bar surface at a rounded corner.
    centre=max(2*bar,72 if bar<=36 else 80)
    extra=max(4,math.ceil(2*(2*t-bar/2)*(1-math.sqrt(.5))))
    w=centre+bar+2*t+extra
    nr=n//4;H=nr*w+(nr-1)*22
    cap=math.pi*t**2/4
    ash=lambda h:max(.18*((w+80)*(h+80)/(w*h)-1),.05)*pitch*w*45/500
    limits=[];end=[];top=[]
    for a,v,b in strength(model,i):
        theta=math.radians(a)
        space=d/2-1000*math.tan(theta)-H/(2*math.cos(theta))
        limits.append(space)
        end.append(2000-54*bar*math.cos(theta)-H/2*math.sin(theta))
        if i==3:top.append(space-54*bar*math.sin(theta))
    return dict(option=model,low=groups[i][0],high=groups[i][1],depth=d,bars=n,bar_mm=bar,degrees=ang,
        n_packets=nr,link=t,pitch=pitch,width=w,height=H,main_clear=centre-bar,packet_clear=22,
        straight_link_clear=pitch-t,hook_tail=max(6*t,65),corner_extra=extra,
        pitch_max=min(w/4,100,8*bar),Ash_packet_mm2=ash(w),Ash_group_mm2=ash(H),area_ratio=max(ash(w),ash(H))/cap,
        straight_mm=54*bar,end_reserve=min(end),face_reserve=min(limits),roof_reserve=min(top)if top else '',
        lateral_gap=(272.5-40-12-32-w)/2,hook_detail='OPEN',plate_transfer='OPEN')
geoms=[geo(m,i)for m in models if m!='P36_archive' for i in range(4)if models[m][i]]
ties=[] if deeper else [geo('D1700_test',0,t,s)for t in [8,10,12,14,16]for s in [28,30,32,34,36]]
cases=rows(c/'ActionEnvelope.csv.gz')
assert len(cases)==35000
lin=collections.defaultdict(list)
for r in cases:
    idx=band(int(r['storey']))
    for m in models:
        if not models[m][idx]:continue
        use,ang=max(((max(float(r['V_kN']),float(r['M_kNm']))/v+float(r['P_kN'])/n)/.87,a)for a,v,n in strength(m,idx))
        if m=='P36_archive':assert abs(use-float(r['ratio']))<1e-7
        key=(m,r['layout'],r['method'],r['storey'])
        lin[key].append((use,ang,r))
static=[]
for (m,layout,method,floor),rec in lin.items():
    use,ang,r=max(rec,key=lambda rr:rr[0])
    static.append(dict(option=m,layout=layout,method=method,storey=floor,rows=len(rec),above=sum(u>1 for u,_,_ in rec),
        upper=use,angle=ang,beam=r['beam'],cut=r['cut'],case=r['case'],P=r['P_kN'],V=r['V_kN'],M=r['M_kNm']))
del cases,lin
print('static',len(static),flush=True)
for g in geoms:print(g['option'],g['low'],round(g['face_reserve'],2),g['roof_reserve'],g['end_reserve'],round(g['area_ratio'],3),g['lateral_gap'])
dynamic=[];details=[];verify=[]
for s in sources:
    ids,tt,aa=history(s)
    rows_seen=0
    for j,obj in enumerate(ids):
        r=by[s['run'],obj]
        idx=band(int(r['storey']))
        V,N,Vo,T,M,Mo,slip=aa[:,j,:].T
        Vpk,Npk,Mpk=(float(r[k])for k in ('V_kN','axial_kN','M_mid_kNm'))
        for model in models:
            if not models[model][idx]:continue
            uppers=[];samples=[];shears=[]
            for angle,v,n in strength(model,idx):
                # Proxy end moment at +/- L/2, neglect distributed loads on the half span. L=2 m.
                sv=abs(V)/v+abs(N)/n
                combined=sv+abs(M)/v
                i=int(np.argmax(combined))
                samples.append((combined[i],angle,i))
                uppers.append((Vpk+Mpk)/v+Npk/n)
                shears.append(np.max(sv))
            val,alpha,k=max(samples)
            assert val<=max(uppers)+1e-5
            rows_seen+=1
            details.append(dict(option=model,layout=s['layout'],motion=s['earthquake'],direction=s['direction'],storey=r['storey'],object=obj,beam=r['beam'],
                sampled_NV=max(shears),sampled_NVM=val,bound_NVM=max(uppers),angle=alpha,sample_s=tt[k],event_s=tt[k]+float(s['start_s']),
                V=V[k],N=N[k],M=M[k],M_plus=M[k]+V[k],M_minus=M[k]-V[k],Vout=Vo[k],T=T[k],Mout=Mo[k],slip=slip[k]))
    verify.append(dict(run=s['run'],member_sha256=s['member_sha256'],index_sha256=s['index_sha256'],clock_sha256=s['clock_sha256'],
        signed=len(tt),accepted=s['accepted_states'],max_gap=max(y-x for x,y in zip(tt,tt[1:])),last_sample=tt[-1],end=float(s['end_s'])-float(s['start_s']),beam_states=len(tt)*100))
    assert rows_seen==(100 if deeper else 344)
    for model in models:
        block=[z for z in details[-rows_seen:]if z['option']==model]
        peak=max(block,key=lambda z:z['sampled_NVM'])
        bound=max(block,key=lambda z:z['bound_NVM'])
        dynamic.append(dict(**peak,n_beams=len(block),signed_over=sum(z['sampled_NVM']>1 for z in block),bounds_over=sum(z['bound_NVM']>1 for z in block),
            max_bound=bound['bound_NVM'],bound_beam=bound['beam'],run=s['run']))
summary=[]
for m in models:
    bl=[z for z in details if z['option']==m]
    peak=max(bl,key=lambda z:z['sampled_NVM'])
    bound=max(bl,key=lambda z:z['bound_NVM'])
    summary.append(dict(option=m,**{k:max(z['upper'] for z in static if z['option']==m and z['method']==k)for k in ['Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS']},
        total=len(bl),signed_NV=max(z['sampled_NV']for z in bl),signed_NVM=peak['sampled_NVM'],bound_NVM=bound['bound_NVM'],
        signed_over=sum(z['sampled_NVM']>1 for z in bl),bounds_over=sum(z['bound_NVM']>1 for z in bl),
        peak=' '.join(str(peak[k])for k in ['layout','motion','direction','object','event_s']),status='HOLD'))
    print(summary[-1])
if deeper:
    assert len(dynamic)==42 and len(details)==4200
    items=[]
    for i,(lo,hi) in enumerate(groups):
        selection=[r for r in details if lo<=int(r['storey'])<=hi]
        sg=max(selection,key=lambda r:r['sampled_NVM'])
        bg=max(selection,key=lambda r:r['bound_NVM'])
        geom=geoms[i]
        linear=[r for r in static if lo<=int(r['storey'])<=hi]
        base={k:max(r['upper']for r in linear if r['method']==k)for k in ['Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS']}
        result=bg['bound_NVM']/.87
        items.append(dict(**geom,**base,signed_nominal=sg['sampled_NVM'],bound_nominal=bg['bound_NVM'],signed_design=sg['sampled_NVM']/.87,
            bound_design=result,plus5pct=result*1.05,force_room_percent=100*(1/result-1),signed_location=' '.join(str(sg[k])for k in ['layout','motion','direction','object','event_s']),
            upper_location=' '.join(str(bg[k])for k in ['layout','motion','direction','object']),signed_rows=len(selection),static_rows=sum(r['rows']for r in linear),
            section_I_factor=(geom['depth']/1500)**3,mass_area_factor=geom['depth']/1500,
            steel_ratio_2A_gross=2*geom['bars']*math.pi*geom['bar_mm']**2/4/(600*geom['depth']),
            projection_ratio_2A_gross=2*geom['bars']*math.pi*geom['bar_mm']**2/4/(600*geom['depth']*math.cos(math.radians(geom['degrees']))),
            status='HOLD - geometry change, development, hooks, local strength and transfer unverified'))
    assert sum(r['signed_rows']for r in items)==4200 and sum(r['static_rows']for r in items)==35000
    if roof:
        save('Revised.csv',items);save('RevisedIntervals.csv',dynamic)
        save('RoofSigned.csv.gz',[r for r in details if int(r['storey'])==25])
        save('RoofLinear.csv.gz',[r for r in static if int(r['storey'])==25])
        sys.exit(0)
    save('Deeper.csv',items);save('DeeperIntervals.csv',dynamic)
    save('DeeperSigned.csv.gz',details);save('DeeperLinear.csv.gz',static)
    sys.exit(0)
assert len(dynamic)==210 and len(details)==42*344
print('States',sum(v['signed'] for v in verify),sum(int(v['accepted']) for v in verify))
save('Summary.csv',summary);save('Geometry.csv',geoms);save('Links.csv',ties)
save('Intervals.csv',dynamic);save('Trace.csv',verify)
save('Signed.csv.gz',details);save('Linear.csv.gz',static)
