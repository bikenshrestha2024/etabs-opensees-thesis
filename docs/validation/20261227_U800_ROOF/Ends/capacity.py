"""Capacity probes at real shared nodes. kN, m, MPa. [REF Ends/README.md]"""
from seat import *
from scipy.optimize import linprog
from itertools import chain
THICK=400
# 56 clear 52 mm holes for an envelope of bars, one 340 square pump/grout port.
HOLES=56
BORE=52
PUMP=340
AREA=1300**2-HOLES*pi*BORE**2/4-PUMP**2
NET=(1300-max(PUMP+6*BORE,8*BORE))/1300
REF=.65*.85*30
WEBFS=310.5
def weight(t=THICK):
    """Gross sleeve plus replacement metal for the mid-height diaphragm. [REF Ends/README.md]"""
    base=77.e-9*((1440**2-1300**2)*1675+(1600**2-1300**2)*1075)
    return base+AREA*t*(77-24.992618)*1e-9
def extras(n):
    """Local heel, support diaphragm and fitting placeholder only. [REF Ends/README.md]"""
    return n*(.5*(SPAN+80)+45)
def diaphragm(v,t=THICK):
    """Gross one-way simple span and conservative minimum strip width across holes. [REF Ends/README.md]"""
    p=v*1e3/AREA
    sig=3*p*650**2/(t*t*NET)
    tau=1.5*p*650/(t*NET)
    weld=1.5*p*650/min(70,t)/(.75*.6*550)
    return p,hypot(sig,sqrt(3)*tau)/WEBFS,weld
def seam(u,h=3.8):
    """Tractions at one isolated vertical P36 interface. Returns stress ratio. [REF Ends/README.md]"""
    H,V,M=u[...,0],u[...,2],u[...,4]
    sn=abs(H)/h+6*abs(M-H*h/2)/(h*h)
    return np.hypot(sn,np.sqrt(3)*V/h)/(36*WEBFS)
def wallpair(u,h):
    """Normal and transverse shear from each plate assumed to meet on one post. [REF Ends/README.md]"""
    return np.column_stack([seam(u,h),abs(u[:,1]),abs(u[:,3]),abs(u[:,5])])
@lru_cache(None)
def component(mode,fixed,speed,mu,ratios,tol):
    """End-state corners plus contact perturbations, inclusive of locked support sensitivity. [REF Ends/README.md]"""
    f=5200*speed**.4
    forces=(f,-f,0) if mode=='FVD' else (T,-C,-.54*C,-.30*C,0)
    rows=[]
    for a,b,off,ratio,slip in product(forces,forces,(-tol,0,tol),ratios,(-mu,mu)):
        u=port(a,b,fixed,off,ratio,slip)
        rows.append(np.r_[u,a,b,off,ratio,slip])
    return np.array(rows)
def choices(rows,speed,mu,ratios,tol,locked=False):
    """Keep transverse support sharing independent from axial sliding. [REF Ends/README.md]"""
    parts=[]
    for row in rows:
        p=component(row['mode'],int(row['fixed']) or locked,speed,mu,ratios,tol).copy()
        p[:,:6]=rotate(p[:,:6],(row['dx'],row['dy']))
        parts.append(p)
    return parts
def largest(parts,faces):
    """Maximize a signed linear form over independent concurrent leg-pair states. [REF Ends/README.md]"""
    controls=[faces@part[:,:6].T for part in parts]
    idx=np.argmax(sum(np.max(control,axis=1) for control in controls))
    critical=[part[np.argmax(c[idx])] for part,c in zip(parts,controls)]
    ans=sum(r[:6] for r in critical)
    return float(faces[idx]@ans),ans,critical
def plate_review():
    """Single-seam force and CJP benchmark. [REF Ends/README.md]"""
    result=[]
    for mode,locked,mu,wi in product(('CHS','FVD'),(False,True),(0.,.05),(2.3,2.75,3.8)):
        d=component(mode,int(locked),1,mu,(.25,.5,1,2,4),50)
        ii=np.argmax(seam(d,wi))
        u=d[ii]
        demand=seam(u,wi)
        result.append(dict(mode=mode,locked=locked,mu=mu,height_m=wi,near_kN=u[6],far_kN=u[7],
           H_kN=u[0],V_kN=u[2],My_kNm=u[4],ratio=demand,thick_required_mm=demand*36,
           transverse_peak_kN=max(abs(d[:,1])),roll_peak_kNm=max(abs(d[:,3])),
           yaw_peak_kNm=max(abs(d[:,5])),unallocated_margin=max(0,1-demand),status='HOLD'))
    save('WallSeams',result)
