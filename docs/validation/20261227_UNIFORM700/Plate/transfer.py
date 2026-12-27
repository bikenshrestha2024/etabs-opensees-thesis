"""P36 constructibility trial. Frozen actions only. Run from the repository root."""
import os,sys,hashlib,math,json,csv
for var in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
from math import cos,sin,tan,radians,pi
import numpy as np
here=Path(__file__).resolve().parent
docs=Path('docs/validation')
old=docs/'20261227_HIERARCHY/Bars'
for src in (old,docs/'20261227_TRANSFER_CHECK/TieOption',docs/'20261227_JOINTS_AND_PILOT/Cages'):
    sys.path.insert(0,str(src.resolve()))
import diagonal_fit as d
import bypass
from diagonal_fit import need
Q=.75*.65*.450*d.area(19)
P=.6*1.1*.345*36
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(n,rows):
    with (here/(n+'.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def headers(model):
    src=old/'Header_actions.csv'
    need(d.sha(src)=='e7b21ef2b7fd24d6516aebe573baf53cefa6aa472de2d09cdbe8eee497a54b19','header source')
    actions=read(src)
    trial=[]
    grouped=defaultdict(list)
    for b in model['coupling_beams']:
        k=round((b['z_m']+1.5)/3.8)
        n,w,a,edge=(5,137,16.6,31) if k<=9 else (4,143,19.5 if k<25 else 7.75,32)
        H=n*w+25*(n-1)
        z=radians(a)
        tail,bend,far=bypass._hook(w,12,24,edge)
        cover=d.cover(a,H,1728 if k==25 else 0)
        reach=1728*cos(z)+H*sin(z)
        ash=max(.18*((w+80)*(H+80)/(n*w*w)-1),.05)*49*w*45/500/d.area(12)
        clear=(282-85-w)/2
        cases=[t for t in actions if t['beam']==b['beam']]
        need(len(cases)==7 and {t['layout'] for t in cases}=={f'M{i}' for i in range(7)},'coverage')
        for t in cases:
            area=d.demand(float(t['shear_or_2M_kN']),float(t['axial_kN']),a)
            need(math.isclose(float(t['use']),area/(n*4*d.area(32)),rel_tol=1e-6),'frozen actions')
        use=max(float(t['use']) for t in cases)
        need(clear>=25 and cover>=40 and reach<=1942 and ash<=1 and min(tail,bend,far)>0,'geometry')
        r=dict(beam=b['beam'],floor=k,cells=n,side=w,bar_centre=edge,alpha_deg=a,axis_extension=1728+H/2*tan(z),
            outer_height=H,hook_gap=tail,bend_gap=bend,same_leaf_bar_gap=w-2*edge-32,cover=cover,reach=reach,
            net_hoop=ash,leaf_gap=clear,prior_use=use,release='HOLD')
        grouped[b['wall_line'],k].append((b,r))
        trial.append(r)
    save('Headers',trial)
    return grouped

def masks(m,group):
    data=[]
    holes=[]
    for w in m['walls']:
        line,_,span=w['pier'].split('_')
        width=int(w['length_mm'])
        h=3800 if width==6000 else 2300
        zone=width//5
        k=round(w['z_m']/3.8)+1
        left,right=map(float,span[1:].split('-'))
        barriers=[]
        for lv,sgn in ((k-1,1),(k,-1)):
            for b,t in group[line,lv]:
                lo,hi=b['opening_m']
                if hi!=left and lo!=right:continue
                a=radians(t['alpha_deg'])
                x0=0 if hi==left else width
                z0=(lv-k+1)*3800-750+sgn*1000*tan(a)
                barriers.append((x0,z0,t['axis_extension'],(1 if hi==left else -1)*cos(a),sgn*sin(a),t['outer_height']))
                if lv==k:
                    bound=min(bypass._barrier(t,zone,v,25) for v in (-1,1))
                    holes.append(dict(pier=w['pier'],jamb_m=hi if hi==left else lo,header=b['beam'],
                              required=w['end_zone_required'],tie_band_mm=bound,blocked=bound>100,release='HOLD'))
        control=d.mask(w,group)
        for variant in ('reference','reserve','compact','intact'):
            x=list(map(int,control['grid_x'].split()))
            z=list(map(int,control['grid_z'].split()))
            if variant in ('compact','intact'):
                x=list(range(zone+80,width-zone,80))
                # 80 mm on X, 100 mm vertically on Y
                interval=100 if width==6000 else 80
                z=list(range(250,h-249,interval))
                if width==2000:z=[t+20 for t in z]
                if width==4000:z=[t+20 for t in z]
            if variant!='reference' and width==4000:
                x=[v for v in x if abs(v-width/2)>=345]
                if variant in ('compact','intact'):
                    # Preserve 604 at transverse wall to leave 26 to its first bar envelope.
                    x=[v for v in range(898,1699,80)]+[v for v in range(2302,3103,80)]
            if variant=='intact' and width==6000:
                x=list(map(int,control['grid_x'].split()))
            omit=[(a,b) for a in x for b in z if any(d.barrier(a,b,*r) for r in barriers)]
            if variant=='intact' and width==4000:
                z=[v for v in z if not any(b==v for a,b in omit)]
                omit=[]
            points={(a,b) for a in x for b in z}-set(omit)
            count=2*len(points)
            if variant=='reference':need(count==control['studs_retained'],'reference grid')
            ix=[b-a for v in (x,z) for a,b in zip(v,v[1:])]
            gaps=[]
            for i in (0,1):
                groups=defaultdict(list)
                for pt in points:groups[pt[i]].append(pt[1-i])
                for g in groups.values():
                    sg=sorted(g)
                    gaps.extend(y-x for x,y in zip(sg,sg[1:]))
            need(min(ix)>=76 and h-max(z)>=240 and min(z)>=240,'spacing')
            data.append(dict(pier=w['pier'],floor=k,kind=variant,width=width,height=h,studs=count,
                    end_band=max(min(z),h-max(z)),min_pitch=min(ix),max_axis_gap=max(gaps),over_608=max(gaps)>608,
                    x=' '.join(map(str,x)),z=' '.join(map(str,z)),
                    omit=' '.join(f'{a}/{b}' for a,b in omit),release='HOLD'))
    need(len(holes)==200 and len(data)==900,'row counts')
    save('Masks',data);save('Jambs',holes)
    print('jamb bands',len(holes),sum(r['blocked'] for r in holes),sum(r['required'] and r['blocked'] for r in holes))
    return data

def framing(study,group):
    cells=[]
    for (line,k),beams in group.items():
        for b,r in beams:
            xl,xr=(v*1000 for v in b['opening_m'])
            y=int(line[1:])*1000
            a=radians(r['alpha_deg'])
            h=r['outer_height']*cos(a)/2+(1000/cos(a)+r['axis_extension'])*sin(a)
            cells.append([xl-r['reach'],y-185,k*3800-750-h,xr+r['reach'],y+185,k*3800-750+h])
    cages=np.array(cells)
    rows=[]
    for i in range(7):
        model=json.loads((study/f'M{i}'/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        for kind in ('COLUMN','BEAM','BRACE'):
            keys=set()
            items=[]
            for r in model['frames']:
                if r['category']!=kind:continue
                a,b=[np.array(model['nodes'][str(t)][:3])*1000 for t in r['nodes']]
                if kind=='BEAM':
                    wide=np.array([350,350,1000])
                    wide[np.argmax(abs(a-b))]=0
                elif kind=='COLUMN':
                    wide=np.array([600,600,0])
                else:wide=np.array([203.2]*3)
                gap=np.maximum(cages[:,:3]-np.maximum(a,b)-wide,np.minimum(a,b)-wide-cages[:,3:]).max(axis=1)
                items.append((gap.min(),r['object']))
                if gap.min()<=0:keys.add(r['object'])
            rows.append(dict(layout=f'M{i}',kind=kind,pieces=len(items),potential_members=len(keys),
                 nearest=min(items)[1] if items else '',gap=min(items)[0] if items else '',release='HOLD'))
    save('Frame',rows)

@lru_cache(None)
def solve(w,zpts,e,k,f):
    # Eliminate the common horizontal translation. Both leaves have identical masks.
    z=np.array([p for p,c in zpts],float)
    n=np.array([2*c for p,c in zpts],float)
    gs=w*36*200/2.6
    gc=w*564*33.54102*e/2.4
    g=gs*gc/(gs+gc)
    D=np.diff(np.eye(len(z)),axis=0)
    A=g*(D.T@(D/np.diff(z)[:,None]))
    V=P*w*f
    b=np.zeros(len(z))
    b[0]=V*gs/(gc+gs)
    b[-1]=V*gc/(gc+gs)
    fixed=np.zeros(len(z),bool)
    need(n.sum()*Q>V,'collective shank bound')
    for i in range(len(z)+1):
        u=np.linalg.solve(A+np.diag(n*k*~fixed),b-n*Q*fixed)
        if i==0:
            local=max(k*u)/Q
            row=z[np.argmax(u)]
        add=(k*u>Q+1e-9)&~fixed
        if not add.any():break
        fixed|=add
    q=np.minimum(k*u,Q)
    need(np.min(u)>0 and np.max(abs(A@u+n*q-b))<1e-6 and abs(n@q-V)<1e-6,'balance')
    return local,row,float(max(u)),int(n[fixed].sum()),float(max(u)*k/Q)

def sweep(data):
    out=[]
    for r in data:
        x=list(map(int,r['x'].split()))
        z=list(map(int,r['z'].split()))
        omitted=Counter(int(v.split('/')[1]) for v in r['omit'].split())
        pts=tuple((p,len(x)-omitted[p]) for p in z if omitted[p]<len(x))
        for f in (.25,.5,1.):
            probes=[(*solve(r['width'],pts,e,k,f),e,k) for e in (.5,.7) for k in (25,100,400)]
            local,row,_,_,_,e,k=max(probes)
            slip=max(probes,key=lambda v:v[2])
            total=r['width']*P*f
            out.append(dict(pier=r['pier'],kind=r['kind'],width=r['width'],f=f,studs=r['studs'],
                V_kN=total,mean=total/(r['studs']*Q),first_shank=local,peak_z=row,Ec=e,k=k,
                first_RC_MPa=1000*f*P/564/local,peak_slip_mm=slip[2],slip_k=slip[-1],
                slip_Ec=slip[-2],max_capped=max(a[3] for a in probes),
                max_slip_to_cap_ratio=max(a[4] for a in probes),release='HOLD'))
    save('Results',out)
    short=[]
    for kind in ('reference','reserve','compact','intact'):
        for w in (2000,4000,6000):
            masks=[r for r in data if r['kind']==kind and r['width']==w]
            for fraction in (.25,.5,1.):
                group=[t for t in out if t['width']==w and t['kind']==kind and t['f']==fraction]
                top=max(group,key=lambda a:a['first_shank'])
                peak=max(group,key=lambda a:a['peak_slip_mm'])
                short.append(dict(kind=kind,width=w,f=fraction,piers=len(group),studs=sum(a['studs'] for a in group),
                    end_band=max(r['end_band'] for r in masks),axis_spacing_flags=sum(a['over_608'] for a in masks),mean=max(a['mean'] for a in group),
                    peak=top['first_shank'],first_RC_MPa=top['first_RC_MPa'],over=sum(a['first_shank']>1 for a in group),
                    capped_slip_mm=peak['peak_slip_mm'],worst_pier=top['pier'],slip_pier=peak['pier'],release='HOLD'))
                if fraction==1: print(kind,w,*(round(short[-1][v],4) for v in ('mean','peak','capped_slip_mm','axis_spacing_flags','studs')))
    save('Summary',short)
if __name__=='__main__':
    m=d.gather(Path(sys.argv[1]))
    cases=headers(m)
    sweep(masks(m,cases))
    framing(Path(sys.argv[1]),cases)
