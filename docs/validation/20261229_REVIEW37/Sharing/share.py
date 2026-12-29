"""P36 signed-action feasibility and independent RC nodal envelopes. No solver."""
from pathlib import Path
import collections, csv, hashlib, json, math, os, sys, struct, gzip
for var in ('MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[var]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np
if not __debug__: raise RuntimeError('Assertions required')
root,out=map(Path,sys.argv[1:3])
u=root/'U55/Wall'
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def records(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)
assert sha(u/'Sources40.csv')=='8f43176a84c03502b8495d7a4307f61478abb28c92898a8874cdf67d5155c7bc'
target='Y12_Z4-8_X6-12@4'
def ratio(V,N,M,L,t,fy):
    S=.9*t*fy*L/1000
    R=np.sqrt(S*S-3*V*V)
    return np.maximum(abs(V)/(.6*S),(N/R)**2+4000*abs(M)/(L*R))
def limit(N,M,L,t,fy):
    S=.9*t*fy*L/1000
    b=4000*abs(M)/L
    R=(b+np.hypot(b,2*N))/2
    return np.where(R>S,-1.,np.minimum(.6*S,np.sqrt(np.maximum(0,S*S-R*R)/3)))
def save(name,rows,compressed=False):
    op=gzip.open if compressed else open
    with op(out/(name+'.csv'+('.gz' if compressed else '')), 'xt',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def mapping(folder,cuts):
    nodes={}
    with (folder/'Direct_OpenSeesPy_Model.py').open(encoding='utf8') as lines:
        for line in lines:
            if line.startswith('ops.node('):
                a=line[9:].split(')')[0].split(',')
                nodes[int(a[0])]=tuple(round(float(v),5) for v in a[1:4])
    targets=json.loads((folder/'Wall_Coupling_Targets.json').read_bytes())['walls']
    g=collections.defaultdict(list)
    assert len(targets)==3200
    for i,(_,tag,nn) in enumerate(targets):
        pts=[nodes[x] for x in nn]
        assert pts[0][2]==pts[1][2]<pts[2][2]==pts[3][2]
        ax=int(pts[0][0]==pts[1][0])
        fixed=pts[0][1-ax]
        assert all(x[1-ax]==fixed for x in pts)
        lo,hi=sorted(x[ax] for x in pts[:2])
        g[ax,fixed,pts[0][2]].append((lo,hi,i,tag))
    ans={}
    for c in cuts:
        xy,_,span=c['pier'].split('_')
        axis=int(xy[0]=='Y')
        lo,hi=map(float,span[1:].split('-'))
        parts=sorted(x for x in g[axis,float(xy[1:]),c['z_m']] if lo<=x[0]<x[1]<=hi)
        assert parts[0][0]==lo and parts[-1][1]==hi and all(a[1]==b[0] for a,b in zip(parts,parts[1:]))
        ans[cutid(c)]=(axis,[x[2] for x in parts],[x[3] for x in parts],(hi-lo)*1000.)
    assert sorted(i for _,ii,_,_ in ans.values() for i in ii)==list(range(3200))
    return ans

def cutid(c):
    return f"{c['pier']}@{c['z_m']:g}"

def read(s,d):
    filenames=['Member_History_Index.json','Wall_Pier_Section_Forces.json','BaseShear_RoofDisplacement_'+s['direction']+'.csv']
    for filename,field in zip(filenames,['index','envelope','clock']):
        assert sha(d/filename)==s[field+'_sha256']
    ix=json.loads((d/filenames[0]).read_bytes())
    env=json.loads((d/filenames[1]).read_bytes())
    times=[float(z['time_s']) for z in records(d/filenames[2])]
    assert len(times)==env['samples']==int(s['accepted_states'])
    stamps={struct.pack('<f',t):i for i,t in enumerate(times)}
    assert len(times)==len(stamps)
    g,=[g for g in ix['groups'] if g['category']=='PIER']
    a=len(g['channels'])
    assert g['channels'][:9]==('V_kN N_kN M_kNm V_OUT_kN M_OUT_kNm T_kNm V_PLATE_kN N_PLATE_kN M_PLATE_kNm'.split()[:a])
    assert len(set(g['members']))==375 and a-6==int(s['plate_channels'])
    ids=[]
    mat=np.empty((int(s['signed_states']),375,a),dtype='<f4')
    digest=hashlib.sha256()
    with (d/'Member_History.f32').open('rb') as f:
        for i in range(len(mat)):
            row=f.read(ix['columns']*4)
            digest.update(row)
            ids.append(stamps[row[:4]])
            mat[i]=np.frombuffer(row,'<f4',count=375*a,offset=4*(g['first']+1)).reshape(375,a)
        assert not f.read(1)
    assert digest.hexdigest()==s['member_sha256'] and all(x<y for x,y in zip(ids,ids[1:])) and np.isfinite(mat).all()
    return env['cuts'],[times[i] for i in ids],dict(zip(g['members'],mat.transpose(1,0,2)))
def analyze(s):
    run=s['run']
    d=root/'Depth650_4000/Cases'/s['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/run/'NONLINEAR_RC'/s['direction']
    keys={k:s[k] for k in ('layout','earthquake','direction','run')}
    pins.append({**keys,**{file:sha(d/file) for file in ['Direct_OpenSeesPy_Model.py','Wall_Coupling_Targets.json','Wall_Peak_Global_Force.out']}})
    cuts,ts,arr=read(s,d)
    geo=mapping(d,cuts)
    F=np.loadtxt(d/'Wall_Peak_Global_Force.out').reshape(3,3200,4,6)
    assert np.isfinite(F).all() and np.allclose(np.maximum(abs(F[0]),abs(F[1])),F[2],rtol=1e-5,atol=.002)
    assert np.max(abs(F[:2,:,:2,:2]))<100000
    start=float(s['start_s'])
    for c in cuts:
        key=cutid(c)
        focus=key==target and run.startswith('M5_Gorkha_XY_')
        ax,ix,tags,L=geo[key]
        y=F[:2,:,:,ax][:,ix,:2]
        # Allow 0.01 kN/node for 7-significant-digit recorder formatting.
        rl,rh=y.sum(axis=(1,2))+np.array([-1,1])*.02*len(ix)
        native_lo,native_hi=rl,rh
        lo,hi=c['link_shear_kN']
        zero=lo==hi==0
        Tmin,Tmax=c['shear_kN']
        Vmin,Vmax=c['plate_shear_kN']
        rl,rh=c.get('rc_shear_kN',(Tmin-Vmax-hi,Tmax-Vmin-lo))
        T=max([Tmin,Tmax],key=abs)
        sign=1 if T>=0 else -1
        peak=c['peak_shear_time_s']
        Rlo=max(rl,T-Vmax-hi)
        Rhi=min(rh,T-Vmin-lo)
        Plo=max(Vmin,T-rh-hi)
        Phi=min(Vmax,T-rl-lo)
        assert Rlo<=Rhi+.01 and Plo<=Phi+.01
        if 'at_peak_shear_kN' in c:
            z=c['at_peak_shear_kN']
            assert abs(z['total']-T)<.01 and Rlo-.01<=z['rc']<=Rhi+.01 and Plo-.01<=z['plate']<=Phi+.01
        vals=arr[key].astype(float)
        V=vals[:,6]
        Tm=vals[:,0]
        assert np.all(Tm-V>=rl+lo-.01) and np.all(Tm-V<=rh+hi+.01)
        outside=max(0.,float(np.max(Tm-V))-native_hi-hi,native_lo+lo-float(np.min(Tm-V)))
        direct_outside=max(0.,native_lo-rl,rh-native_hi) if 'rc_shear_kN' in c else None
        full=vals.shape[1]>=9
        if full:
            N,M=vals[:,7],vals[:,8]
            nm=max(map(abs,c['plate_vertical_kN']))
            mm=max(map(abs,c['plate_moment_kNm']))
        # Upper bound on absolute net shear for every accepted state.
        Qmax=min(max(abs(Tmin-hi),abs(Tmax-lo)),max(abs(rl+Vmin),abs(rh+Vmax)))
        base=dict(**keys,cut=key,L_mm=L,native_low=native_lo,native_high=native_hi,sample_outside_kN=outside,direct_outside_kN=direct_outside,zero_link=zero,signed_NM=full,record_s=round(start+peak,9),sample_at_peak=peak in ts,total_kN=T,rc_low_kN=Rlo,rc_high_kN=Rhi,plate_low_kN=Plo,plate_high_kN=Phi,rc_abs_upper_kN=max(abs(rl),abs(rh)),net_shear_upper_kN=Qmax)
        for name,t,gross,fy in [('u55',55,600,335),('alt',70,600,335),('wide',70,1200,335),('nom',55,600,345)]:
            C=.8*L*(gross-t)*.62*math.sqrt(45)/1000
            bound=float(limit(nm,mm,L,t,fy)) if full else None
            required=max(Qmax-C,0.)
            score=None
            gap=None
            if full and zero:
                cp=limit(N,M,L,t,fy)
                gap=float(np.min(cp-np.maximum(abs(Tm)-C,0)))
                score=float(np.max(ratio(V,N,M,L,t,fy)))
            base.update({name+'_required_kN':required,name+'_plate_bound_kN':bound,
                name+'_bound_fits':None if not full else bound>=required,
                name+'_sample_min_gap_kN':gap,name+'_plate_sample':score})
            if focus:
                pmin=T-C
                assert zero and peak not in ts
                cases.append(dict(case=name,t=t,gross=gross,fy=fy,record_s=start+peak,total_kN=T,
                    RC_limit_kN=C,rc_lower_bound_kN=Rlo,rc_upper_bound_kN=Rhi,plate_extrema_low_kN=Plo,plate_extrema_high_kN=Phi,node_estimate_high_rc_kN=native_hi,node_estimate_low_plate_kN=T-native_hi,
                    required_plate_kN=pmin,required_share=pmin/T,allowable_plate_bound_kN=bound,allowed_share=min(1,bound/T),
                    minimum_increase_kN=max(0,pmin-Phi),gap_kN=pmin-Phi,score_bound_required=ratio(pmin,nm,mm,L,t,fy),
                    score_bound_full=ratio(abs(T),nm,mm,L,t,fy),N_abs_bound_kN=nm,M_abs_bound_kNm=mm))
                for j in [max(i for i,x in enumerate(ts) if x<peak),min(i for i,x in enumerate(ts) if x>peak)]:
                    v=max(0,Tm[j]-C)
                    near.append(dict(case=name,record_s=round(start+ts[j],9),total_kN=Tm[j],plate_kN=V[j],rc_kN=Tm[j]-V[j],N_kN=N[j],M_kNm=M[j],rc_ref=(Tm[j]-V[j])/C,observed_share=V[j]/Tm[j],required_share=v/Tm[j],permitted_share=min(1,cp[j]/Tm[j]),plate_cap_kN=cp[j],actual_split_score=ratio(V[j],N[j],M[j],L,t,fy),required_score=ratio(v,N[j],M[j],L,t,fy)))
        if focus:
            for i,tag in enumerate(tags):
                nodes.append(dict(element=tag,I_y_min=y[0,i,0],I_y_max=y[1,i,0],J_y_min=y[0,i,1],J_y_max=y[1,i,1]))
        base['rc_sample_abs']=float(max(abs(Tm-V))) if zero else None
        base['rc_min_peak_abs']=max(0,Rlo,-Rhi)
        data.append(base)
pins=[]; data=[]; near=[]; cases=[]; nodes=[]
for s in records(u/'Sources40.csv'):
    analyze(s)
    print(len(data),s['run'],flush=True)
assert len(data)==15000 and len(cases)==4 and len(nodes)==8 and len(near)==8
out.mkdir(parents=True,exist_ok=True)
save('Cuts',data,True)
save('M5',cases)
save('M5Signed',near)
save('M5Nodes',nodes)
save('Sources',pins)
