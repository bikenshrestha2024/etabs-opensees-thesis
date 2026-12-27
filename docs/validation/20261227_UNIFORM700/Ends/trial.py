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
def patch(idx,q,eye=84,inner=90,outer=48,d=260,frac=1):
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

def elastic(eye,n,factor,imbalance=1.0,free=False):
    """Elastic pin with compression-only radial line springs, rigid parallel lugs."""
    t=[48,eye,90,eye,90,eye,48]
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
    dof=len(x)*2+2
    K=np.zeros((dof,dof))
    for j,h in enumerate(np.diff(x)):
        a=12*EI/GA/h**2
        K[j*2:j*2+4,j*2:j*2+4]+=EI/h**3/(1+a)*np.array([
            [12,6*h,-12,6*h],[6*h,(4+a)*h*h,-6*h,(2-a)*h*h],
            [-12,-6*h,12,-6*h],[6*h,(2-a)*h*h,-6*h,(4+a)*h*h]])
    B=np.zeros((len(x),dof))
    np.fill_diagonal(B[:,0:-1:2],1-2*(blocks%2))
    B[:,-1]=blocks%2
    if free:B[:,-2]=x*(blocks%2)
    else:K[-2,-2]=1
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
                rocking=free,tilt_mrad=u[-2]*1000,head_moment_kNm=(x@(f*(blocks%2)))/1000,travel_mm=u[-1],peak_projected_index=max(f/v)/(.75*1.8*.345*d),
                share_index=max(shares/[.28,.4,.56,.4,.56,.4,.28]),
                residual_kN=residual,**{'q'+str(i):s for i,s in enumerate(shares)})


def lug_limit(k):
    # Width 480, d=260, 261 bore. Cases per AISC D5 and J7.
    t=[48,84,90,84,90,84,48][k]
    be=min(2*t+16,109.5)
    check(280-130.5>=1.33*be and 480>=260+2*be,'D5 geometry')
    return min(.75*.45*2*t*be,.75*.6*.45*2*t*(280-.5),.75*1.8*.345*260*t,.9*.345*480*t)

def pins():
    r=[]
    for i,q in product(range(3),[.3,.4,.5,.6,.7]):
        s=pin_stats(patch(i,q,84))
        s['lug_index']=max(s['q'+str(k)]*T/lug_limit(k) for k in range(7))
        lower=patch(i,q,84,frac=.90)
        r.append(dict(eye=i+1,forced_left=q,margin_90_mm=lower[0],**s))
    write('Pressures',r)
    rr=[]
    for n,k,im,free in product([12,24],[.25,1,4],[.5,1,2],[False,True]):
        j=elastic(84,n,k,im,free)
        j['lug_index']=max(j['q'+str(i)]*T/lug_limit(i) for i in range(7))
        rr.append(j)
    write('Contact',rr)
    print('pin',min(i['margin_mm'] for i in r),min(i['margin_90_mm'] for i in r),
           max(i['stress_index'] for i in r),max(i['lug_index'] for i in r))
    print('elastic',max(i['peak_projected_index'] for i in rr),max(i['share_index'] for i in rr),
        max(i['lug_index'] for i in rr),max(abs(i['peak_projected_index']-j['peak_projected_index']) for i,j in zip(rr,rr[18:])))


D=1500
W=300
TW=80
TF=100
BOX_AREA=W*D-(W-2*TW)*(D-2*TF)
Z=(W*D**3-(W-2*TW)*(D-2*TF)**3)/(6*D)
RY=sqrt((D*W**3-(D-2*TF)*(W-2*TW)**3)/12/BOX_AREA)
CENTRE=350+25+W/2
END=610
RADIUS=(sum([48,84,90,84,90,84,48])+6*3+40)/2
TOE=670
HEAD=750
SEAT=390

def steel(h,v,span,q):
    """Side boxes simply supported at centre depth. Rigid drop from that point to seat."""
    h,v=abs(h),abs(v)
    Wt=BOX_AREA*77e-6*span
    Fe=pi*pi*200000*(RY/(span*1000))**2
    Fc=345*.658**(345/Fe) if 345/Fe<=2.25 else .877*Fe
    M=q*(span*v/4+.89*h/2)+1.5*Wt*span/8
    R=v/2+.89*h/span
    V=q*R+.75*Wt
    N=q*h
    s=N*1000/BOX_AREA+M*1e6/Z
    shear=1000*V/2/TW/(D-2*TF)
    P=1000*N/(.9*Fc*BOX_AREA)
    m=1e6*M/(.9*345*Z)
    def section(t,d):
        arm=1050+d/2-890
        a=1000*N*(1+6*arm/d)/(t*d)
        b=1500*V/(t*d)
        return hypot(a,sqrt(3)*b)/310.5
    return dict(span_m=span,share=q,H_kN=h,V_kN=v,pair_weight_kN=2*Wt,
        end_R_kN=R+1.5*Wt,box_kNm=M,steel_stress=hypot(s,sqrt(3)*shear)/310.5,
        interaction=P+8*m/9 if P>=.2 else P/2+m,
        seat_index=section(SEAT,560),wall140=section(140,1100),wall180=section(180,1100),
        imbalance_kNm=(2*q-1)*CENTRE*hypot(h,v)/1000)
