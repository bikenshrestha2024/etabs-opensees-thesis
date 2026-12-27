"""Static trial only. kN and mm unless labelled. No production writes."""
from pathlib import Path
from itertools import product
from math import sqrt, pi, sin, acos, hypot, isclose
import csv, hashlib, json, sys
import numpy as np
from scipy.optimize import linprog

OUT=Path(__file__).resolve().parent
A=pi*(406.4-20)*20
T=1.1*1.25*.345*A
C=T/1.1
L=hypot(3000,3800)
G,S=3000/L,3800/L
def check(x,s):
    if not x: raise ValueError(s)
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def write(file,rows):
    with (OUT/(file+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def patch(idx,q,eye=70,inner=90,outer=46,d=260,frac=1):
    """Choose one common resultant per ear. Each eye resolves to two adjacent ears."""
    t=np.array([outer,eye,inner,eye,inner,eye,outer],dtype=float)
    x=np.cumsum(t+3)-t/2-3
    x-=x[3]
    F=np.array([.3,.4,.3] if idx==1 else [.4,.2,.4])
    # Modest unforced split alternatives for the two other eyes.
    best=None
    for uv in product([.35,.425,.5,.575,.65],repeat=2):
        p=np.insert(np.array(uv),idx,q)
        R=np.zeros((3,4))
        for i,v in enumerate(p):
            R[i,i]=v
            R[i,i+1]=1-v
        ear=F@R
        if np.any(ear>np.array([.28,.56,.56,.28])+1e-10): continue
        shares=np.empty(7)
        shares[::2]=ear
        shares[1::2]=F
        B=np.zeros((7,4))
        B[::2]=np.eye(4)
        B[1::2]=R
        width=shares*T/(.75*1.8*.345*d*frac)
        margin=(t-width)/2
        opt=linprog([0]*4+[-1],A_ub=np.column_stack((np.vstack((B,-B)),np.ones(14))),
                    b_ub=np.r_[x+margin,margin-x],A_eq=[[*ear,0]],b_eq=[0],
                    bounds=[(None,None)]*5,method='highs')
        if not opt.success: continue
        points=B@opt.x[:4]
        if best is None or best[0]<opt.x[4]:
            best=(opt.x[4],points,x,t,shares,width,p)
    return best

def pin_stats(res,d=260):
    margin,x,centres,t,shares,width,p=res
    f=T*shares.copy()
    f[::2]*=-1
    edges=np.sort(np.r_[x-width/2,x+width/2])
    check(min(np.diff(edges))>0 and abs(sum(f))<1e-6 and abs(x@f)<1e-5,'unbalanced pin')
    force=moment=vm=0
    for m in edges:
        z=np.clip(m-x+width/2,0,width)
        V=(z/width)@f
        M=(z/width*(m-x+width/2-z/2))@f
        force=max(force,abs(V))
        moment=max(moment,abs(M))
    # Combined bound from separate elastic maxima.
    vm=hypot(32000*moment/pi/d**3,sqrt(3)*16000*force/(3*pi*d**2))/310.5
    return dict(margin_mm=margin,moment_kNm=moment/1000,shear_kN=force,stress_index=vm,
                **{'left_'+str(i):j for i,j in enumerate(p)},
                **{'q'+str(i):s for i,s in enumerate(shares)},
                **{'offset_mm_'+str(i):y for i,y in enumerate(x-centres)})

def elastic(eye,n,factor,imbalance=1.0,inner=90):
    """Elastic pin with compression-only radial line springs, rigid parallel lugs."""
    t=[46,eye,inner,eye,inner,eye,46]
    pos=[];lug=[];length=[]
    z=-(sum(t)+18)/2
    for i,th in enumerate(t):
        pos.extend(z+(np.arange(n)+.5)*th/n)
        length.extend([th/n]*n)
        lug.extend([i]*n)
        z+=th+3
    d=260
    EI=200*pi*d**4/64
    GA=200/2.6*pi*d**2/4*.9
    x=np.array(pos)
    blocks=np.array(lug)
    v=np.array(length)
    k=200*factor*v*np.where(blocks==1,imbalance,1)
    dof=len(x)*2+1
    K=np.zeros((dof,dof))
    for j,h in enumerate(np.diff(x)):
        a=12*EI/GA/h**2
        K[j*2:j*2+4,j*2:j*2+4]+=EI/h**3/(1+a)*np.array([
            [12,6*h,-12,6*h],[6*h,(4+a)*h*h,-6*h,(2-a)*h*h],
            [-12,-6*h,12,-6*h],[6*h,(2-a)*h*h,-6*h,(4+a)*h*h]])
    B=np.zeros((len(x),dof))
    np.fill_diagonal(B[:,0:-1:2],1-2*(blocks%2))
    B[:,-1]=blocks%2
    P=np.zeros(dof);P[-1]=T
    active=np.ones(len(k),bool)
    for count in range(10):
        u=np.linalg.solve(K+B.T@np.diag(active*k)@B,P)
        disp=B@u
        if np.array_equal(active,disp>0):break
        active=disp>0
    else:raise ValueError('contact failed')
    f=k*np.maximum(0,disp)
    reactions=f*(1-2*(blocks%2))
    residual=max(abs(sum(reactions)),abs(x@reactions)/500,abs(sum(f[blocks%2==1])-T))
    check(residual<.01,'elastic imbalance')
    shares=np.bincount(blocks,f)/T
    return dict(eye_mm=eye,n=n,line_k_kN_mm2=200*factor,left_eye_k_factor=imbalance,
                head_moment_kNm=(x@(f*(blocks%2)))/1000,travel_mm=u[-1],peak_projected_index=max(f/v)/(.75*1.8*.345*d),
                share_index=max(shares/[.28,.4,.56,.4,.56,.4,.28]),
                residual_kN=residual,**{'q'+str(i):s for i,s in enumerate(shares)})

def history(old):
    x=193.2
    theta=acos(20/x)
    U=(1+((x*sin(theta)/theta-20)/750)**3.2)**-10
    weld=2*.75*.6*.49*19/sqrt(2)
    basic=24*sqrt(5000)*(150/25.4)**1.5*.0044482216
    pry=2*.75*2*.95*basic*(4050+450)*(456+450)/(9*150**2)
    vals=[('P36 two 19 mm fillets',7.452,weld,'kN/mm','Weld metal'),
          ('Legacy slot 42 mm',A,U*(A-2*42*20),'mm2','Gross / effective area'),
          ('Prior apex pryout T vs C',hypot((T+C)*G,(T-C)*S),pry,'kN','Paired concrete reference')]
    rr={r['item']:r for r in read(old/'Local.csv')}
    for name,a,b,units,meaning in vals:
        check(isclose(a/b,float(rr[name]['ratio'])),name)
    write('Historic',[dict(item=name,demand=a,resistance=b,unit=units,ratio=a/b,meaning=m) for name,a,b,units,m in vals])

def variants(archive,study,rows,legs,cases):
    detail=[]
    for m in ('M'+str(i) for i in range(7)):
        pts=json.loads((study/m/'OpenSees_Complete_Model_Data_V118.json').read_bytes())['nodes']
        for r in rows:
            if r['layout']!=m or r['level']!='head':continue
            node=r['node']
            x,y,z=pts[node]
            b0=int(float(r['width_mm']))
            for width in (550,650,700,750,800,850,900):
                wall=b0==600
                b=b0 if width==550 or wall or y not in (0,18) else (1250 if x in (0,24) else 1400)
                head0={600:370,1100:175,1250:130,1400:110}[b]
                # Maintain 25 gap to RC on both sides. Enclose the broadened seat.
                centre=width/2+25+125
                reach=max(b/2+head0,centre+190+10)
                toe=120 if wall else 70
                lo=(b/2+toe+279*S+80)/G
                hi=(1000+279*G+80)/S
                gap=.375*(L-lo-hi)-610
                back=hi*G-279*S-reach
                # Recess needed to restore 5 mm axial and 10 mm upper clearance.
                recess=max(0,(5-gap)*G/.375)
                n=int(r['legs'])
                detail.append(dict(layout=m,node=node,x_m=x,y_m=y,beam_mm=width,column_or_wall=b,legs=n,
                  seat_centre_mm=centre,required_face_half_mm=reach,axial_mm=gap,
                  head_return_mm=back,lo_recess_mm=recess,hi_trim_mm=max(0,10-back)))
    write('WidthFit',detail)
    trims=[]
    for r in detail:
        if r['beam_mm']<850:continue
        toe_cut=70 if r['column_or_wall']==1400 else 0
        new_gap=r['axial_mm']+.375*toe_cut/G
        new_return=r['head_return_mm']+r['required_face_half_mm']-755
        seat_side=r['seat_centre_mm']-190-275
        trims.append(dict(layout=r['layout'],node=r['node'],legs=r['legs'],width=r['beam_mm'],
           toe_recess_mm=toe_cut,head_trim_mm=r['required_face_half_mm']-755,centre_gap_mm=new_gap,
           return_mm=new_return,seat_to_trim_mm=seat_side,remaining_mm=755-r['column_or_wall']/2,
           status='Geometry only, section redesign required'))
    write('Setback',trims)
    summary=[]
    for w in (550,650,700,750,800,850,900):
        d=[r for r in detail if r['beam_mm']==w]
        summary.append(dict(beam_mm=w,legs=sum(r['legs'] for r in d),
            axial_negative=sum(r['legs'] for r in d if r['axial_mm']<0),
            return_negative=sum(r['legs'] for r in d if r['head_return_mm']<0),
            tight_axial=min(r['axial_mm'] for r in d),tight_return=min(r['head_return_mm'] for r in d),
            max_toe_recess=max(r['lo_recess_mm'] for r in d),max_head_trim=max(r['hi_trim_mm'] for r in d)))
    write('Widths',summary)
    cap=[]
    for q,h,t in product((.7,.8),(560,1100),(70,100,140)):
        # One of two hypothetical deep collector plates. One bay only.
        arm=1050+h/2-890
        area=t*h
        val=[]
        for H,R in cases:
            stress=1000*q*H*(1+6*arm/h)/area
            tau=1500*q*R/area
            val.append(hypot(stress,sqrt(3)*tau)/310.5)
        cap.append(dict(share=q,depth_mm=h,t_mm=t,arm_mm=arm,face_peak=max(val),
                        added_kN_m_pair=2*area*77e-6))
    write('Collectors',cap)

def lug_limit(k):
    # Width 480, d=260, 261 bore. Cases per AISC D5 and J7.
    t=[46,76,90,76,90,76,46][k]
    be=min(2*t+16,109.5)
    check(280-130.5>=1.33*be and 480>=260+2*be,'D5 geometry')
    return min(.75*.45*2*t*be,.75*.6*.45*2*t*(280-.5),.75*1.8*.345*260*t,.9*.345*480*t)

def pins():
    r=[]
    for i,q in product(range(3),[.3,.4,.5,.6,.7]):
        s=pin_stats(patch(i,q,76))
        s['lug_index']=max(s['q'+str(k)]*T/lug_limit(k) for k in range(7))
        lower=patch(i,q,76,frac=.90)
        r.append(dict(eye=i+1,forced_left=q,margin_90_mm=lower[0],**s))
    write('Pressures',r)
    rr=[]
    for n,k,im in product([12,24],[.25,1,4],[.5,1,2]):
        j=elastic(76,n,k,im)
        j['lug_index']=max(j['q'+str(i)]*T/lug_limit(i) for i in range(7))
        rr.append(j)
    write('Contact',rr)
    print('pin',min(i['margin_mm'] for i in r),min(i['margin_90_mm'] for i in r),
           max(i['stress_index'] for i in r),max(i['lug_index'] for i in r))
    print('elastic',max(i['peak_projected_index'] for i in rr),max(i['share_index'] for i in rr),
        max(i['lug_index'] for i in rr),max(abs(i['peak_projected_index']-j['peak_projected_index']) for i,j in zip(rr,rr[9:])))

def sleeve(b,t,n,x,y,cases,q):
    # Absolute H and R for one bay kept paired. Bound same-sense normal and resultant shear separately.
    out=b+2*t
    area=out**2-b**2
    Z=(out**4-b**4)/6/out
    e=425*(2*q-1)
    s=max(1000*n*(R/area+(H*1330+R*(out/2+e))/Z) for H,R in cases)
    tau=1000*(hypot(x,y)/(2*t*b)+(x+y)*e/(2*t*(b+t)**2))
    return hypot(s,sqrt(3)*tau)/310.5

def run(archive,study):
    old=archive/'20261227_JOINTS_AND_PILOT'
    src=archive/'20261227_TRANSFER_CHECK'/'Receiver'
    history(old/'Steel')
    hashes=json.loads((old/'source.json').read_text(encoding='utf8'))['models']
    rows=read(src/'Interfaces.csv')
    legs=read(src/'Legs.csv')
    boxes=read(src/'Girders.csv')
    cases=[(abs(float(i['H'])),abs(float(i['V']))/2+.89*abs(float(i['H']))/6+.75*float(i['weight_pair_kN']))
           for i in boxes if i['q']=='0.7']
    check(len(cases)==25 and len(legs)==296,'cases')
    seats=[]
    for q,width in product([.7,.8],[250,380]):
        for n,(H,R) in enumerate(cases):
            area=width*560
            sigma=1000*q*H*(1+6*440/560)/area
            tau=1500*q*R/area
            seats.append(dict(case=n,share=q,seat_width_mm=width,H_bound=H,R_bound=R,
                heel_moment_kNm=.44*H*q,stress_index=hypot(sigma,sqrt(3)*tau)/310.5))
    write('Seats',seats)
    top=[]
    layouts=[]
    for m in ('M'+str(i) for i in range(7)):
        p=study/m
        f=p/'OpenSees_Complete_Model_Data_V118.json'
        cfg=p/'OpenSees_Complete_Model_Config_V118.json'
        sch=p/'09_SOFTWARE_DIAGNOSTICS'/'REINFORCEMENT_DESIGN'/'20261226_235303'/'Reinforcement_Design.json'
        check([hashlib.sha256(a.read_bytes()).hexdigest() for a in [f,cfg,sch]]==hashes[m],'stale '+m)
        data=json.loads(f.read_bytes())
        pts=data['nodes']
        active=[i for i in legs if i['layout']==m]
        results=[]
        for r in rows:
            if r['layout']!=m or r['level']!='head':continue
            k=r['node']
            beams=[i for i in data['frames'] if i['category']=='BEAM' and int(k) in i['nodes']]
            check(len({i['object'] for i in beams})==int(r['beam_intrusions']),'beam count')
            check(all(i['properties']['section']=='Beam 550*1000' for i in beams),'section')
            wall=r['role']=='Wall'
            b=int(float(r['width_mm']))
            n=int(r['legs'])
            x,y=float(r['Hx_bound']),float(r['Hy_bound'])
            toe,head=(120,370) if wall else (70,{1100:175,1250:130}[b])
            # Outer pin envelope includes two 20 mm retainers and six 3 mm gaps.
            radius=(2*46+3*76+2*90+18+40)/2
            lo=(b/2+toe+radius*S+80)/G
            hi=(1000+radius*G+80)/S
            gap=.375*(L-lo-hi)-610
            back=hi*G-radius*S-b/2-head
            rays=set()
            if wall:
                for i in data['shells']:
                    if int(k) not in i['nodes'] or i['category']!='SHEAR WALL':continue
                    for v in i['nodes']:
                        a=pts[str(v)]
                        delta=tuple(int(np.sign(round(u-v,4))) for u,v in zip(a,pts[k]))
                        if delta[2]==0 and delta[:2]!=(0,0): rays.add(delta[:2])
            hit=0
            for leg in active:
                if leg['upper']!=k:continue
                vec=tuple(int(np.sign(round(u-v,4))) for u,v in zip(pts[leg['top']],pts[k]))
                check(vec[:2] not in rays,'non-exposed face')
                hit+=1
            check(hit==n,'interfaces')
            # Lower bound for a concentrated force to a P36 line, no coexisting plate stress.
            line=max(1000*H/(.6*345) for H,R in cases)/36
            j=dict(layout=m,node=k,role=r['role'],legs=n,width=b,returned_walls=len(rays),
                crossings=r['beam_intrusions'],shoe_projection=head,
                beam_clear_mm=1050-1000,upper_clear_mm=back,middle_margin_mm=gap,
                free_tube_mm=L-lo-hi-1220,column_index=None if wall else sleeve(b,head,n,x,y,cases,.7),
                wall_extra_line_mm=line if wall else None,wall_560_nominal_shear_index=line/560 if wall else None,
                disposition='HOLD')
            top.append(j);results.append(j)
        crossings=lambda role:sum(int(i['crossings']) for i in results if i['role']==role)
        layouts.append(dict(layout=m,legs=len(active),heads=len(results),column_beams=crossings('Column'),
            wall_beams=crossings('Wall'),max_ring=max((i['column_index'] for i in results if i['column_index']),default=None),
            min_axial_mm=min((i['middle_margin_mm'] for i in results),default=None),
            min_return_mm=min((i['upper_clear_mm'] for i in results),default=None),
            status='HOLD' if results else 'No CHS'))
    check(len(top)==142 and sum(int(i['crossings']) for i in top)==374,'total')
    write('Heads',top)
    write('Layouts',layouts)
    print('seats',[(q,w,max(i['stress_index'] for i in seats if i['share']==q and i['seat_width_mm']==w)) for q,w in product([.7,.8],[250,380])])
    variants(archive,study,rows,legs,cases)
    pins()
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
