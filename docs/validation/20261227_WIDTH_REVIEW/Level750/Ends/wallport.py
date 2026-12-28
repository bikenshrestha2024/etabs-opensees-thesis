"""Resolve wall post actions to the face and centre cut before interpreting any plate limit."""
from calculate import mech,BASE,OUT,read,save,np,SPECS
from functools import lru_cache
H=2750.
B=140.
TW=28.
TF=65.
SY=.9*345
P36=.6*345*36/1000
def box(H,B,t,c):
    area=B*H-(B-2*t)*(H-2*c)
    Sy=(B*H**3-(B-2*t)*(H-2*c)**3)/(6*H)
    Sz=(H*B**3-(H-2*c)*(B-2*t)**3)/(6*B)
    return area,Sy,Sz
def stresses(d,x):
    """Resolve from base to x away from P36 centre and 1.4 m above the lower diaphragm."""
    P,Q,V,R,M,Z=d.T[:6]
    return P,Q,V,R+1.4*Q,M+x*V-1.4*P,Z-x*Q
def section(d,x,t):
    """Out-of-plane stress screen with a rectangular thin strip or shear flow in a closed section."""
    P,Q,V,R,M,Z=[abs(v) for v in stresses(d,x)]
    if t:
        a=H*t
        sig=P*1e3/a+M*6e6/(H*H*t)+Z*6e6/(H*t*t)
        tv=1.5*V*1e3/a+3.06e6*R/(H*t*t)
        tq=1.5*Q*1e3/a
    else:
        a,sy,sz=box(H,B,TW,TF)
        assert a<=H*60
        sig=P*1e3/a+M*1e6/sy+Z*1e6/sz
        flow=R*1e6/(2*(B-TW)*(H-TF))
        tv=1.5*V*1e3/(2*TW*(H-2*TF))+flow/TW
        tq=1.5*Q*1e3/(2*B*TF)+flow/TF
    return sig,tv,tq
def value(sig,tv,tq,wall=(0.,0.)):
    z,t=wall
    return np.sqrt(sig**2+z**2+sig*z+3*((tv+t)**2+tq**2))/SY
def probe():
    # Probe every force and eccentricity corner before checking the two critical cuts.
    out=[];ties=[]
    for mode in ['CHS','FVD']:
        for scenario,mu,ratios,tol,locked in SPECS:
            d=mech.component(mode,locked,1.,mu,ratios,tol)
            # Four transverse reaction equations at the exterior post. Resolve Q, Mx and Mz only.
            # This identifies actions required at a separate collector, without crediting that collector.
            p,q,v,r,m,z=stresses(d,.5)
            rx=np.array([-.14,-.14,.14,.14])
            rz=np.array([-1.2,1.2,-1.2,1.2])
            loads=q[:,None]/4+z[:,None]*rx/(4*.14**2)-r[:,None]*rz/(4*1.2**2)
            residual=np.max(abs(np.stack([loads.sum(axis=1)-q,loads@rx-z,-loads@rz-r])))
            assert residual<1.e-7
            j=np.argmax(abs(loads).max(axis=1))
            ties.append(dict(mode=mode,scenario=scenario,peak_kN=max(abs(loads[j])),
                near_kN=d[j,6],far_kN=d[j,7],offset_mm=d[j,8],relative_k=d[j,9],mu=d[j,10],
                **{f'key{i}_kN':a for i,a in enumerate(loads[j])},
                Q_kN=q[j],Mx_at_post_kNm=r[j],Mz_at_post_kNm=z[j],max_closure_error=residual,
                status='Collector not modelled'))
            for t,x,label in [(60,.3,'face'),(60,0,'centre'),(0,.3,'face'),(0,0,'centre'),(36,0,'root')]:
                sig,tv,tq=section(d,x,t)
                h=value(sig,tv,tq)
                j=h.argmax()
                p,q,v,r,m,z=[a[j] for a in stresses(d,x)]
                out.append(dict(mode=mode,scenario=scenario,shape='flat'+str(t) if t else 'box',cut=label,
                    P_kN=p,Q_kN=q,V_kN=v,R_kNm=r,M_kNm=m,Z_kNm=z,near_kN=d[j,6],far_kN=d[j,7],
                    offset_mm=d[j,8],relative_k=d[j,9],mu=d[j,10],normal_MPa=sig[j],vertical_MPa=tv[j],
                    transverse_MPa=tq[j],index=h[j],status='HOLD'))
    save('WallPorts',out)
    save('Transverse',ties)
    return out
def joint():
    # Limit the effective shear plane to the thinner base metal at a CJP.
    result=[]
    for fu in (450,460,490):
        for t in [36,60]:
            shear=min(.6*.345*t,.75*.6*fu*.001*t)
            result.append(dict(base_Fu_MPa=fu,connected_plane_mm=t,nominal_web_kN_mm=P36,
                  shear_yield_kN_mm=.6*.345*t,shear_rupture_kN_mm=.75*.6*fu*.001*t,web_index=P36/shear,
                  expected_only_index=1.1*P36/shear,governs='P36 side' if t==36 else 'return alone',status='HOLD'))
    save('Boundary',result)

@lru_cache(None)
def root(mode):
    d=mech.component(mode,False,1.,.05,(.25,.5,1.,2.,4.),50)
    Hx,Q,V,R,M,Z=stresses(d,0.)
    sn=(abs(Hx)/2.75+6*abs(M)/2.75**2)/36
    shear=abs(V)/2.75/36
    return sn,shear,section(d,0.,36)
def reserve(m,a,wall):
    key=mech.pier(a)
    sn,st,face=root(a['mode'])
    weights=dict(elastic=36*200/(36*200+564*33.54102),full=1.)
    record=dict(layout=m,pier=key,node=a['foot'],arm=a['brace'],mode=a['mode'],status='HOLD')
    for label,frac in weights.items():
        pack=[]
        for n in wall:
            if n.startswith('MRSM') and '_NEG_' in n:continue
            z,t=mech.wallstress(wall,key,n)
            pack.append((max(value(sn,st,0.,(z*frac,t*frac))),max(value(*face,(z*frac,t*frac))),n))
        for ix,case in enumerate(['planar','all_six']):
            top=max(pack,key=lambda x:x[ix])
            record[case+'_'+label]=top[ix]
            record[case+'_'+label+'_case']=top[-1]
    return record
if __name__=='__main__':
    joint()
    for r in probe():
        if r['mode']=='CHS': print(r['scenario'],r['shape'],r['cut'],round(r['index'],5))
