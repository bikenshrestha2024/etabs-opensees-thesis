"""4.00 m receiver screens. Use only the angle-independent side-box kernel.
Steel forces in kN, lengths in mm except heights of reactions in metres.
No writing to prior studies and no solver. Use a dedicated Python process.
"""
from mass import *
from itertools import product,combinations
from functools import lru_cache
from math import sqrt,hypot
import numpy as np
from scipy.linalg import null_space
from scipy.optimize import linprog
import mechanics as mech
W=hypot(H,3.)
G=3./W
S=H/W
mech.G=G;mech.S=S
mech.ZC=1000*(H-HEAD)
mech.ECC=1000*(SIDE-HEAD)
mech.BOX=mech.AB*mech.L*STEEL*1e-9
mech.CROSS=mech.AHDR*(2*mech.Y-mech.W)*STEEL*1e-9
mech.supports.cache_clear()
T=1.1*1.25*.345*pi*20*(406.4-20)
C=T/1.1
REF=.65*.85*30
RAD=293. # mm. Retained interleaved pin lug envelope radius.
A=1300**2-340**2-56*pi*52**2/4
Z=(1300**4/12-340**4/12-56*pi*52**2/4*650**2)/650.
MASS=(1.44**2-1.3**2)*(CHANGE-BOTTOM)*STEEL+(1.6**2-1.3**2)*(TOP-CHANGE)*STEEL+1.3**2*.4*(STEEL-RC)
EXTRA=mech.BOX+mech.CROSS/2.+85.
def geometry(role):
    toe=720 if role=='Column'else 700
    lower=(toe+RAD*S+80)/G
    upper=max((1000*DEPTH+RAD*G+80)/S,(800+RAD*S+16)/G)
    d=W*1000-lower-upper
    return dict(role=role,workpoint_mm=W*1000,low_setback_mm=lower,high_setback_mm=upper,
       free_CHS_mm=d-1080,pin_span_mm=d-560,middle_margin_mm=.375*d-540,
       upper_return_mm=upper*G-RAD*S-800,low_pin_to_floor_mm=(lower+280)*S-(3*RAD+50)*G-130*S,
       upper_pin_to_other_mm=2*(upper+280)*G-(4*RAD+50)*S-2*130*G,side_elev_m=SIDE,head_elev_m=HEAD,
       ordinary_clear_mm=2950,side_under_mm=(SIDE-.75)*1000,head_under_mm=(HEAD-.295)*1000)

def port(a,b,fixed,offset,ratio,slip):
    # Side-reaction eccentricities from the current 4.00 m floor only.
    p=np.array([(b-a)*G,-(a+b)*S])
    R=mech.supports(offset,ratio)[0]@p
    ans=np.array([G*a,0.,S*a,0.,0.,0.])
    for (h,mz,v,mx,my),y in zip(R,(-mech.Y,mech.Y)):
        v0=v/2+my/mech.L
        h0=h-slip*abs(v-v0) if fixed else slip*abs(v0)
        w=mz/mech.L
        ans+=np.array([h0,w,v0,(mx/2+y*v0)/1000-SIDE*w,SIDE*h0-.8*v0,.8*w-.001*y*h0])
    return ans

@lru_cache(None)
def states(fixed,tol,lo,hi,mu):
    out=[]
    trials=[T,-C,-.54*C,-.30*C,0]
    for a,b,o,t,s in product(trials,trials,(-tol,0,tol),sorted({lo,sqrt(lo),1.,sqrt(hi),hi}),(-mu,mu)):
        out.append(np.r_[port(a,b,fixed,o,t,s),a,b,o,t,s])
    return np.array(out)
def parts(group,settings,jam=False):
    out=[]
    for row in group:
        f=states(jam or int(row['fixed']),*settings)
        out.append(mech.rotate(f[:,:6],(float(row['dx']),float(row['dy']))))
    return out
@lru_cache(None)
def pads():
    height=(LEN-.4)/2
    M=[]
    for ax,z,y in product((0,1),(BOTTOM+height/2,TOP-height/2),(-.325,.325)):
        M.append([1.,0.,0.,0.,z,-y]if ax==0 else [0.,1.,0.,-z,0.,y])
    mat=np.array(M).T*650*height
    P=mat[[0,1,3,4,5],:]
    faces=[]
    for subset in combinations(range(8),4):
        n=null_space(P[:,subset].T)
        if n.shape[1]!=1:continue
        basis=n[:,0]/np.abs(n[:,0]@P).sum()
        faces.extend([basis,-basis])
    return mat,np.insert(np.unique(np.round(faces,14),axis=0),2,0.,axis=1)

