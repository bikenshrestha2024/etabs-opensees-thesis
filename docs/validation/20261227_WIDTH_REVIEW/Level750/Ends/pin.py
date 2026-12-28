"""CHS clevis reversal and first-closure sensitivity. Forces in kN, distances in mm."""
import numpy as np
from itertools import product
from math import pi
from calculate import mech,save

D=260
THK=np.array([48,84,90,84,90,84,48],float)
GAP=3
T=mech.T
def pin(n,ratio,tilt,soft,gap,THK=THK,D=D,bias=1):
    # Piecewise constant contact traction strips and a shear-flexible solid pin.
    start=np.cumsum(THK+GAP)-THK-GAP-(THK.sum()+(len(THK)-1)*GAP)/2
    i=np.repeat(np.arange(len(THK)),n)
    w=THK[i]/n
    x=start[i]+w*(np.arange(len(i))%n+.5)
    signs=1-2*(i%2)
    springs=w*200*ratio*np.where(i==bias,soft,1.)
    EI=200*pi*D**4/64
    GA=200/2.6*.9*pi*D**2/4
    size=2*len(i)+2
    k=np.zeros((size,size))
    for j,l in enumerate(np.diff(x)):
        s=12*EI/(GA*l*l)
        k[2*j:2*j+4,2*j:2*j+4]+=EI/(l**3*(1+s))*np.array([
            [12,6*l,-12,6*l],[6*l,(4+s)*l*l,-6*l,(2-s)*l*l],
            [-12,-6*l,12,-6*l],[6*l,(2-s)*l*l,-6*l,(4+s)*l*l]])
    b=np.zeros((len(i),size))
    np.fill_diagonal(b[:,:-2:2],signs)
    b[:,-1]=i%2
    if tilt:b[:,-2]=x*(i%2)
    else:k[-2,-2]=1
    applied=np.zeros(size)
    applied[-1]=T
    closed=np.ones(len(i),bool)
    # Uniform clearance cancels under full reversal once contacts reseat.
    # Perturb the outer left eye relative to all other contacts.
    misfit=gap*(i==bias)
    for _ in range(25):
        c=closed*springs
        u=np.linalg.solve(k+(b.T*c)@b,applied+b.T@(c*misfit))
        strain=b@u-misfit
        current=strain>0
        if np.array_equal(closed,current):break
        closed=current
    else:raise RuntimeError('inconsistent pin contacts')
    q=springs*np.maximum(0,strain)
    f=q*signs
    res=max(abs(sum(f)),abs(x@f)/500,abs(sum(q[i%2==1])-T))
    assert res<.01
    # Critical transverse cuts occur at contact-strip ends and at V = 0.
    shear=np.r_[0.,np.cumsum(f)[:-1]]
    l=np.where(abs(f)>1e-9,np.clip(-shear*w/np.where(abs(f)>1e-9,f,1),0,w),0.)
    cuts=np.r_[x-w/2,x+w/2,x-w/2+l]
    u0=cuts[:,None]-x+w/2
    engaged=np.minimum(w,np.maximum(0,u0))
    v=(f/w)*engaged
    m=(v*(u0-engaged/2)).sum(axis=1)
    # Upper bound combines maxima at different sections and fibres.
    bend=max(abs(m))*32/(pi*D**3)
    tau=4/3*max(abs(v.sum(axis=1)))/(pi*D**2/4)
    shares=np.bincount(i,q)/T
    return dict(n=n,contact_ratio=ratio,rocking=tilt,left_factor=soft,left_gap_mm=gap,
                error_kN=res,M_kNm=max(abs(m))/1e3,V_kN=max(abs(v.sum(axis=1))),
                pin_index=np.hypot(bend,np.sqrt(3)*tau)/.3105,
                exact_fibre=max(bend,np.sqrt(3)*tau)/.3105,projected=max(q/w)/(.75*1.8*.345*D),
                share_index=max(shares/(np.array([.28,.4,.56,.4,.56,.4,.28]) if len(THK)==7 else [.5,1,.5])),
                **{f'p{j}':v for j,v in enumerate(shares)})
def lug(s,b,dh,THK=THK,D=D):
    be=np.minimum(2*THK+16,(b-dh)/2)
    a=min(280,260)-dh/2
    cap=np.vstack([.75*.45*2*THK*be,.75*.6*.45*(1. if dh-D<=1 else .95)*2*THK*(a+D/2),
                   .75*1.8*.345*D*THK,.90*.345*b*THK])
    demand=np.array([s[f'p{i}'] for i in range(len(THK))])*T
    return float(np.max(demand/cap)),float(min(a-1.33*be))
def fork():
    """One eye, two cheeks. Perturb only one cheek, the other is its mirror case."""
    rows=[]
    for d,w,t in [(300,460,[136,234,136]),(310,462,[138,244,138]),(320,465,[139,254,139])]:
        thk=np.array(t)
        for n,k,tilt,soft,gap in product([24,48],[.25,.5,1.,2.,4.],[False,True],[.5,1.,2.],[-.5,0.,.5]):
            a=pin(n,k,tilt,soft,gap,thk,d,0)
            a['lug_1'],a['edge_1_mm']=lug(a,w,d+1,thk,d)
            a['lug_2'],a['edge_2_mm']=lug(a,w,d+2,thk,d)
            assert sum(t)+6+40<=586 and min(a['edge_1_mm'],a['edge_2_mm'])>=0
            rows.append(dict(d_mm=d,w_mm=w,outer_mm=t[0],centre_mm=t[1],**a,status='HOLD'))
        for h in [.5,1.,4.]:
            print(d,h,*[round(max(r[k] for r in rows if r['d_mm']==d and r['contact_ratio']<=h),4)
                for k in ['pin_index','exact_fibre','projected','lug_1','lug_2']])
    save('Fork',rows)
def run():
    rows=[]
    for n,k,tilt,soft in product([12,24],[.25,1,4],[False,True],[.5,1,2]):
        for gap in [0.,-.10,.10,-.25,.25,-.50,.50]:
            a=pin(n,k,tilt,soft,gap)
            if gap==0.:
                old=mech.trial.elastic(84,n,k,soft,tilt)
                for j in range(7):assert abs(a[f'p{j}']-old[f'q{j}'])<1e-6
            for b in (450,480):
                for hole in (261,262):
                    u,margin=lug(a,b,hole)
                    a[f'lug_{b}_{hole}']=u
                    a[f'edge_reserve_{b}_{hole}_mm']=margin
            rows.append(dict(**a,status='HOLD'))
    save('PinContacts',rows)
    fork()
    for limit in [0,.1,.25,.5]:
        print(limit,{k:round(max(r[k] for r in rows if abs(r['left_gap_mm'])<=limit),5)
            for k in ['pin_index','projected','share_index','lug_450_261','lug_480_261']})
if __name__=='__main__':run()
