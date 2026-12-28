"""Cache separate concrete and steel contributions to the same 160-strip, 90-point interaction curve. Verify every assigned section independently in verify.py."""
import numpy as np
from functools import lru_cache
from components.nbc105 import rc_section_design as rc
@lru_cache(None)
def mesh(D):
    axis=D*np.geomspace(.005,1.,90)
    y=(np.arange(160)+.5)*D/160.
    return axis,y

def concrete(e):return rc.CONCRETE_FACTOR*45.*(1-np.square(1-np.clip(e/.002,0.,1.)))

@lru_cache(None)
def steel(D,y,A):
    axis,_=mesh(D)
    e=.0035*(1-y/axis)
    f=(rc.steel_stress(e,550)-concrete(e))*A
    return f,f*(D/2-y)
@lru_cache(None)
def section(D,W):
    axis,y=mesh(D)
    s=concrete(.0035*(1.-y[None,:]/axis[:,None]))*W*D/160.
    n,m=s.sum(1),(s*(D/2-y)).sum(1)
    rows,db=rc.side_bars(W,D)
    for i in range(rows):
        a,b=steel(D,D*(i+1)/(rows+1),2*rc.bar_area(db))
        n=n+a;m=m+b
    return n,m
@lru_cache(None)
def faces(D,f,tension):
    n=m=0.
    for y,area in f.positions(41):
        a,b=steel(D,D-y if tension else y,area)
        n=n+a;m=m+b
    return n,m
@lru_cache(None)
def capacity(D,t,b,W):
    n,m=section(D,W);p,q=faces(D,t,True);u,v=faces(D,b,False)
    force=n+p+u
    i=np.searchsorted(force,0.)
    assert 0<i<len(n)
    a=i-1
    return ((m[a]+q[a]+v[a])*force[i]-(m[i]+q[i]+v[i])*force[a])/(force[i]-force[a])/1.e6
