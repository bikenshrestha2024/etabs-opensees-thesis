"""Wall post section equilibrium, projected bores, hinge and weight sensitivities. [REF Ends/README.md]"""
from capacity import *

def post(t,b,mode):
    """Axial in kN, moment kNm, sectional stress MPa. [REF Ends/README.md]"""
    legs=component(mode,False,1,.05,(.25,.5,1,2,4),50)
    a=legs[:,6]
    H,V,M=legs[:,0],legs[:,2],legs[:,4]
    x=.300+t/2000
    toe=x*S/G
    z0=.025
    top=2.775
    h=top-z0
    mid=(top+z0)/2
    B=12*(M+.3*V-mid*H)/h**3
    p0=H/h-B*h/2
    q=V/h
    profiles=[]
    for z,engaged in list((z,False) for z in np.linspace(z0,toe,31))+list((z,True) for z in np.linspace(toe,top,101)):
        s=z-z0
        f=p0*s+B*s*s/2
        m=z0*f+p0*s*s/2+B*s**3/3-.3*q*s
        hx=engaged*a*G-f
        nv=engaged*a*S-q*s
        my=-m-z*hx+x*nv
        sig=1e3*abs(nv)/(b*t)+6e6*abs(my)/(b*t*t)
        tau=1500*abs(hx)/(b*t)
        vm=np.hypot(sig,np.sqrt(3)*tau)/WEBFS
        j=np.argmax(vm)
        profiles.append(dict(mode=mode,t_mm=t,b_mm=b,near_kN=a[j],far_kN=legs[j,7],
              z_m=z,H_kN=hx[j],N_kN=nv[j],M_kNm=my[j],vm=vm[j]))
    assert np.allclose(f,H) and np.allclose(m,M)
    result=max(profiles,key=lambda r:r['vm'])
    seam0=np.hypot(abs(H)/h+6*abs(M-mid*H)/h**2,np.sqrt(3)*q)/36/WEBFS
    seam1=np.hypot(abs(H)/h+6*abs(M+.3*V-mid*H)/h**2,np.sqrt(3)*q)/36/WEBFS
    g=trial.geometry(300,t,500)
    return dict(**result,inner_seam=max(seam0),outer_seam=max(seam1),free_CHS_mm=g['free_CHS_mm'],
        middle_clear_mm=g['middle_margin_mm'],corner_clear_mm=300-b/2,
        transverse_peak_kN=max(abs(legs[:,1])),roll_peak_kNm=max(abs(legs[:,3])),
        yaw_peak_kNm=max(abs(legs[:,5])),status='HOLD')
def pins():
    """Re-evaluate the seven stacked leaves with actual elastic pressure shares. [REF Ends/README.md]"""
    results=[]
    for n,k,im,free in product([12,24],[.25,1,4],[.5,1,2],[False,True]):
        r=trial.elastic(84,n,k,im,free)
        r['lug']=max(r['q'+str(i)]*T/trial.lug_limit(i) for i in range(7))
        # Leaf reactions only. Pin flexure and through-thickness effects are separate.
        results.append(r)
    save('Pins',results)
    print('Pin',[(k,max(r[k] for r in results)) for k in ('peak_projected_index','share_index','lug')])
if __name__=='__main__':
    r=[post(t,560,mode) for mode,t in product(('CHS','FVD'),(350,400,420))]
    save('Posts',r)
    for z in r[:3]:print(z)
    pins()
