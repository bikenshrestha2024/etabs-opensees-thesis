"""Level750 variable-row sensitivity [REF Plate/README.md]. Monotonic ideal-plastic redistribution only.

Uses path.py's proposed two-face masks and relative strip equilibrium. The
assumed capped shank resistance is a numerical upper envelope for this model.
It is not a measured slip law, a cyclic capacity, or a concrete check.
"""
from pathlib import Path
import csv, sys
import numpy as np
from functools import lru_cache
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'Plate'))
from path import P,Q,strip,read
Q_STEEL=Q

@lru_cache(None)
def solve(width,height,stations,n,e,k,path,rc,cap=Q,line=P):
    Q=cap
    z=np.array((0,*stations,height),float)
    N=np.array((0,*n,0),float)
    N[[0,-1]]=0
    gs=width*36*200/2.6
    gc=width*564*33.54102*e/2.4
    step=np.diff(np.eye(len(z)),axis=0)
    L=(step.T*(gs*gc/(gs+gc)/np.diff(z)))@step
    V=line*width
    feed=np.zeros(len(z))
    if path=='through':
        feed[-1]=(gc*V-gs*rc*.564*width)/(gs+gc)
        feed[0]=-feed[-1]
    else:
        feed[[0,-1]]=V*np.array([gs,gc])/(gs+gc)
    assert abs(feed.sum())<sum(N)*Q
    elastic=np.linalg.solve(L+np.diag(N*k),feed)
    ratio=np.abs(elastic[1:-1]).max()*k/Q
    if line==P and cap==Q_STEEL:assert abs(ratio-strip(width,height,stations,n,e,k,path,rc)['elastic_index'])<1e-8
    def calc(u):
        return L@u+N*np.clip(k*u,-Q,Q)-feed
    slip=elastic.copy()
    for it in range(100):
        err=calc(slip)
        res=max(abs(err))
        if res<1e-7:break
        active=np.abs(slip)*k<Q
        delta=np.linalg.solve(L+np.diag(N*active*k),-err)
        for j in range(40):
            u=slip+delta*2.**(-j)
            if np.linalg.norm(calc(u))<np.linalg.norm(err):break
        else:raise ValueError('No residual decrease')
        slip=u
    else:raise ValueError('Nonconvergence')
    force=np.clip(slip*k,-Q,Q)
    # Equilibrium check at each cut, including end bands without shanks.
    total=V+(rc*.564*width if path=='through' else 0.)
    steel=gs/(gs+gc)*(total+gc*np.diff(slip)/np.diff(z))
    assert abs(steel[-1]-V)<1e-6
    assert abs(steel[0]-(V if path=='through' else 0))<1e-6
    assert max(abs(np.diff(steel)-N[1:-1]*force[1:-1]))<1e-6
    assert abs(N@force-feed.sum())<1e-6
    m=max(abs(slip[1:-1]))
    return dict(width_mm=width,path=path,RC_MPa=rc,Ec_ratio=e,K_kN_mm=k,
        elastic_peak=ratio,shank_cap_kN=Q,count=int(sum(N)),peak_shank_kN=float(max(abs(force[1:-1]))),
        saturated=int(sum(N[np.abs(slip)*k>=Q])),at_cap_mm=Q/k,
        required_slip_mm=m,post_cap_mm=max(0,m-Q/k),edge_slip_mm=max(abs(slip)),residual_kN=res,
        state='HOLD')

def run():
    assert __debug__
    values=[]
    for g in read(base/'Masks.csv'):
        for path,rc in [('exchange',0),('through',0),('through',3),('through',6)]:
            for e in (.5,.7):
                for k in (25,100,400):
                    row=solve(int(g['width_mm']),int(g['height_mm']),tuple(map(int,g['rows_mm'].split())),tuple(map(int,g['shanks_per_row'].split())),e,k,path,rc)
                    assert row['count']==int(g['shanks'])
                    values.append(dict(pier=g['pier'],**row))
    assert len(values)==5400
    with (base/'Slip.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(values[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(values)
    for key in ['required_slip_mm','post_cap_mm','elastic_peak']:
        print(key,max(values,key=lambda q:q[key]))




if __name__=='__main__':run()
