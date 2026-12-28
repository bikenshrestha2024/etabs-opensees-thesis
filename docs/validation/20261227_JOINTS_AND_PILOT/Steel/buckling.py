"""Conditional analytical P36 shear buckling test. See README for proof and limitations."""
from pathlib import Path
import csv
import sys
import numpy as np
from math import pi
from route import save, require

D = 200000 * 36**3 / (12*(1-.30**2))  # N mm
N = .6*345*36  # N/mm


def free(w,h,k):
    """Ritz upper bound, no point springs. Gij = 2 integral (dx phi_i)(dz phi_j)."""
    modes=np.arange(1,k+1,dtype=float)
    a,b=modes[:,None],modes[None,:]
    Z=np.divide(4*a*b,b*b-a*a,out=np.zeros((k,k)),where=(a+b)%2==1)
    G=-2*np.kron(Z,Z)/(w*h)
    Q=((a*pi/w)**2+(b*pi/h)**2).ravel()
    return 1/np.linalg.eigvalsh(G/(D*Q[:,None]*Q[None,:]))[-1]


def springs(w,h,pts,k,cut=1):
    """One transverse spring per location with the opposite support held fixed."""
    coords=np.array(sorted(pts))
    x,ix=np.unique(coords[:,0],return_inverse=True)
    y,iy=np.unique(coords[:,1],return_inverse=True)
    ix,iy=ix.ravel(),iy.ravel()
    modes=np.arange(1,k+1)
    X=np.sin(np.outer(x*pi/w,modes))*np.sqrt(2/w)
    Y=np.sin(np.outer(y*pi/h,modes))*np.sqrt(2/h)
    Q=(modes[:,None]*pi/w)**2+(modes[None,:]*pi/h)**2
    e=D*Q**2-N*Q
    m,n=np.nonzero(e<=0)
    if not len(m):
        return dict(low=0,tail=0,margin_mm_N='NA',sufficient_K_N_mm=0)
    A=X[ix[:,None],m]*Y[iy[:,None],n]
    pos=(e>0)&(Q<cut*N/D)
    r,s=np.nonzero(pos)
    A=np.column_stack([X[ix[:,None],r]*Y[iy[:,None],s],A])
    require(np.linalg.matrix_rank(A)==len(m)+len(r),'rank')
    U,R=np.linalg.qr(A)
    A0=R[:,len(r):]
    f=np.divide(1,e,out=np.zeros_like(e),where=e>0)
    work=[]
    for u in U.T:
        M=np.zeros((len(x),len(y)))
        M[ix,iy]=u
        work.append(((X.T@M@Y)*np.sqrt(f)).ravel())
    C=np.asarray(work)@np.asarray(work).T
    b=max(w,h)
    q0=((k+1)*pi/b)**2
    require(q0>N/D,'order')
    tail=4*len(coords)/(w*h)*(b/pi)**4/(D-N/q0)/k**2
    def safe(compliance):
        g=C+(compliance+tail)*np.eye(len(C))
        return np.linalg.eigvalsh(A0.T@np.linalg.solve(g,A0)+np.diag(e[m,n]))[0]>0
    low,high=0.,1.
    for _ in range(55):
        mid=(low+high)/2
        if safe(mid):
            low=mid
        else:
            high=mid
    margin=low
    return dict(low=len(m),tail=tail,margin_mm_N=margin,sufficient_K_N_mm=1/margin if margin>0 else 'unresolved')


def main(src):
    g={}
    xs={}
    with (src/'Plate/PierTransfer.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==225,'count')
    for r in rows:
        w,h,p=[int(r[k]) for k in ('L_mm','H_credited_mm','trial_pitch_mm')]
        cols=list(map(int,r['column_ranges_1_face'].split()))
        exc={tuple(map(int,a.split('/')))for a in r['exclusions_1_face'].split()}
        pts={(x,y) for x in cols for y in range(250,h-240,p)}-exc
        require(2*len(pts)==int(r['studs_after_diagonals']),'count')
        xs[w]=set(cols)&xs.get(w,set(cols))
        g[w]=pts & g.get(w,pts)
    save('Points',[dict(width_mm=w,x_mm=x,z_mm=z)for w,pts in g.items()for x,z in sorted(pts)])
    extra={w:{(x,z) for x in xs[w] for z in range(2450,3501,150)} for w in (2000,4000)}
    save('UpperTrialPoints',[dict(width_mm=w,x_mm=x,z_mm=z)for w,pts in extra.items()for x,z in sorted(pts)])
    table=[]
    for w,pts in g.items():
        for h,trial in ([(2300,False),(3800,False),(3800,True)] if w!=6000 else [(3800,False)]):
            use=pts|extra[w] if trial else pts
            a,b=free(w,h,10),free(w,h,18)
            require(b<=a+1e-6,'Ritz')
            for k in (128,256,512,768):
                table.append(dict(width_mm=w,height_mm=h,common_points=len(use),upper_trial=trial,order=k,
                   N_nominal_N_mm=N,steel_Ritz10_N_mm=a,steel_Ritz18_N_mm=b,
                   steel_upper_over_nominal=b/N,**springs(w,h,use,k,2.0)))
    save('SpringBounds',table)


if __name__=='__main__':
    main(Path(sys.argv[1]))
