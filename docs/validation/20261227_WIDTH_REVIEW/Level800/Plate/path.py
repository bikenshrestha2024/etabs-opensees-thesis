"""P36 stud, edge and jamb envelopes under locked Level800 results. [REF Plate/README.md]"""
from wall import here,save,read,need,area,detail,register,np,radians,cos,sin,tan,pi,sqrt,defaultdict,json
from functools import lru_cache
# AISC 341-22 D2.8/H6, 360-22 I8.3, conditional steel limits.
Q=.75*.65*.45*area(19)
T=.75*.75*.45*area(19)
P=.6*1.10*.345*36

def station_masks(k,w,station):
    """Two separate stud faces. Reserve the diagonal projection, incl. its staggered tips."""
    h=2300 if w<6000 else 3800
    if w==2000:
        xs=np.arange(460,1341,80)+(200 if station==(0,) else 0)
    elif w==4000:
        xs=np.r_[np.arange(1000,1801,80),np.arange(2200,3001,80)]
    else:xs=np.arange(1260,4741,120)
    z=np.arange(276,2025,76)if w!=6000 else np.arange(280,3521,120)
    sides=[]
    for face in (-1,1):
        mask=np.ones((len(z),len(xs)),bool)
        for jamb in station:
            # Rising with x on the positive face. Opening side determines sign.
            slope=face*(1 if jamb==0 else -1)
            for m in (k-1,k):
                if not m:continue
                d=detail(m)
                a=radians(d['angle_deg'])
                dx=np.abs(xs-jamb)
                zline=(m-k+1)*3800-750+slope*(1000+dx)*tan(a)
                normal=np.abs(z[:,None]-zline)*cos(a)
                mask&=~((dx<=d['seat_projection_mm']+41)&(normal<=d['group_height_mm']/2+41))
        sides.append(mask)
    pair=np.stack(sides)
    pitch_z=max((max(np.diff(z[v])) if v.sum()>1 else np.inf) for face in pair for v in face.T)
    pitch_x=max((max(np.diff(xs[v])) if v.sum()>1 else 0) for face in pair for v in face)
    end=max(max(min(z[v]),h-max(z[v]))for face in pair for v in face.T)
    count=pair.sum(axis=(0,2))
    use=count>0
    rows=tuple(z[use].tolist())
    heads=tuple(count[use].tolist())
    need(min(np.diff(xs))>=76 and min(np.diff(z))>=76 and len(rows)>=2,'stations')
    encode=lambda v:' '.join(''.join('1' if b else '0'for b in row)for row in v)
    return h,rows,heads,dict(z_candidates_mm=' '.join(map(str,z)),x_candidates_mm=' '.join(map(str,xs)),
        minus_face=encode(pair[0]),plus_face=encode(pair[1]),rows_mm=' '.join(map(str,rows)),
        shanks_per_row=' '.join(map(str,heads)),shanks=sum(heads),max_inner_x_mm=pitch_x,max_inner_z_mm=pitch_z,
        max_end_band_z_mm=end,over_608=bool(max(pitch_x,pitch_z,end)>608))

@lru_cache(None)
def strip(w,h,rows,heads,e,K,kind,rc):
    # Eliminate the common translation of two shear strips at each row.
    z=np.r_[0.,rows,float(h)];n=np.r_[0.,heads,0.]
    gs=w*36*200/2.6
    gc=w*564*33.54102*e/2.4
    s=gs/(gs+gc);c=1-s
    V=w*P
    R=w*.564*rc
    through=kind=='through'
    b=np.zeros(len(z));b[-1]=V*c-R*s if through else V*c
    b[0]=-b[-1] if through else V*s
    D=np.diff(np.eye(len(z)),axis=0)
    A=gs*c*(D.T@(D/np.diff(z)[:,None]))
    u=np.linalg.solve(A+np.diag(n*K),b)
    force=n*K*u
    total=V+(R if through else 0)
    steel=s*(total+gc*np.diff(u)/np.diff(z));conc=total-steel
    err=max(abs(force.sum()-b.sum()),max(abs(A@u+force-b)),abs(steel[-1]-V),
            abs(steel[0]-(V if through else 0)),max(abs(np.diff(steel)-force[1:-1])))
    need(err<1e-6,'row imbalance')
    i=1+abs(u[1:-1]).argmax()
    return dict(mode=kind,active_RC_MPa=rc,E_fraction=e,K_kN_mm=K,elastic_index=abs(K*u[i])/Q,
        shank_kN=K*u[i],z_mm=z[i],slip_mm=abs(u[i]),max_end_slip_mm=max(abs(u[0]),abs(u[-1])),
        shank_total_kN=force.sum(),steel_from_kN=steel[0],steel_to_kN=steel[-1],
        concrete_from_kN=conc[0],concrete_to_kN=conc[-1],residual_kN=err)

def buckling(w,h):
    # Simply supported all four edges, lower-order elastic screening (bare plate / transformed section).
    short=min(w,h);long=max(w,h)
    coeff=5.34+4*(short/long)**2
    Dp=200000*36**3/(12*(1-.3**2))
    Dc=33541.02*.5*(600**3-36**3)/(12*(1-.2**2))
    critical=coeff*pi**2*Dp/(short**2*36)
    return dict(short_mm=short,long_mm=long,k_tau=coeff,bare_tau_cr_MPa=critical,
        nominal_tau_MPa=207,bare_index=207/critical,ideal_full_index=207/(critical*(1+Dc/Dp)),
        fraction_Dc_needed=max(0,207/critical-1)*Dp/Dc)

