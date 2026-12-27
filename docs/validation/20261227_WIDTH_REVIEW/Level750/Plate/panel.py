"""Simply supported plate and two concrete leaves with discrete normal springs. [REF Plate/README.md]"""
import os
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[var]='1'
from wall import here,read,save,np,pi
from scipy.linalg import eigh,solve
from functools import lru_cache
@lru_cache(None)
def solve_grid(w,h,grid,x,z,n,K):
    x=np.array(x);z=np.array(z)
    i=np.arange(1,n+1)
    a,b=np.meshgrid(i,i,indexing='ij')
    # Integrals of sin(m*pi*x/w)' sin(n*pi*x/w), odd m+n only.
    J=np.divide(2*a*b,b*b-a*a,out=np.zeros((n,n)),where=(a+b)%2==1)
    Kg=np.kron(J,J.T)+np.kron(J.T,J)
    coeff=(((pi*a/w)**2+(pi*b/h)**2)**2*w*h/4).ravel()
    P=np.diag(coeff*200000*36**3/(12*(1-.3**2)))
    C=np.diag(coeff*2*.5*33541.02*282**3/(12*(1-.2**2)))
    mult=np.array(grid).reshape(len(z),len(x))
    j,l=np.nonzero(mult)
    shape=(np.sin(pi*x[l,None]*i/w)[:,:,None]*np.sin(pi*z[j,None]*i/h)[:,None,:]).reshape(len(j),-1)
    B=K*1000*(shape.T*mult[j,l])@shape
    transfer=solve(C+B,B,assume_a='pos')
    condensed=P+B-B@transfer
    value,v=eigh(Kg,condensed,subset_by_index=(n*n-1,n*n-1))
    critical=1/value[-1]
    mode=v[:,-1]
    ref=np.sin(pi*np.linspace(0,1,141)[:,None]*i)
    peak=np.abs(ref@mode.reshape(n,n)@ref.T).max()
    dq=K*np.max(abs(shape@(mode-transfer@mode)))/peak
    return dict(terms_each_dir=n,normal_K_kN_per_mm=K,critical_kN_per_mm=critical/1000,
       nominal_index=.6*.345*36*1000/critical,expected_index=.6*1.1*.345*36*1000/critical,
       peak_tension_kN_at_1mm_shape=dq)
def run():
    data=[]
    mass={r['pier']:r for r in read(here/'Mass.csv')}
    for r in read(here/'Grid.csv'):
        w=int(mass[r['pier']]['width_mm']);h=int(mass[r['pier']]['height_mm'])
        x,z=[tuple(map(int,r[q].split()))for q in ('x_mm','z_mm')]
        grid=tuple(sum(v)for v in zip(*[list(map(int,r[q].replace(' ','')))for q in ('minus','plus')]))
        for n in (8,14):
            for K in (0,1,10,100):
                result=solve_grid(w,h,grid,x,z,n,K)
                data.append(dict(pier=r['pier'],width_mm=w,height_mm=h,**result,status='CONDITIONAL_EDGE_SUPPORT'))
    save('Panel',data)
    for k in (0,1,10,100):
        rows=[r for r in data if r['normal_K_kN_per_mm']==k and r['terms_each_dir']==14]
        print(k,max(r['nominal_index'] for r in rows),max(r['peak_tension_kN_at_1mm_shape']for r in rows))
if __name__=='__main__':run()
