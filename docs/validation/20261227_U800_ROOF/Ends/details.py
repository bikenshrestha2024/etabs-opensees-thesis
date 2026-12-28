"""Spatial and weight checks of the proposed load path. [REF Ends/README.md]"""
from capacity import *
from scipy.optimize import minimize_scalar

def holes():
    """Place bores on actual Fe550 cage coordinates and measure residual ligaments. [REF Ends/README.md]"""
    path=BASE/'Frame/ColumnCoordinates.csv'
    bars=read(path)
    out=[]
    for name in sorted({r['cage'] for r in bars}):
        q=[r for r in bars if r['cage']==name]
        pts=np.array([[float(r[k]) for k in ('x_mm','y_mm','diameter_mm')] for r in q])
        p=pts[:,:2]
        dist=np.linalg.norm(p[:,None,:]-p[None,:,:],axis=2)
        between=np.min(dist+1e6*np.eye(len(q)))-BORE
        side=650-np.max(abs(p))-BORE/2
        port=np.min(np.linalg.norm(np.maximum(0.,abs(p)-PUMP/2),axis=1))-BORE/2
        tolerance=(BORE-np.max(pts[:,2]))/2
        assert len(q)<=HOLES and min(between,side,port,tolerance)>0
        # Inflate every intersected bore to a square for minimum width.
        width=1300
        for v in p.T:
            candidates=np.unique(np.r_[0,v-BORE/2,v+BORE/2,-PUMP/2,PUMP/2])
            for x in candidates:
                width=min(width,1300-sum(abs(v-x)<=BORE/2)*BORE-PUMP*(abs(x)<=PUMP/2))
        assert width>=1300*NET
        out.append(dict(cage=name,source_sha256=trace(path),bars=len(q),hole_mm=BORE,radial_mm=tolerance,
            between_bores_mm=between,edge_mm=side,pump_clear_mm=port,min_strip_mm=width,
            area_mm2=1300**2-PUMP**2-len(q)*pi*BORE**2/4,decision='PROJECTED CLEAR ONLY'))
    save('Bores',out)
def mass():
    """Establish net known replacement and isolate allowances. [REF Ends/README.md]"""
    # 400 radial x 560 transverse gross external post and 300 continuation of P36 into the return.
    posts=77e-9*400*560*2750+(77-24.992618)*1e-9*300*36*2750
    data=read(OUT/'Ports.csv')
    out=[]
    for wt in read(BASE/'Build/Weights.csv'):
        m=wt['layout']
        rows=[r for r in data if r['layout']==m]
        for allports in [False,True]:
            if allports and all(r['mode']=='CHS' for r in rows):continue
            active=[r for r in rows if allports or r['mode']=='CHS']
            n=len(active)//2
            nc=sum(g[0]['role']=='Column' for g in group(active).values())
            nw=sum(r['role']=='Wall' for r in active)
            w=nc*weight()+nw*posts+n*SPAN
            extra=80*n+45*len(active)
            out.append(dict(layout=m,include_device_allowance=allports,bays=n,columns=nc,wall_arms=nw,
                span_kN=n*SPAN,net_sleeve_plate_kN=nc*weight(),wall_kN=nw*posts,
                subtotal_kN=w,unmeasured_allowance_kN=extra,trial_kN=w+extra,
                trial_t=(w+extra)/9.80665,additional_pct_table5=100*(w+extra)/float(wt['active_Table5_kN']),
                decision='NOT IN BUILDING'))
    save('Weight',out)
def elastic(zeta):
    """Graded normal stiffness proportional to 1/(zeta + |z-z_c|), exact integration. [REF Ends/README.md]"""
    a,b=THICK*.5,1375.
    B=1300.
    integral=np.log((b+zeta)/(a+zeta))
    J=(b*b-a*a)/2-zeta*(b-a)+zeta*zeta*integral
    A=2*B*integral
    I=2*B*J
    yaw=2*A*B/6
    H=np.array([[1000/A,0,0,0,0,0],[0,1000/A,0,0,0,0]])
    M=np.array([[-1.4,0,0,0,1,0],[0,-1.4,0,-1,0,0]])*1.e6/I
    T=np.array([0,0,0,0,0,1.e6/yaw])
    return np.vstack([(sx*H+sz*z*M+sy*T)/(zeta+z) for sx,sz,sy,z in product((-1,1),(-1,1),(-1,1),(a,b))])
def grade():
    """Check alternative stiffness distributions at every actual station. [REF Ends/README.md]"""
    allrows=read(OUT/'Ports.csv')
    for r in allrows:
        for k in ('dx','dy'):r[k]=float(r[k])
    sample=[g for g in group(allrows).values() if g[0]['role']=='Column']
    out=[]
    for label,mu,tol,ratios in [('guided',.05,50,(.25,.5,1,2,4)),('aligned',.03,10,(.67,1,1.5)),('tight',.02,5,(.8,1,1.25)),('ideal',0.,0,(1,))]:
        clusters={}
        for g in sample:
            key=tuple(sorted((r['dx'],r['dy'],r['fixed'],r['mode']) for r in g))
            if key not in clusters:clusters[key]=choices(g,1.,mu,ratios,tol)
        def peak(zeta):
            faces=elastic(zeta)
            return max(largest(p,faces)[0] for p in clusters.values())
        best=minimize_scalar(peak,bounds=(0,5000),method='bounded')
        for z in [round(best.x),400,850,1500]:
            p=peak(z)
            out.append(dict(load=label,offset_mm=tol,mu=mu,min_ratio=min(ratios),max_ratio=max(ratios),
               zeta_mm=z,stiffness_centre_edge=(z+1375)/(z+THICK/2),peak_MPa=p,index_30=p/REF,
               index_35=p/(.65*.85*35),minimum_fc_MPa=p/(.65*.85),status='HOLD'))
    save('Graded',out)
    for r in out[::4]:print(r)
if __name__=='__main__':
    holes()
    mass()
    grade()