def pier_rows():
    layout=defaultdict(list)
    for r in read(here/'Piers.csv'):layout[r['pier']].append(r)
    need(len(layout)==225 and all(len(group)==7 for group in layout.values()),'action coverage')
    masks=[];control=[];actual=[];stability=[]
    mass={r['pier']:int(r['shanks'])for r in read(here/'Mass.csv')}
    for boundary in read(here/'CommonBoundaries.csv'):
        key=boundary['pier'];k=int(boundary['floor'])
        group=layout[key]
        w=int(group[0]['width_mm'])
        station=() if w==6000 else ((0,w)if w==4000 else ((w,) if key.endswith('X6-8') else (0,)))
        h,z,n,mask=station_masks(k,w,station)
        need(mass[key]==sum(n),"stud mass mismatch")
        masks.append(dict(pier=key,floor=k,width_mm=w,height_mm=h,**mask))
        stability.append(dict(pier=key,**buckling(w,h),status='REVIEW'))
        for kind,rc in [('exchange',0),('through',0),('through',3),('through',6)]:
            cases=[strip(w,h,z,n,e,K,kind,rc)for e in (.5,.7)for K in (25,100,400)]
            peak=max(cases,key=lambda r:r['elastic_index'])
            V=w*P
            control.append(dict(pier=key,width_mm=w,expected_steel_kN=V,shanks=sum(n),
                collective_full_index=V/(Q*sum(n)),max_slip_mm=max(t['slip_mm']for t in cases),**peak,
                bounded_RC_transfer_MPa=V/peak['elastic_index']/(.564*w)if kind=='exchange' else '',
                status='HOLD'))
            if kind=='exchange':
                for r in group:
                    # Linear scaling to a forced exchange of the whole section-cut shear.
                    fraction=float(r['V_kN'])/V
                    idx=fraction*peak['elastic_index']
                    actual.append(dict(layout=r['layout'],model_sha256=r['model_sha256'],pier=key,case=r['case'],
                        cut=r['cut'],face=r['face'],V_kN=r['V_kN'],peak_shank_kN=idx*Q,shear_use=idx,
                        remaining_steel_tension_kN=T*max(0,1-idx**(5/3))**.6,shanks=sum(n),
                        elastic_slip_mm=max(t['slip_mm']for t in cases)*fraction,status='HOLD'))
    for title,rows in [('Masks',masks),('Transfer',control),('Exchange',actual),('Buckling',stability)]:save(title,rows)
    print('Studs',sum(r['shanks'] for r in masks),sum(r['over_608'] for r in masks),'over pitch')
    print('Transfer full',max(r['collective_full_index']for r in control),max(r['elastic_index']for r in control))
    print('Exchange',max(actual,key=lambda r:r['shear_use']),sum(r['shear_use']>1 for r in actual))

def trimmers():
    result=[]
    # Full storey VBE at 3.8 m. HBE feeds one full panel width.
    # Symmetric end transfer, screen axial, weld and gross shear yielding of receiver.
    for w in (2000,4000,6000):
        for edge,span,depth in [('VBE',3800,w//5-80),('HBE',w,920)]:
            for trial,t in [('integral',36),('thickened',{2000:380,4000:170,6000:110}[w] if edge=='VBE' else {2000:75,4000:140,6000:210}[w])]:
                for rc in (0,3,6):
                    q=P+rc*.564
                    axial=q*span/2
                    A=t*depth
                    # Two load actions are successive segments, not independent strengths to be added.
                    axial_i=axial/(.9*.345*A)
                    rupture_i=axial/(.75*.6*.45*A)
                    shear_i=axial/(.9*.6*.345*A)
                    result.append(dict(width_mm=w,edge=edge,trial=trial,RC_active_MPa=rc,
                        line_kN_per_mm=q,web_nominal_kN_mm=.6*36*.345,web_CJP_base_shear_yield_kN_mm=.9*.6*.345*36,web_CJP_base_rupture_kN_mm=.75*.6*.45*36,Fu_min_for_7_452_MPa=7.452/(.75*.6*36)*1000,
                        edge_span_mm=span,return_depth_mm=depth,t_mm=t,each_end_kN=axial,
                        min_t_axial_mm=axial/(.9*.345*depth),min_t_base_rupture_mm=axial/(.75*.6*.45*depth),
                        min_t_shear_mm=axial/(.9*.6*.345*depth),axial_index=axial_i,base_rupture_index=rupture_i,
                        base_shear_index=shear_i,peak=max(axial_i,rupture_i,shear_i),
                        diagonal_gap_mm=(600-t)/2-89-143 if w<6000 and edge=='VBE' else '',status='HOLD'))
    save('Trimmers',result)
    print('Trimmer strength max',max(r['peak'] for r in result if r['trial']=='thickened'))

if __name__=='__main__':
    trimmers()
    pier_rows()
