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
TW=65
TF=90
BOX_AREA=W*D-(W-2*TW)*(D-2*TF)
Z=(W*D**3-(W-2*TW)*(D-2*TF)**3)/(6*D)
RY=sqrt((D*W**3-(D-2*TF)*(W-2*TW)**3)/12/BOX_AREA)
CENTRE=400+25+W/2
END=540
RADIUS=(sum([48,84,90,84,90,84,48])+6*3+40)/2
TOE=720
HEAD=800
SEAT=390

def trace(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def geometry(half,toe,head):
    # Clearance measured along the sloping working line.
    lo=(half+toe+RADIUS*S+80)/G
    hi=max((1000+RADIUS*G+80)/S,(half+head+RADIUS*S+16)/G)
    d=L-lo-hi
    pin=d-560
    # Added clearance along an insertion path directed down into the bay.
    return dict(lower_setback_mm=lo,upper_setback_mm=hi,
        fixed_end_mm=END,middle_margin_mm=.375*d-END,upper_return_mm=hi*G-RADIUS*S-half-head,
        pin_span_mm=pin,free_CHS_mm=d-2*END,
        low_pin_to_floor_mm=(lo+280)*S-(3*RADIUS+50)*G-130*S,
        upper_pin_to_opposite_mm=2*(hi+280)*G-(4*RADIUS+50)*S-2*130*G,
        pin_span_workpoint_ratio=pin/L)


EXPECTED=('758ce99f3b','defeded888','4e56672eec','cfd35b7b81','00c87a6f34','a4d9cc5960','c2d802dca1')
def verify(root,ref):
    previous=read(ref/'FreshStatus.csv')
    prev={(r['layout'],r['brace']):r for r in read(ref/'Changes.csv')}
    layouts=[];legs=[];devices=[]
    for idx,(nunit,nfvd) in enumerate(((0,0),(20,0),(0,20),(56,0),(36,20),(112,0),(72,40))):
        m='M'+str(idx); folder=root/m
        model=folder/'OpenSees_Complete_Model_Data_V118.json'
        cfg=folder/'OpenSees_Complete_Model_Config_V118.json'
        sha=trace(model)
        check(sha.startswith(EXPECTED[idx]),m+' identity')
        data=json.loads(model.read_bytes())
        check(trace(cfg)==data['config_sha256'] and json.loads(cfg.read_bytes())['uniform_frame_trial']['use_column_faces'],m+' cfg')
        schedule=read(folder/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv')
        check(len(schedule)==750 and isclose(sum(float(r['clear_length_m']) for r in schedule),3687.5)
               and all(float(r[k]) in (0,.65) for k in ('end_i_m','end_j_m') for r in schedule),m+' offsets')
        columns=set()
        braces={}
        for f in data['frames']:
            if f['category']=='BRACE':
                braces[f['object']]=f
            elif f['category'] in ('BEAM','COLUMN'):
                check((f['physical_width_m'],f['physical_depth_m'])==((.8,1.) if f['category']=='BEAM' else (1.3,1.3)),m+' sizes')
                if f['category']=='COLUMN': columns.update(f['nodes'])
        walls={i for w in data['shells'] if w['category']=='SHEAR WALL' for i in w['nodes']}
        check(sum(w['category']=='SHEAR WALL' and w['properties'].get('steel_plate_m')==.036 for w in data['shells'])==3200,m+' plate')
        proposed={}
        if nfvd:
            file=folder/'09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio'/sha/'Inverted_V_Review.json'
            review=json.loads(file.read_bytes())
            check(review['identity']['model_sha256']==sha and review['identity']['config_sha256']==trace(cfg) and not review['active'],m+' reserved')
            proposed={str(i['source_frame']):i for i in review['proposed']}
        check(len(proposed)==nfvd and len(braces)==nunit+nfvd and set(proposed)<=set(braces),m+' members')
        xyz={int(i):tuple(round(u,5) for u in p[:3]) for i,p in data['nodes'].items()}
        at={v:k for k,v in xyz.items() if k in columns or k in walls}
        for obj,f in braces.items():
            fluid=obj in proposed
            if fluid:
                r=proposed[obj]
                i,j=r['node_i'],r['node_j']
                params=r['parameters']
            else:
                check(f['properties']['round_m']==[.4064,.02],m+' steel type')
                i,j=f['nodes']
            x,y,z=xyz[i]
            u,v,w=xyz[j]
            check(isclose(w-z,3.8) and sorted([abs(x-u),abs(y-v)])==[0,3],m+' active leg')
            upper=at[x,y,w]
            wall=i in walls
            check((i in columns) != wall and (upper in walls)==wall,m+' support type')
            half=300 if wall else 650
            toe=420 if wall else TOE
            line=dict(layout=m,brace=obj,role='Wall' if wall else 'Column',foot=i,apex=j,upper=upper,
                      x_m=x,y_m=y,z_m=z,dx=(u-x)/3,dy=(v-y)/3)
            if fluid:
                devices.append(dict(**line,Cd=params['Cd'],K=params['K'],alpha=params['alpha'],status='RESERVED'))
            else:
                prior=prev[m,obj]
                check(prior['role']==line['role'] and int(prior['foot'])==i and int(prior['apex'])==j,m+' topology')
                geometry_trial=geometry(half,toe-half,HEAD-half)
                check(min(geometry_trial[k] for k in ('middle_margin_mm','upper_return_mm','free_CHS_mm'))>0,m+' clearance')
                legs.append(dict(**line,tension_700_kN=prior['T_700_kN'],compression_700_kN=prior['C_700_kN'],**geometry_trial))
        a=[r for r in legs if r['layout']==m]
        b=[r for r in devices if r['layout']==m]
        active={i['foot'] for i in a}
        other={i['foot'] for i in b}
        for i in a+b:
            check(sum(i['apex']==j['apex'] for j in a+b)==2,'paired apex')
        old=next(r for r in previous if r['layout']==m)
        layouts.append(dict(layout=m,trial_identity=sha,CHS=nunit,FVD_reserved=nfvd,shared_foot=len(active&other),
                    CHS_receivers=len(active),FVD_receivers=len(other),common_receivers=len(active|other),
                    source_700_apex_peak_kN=old['apex_700_ULS_peak_kN'],status='HOLD'))
    check(len(legs)==296 and len(devices)==80 and sum(r['shared_foot'] for r in layouts)==30,'coverage')
    write('Layouts',layouts);write('Legs',legs);write('Devices',devices)
    print('U800 296 CHS, 80 damper hosts, 30 shared foot locations')
    pins()

if __name__=='__main__':verify(Path(sys.argv[1]),Path(sys.argv[2]))
