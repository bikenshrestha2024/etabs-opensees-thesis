"""Fresh U800 reinforcement and connector screens. No model mutation or solver."""
import os,sys,hashlib,math,json,csv
for var in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[var]='1'
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
from math import cos,sin,tan,radians,pi,hypot,sqrt
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()))
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.model.damper_hosts import review_path
from components.nbc105 import reinforcement_design as rd
P=.6*1.1*.345*36
Q=.75*.65*.450*pi*19**2/4
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(n,rows):
    with (here/(n+'.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def area(d):return pi*d*d/4
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def hook(w,db,edge):
    # Round the interior of the 12 mm link on a 24 mm inside radius.
    x=36-30/sqrt(2); y=72-x
    def distance(j,k):
        u=min(72/sqrt(2),max(0,(j-x+k-y)/2))
        return hypot(j-x-u,k-y-u)-db/2-6
    tail=min(distance(j,k)for j in (edge,w-edge)for k in (edge,w-edge))
    bend=24-db/2-sqrt(2)*(36-edge)
    return min(tail,bend,w-18-y-72/sqrt(2),edge-12-db/2)

def detail(k):
    # Per-cell cuts keep 1.5 Ld on the shortest bar at either jamb.
    ds=[32,36,32,36,32] if k<=9 else [32]*4
    w=145 if k<=9 else 143
    a=15.5 if k<=9 else (19.5 if k<25 else 7.75)
    n=len(ds); H=n*w+25*(n-1)
    t=radians(a); c=cos(t);s=sin(t)
    jj=[(i-(n-1)/2)*(w+25)for i in range(n)]
    bars=[(z+u*(w/2-(33 if db==36 else 32)),db)for z,db in zip(jj,ds)for u in (-1,1)]
    spacing=min(y-x-(d+e)/2 for (x,d),(y,e)in zip(bars,bars[1:]))
    bend=min(hook(w,db,33 if db==36 else 32)for db in ds)
    length=[54*db for db in ds]
    stack=750-1000*tan(t)-H/(2*c)
    tip=750-1000*tan(t)-max((abs(v)+w/2)/c+(dev+w*tan(t))*s for v,dev in zip(jj,length))
    depth=max(length)*c+w*s
    req=max(.18*((w+80)*(H+80)/(n*w*w)-1),.05)*49*w*.09/area(12)
    isolated=max(.18*((w+80)**2/(w*w)-1),.05)*49*w*.09/area(12)
    lateral=(282-85-w)/2
    As=sum(4*area(db)for db in ds)
    need(stack>=40 and (k<25 or tip>=40) and depth<=1942 and bend>0 and spacing>=max(ds)
         and lateral>=25 and req<=1 and 200*As/(600*1500)<4,'cage geometry')
    row=dict(floor=k,cells=n,db_order=' '.join(map(str,ds)),side=w,H=H,angle=a,As=As,
      two_groups_pct=200*As/(600*1500),longest_cut_mm=depth,cover=stack,roof_tip_cover=tip if k==25 else '',
      min_corner_or_tail_gap=bend,link_index=req,isolated_index=isolated,leaf_clear_mm=lateral,
      minimum_axial_clear=spacing,terminal_offset_mm=w*tan(t),release='HOLD')
    return row,bars,jj,length

def barred(k,zone,dt,gap):
    row,bars,*_=detail(k); t=radians(row['angle'])
    blocks=[]
    for v,db in bars:
        r=(dt+db)/2+gap
        if blocks and blocks[-1][1]>=v-r:blocks[-1][1]=v+r
        else:blocks.append([v-r,v+r])
    out=[]
    for sign in (-1,1):
        j=k*3800-750+sign*1000*tan(t); end=j+sign*zone*tan(t)
        out.append(max(max(0,min(95000,min(j,end)+b/cos(t))-max(0,max(j,end)+a/cos(t)))for a,b in blocks))
    return min(out)

def inventory():
    rows=[];grid=[];jambs=[]
    for k in range(1,26):
        row=detail(k)[0]
        for line in ('X6','X12'):
            for u in (8,14):rows.append(dict(beam=f'{line}_Z{k*3.8-1.5:g}_gap{u}-{u+2}',**row))
        for line in ('X6','X12','Y6','Y12','Y18'):
            for left,right in ([(6,8),(10,14),(16,18)] if line[0]=='X' else [(6,12)]):
                w=(right-left)*1000
                h=3800 if w==6000 else 2300
                zone=w//5
                pier=f'{line}_Z{(k-1)*3.8:g}-{(k-1)*3.8+h/1000:g}_X{left}-{right}'
                obstructions=[]
                for v in (() if w==6000 else ((0,w) if w==4000 else [w if left==6 else 0])):
                    jambs.append(dict(pier=pier,floor=k,station=left*1000+v,zone=zone,
                           min8=barred(k,zone,8,25),min12=barred(k,zone,12,25),min16=barred(k,zone,16,25),
                           min8_at15=barred(k,zone,8,15),face_strip=282-row['side']-50,
                           release='HOLD'))
                    for level,sign in ((k-1,1),(k,-1)):
                        if level==0:continue
                        r,_,vv,aa=detail(level)
                        a=radians(r['angle']);c=cos(a);s=sign*sin(a)
                        z0=(level-k+1)*3800-750+1000*s/c
                        for ov,l in zip(vv,aa):
                            obstructions.append((v,z0+ov/c,l+r['side']*abs(s/c),c,s,r['side']))
                x=list(range(zone+80,w-zone,80)) if w<6000 else list(range(1250,4751,150))
                if w==4000:x=list(range(898,1699,80))+list(range(2302,3103,80))
                zz=list(range(270,2031,80)) if w!=6000 else list(range(250,3551,100))
                def clearance(l,z):
                    def gap(x0,z0,length,c,s,b):
                        dx=abs(l-x0);dz=z-z0
                        u=c*dx+s*dz;v=c*dz-s*dx
                        return hypot(max(-u,u-length,0),max(abs(v)-b/2,0))-16
                    return min((gap(*o) for o in obstructions),default=1e6)
                # Omit the entire row if any head would enter a cell reservation.
                cc={z:min(clearance(l,z)for l in x)for z in zz}
                z=[v for v in zz if cc[v]>=25]
                pitch=np.r_[np.diff(x),np.diff(z)]
                need(min(pitch)>=76 and max(pitch)<=608 and min(z)>=240 and h-max(z)>=240,'pitch')
                grid.append(dict(pier=pier,floor=k,width=w,height=h,x=' '.join(map(str,x)),z=' '.join(map(str,z)),
                    two_faces=2*len(x)*len(z),inner_gap=max(pitch),min_clear=min(cc[v] for v in z) if obstructions else '',
                    free_start=z[0],free_end=h-z[-1],release='HOLD'))
    need((len(rows),len(grid),len(jambs))==(100,225,200),'inventory')
    return rows,grid,jambs

@lru_cache(None)
def test(width,height,rows,per_row,e,K,kind,rc):
    # Governing equilibrium in the relative DOF, with unconnected end bands retained.
    z=np.array([0,*rows,height],float)
    n=np.r_[0.,np.full(len(rows),per_row),0.]
    gs=width*36*200/2.6
    gc=width*564*33.54102*e/2.4
    gsbar=gs/(gs+gc)
    gcbar=gc/(gs+gc)
    V=P*width
    R=rc*.564*width
    if kind=='through':
        # Continuous plate into a welded edge above AND below. RC carries its own pair.
        top=V*gcbar-R*gsbar
        bottom=-top
    else:
        # Steel at top, RC alone at bottom. Entire benchmark must exchange.
        top=V*gcbar;bottom=V*gsbar
    D=np.diff(np.eye(len(z)),axis=0)
    A=gs*gc/(gs+gc)*(D.T@(D/np.diff(z)[:,None]))
    b=np.zeros(len(z));b[0]=bottom;b[-1]=top
    u=np.linalg.solve(A+np.diag(n*K),b)
    q=K*u
    err=max(np.max(abs(A@u+n*q-b)),abs(n@q-(bottom+top)))
    # Recover shears on each strip independently from slip gradient and total.
    total=V+(R if kind=='through' else 0.)
    steel=gsbar*(total+gc*np.diff(u)/np.diff(z))
    concrete=total-steel
    err=max(err,abs(steel[-1]-V),abs(steel[0]-(V if kind=='through' else 0.)),
            np.max(abs(np.diff(steel)-q[1:-1]*n[1:-1])))
    need(err<1e-6,'series branch residual')
    j=1+np.argmax(abs(q[1:-1]))
    return dict(index=abs(q[j])/Q,peak_z=z[j],slip_mm=abs(u[j]),edge_mm=max(abs(u)),
               q_kN=q[j],sum_pos_kN=n@np.maximum(q,0),sum_neg_kN=n@np.minimum(q,0),
               steel_peak=max(abs(steel)),RC_peak=max(abs(concrete)),max_residual_kN=err,Ec=e,k=K)

def sweep(grid):
    allrows=[];controls=[];caps=[]
    for g in grid:
        w=g['width'];h=g['height']
        for path,rc in [('exchange',0),('through',0),('through',3),('through',6)]:
            cases=[test(w,h,tuple(map(int,g['z'].split())),2*len(g['x'].split()),e,k,path,rc)
                        for e in (.5,.7) for k in (25,100,400)]
            r=max(cases,key=lambda t:t['index'])
            V=P*w
            allrows.append(dict(pier=g['pier'],width=w,path=path,RC_assumed_MPa=rc,V_kN=V,
                    shanks=g['two_faces'],collective_upper=V/(Q*g['two_faces']),
                    max_slip=max(t['slip_mm']for t in cases),**r,release='HOLD'))
    for w in (2000,4000,6000):
        for path,rc in [('exchange',0),('through',0),('through',3),('through',6)]:
            rs=[r for r in allrows if r['width']==w and r['path']==path and r['RC_assumed_MPa']==rc]
            controls.append(dict(**max(rs,key=lambda t:t['index']),over=sum(r['index']>1 for r in rs),
                peak_collective_upper=max(r['collective_upper'] for r in rs),piers=len(rs)))
        # Boundary collectors. Assume ideal equal end restraint as a lower-bound force split.
        for edge,span,depth in [('HBE',w,920),('VBE',2300 if w<6000 else 3800,w/5-80)]:
            for p in (36,80,100):
                for rc in (0,3,6):
                    input_line=P+rc*.564
                    end=input_line*span/2
                    req=end/(.9*.345*depth)
                    # Capacity at the *return*, independent of CJP over the long edge.
                    weld=.75*.6*.55*depth*p
                    caps.append(dict(width=w,edge=edge,span=span,available_depth=depth,
                        spine_mm=p,RC_assumed_MPa=rc,feed_kN_per_mm=input_line,
                        single_end_kN=end,required_mm=req,axial_index=req/p,end_weld_shear_index=end/weld,
                        jamb_leaf_clear=(600-p-2*85-2*145)/4 if w<6000 else '',
                        edge_nominal_kN_mm=.6*.345*36,CJP_throat_kN_mm=.75*.60*.55*36,release='HOLD'))
    save('Transfer',allrows);save('Critical',controls);save('Returns',caps)

def geometry(study):
    bars,grid,jambs=inventory()
    save('Headers',bars);save('Masks',grid);save('Jambs',jambs)
    sweep(grid)
    # Compare all seven physical frame envelopes to the extending cell stacks.
    cells=[]
    for r in bars:
        line,band,gap=r['beam'].split('_')
        x,X=[1000*float(v)for v in gap[3:].split('-')]
        y=int(line[1:])*1000
        z=r['floor']*3800-750
        d=r['longest_cut_mm'];a=radians(r['angle'])
        h=(1000+d)*tan(a)+r['H']/(2*cos(a))
        cells.append((x-d,y-190,z-h,X+d,y+190,z+h))
    boxes=np.array(cells)
    out=[]
    for i in range(7):
        folder=study/f'M{i}'
        model=folder/'OpenSees_Complete_Model_Data_V118.json'
        m=json.loads(model.read_bytes())
        digest=sha(model)
        from replay import register
        need(digest==register(study)[folder.name],'U800 only')
        need(all(m['supports'][str(j)]==[1]*6 for j in PROJECT_PRIMARY_32),'32 support tags')
        file=review_path(folder,digest)
        legs={str(r['source_frame'])for r in json.loads(file.read_bytes()).get('proposed',[])}if file.is_file()else set()
        need(len(legs)==(0,0,20,0,20,0,40)[i],'missing device review')
        for kind in ('BEAM','COLUMN','BRACE','DEVICE'):
            keys=set();items=[]
            for f in m['frames']:
                if ('DEVICE' if str(f['object'])in legs and f['category']=='BRACE' else f['category'])!=kind:continue
                a,b=[np.array(m['nodes'][str(t)][:3])*1000 for t in f['nodes']]
                if kind=='BEAM':
                    wide=np.array([400,400,1000]); wide[np.argmax(abs(a-b))]=0
                elif kind=='COLUMN':wide=np.array([650,650,0])
                elif kind=='BRACE': wide=np.array([203.2]*3)
                else:wide=np.zeros(3)
                g=np.maximum(boxes[:,:3]-np.maximum(a,b)-wide,np.minimum(a,b)-wide-boxes[:,3:]).max(axis=1)
                items.append((g.min(),f['object']))
                if g.min()<=0:keys.add(f['object'])
            out.append(dict(layout=f'M{i}',model_sha256=digest,kind=kind,segments=len(items),potential=len(keys),
                gap=min(items)[0] if items else '',nearest=min(items)[1]if items else '',release='HOLD'))
    save('Frame',out)
    print('Models checked',len(out)//4,'headers',len(bars),'shanks',sum(r['two_faces']for r in grid))
if __name__=='__main__':geometry(Path(sys.argv[1]))