def worst(parts,faces):
    units=[faces@r.T for r in parts]
    k=np.argmax(sum(np.max(u,axis=1)for u in units))
    state=sum(r[u[k].argmax()]for r,u in zip(parts,units))
    return float(faces[k]@state),state
def elastic(zeta):
    # Continuous liner with stiffness proportional to 1/(zeta+abs(z-centre)).
    a,b=200.,LEN*500.
    log=np.log((b+zeta)/(a+zeta))
    J=(b*b-a*a)/2-zeta*(b-a)+zeta*zeta*log
    area=2*1300*log
    I=2*1300*J
    yaw=2*area*1300/6
    x=np.array([[1000/area,0,0,0,0,0],[0,1000/area,0,0,0,0]])
    m=np.array([[-MID,0,0,0,1,0],[0,-MID,0,-1,0,0]])*1.e6/I
    t=np.array([0,0,0,0,0,1.e6/yaw])
    return np.vstack([(sx*x+sz*z*m+sy*t)/(zeta+z)for sx,sz,sy,z in product((-1,1),(-1,1),(-1,1),(a,b))])
def body():
    angles=[geometry(x)for x in ['Column','Wall']]
    save('Geometry',angles)
    print('Geometry',angles)
    for g in angles:assert min(g[k]for k in ['free_CHS_mm','middle_margin_mm','upper_return_mm','low_pin_to_floor_mm','upper_pin_to_other_mm'])>0
    steel=[]
    for off,ratio in product((-50,0,50),(.25,.5,1,2,4)):
        values=[mech.steel(a,b,off,ratio,.05) for a,b in product((T,-C,-.54*C,-.30*C,0),repeat=2)]
        steel.append(dict(offset_mm=off,ratio=ratio,**dict(zip(('head','box','seat','key','bearing','slide','dz_mm','max_H_kN','max_V_kN'),np.max(values,axis=0)))))
    save('Steel',steel)
    print('Steel',[(k,max(x[k]for x in steel))for k in steel[0]])
    data=read(ROOT/'Ports.csv')
    grouping=defaultdict(list)
    for r in data:grouping[r['layout'],r['foot']].append(r)
    rows=[]
    mat,faces=pads()
    equal=np.linalg.pinv(mat)
    for label,setting in [('guided',(50,.25,4,.05)),('aligned',(5,.8,1.25,.02)),('jam',(50,.25,4,0))]:
        for (layout,foot),group in grouping.items():
            if group[0]['role']!='Column':continue
            ps=parts(group,setting,jam=(label=='jam'))
            p,u=worst(ps,faces)
            lp=linprog([0]*8+[1],A_ub=np.c_[np.r_[np.eye(8),-np.eye(8)],-np.ones(16)],
                    b_ub=np.zeros(16),A_eq=np.c_[mat,np.zeros(6)],b_eq=u*[1,1,0,1,1,1],bounds=[(None,None)]*9)
            assert lp.success and abs(lp.fun-p)<1e-7
            peak=worst(ps,elastic(230.))[0]
            pe=worst(ps,np.vstack([equal,-equal]))[0]
            v=worst(ps,np.eye(6)[[2]])[0]
            neg=worst(ps,-np.eye(6)[[2]])[0]
            vd=max(v,neg)+1.5*(MASS+EXTRA*len(group))
            press=vd*1000/A
            f=648./1300
            vm=hypot(3*press*650**2/(400**2*f),sqrt(3)*1.5*press*650/(400*f))/310.5
            rows.append(dict(layout=layout,foot=foot,column=group[0]['column'],floor=group[0]['floor'],case=label,
                ports=len(group),tension_limit_kN=T,compression_limit_kN=C,minimax_MPa=p,
                minimax30=p/REF,equal30=pe/REF,graded_230_MPa=peak,graded30=peak/REF,
                max_up_kN=v,max_down_kN=neg,local_MPa=press,diaphragm30=press/REF,
                diaphragm35=press/(.65*.85*35),plate_vm=vm,
                next_check='Requires host forces and physical interface validation'))
    save('Bearing',rows)
    for label in ['guided','aligned','jam']:
        subset=[r for r in rows if r['case']==label]
        print(label,len(subset),[(k,round(max(x[k]for x in subset),4),sum(x[k]>1 for x in subset))for k in ['minimax30','equal30','graded30','diaphragm30','diaphragm35','plate_vm']])
if __name__=='__main__':body()
