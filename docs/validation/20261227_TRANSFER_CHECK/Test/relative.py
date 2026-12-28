"""P36 illustrative shear buckling calculation including concrete leaf compliance."""
from pathlib import Path
import sys
import numpy as np
from math import pi
from components_test import grids, table, check


def bound(w, pts, order, factor):
    # Galerkin proof and notation in README. Two leaves, moving relative to P36.
    h=3800
    D = 200000 * 36**3 / (12*(1-.30**2))
    N = .6 * 345 * 36
    B = 2 * 33541.02 * factor * 282**3 / (12*(1-.20**2))
    xy = np.array(sorted(pts))
    x,i = np.unique(xy[:,0], return_inverse=True)
    z,j = np.unique(xy[:,1], return_inverse=True)
    i, j = i.ravel(), j.ravel()
    m = np.arange(1,order+1)
    X = np.sin(np.outer(x*pi/w,m))*np.sqrt(2/w)
    Y = np.sin(np.outer(z*pi/h,m))*np.sqrt(2/h)
    q = (m[:,None]*pi/w)**2+(m[None,:]*pi/h)**2
    e = D*q**2-N*q
    r,s = np.nonzero(e<=0)
    a,b = np.nonzero((e>0)&(q<2*N/D))
    samples = np.column_stack([X[i[:,None],a]*Y[j[:,None],b],
                               X[i[:,None],r]*Y[j[:,None],s]])
    check(np.linalg.matrix_rank(samples)==len(r)+len(a), "sample rank")
    U,R = np.linalg.qr(samples)
    A = R[:,len(a):]
    # Positive steel modes and every common concrete mode in series.
    f = np.divide(1,e,out=np.zeros_like(e),where=e>0) + 1/(B*q**2)
    work = []
    for u in U.T:
        field = np.zeros((len(x),len(z)))
        field[i,j] = u
        work.append(((X.T@field@Y)*np.sqrt(f)).ravel())
    C = np.asarray(work)@np.asarray(work).T
    span = max(w,h)
    q0 = ((order+1)*pi/span)**2
    check(q0>N/D,"order")
    tail = 4*len(pts)/(w*h)*(span/pi)**4*(1/(D-N/q0)+1/B)/order**2
    def residual(flex):
        e0=np.diag(e[r,s])
        return float(np.linalg.eigvalsh(e0+A.T@np.linalg.solve(C+(flex+tail)*np.eye(len(C)),A))[0])
    low,high=0.,1.
    for _ in range(54):
        mid=(low+high)/2
        if residual(mid)>0:
            low=mid
        else:
            high=mid
    return dict(width_mm=w, concrete_factor=factor, points=len(pts), order=order,
                residual_at_rigid=residual(0), k_per_pair_kN_mm=.001/low if low else "unresolved")


def coupled(w, pts, order, factor, modes=20, eta=.10):
    """Retain signed shear among low modes. Bound high cross terms by Young's inequality."""
    h=3800.
    N=.6*345*36
    D=200000*36**3/(12*(1-.3**2))
    B=2*33541.02*factor*282**3/(12*(1-.2**2))
    xy=np.array(sorted(pts))
    x,i=np.unique(xy[:,0],return_inverse=True)
    z,j=np.unique(xy[:,1],return_inverse=True)
    i,j=i.ravel(),j.ravel()
    m=np.arange(1,order+1,dtype=float)
    X=np.sin(np.outer(x*pi/w,m))*np.sqrt(2/w)
    Y=np.sin(np.outer(z*pi/h,m))*np.sqrt(2/h)
    q=(m[:,None]*pi/w)**2+(m[None,:]*pi/h)**2
    reduced=q[:modes,:modes].ravel()
    a,b=m[:modes,None],m[None,:modes]
    Z=np.divide(4*a*b,b*b-a*a,out=np.zeros((modes,modes)),where=(a+b)%2==1)
    cross=-2*np.kron(Z,Z)/(w*h)
    low=np.diag(D*reduced**2-eta*N*reduced)
    high=N*(1+1/eta)
    rem=D*q**2-high*q
    rem[:modes,:modes]=np.inf
    span=max(w,h)
    check(rem.min()>0 and order>modes, "tail not coercive")
    q0=((order+1)*pi/span)**2
    tail=4*len(pts)/(w*h)*(span/pi)**4*(1/(D-high/q0)+1/B)/order**2
    f=1/rem+1/(B*q**2)
    sample=(X[i,:modes,None]*Y[j,None,:modes]).reshape(len(pts),-1)
    U,R=np.linalg.qr(sample[:,reduced<2*N/D],mode="reduced")
    V=U.T@sample
    work=[]
    for u in U.T:
        field=np.zeros((len(x),len(z)))
        field[i,j]=u
        work.append(((X.T@field@Y)*np.sqrt(f)).ravel())
    C=np.asarray(work)@np.asarray(work).T
    # Woodbury inertia equivalence. Require C+flex*I + V K0^-1 V' to have
    # precisely the same negative inertia as K0, so K0 + V'(C+flex I)^-1 V > 0.
    limits=[]
    for sign in (1,-1):
        K=low+sign*N*cross
        eig=np.linalg.eigvalsh(K)
        neg=int(sum(eig<0))
        check(min(abs(eig))>1e-10 and neg<=len(C), "projection rank or zero mode")
        limit=-np.linalg.eigvalsh(C+V@np.linalg.solve(K,V.T))[neg-1]-tail if neg else np.inf
        limits.append(limit)
    limit=min(limits)
    return dict(width_mm=w, concrete_factor=factor, points=len(pts), order=order, modes=modes,
                eta=eta, bound_mm_N=limit, k_per_pair_kN_mm=.001/limit if limit>0 else "unresolved")


if __name__ == "__main__":
    groups,_ = grids(Path(sys.argv[1]))
    data = [bound(w,pts,o,f) for w,pts in groups.items()
            for f in (.1,.25,.5) for o in (128,256,512)]
    for row in data[2::3]:
        print(row["width_mm"],row["concrete_factor"],row["k_per_pair_kN_mm"])
    table(Path(sys.argv[2])/"Relative.csv",data)
    full = [coupled(w,pts,o,f,m,eta) for w,pts in groups.items()
            for f in (.1,.25,.5) for o,m,eta in [(256,16,.15),(512,20,.10),(768,26,.06)]]
    table(Path(sys.argv[2])/"Coupled.csv",full)
    for r in full[2::3]:
        print(r["width_mm"],r["concrete_factor"],r["k_per_pair_kN_mm"])
