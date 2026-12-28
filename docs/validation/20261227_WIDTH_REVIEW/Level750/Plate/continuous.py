"""Rectangular continuous-tie feasibility and phase controls in the actual residual leaf.
[REF Plate/README.md] Level750. Mechanical equivalence to NBC detailing is unverified.
"""
from wall import detail,area,save,here,read,register,rd,need,json,defaultdict,np,sqrt
from functools import lru_cache
from scipy.spatial import cKDTree
p=77.;c=2/sqrt(5);s=1/sqrt(5)
pitch=p/c
span=p/s
x0=48.;depth=236.
inset=7.25;shift=4.45;step=span-2*inset
db=20.;tie=16.;radius=40.
def course(sign):
    span=step
    # Coordinates from the transverse leg. One pitch rise on the plate-side return.
    parts=[]
    def line(x,y,X,Y):
        a=np.linspace(0,1,int(max(abs(X-x),abs(Y-y))/.12)+2)
        parts.append(np.c_[x+a*(X-x),y+a*(Y-y)])
    def bend(x,y,start):
        a=np.radians(np.linspace(start,start+90,540))
        parts.append(np.c_[x+radius*np.cos(a),y+radius*np.sin(a)])
    b=depth-8
    line(radius,8,span-radius,8)
    bend(span-radius,48,-90)
    line(span,48,span,b-radius)
    n=sum(map(len,parts))
    bend(span-radius,b-radius,0)
    line(span-radius,b,radius,b)
    bend(radius,b-radius,90)
    j=sum(map(len,parts))
    line(0,b-radius,0,48)
    bend(radius,48,180)
    xy=np.vstack(parts);z=np.zeros(len(xy))
    z[:n]=sign*shift*(2*xy[:n,0]/span-1)
    z[n:j]=(span-xy[n:j,0])*(pitch-2*sign*shift)/span+sign*shift
    z[j:]=pitch+sign*shift*(2*xy[j:,0]/span-1)
    return np.c_[xy,z]
def ends():
    # Two terminal hooks, 135 degrees, 6dt, in the free band, not at every turn.
    d=2.5*tie
    a=np.linspace(0,3*np.pi/4,820)
    path=np.c_[d*(1-np.sin(a)),48-d*np.cos(a)]
    extra=np.arange(0,96.01,.1)/sqrt(2)
    return np.vstack([path, path[-1]+extra[:,None]])
@lru_cache(None)
def geometry(n,m,heavy=False):
    tail=ends();neighbor=1e5
    d=detail(1 if n==5 else 11)
    row=(np.arange(n)-(n-1)/2)*p
    win=(row[1:]+row[:-1])/2
    side=120.5+np.array([-p/2,p/2])
    sch=d['link_pitch_mm']
    w=span*m+tie-2*inset
    ash=rd.rc.link_area(pitch,depth,(w+80)*600,2*w*depth,45,550)
    straight=1e5;bar_clear=1e5;hook_clear=1e5;corner_clear=1e5
    limits=[];phases=[]
    for sign in (-1,1):
        shape=course(sign)
        stacks=np.vstack([shape+[0,0,pitch*k] for k in [-1,0,1]])
        neighbor=min(neighbor,cKDTree(stacks).query(shape+[span,0,0])[0].min()-16)
        phi=(x0/c+sign*.5*win+sch/2-sign*2.875*(np.arange(n-1)-(n-2)/2))%sch
        phases.append(' '.join(f'{a:.6f}'for a in phi))
        # The period in x is one cell and includes four diagonal link pitches.
        for j in (0,1):
            left=x0+j*span
            base=sign*.5*left+win[0]/c
            x,y,dz=shape.T
            X=x+left+inset
            # Clearance to four corner bars incl. curved portions of each turn.
            for t,ux,db0 in [(38.5,25,20),(205.5,35,25) if heavy else (depth-33,25,20)]:
                for u in (ux,step-ux,step/2):
                    r0=8+db0/2
                    corner_clear=min(corner_clear,min(np.hypot(x-u,y-t))-r0,min(np.hypot(tail[:,0]-u,tail[:,1]-t))-r0)
            # Two extra turns at each terminal. A flip may use the opposite corner.
            for t in (-3,n+2):
                Z=base+t*pitch
                for xx in (left+tail[:,0],left+step-tail[:,0]):
                    v=Z*c-sign*xx*s
                    hook_clear=min(hook_clear,min(abs(v))-d['group_height_mm']/2-8)
            for t in range(-3,n+3):
                Z=base+t*pitch+dz
                v=Z*c-sign*X*s;u=X*c+sign*Z*s
                dy=np.minimum(abs(y-side[0]),abs(y-side[1]))
                for a in row:
                    bar_clear=min(bar_clear,np.min(np.hypot(dy,v-a))-26)
                for center,ph in zip(win,phi):
                    qv=abs(v-center)-35.5;qy=abs(y-120.5)-35.5
                    sd=np.hypot(np.maximum(0,qv),np.maximum(0,qy))+np.minimum(0,np.maximum(qv,qy))-30
                    ax=abs((u-ph+sch/2)%sch-sch/2)
                    straight=min(straight,np.min(np.hypot(ax,sd))-14)
            limits.append(f'{base-3*pitch:.4f} {base+(n+2)*pitch:.4f}')
    # Continuity to adjacent cells through the shared station. Close end tolerances are reported.
    cos_min=1/sqrt(1+((pitch+2*shift)/step)**2)

    return dict(bays_per_leaf=m,each_cell_width_mm=step+16,each_cell_depth_mm=depth,
        enlarged_zone_mm=w+80,front_db_mm=20,rear_db_mm=25 if heavy else 20,corner_bars_per_end=8*m,link_mm=16,link_pitch_mm=pitch,
        diagonal_links_plus_mm=phases[1],diagonal_links_minus_mm=phases[0],
        rear_slope=(pitch+2*shift)/step,rise_factor=cos_min,ash_mm2=ash,projected_ash_use=ash/(cos_min*area(tie)),
        straight_to_diagonal_mm=bar_clear,turn_to_ring_mm=straight,terminal_to_band_mm=hook_clear-12,
        turn_to_corner_bar_mm=corner_clear,adjacent_turn_mm=neighbor,plate_gap_mm=282-40-depth,
        terminal_phases=' / '.join(limits),status='REVIEW_CONTINUOUS_TIE')
