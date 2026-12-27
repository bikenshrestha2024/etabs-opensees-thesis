"""P36 local transfer sensitivity. Run from repository root, no solver writes."""
import os
for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
from collections import Counter
from functools import lru_cache
import sys, csv, math, hashlib
import numpy as np

here=Path(__file__).resolve().parent
prior=Path('docs/validation/20261227_TRANSFER_CHECK')
grid=here.parent/'Bars/Grid.csv'
Q=.75*.65*.450*math.pi*19**2/4  # kN, shank screen only
P=.6*1.1*.345*36               # kN per mm width, upper test
F=(.1,.2,.25,.3,.4,.5,1)
def require(x,what):
    if not x: raise ValueError(what)
def read(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def save(name,rows):
    with (here/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def mask(r):
    w=5*int(r['zone'])
    a,b=map(float,r['pier'].split('_Z')[1].split('_')[0].split('-'))
    h=round(1000*(b-a))
    X,Z=[list(map(int,r[s].split())) for s in ('grid_x','grid_z')]
    omit={tuple(map(int,v.split('/'))) for v in r['omit_each_face'].split()}
    allowed={(x,z) for x in X for z in Z}
    sites=allowed-omit
    n=2*len(sites)
    require(omit<=allowed and n==int(r['studs_retained']) and min(Z)>0 and max(Z)<h,'sites')
    require(h==(2300 if w<6000 else 3800) and math.isclose(w*P/(n*Q),float(r['steel_only_use'])),'geometry')
    return w,h,tuple(sorted(Counter(z for x,z in sites).items()))

@lru_cache(None)
def probe(w,h,rows,e,k):
    # Two identical leaves act symmetrically. Eliminate their common rigid shift.
    # Three load cases. Impose unit shear through steel and extract through concrete.
    mid=np.arange(1,10,2)*h/10
    z=np.unique([0,h,*mid,*dict(rows)])
    n=len(z)
    i=np.searchsorted(z,[p for p,_ in rows])
    counts=np.array([2*c for _,c in rows])
    d=np.diff(np.eye(n),axis=0)
    dk=d.T@(d/np.diff(z)[:,None])
    core=np.zeros((2*n,2*n))
    core[:n,:n]=w*36*200/2.6*dk
    core[n:,n:]=w*564*33.54102*e/2.4*dk
    B=np.eye(n)[i]
    B=np.column_stack((B,-B))
    force=np.zeros((2*n,3))
    force[n-1,0]=1
    force[n,0]=-1
    j=np.searchsorted(z,mid)
    force[j,1:]=.2  # distribute steel delivery via five equal side-collector zones
    force[n,1]=-1  # retain extraction at bottom
    force[n+j,2]=-.2  # or also collect locally on RC side
    active=np.arange(2*n)!=n
    K=core+B.T@((k*counts)[:,None]*B)
    u=np.zeros_like(force)
    u[active]=np.linalg.solve(K[np.ix_(active,active)],force[active])
    shank=k*(B@u)
    require(np.max(abs(K@u-force))<1e-8 and np.max(abs(counts@shank-1))<1e-8,'balance')
    peak=np.argmax(abs(shank),axis=0)
    return tuple((int(z[i[p]]),float(abs(shank[p,q]))) for q,p in enumerate(peak))

def main():
    require(hashlib.sha256(grid.read_bytes().replace(b'\r\n', b'\n')).hexdigest()=='eb75d12bb2b9f8fe14cdc80c3bd431aacc99f95e631bd93c1d8bddfbfd29aa99','update source')
    archive={r['pier']:mask(r) for r in read(prior/'Rebar/Pier_masks.csv')}
    errs=[]
    for r in read(prior/'Test/WallCases.csv'):
        w,h,counts=archive[r['pier']]
        _,p=probe(w,3800,counts,float(r['modifier']),int(r['k_kN_mm']))[0]
        errs.append(abs(p/float(r['kN_per_kN'])-1))
    require(len(errs)==36 and max(errs)<.01,'legacy residual')
    source=read(grid)
    require(len(source)==len({r['pier'] for r in source})==225,'all piers')
    result=[]
    for r in source:
        w,h,counts=mask(r)
        for path,name in enumerate(('end','feed5','paired5')):
            cases=[]
            for e in (.5,.7):
                for k in (25,100,400):
                    z,p=probe(w,h,counts,e,k)[path]
                    cases.append((p*w*P/Q,e,k,z,p))
            ratio,e,k,z,p=max(cases)
            result.append(dict(pier=r['pier'],path=name,width=w,cut=h,studs=int(r['studs_retained']),
                               mean_upper=float(r['steel_only_use']),peak_upper=ratio,peak_row=z,Ec_factor=e,
                               k_kN_mm=k,upper_kN=P*w,first_kN=Q/p,first_share=1/ratio,
                               first_RC_MPa=1000*Q/p/(w*564),peak_slip_upper_mm=p*P*w/k,
                               omit_face=len(r['omit_each_face'].split()),decision='HOLD'))
    save('Pier',result)
    table=[]
    for name in ('end','feed5','paired5'):
        for w in (2000,4000,6000):
            group=[r for r in result if r['path']==name and r['width']==w]
            critical=max(group,key=lambda r:r['peak_upper'])
            for f in F:
                total=P*w*f
                table.append(dict(path=name,width=w,n=len(group),share=f,total_kN=total,
                                  equivalent_RC_MPa=1000*P*f/564,collective=max(t['mean_upper'] for t in group)*f,
                                  local=critical['peak_upper']*f,over=sum(t['peak_upper']*f>1 for t in group),
                                  first_share=critical['first_share'],first_RC_MPa=critical['first_RC_MPa'],
                                  pier=critical['pier'],interface_pickup_kN=total/(1 if name=='end' else 5),
                                  additional_external_couple_kNm=total*critical['cut']/1000*{'end':0,'feed5':.5,'paired5':1}[name]))
            print(name,w,round(critical['peak_upper'],4),round(critical['first_RC_MPa'],4),critical['pier'])
    save('Sensitivity',table)
    print('Previous engine relative deviation',max(errs),'shank',Q,'unique cases',probe.cache_info())
    print('Minimum steel sharing criterion',max(r['mean_upper'] for r in result))

if __name__=='__main__':
    main()