def cases():
    states=(T,-C,-.54*C,-.30*C,0)
    rows=[]
    for a,b,span,q in product(states,states,(4.5,6),(.7,.8)):
        h,v=(a-b)*G,-(a+b)*S
        rows.append(dict(left=a,right=b,**steel(h,v,span,q)))
    write('Boxes',rows)
    return rows

def ring(n,axes,opt,thickness,arm,reach):
    b=1200
    t=thickness
    area=(b+2*t)**2-b**2
    Z=((b+2*t)**4-b**4)/6/(b+2*t)
    s=max(1000*n*(r/area+(h*arm+r*(reach+e))/Z) for h,r,e in opt)
    peak=max(h for h,r,e in opt)
    torque=max(h*e for h,r,e in opt)
    shear=1000*(peak*hypot(*axes)/(2*t*b)+n*torque/(2*t*(b+t)**2))
    return hypot(s,sqrt(3)*shear)/310.5

def trace(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def geometry(half,toe,head):
    # Clearance measured along the sloping working line.
    lo=(half+toe+RADIUS*S+80)/G
    hi=(1000+RADIUS*G+80)/S
    d=L-lo-hi
    pin=d-560
    # Added clearance along an insertion path directed down into the bay.
    return dict(lower_setback_mm=lo,upper_setback_mm=hi,
        fixed_end_mm=END,middle_margin_mm=.375*d-END,upper_return_mm=hi*G-RADIUS*S-half-head,
        pin_span_mm=pin,free_CHS_mm=d-2*END,
        low_pin_to_floor_mm=(lo+280)*S-(3*RADIUS+50)*G-130*S,
        upper_pin_to_opposite_mm=2*(hi+280)*G-(4*RADIUS+50)*S-2*130*G,
        pin_span_workpoint_ratio=pin/L)

def verify(study,docs,trial):
    source=json.loads((docs/'20261227_JOINTS_AND_PILOT/source.json').read_bytes())
    check(source['schedule']=='20261226_235303','input schedule')
    original=study.parent/'Slab_Transfer_550'/'Connections235303'
    for row in read(docs/'20261227_JOINTS_AND_PILOT/Steel/Inputs.csv'):
        check(trace(original/row['file'])==row['sha256'],row['file'])
    action=read(original/'Brace/Sources.csv')
    joints=read(original/'Brace/Joints.csv')
    braces=read(original/'Brace/BraceLegs.csv')
    ids=read(docs/'20261227_TRANSFER_CHECK/Test/Identity.csv')
    check(len(action)==343,'file count')
    legs=read(docs/'20261227_TRANSFER_CHECK/Receiver/Legs.csv')
    check(len(legs)==len(braces)==296,'steel leg count')
    for idx,counts in enumerate([(0,0),(20,0),(0,20),(56,0),(36,20),(112,0),(72,40)]):
        m='M'+str(idx)
        root=study/m
        f=root/'OpenSees_Complete_Model_Data_V118.json'
        config=root/'OpenSees_Complete_Model_Config_V118.json'
        sch=root/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN'/source['schedule']/'Reinforcement_Design.json'
        hashes=[trace(t) for t in (f,config,sch)]
        check(hashes==source['models'][m],m+' identity')
        check(next(x['physical'] for x in ids if x['layout']==m)=='32','supports')
        files=[t for t in action if t['layout']==m]
        check(len(set(t['case'] for t in files))==49,m+' incomplete')
        for t in files:
            check(t['model_sha256']==hashes[0] and t['design_sha256']==hashes[2],m+' case receipt')
            check(trace(study/t['input'].replace(chr(92),'/'))==t['sha256'],t['case'])
        data=json.loads(f.read_bytes())
        pts=data['nodes']
        model=trial/m/f.name
        verified='Trial dimensions on archived geometry'
        if model.exists():
            d=json.loads(model.read_bytes())
            cfgpath=model.with_name(config.name)
            trial_cfg=json.loads(cfgpath.read_bytes())['uniform_frame_trial']
            check(trial_cfg['use_column_faces'] and trial_cfg['parent']==hashes[0],m+' incorrect parent/faces')
            check(trace(cfgpath)==d['config_sha256'],m+' trial config')
            beams=read(model.parent/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv')
            check(len(beams)==750 and isclose(sum(float(i['clear_length_m']) for i in beams),3750)
                  and all(float(i[k]) in (0,.6) for i in beams for k in ('end_i_m','end_j_m')),m+' offsets')
            if m=='M1':check(trace(model).startswith('214704f9'),m+' stale geometry')
            check(all(d[k]==data[k] for k in ['nodes','supports','diaphragms','shells']),m+' trial mesh')
            for a,b in zip(data['frames'],d['frames'],strict=True):
                check(all(a[k]==b[k] for k in ('nodes','category','object','length')),m+' trial frames')
                if b['category']=='BRACE':check(a['properties']==b['properties'],m+' brace properties')
                if b['category'] in ('BEAM','COLUMN'):
                    check((b['physical_width_m'],b['physical_depth_m'])==((.7,1) if b['category']=='BEAM' else (1.2,1.2)),m+' trial dimensions')
            verified=trace(model)
        selected=[i for i in legs if i['layout']==m]
        frames={i['object']:i for i in data['frames'] if i['category']=='BRACE'}
        other=set(frames)-set(i['brace'] for i in selected)
        check(counts==(len(selected),len(other)),m+' assignments')
        device={str(n) for key in other for n in frames[key]['nodes']}
        for i in selected:
            z=next(r for r in braces if r['layout']==m and r['brace']==i['brace'])
            check(all(isclose(float(i[k]),float(z[k])) for k in ('tension_kN','compression_kN')),m+' force')
            f=frames[i['brace']]
            check(f['properties']['round_m']==[.4064,.02] and isclose(f['length']*1000,L),'CHS')
            check(list(map(str,f['nodes']))==[i['foot'],i['top']],'end tags')
            b,a,u=(pts[i[k]] for k in ('foot','top','upper'))
            check(u[:2]==b[:2] and isclose(a[2],u[2]) and isclose(3.8,a[2]-b[2]),'joint')
            i['direction']=tuple(int(np.sign(round(h-j,4))) for h,j in zip(a[:2],b[:2]))
            check(sum(map(abs,i['direction']))==1,'direction')
        yield m,data,selected,other,device,verified,[i for i in joints if i['layout']==m]

def transfers():
    out=[]
    # A is the near foot. x points inward. At the apex z is positive upwards.
    for a,b in product((T,-C,-.54*C,-.30*C,0),repeat=2):
        h=(b-a)*G
        v=-(a+b)*S
        vleft=v/2+.89*h/4.5
        vright=v-vleft
        check(abs(2.25*(vleft-vright)-.89*h)<1e-7,'reaction moment')
        check(abs((a+b)*S+vleft+vright)<1e-7,'reaction balance')
        out.append(dict(near=a,far=b,apex_H=h,apex_V=v,foot_H=G*a,foot_V=S*a,head_V=vleft,
                vertical_residual=S*a+vleft,combined_H_none=G*a,combined_H_full=G*a+h))
    write('Balance',out)
    return out


def signed_toe(dirs,extra):
    # Each force at the sleeve lies on its actual brace line. Compute moments at the ring centroid.
    z=TOE*S/G
    area=(1200+140)**2-1200**2
    Z=(1340**4-1200**4)/6/1340
    largest=0
    for forces in product((T,-C,0,-.3*C,-.54*C),repeat=len(dirs)):
        hx,hy=[sum(p*G*u[k] for p,u in zip(forces,dirs)) for k in (0,1)]
        v=S*sum(forces)
        x,y=[sum(p*S*TOE*u[k] for p,u in zip(forces,dirs)) for k in (0,1)]
        check(abs(x-z*hx)<1e-6 and abs(y-z*hy)<1e-6,'line of action')
        # Reserve the measured elastic head moment about either horizontal axis at each port.
        sigma=1000*(abs(v)/area+(abs(x)+abs(y)+len(dirs)*extra*1000)/Z)
        tau=1000*hypot(hx,hy)/(2*70*1200)
        largest=max(largest,hypot(sigma,sqrt(3)*tau)/310.5)
    return largest

def main(study,docs,trial):
    boxes=cases()
    eq=transfers()
    upper=[(s['H_kN'],s['end_R_kN'],(2*s['share']-1)*CENTRE) for s in boxes]
    lower=[(T*G,T*S,0)]
    layouts=[];legs=[];nodes=[]
    for m,data,active,other,device,verified,joints in verify(study,docs,trial):
        pts=data['nodes']
        interface={}
        for leg in active:
            wall=leg['role']=='Wall'
            width=300 if wall else 600
            toe=420 if wall else TOE
            g=geometry(width,toe-width,HEAD-width)
            # Each tag is a physical brace, not a subdivision of an analysis member.
            for level in ('foot','upper'):
                node=leg[level]
                interface.setdefault((node,level,wall),[]).append(leg)
            legs.append(dict(layout=m,brace=leg['brace'],role=leg['role'],foot=leg['foot'],apex=leg['top'],
                        upper=leg['upper'],near_device=leg['foot'] in device,
                        tension_550_kN=leg['tension_kN'],compression_550_kN=leg['compression_kN'],**g))
        check(all(sum(z['top']==i['top'] for z in active)==2 for i in active),'incomplete chevron')
        for (node,level,wall),items in interface.items():
            head=level=='upper'
            beams={f['object'] for f in data['frames'] if f['category']=='BEAM' and int(node) in f['nodes']}
            rays=set()
            if wall:
                for f in data['shells']:
                    if int(node) not in f['nodes'] or f['category']!='SHEAR WALL':continue
                    for v in f['nodes']:
                        u=tuple(int(np.sign(round(a-b,4))) for a,b in zip(pts[str(v)],pts[node]))
                        if u[2]==0 and any(u[:2]):rays.add(u[:2])
            dirs=[i['direction'] for i in items]
            check(len(set(dirs))==len(dirs) and not rays.intersection(dirs),'overlapping port')
            axes=[sum(abs(d[k]) for d in dirs) for k in [0,1]]
            n=len(dirs)
            opt,t,arm,reach=(upper,150,1330,HEAD) if head else (lower,70,1100,TOE)
            independent=ring(n,axes,opt,t,arm,reach) if not wall else None
            steel_index=independent if head or wall else signed_toe(dirs,275)
            # Per-axis lower bound, assuming full uniform compression across available loaded width.
            max_h=max(axes)*max(h for h,r,e in opt)
            width=600 if wall else 1200
            # No strength credit for concrete. 0.65 x 0.85 used only as a diagnostic denominator.
            fc=max_h*1000/(width*560*.65*.85)
            residual=max(abs(i['vertical_residual']) for i in eq)*n
            local_id=items[0]['foot']
            shared=local_id in device
            nodes.append(dict(layout=m,node=node,level=level,wall=wall,x=pts[node][0],y=pts[node][1],
                    z=pts[node][2],legs=n,devices_shared=shared,crossings=len(beams) if head else 0,
                    CHS_band_index=steel_index,independent_bound=independent,H_axis_bound_kN=max_h,
                    mean_contact_MPa=max_h*1000/(width*560),fc_required_trial_MPa=fc,
                    vertical_pair_bound_kN=residual if head else None,
                    fc_for_1400_high_MPa=fc*.4,
                    axial_key_area_trial_mm2=residual*1000/(.85*.65*35) if head else None,
                    wall_full_H_seam_ratio=max_h/(.6*.345*36*560) if wall and head else None))
        rows=[r for r in nodes if r['layout']==m]
        gs=[r for r in legs if r['layout']==m]
        source=[r for r in joints if r['basis'] in ('ESM_ULS','MRSM_ULS') and r['joint']=='Apex']
        n=len(active)//2
        boxweight=BOX_AREA*77e-6*4.5*2*n
        # Two closed bands only, outside original column. No interconnecting tube included.
        bands=sum(77e-9*560*((1200+2*(150 if r['level']=='upper' else 70))**2-1200**2)
                     for r in rows if not r['wall'])
        layouts.append(dict(layout=m,source_files=49,trial_identity=verified,CHS=len(active),
            reserved_other_legs=len(other),apex=n,heads=len(rows)//2,
            shared_heads=sum(i['level']=='upper' and i['devices_shared'] for i in rows),
            beam_crossings=sum(i['crossings'] for i in rows),
            min_end_mm=min((r['middle_margin_mm'] for r in gs),default=None),
            min_head_mm=min((r['upper_return_mm'] for r in gs),default=None),
            source_550_apex_peak_kN=max((float(r['R_kN']) for r in source),default=None),
            max_band=max((r['CHS_band_index'] for r in rows if not r['wall']),default=None),
            box_weight_kN=boxweight,band_weight_kN=bands,decision='HOLD' if n else 'No CHS'))
    check(len(nodes)==284 and len(legs)==296 and sum(i['beam_crossings'] for i in layouts)==374,'totals')
    check(sum(i['shared_heads'] for i in layouts)==30,'device interfaces')
    check(min(i['middle_margin_mm'] for i in legs)>0 and min(i['upper_return_mm'] for i in legs)>0,'clearances')
    check(all(len(r['trial_identity'])==64 for r in layouts),'trial exports missing')
    write('Layouts',layouts)
    write('Legs',legs)
    write('Nodes',nodes)
    pins()
    print('Steel legs',len(legs),'interfaces',len(nodes),'source actions',343)
if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