def register_cages(folder=None):
    # For preflight a source folder may be read without publishing results.
    study=folder or here
    sections=read(study.parent/'Build/PierSizing.csv')
    if folder is None:
        reg=register()
        need(len(sections)==1575 and all(row['model_sha256']==reg[row['layout']] and float(row['rebar_MPa'])==550 for row in sections),'design file')
    prior={r['pier']:r for r in read(study/'CommonBoundaries.csv')}
    groups=defaultdict(list)
    for item in sections:groups[item['pier']].append(item)
    assert len(groups)==225 and all(len(x)==7 for x in groups.values())
    checks=[];jambs=[]
    openings=read(study/'Openings.csv')
    H_extra=max(float(r['H_edge_need_mm2']) for r in openings)
    for r in openings:
        pier=r['pier']
        neighbor=r['beam']
        k=int(r['floor'])
        row=detail(k)
        n=row['bars_per_diagonal']//2
        is_confined=prior[pier]['net_trigger']=='True'
        short=float(r['nominal_boundary_mm'])==400
        m=3 if short else 5
        # Straight replacement bars and continued curtain share one steel layer. No counting twice.
        # Use the full ordinary horizontal curtain plus two interrupted half-areas in a shared header.
        width=2 if short else 4
        wrows=[row_ for key in groups if key.startswith(neighbor.split('_')[0]+'_') and
                  abs(float(key.split('_')[1][1:].split('-')[0])-3.8*(k-1))<.01 for row_ in groups[key]]
        def calc(t):
            b,s0=json.loads(t)
            return area(b)/s0
        Hweb=max(calc(t['horizontal_bars']) for t in wrows)
        Vweb=max(calc(t['web_bars']) for t in wrows)
        Hreq=Hweb*1500+H_extra
        kbars=17 if (k<=10 or k>=18) else 16
        hbars=(np.arange(kbars)-(kbars-1)/2)*pitch
        href=kbars*area(28)
        if k==1:
            n0=16 if short else 20
            vprov=20*area(20)+n0*area(25)
            sched=f'20D20 + {n0}D25'
        elif k==2 and short:
            vprov=36*area(20);sched='36D20'
        else:
            vprov=32*area(20)+4*area(12) if short else 44*area(20)
            sched='32D20 + 4D12' if short else '44D20'
        webpitch=80 if k==1 else 95
        gbar=int(3<=k<=5)
        hnet=href-area(28)*gbar
        vreq=float(r['max_existing_end_mm2'])+float(r['V_edge_need_mm2'])
        nominal=400 if short else 800
        cwt=False
        if is_confined and int(row['pitch_mm'])==77:
            cwt=True
            a=geometry(n,m,k==1)
            first=-(n-2)/2*p
            hz=np.array([sign*.5*(1000+x0)+first/c+np.arange(-25,26)*pitch for sign in (-1,1)])
            delta=np.min(abs(hbars[:,None,None]-hz))-shift-8-14
            jambs.append(dict(pier=pier,floor=k,station_mm=r['station_mm'],H_clear_to_front_run_mm=delta,
                 H_clear_to_vertical_mm=.5,vertical_to_diagonal_mm=.5,**a))
        checks.append(dict(beam=neighbor,pier=pier,floor=k,station_mm=r['station_mm'],confined=is_confined,route_checked=cwt,
            V_end_need_mm2=r['max_existing_end_mm2'],V_extra_need_mm2=r['V_edge_need_mm2'],V_combined_mm2=vreq,
            V_schedule=sched,V_proposed_mm2=vprov,
            V_total_use=vreq/vprov,V_nominal_proxy_pct=100*vprov/(600*nominal),
            V_zone_mm=m*span+16-2*inset+80,V_enlarged_pct=100*vprov/(600*(m*span+16-2*inset+80)),
            V_web_mm2_per_m=Vweb*1000,V_web_D20_pitch=webpitch,V_web_use=Vweb*webpitch/area(20),
            H_ordinary_face_mm2=1500*Hweb,H_extra_at_edge_mm2=r['H_edge_need_mm2'],H_total_face_mm2=Hreq,
            H_per_face_D28=kbars,H_G_pair_per_face=gbar,H_proposed_mm2=href,H_net_mm2=hnet,H_total_use=Hreq/hnet,
            z_centers_from_header_mid_mm=' '.join(f'{u:.3f}' for u in hbars),
            H_end_cover_mm=750-max(hbars)-14,H_seat_est_mm=1120,H_seat_free_mm=822,
            H_face_stack_mm=88.5,controlling_status='REVIEW_INTEGRATED_ROUTE'))
    if folder is None:
        save('Routes',checks);save('Jambs',jambs)
    print('seats',len(checks),len(jambs),'H',max(r['H_total_use']for r in checks),'V',max(r['V_total_use']for r in checks),
          'web',max(r['V_web_use']for r in checks),'front gap',min(r['H_clear_to_front_run_mm']for r in jambs))
    return checks,jambs


if __name__=='__main__':register_cages()