def design():
    """Benchmark pressures, diaphragm and guide shoes for each transfer station. [REF Ends/README.md]"""
    layouts,ports=stations()
    save('Layouts',layouts)
    save('Ports',ports)
    out=[]
    mat,faces=pad(THICK)
    uniform=np.linalg.pinv(mat)
    A=1300*(2750-THICK)
    Z=2*1300*(1375**3-(THICK/2)**3)/(3*1375)
    yaw=2*(2750-THICK)*1300**2/6
    stiff=np.array([[1000/A,0,0,0,0,0],[0,1000/A,0,0,0,0]])
    bend=np.array([[-1.4,0,0,0,1,0],[0,-1.4,0,-1,0,0]])*1.e6/Z
    torsion=np.array([0,0,0,0,0,1.e6/yaw])
    edge=np.vstack([sx*stiff+sz*bend+sy*torsion for sx,sz,sy in product([-1,1],repeat=3)])
    unit=np.array([[0,0,1,0,0,0],[0,0,-1,0,0,0]])
    bearing=[]
    for (m,foot),rows in group(ports).items():
        nc=sum(r['mode']=='CHS' for r in rows)
        nf=len(rows)-nc
        for label,mu,ratios,tol,locked in [('centred',0.,(1,),0,False),
                   ('guided',.05,(.25,.5,1,2,4),50,False),('jam',0.,(.25,.5,1,2,4),50,True)]:
            for speed in ((0.,.25,.5,1.) if nf and label=='guided' else (1. if nf else 0.,)):
                parts=choices(rows,speed,mu,ratios,tol,locked)
                p,u,critical=largest(parts,faces)
                pe=largest(parts,np.vstack([uniform,-uniform]))[0] if rows[0]['role']=='Column' else 0
                pl=largest(parts,edge)[0] if rows[0]['role']=='Column' else 0
                v,_,_=largest(parts,unit)
                col=rows[0]['role']=='Column'
                wt=(weight() if col else 0)+extras(len(rows))
                vd=v+1.5*wt
                press,vm,weld=diaphragm(vd)
                if col and label=='guided':
                    # Check dual-plane pressure with a separate direct optimization at the governing vector.
                    lp=linprog([0]*8+[1],A_ub=np.c_[np.r_[np.eye(8),-np.eye(8)],-np.ones(16)],
                         b_ub=np.zeros(16),A_eq=np.c_[mat,np.zeros(6)],b_eq=u*[1,1,0,1,1,1],bounds=[(None,None)]*9)
                    assert lp.success and abs(lp.fun-p)<1.e-7
                    bearing.append(dict(layout=m,foot=foot,speed=speed,pressure=p,residual_kN=max(abs(mat@lp.x[:8]-u*[1,1,0,1,1,1])),
                        **{'p'+str(i):r for i,r in enumerate(lp.x[:8])}))
                out.append(dict(layout=m,foot=foot,role=rows[0]['role'],column=rows[0]['column'],
                    CHS=nc,FVD=nf,level=round(rows[0]['z_m']/3.8)+1,assumption=label,speed_m_s=speed if nf else None,
                    Hx_kN=u[0],Hy_kN=u[1],V_at_pad_kN=u[2],Mx_kNm=u[3],My_kNm=u[4],Mz_kNm=u[5],
                    ports='|'.join(r['brace'] for r in rows),near_far='|'.join(f'{r[6]:.3f}/{r[7]:.3f}' for r in critical),
                    pressure_MPa=p if col else None,pad_30=p/REF if col else None,pad_35=p/(.65*.85*35) if col else None,
                    equal_springs_30=pe/REF if col else None,linear_edge_30=pl/REF if col else None,
                    V_max_kN=v,VD_kN=vd if col else None,diaphragm_MPa=press if col else None,
                    diaphragm_30=press/REF if col else None,plate_vm=vm if col else None,root_weld_shear=weld if col else None,status='HOLD'))
    save('Fit',out)
    save('PadEquilibrium',bearing)
    plate_review()
    sr=[]
    for off,ratio in product((-50,0,50),(.25,.5,1,2,4)):
        values=[steel(a,b,off,ratio,.05) for a,b in product((T,-C,-.54*C,-.30*C,0),repeat=2)]
        sr.append(dict(shift_mm=off,ratio=ratio,**dict(zip(('head','box','seat','key','bearing','gross_slide','dz_mm','max_H_kN','max_V_kN'),np.max(values,axis=0)))))
    save('Steel',sr)
    for label in ['centred','guided','jam']:
        rows=[r for r in out if r['assumption']==label and r['role']=='Column']
        print(label,[(k,max(r[k] for r in rows),len([r for r in rows if r[k]>1])) for k in ('pad_30','pad_35','equal_springs_30','linear_edge_30','diaphragm_30','plate_vm','root_weld_shear')])
    print('Steel peaks',[(k,max(r[k] for r in sr)) for k in sr[0]])
if __name__=='__main__':design()
