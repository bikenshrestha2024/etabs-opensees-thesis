"""Recheck Level750 with connector dead load M0 to M6 without changing a model.
Run from repository root with project Python -B. [REF Plate/README.md]
"""
from pathlib import Path
import os, sys, json, csv, hashlib
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'
sys.path.insert(0,str(Path.cwd()))
from math import pi,sin,cos,tan,sqrt,radians,hypot,ceil
from collections import Counter,defaultdict
import numpy as np
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105 import reinforcement_design as rd
from components.nbc105.linear_foundation_combinations import WALL_ACTIONS

here=Path(__file__).resolve().parent
root=here.parent/'U750'

def need(condition,reason):
    if not condition: raise ValueError(reason)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def save(file,rows):
    with (here/(file+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def area(d):return d*d*pi/4
def register():
    rows=read(here.parent/'Build/Weights.csv')
    reg={r['layout']:r['model_sha256'] for r in rows}
    need(len(rows)==len(reg)==7 and set(reg)=={f'M{i}' for i in range(7)},'coverage')
    need(all(abs(float(r['level25_roof_kN'])-720)<1e-6 and float(r['level25_other_kN'])==0 for r in rows),'roof')
    need(all(len(v)==64 and int(v,16)>0 for v in reg.values()) and len(set(reg.values()))==7,'model digests')
    return reg

def source_rows(layout,digest):
    folder=root/layout
    model=folder/'OpenSees_Complete_Model_Data_V118.json'
    need(sha(model)==digest,'wrong source')
    m=json.loads(model.read_bytes())
    need(all(m['supports'][str(j)]==[1]*6 for j in PROJECT_PRIMARY_32),'32 supports')
    for kind,dims in [('BEAM',(0.75,1.)),('COLUMN',(1.3,1.3))]:
        need({(r['physical_width_m'],r['physical_depth_m'])for r in m['frames']if r['category']==kind}=={dims},kind)
    walls=[r for r in m['shells'] if r['category']=='SHEAR WALL']
    opening=[tuple(np.mean([m['nodes'][str(t)][:3] for t in r['nodes']],axis=0).round(5)) for r in walls if r['properties'].get('steel_plate_m') is None]
    ref={(x,y,round(3.8*k-.75,5)) for x in (8.5,9.5,14.5,15.5) for y in (6,12) for k in range(1,26)}
    need(len(opening)==200 and set(opening)==ref and sum(r['properties'].get('steel_plate_m')==.036 for r in walls)==3200 and len(walls)==3400,'P36')
    combos=rd.combination_folders(folder,digest,state='ULS') | rd.combination_folders(folder,digest,state='SLS')
    need(len(combos)==49 and Counter(k[:8] for k in combos)=={'ESM_ULS_':16,'MRSM_ULS':16,'ESM_SLS_':8,'MRSM_SLS':8,'ULS_GRAV':1},'49 actions per layout')
    return combos,[dict(layout=layout,model_sha256=digest,case=k,wall_sha256=sha(p/WALL_ACTIONS))for k,p in sorted(combos.items())]

def detail(level,trial=None):
    # Square overlapping links around each 2x2 set. Transverse dimensions are normal to bars.
    # Individually cut parallel bars develop 60db from their own wall-face intersections.
    if trial is None:
        if level<11: trial=36,5,26.56505117707799,77,33,48.125
        elif level<18: trial=36,4,26.56505117707799,77,33,48.125
        elif level<25: trial=36,3,29,72,32,32
        else: trial=32,5,9.5,70,32,36
    d,n,a,p,c,s=trial
    t=radians(a)
    w=2*c+p
    h=2*c+(n-1)*p
    # Inside bend radius = 2 x link diameter. End of 135 degree bend and tail.
    b=12 if p==77 else 10
    x=3*b-2.5*b/sqrt(2)
    y=6*b-x
    tail=max(6*b,65)/sqrt(2)
    def gap(i,j):
        u=min(tail,max(0,(i-x+j-y)/2))
        return hypot(i-x-u,j-y-u)-(b+d)/2
    clear=min(min(gap(i,j)for i in (c,c+p)for j in (c,c+p)),w-b-y-tail,
              2*b-d/2-sqrt(2)*max(0,3*b-c),c-b-d/2)
    cover=750-1000*tan(t)-h/(2*cos(t))
    tip=cover-(60*d)*sin(t)
    cut=60*d*cos(t)+d*sin(t)/2
    ash=rd.rc.link_area(s,w,(w+80)*(h+80),w*h,45,550)
    return dict(floor=level,fy_MPa=550,angle_deg=a,bars_per_diagonal=n*2,db_mm=d,
       As_mm2=2*n*area(d),total_pct=4*n*area(d)/(600*1500)*100,
       pitch_mm=p,clear_mm=p-d,group_width_mm=w,group_height_mm=h,face_cover_mm=cover,
       link_mm=b,link_pitch_mm=s,overlapping_links=n-1,link_index=ash/area(b),hook_gap_mm=clear,
       link_layer_clear_mm=(13.5 if p==77 else s/2)-b,roof_tip_cover_mm=tip if level==25 else '',
       Ld_est_mm=40*d,anchor_mm=60*d,seat_projection_mm=cut,seat_margin_mm=1942-cut,seat_use=cut/1942,
       square_end_projection_mm=60*d*cos(t)+h*sin(t),face_reserved_mm=282-25-w-25,
       strength_kN=1.74*.550*2*n*area(d)*sin(t),status='HOLD')

def envelope(A,name,digest):
    need(A.wall_g.shape==A.wall_e.shape==(25,475,2,6) and len(set(A.names))==25,'cuts')
    total=np.abs(A.wall_g)+np.abs(A.wall_e)
    need(np.isfinite(total).all(),'forces')
    piers={};heads=[];peaks={};alts=[];stress=[];balance=[]
    for j,item in enumerate(A.walls):
        key=item['member'];L=float(item['length_m'])
        need(item['material']=='M45' and float(item['thickness_m'])==.6,'material')
        if item['kind']=='COUPLING_BEAM':
            need(L==2 and abs(float(item['z_high_m'])-float(item['z_low_m'])-1.5)<1e-6,'header')
            level=round(float(item['z_high_m'])/3.8)
            V,N=rd.diagonal_forces(total[:,j],L)
            v=total[:,j,:,1]
            vh=np.unravel_index(v.argmax(),v.shape)
            eq=np.abs(A.wall_e[:,j,:,1])
            eh=np.unravel_index(eq.argmax(),eq.shape)
            stress.append(dict(layout=name,model_sha256=digest,beam=key,floor=level,case=A.names[vh[0]],face=vh[1],
                  Vmax_kN=v[vh],gross_MPa=v[vh]/900,eq_case=A.names[eh[0]],eq_face=eh[1],Emax_kN=eq[eh],
                  E_gross_MPa=eq[eh]/900,threshold_552_MPa=.1*sqrt(45)*2/1.5,
                  diagonal_on_gross=eq[eh]/900>.1*sqrt(45)*2/1.5,wall_reference_MPa=.62*sqrt(45),
                  above_wall_reference=v[vh]/900>.62*sqrt(45),status='HOLD'))
            d0=detail(level)
            alpha=d0['angle_deg']
            # All seismic forces and moments stay on the diagonals. L3-5 allocate a third
            # of GRAVITY axial to two dedicated straight centre bars, one per face.
            ng=np.abs(A.wall_g[:,j,:,0])
            ne=np.abs(A.wall_e[:,j,:,0])
            need(np.allclose(N,ng+ne),'N components')
            frac=1/3 if 3<=level<=5 else 0
            G_pair=ng*frac
            pair_limit=2*.87*.55*area(28)
            req=rd.rc.diagonal_steel_mm2(V,N-G_pair,fy=550,angle_deg=alpha)
            i,b=np.unravel_index(req.argmax(),req.shape)
            l,u=np.unravel_index(G_pair.argmax(),G_pair.shape)
            balance.append(dict(layout=name,model_sha256=digest,beam=key,floor=level,case=A.names[i],face=b,V_or_2M_kN=V[i,b],
                  E_N_kN=ne[i,b],G_N_kN=ng[i,b],G_fraction_to_pair=frac,diagonal_N_kN=N[i,b]-G_pair[i,b],
                  diag_mm2=d0['As_mm2'],angle_deg=alpha,diag_use=req[i,b]/d0['As_mm2'],G_pair_kN=G_pair[i,b],
                  peak_G_pair_kN=G_pair[l,u],peak_pair_case=A.names[l],peak_pair_face=u,
                  peak_pair_use=G_pair[l,u]/pair_limit,straight_D28_per_face=int(frac>0),status='REVIEW_GRAVITY_SPLIT'))
            for mark,trial in [('main',None),('8D40',(40,4,27.5,80,32,36)),('16D32',(32,8,22,70,32,36))]:
                d=detail(level,trial)
                # ABS G + ABS E is an upper envelope, retaining each pair, joint face and station.
                req=rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=d['angle_deg'])
                ix=np.unravel_index(req.argmax(),req.shape)
                q=total[ix[0],j,ix[1]]
                record=dict(layout=name,model_sha256=digest,beam=key,mark=mark,case=A.names[ix[0]],face=ix[1],
                       V_or_2M_kN=V[ix],V_kN=q[1],M_kNm=q[4],N_kN=N[ix],As_req_mm2=req[ix],use=req[ix]/d['As_mm2'],
                       Vtrans_max_kN=max(total[:,j,:,2].flat),Tmax_kNm=max(total[:,j,:,3].flat),Mout_max_kNm=max(total[:,j,:,5].flat),**d)
                (heads if trial is None else alts).append(record)
            continue
        need(item['kind']=='PIER','member')
        m=L*1000
        f,where=A.sets('wall',j,[0,4])
        edge=-f[:,0]*1e3/m+6*np.abs(f[:,1])*1e6/m**2
        k=edge.argmax()
        peaks[key]=max(peaks.get(key,(-np.inf,'','')),(float(edge[k]),A.names[where[k]],item['cut']))
        v=total[:,j,:,1]
        ix=np.unravel_index(v.argmax(),v.shape)
        if key not in piers or v[ix]>piers[key]['V_kN']:
            piers[key]=dict(layout=name,model_sha256=digest,pier=key,width_mm=round(m),case=A.names[ix[0]],cut=item['cut'],face=ix[1],
                V_kN=v[ix],Vn_web_kN=.6*.345*36*m,all_shear_web_index=v[ix]/(.9*.6*.345*36*m))
    need(len(piers)==225 and len({r['beam'] for r in heads})==len(heads)==100,'wall coverage')
    for key,row in piers.items():
        p,case,cut=peaks[key]
        row.update(stress_case=case,stress_cut=cut,gross_MPa=p/600,net_MPa=p/564,
                seats=0 if key[0]=='Y' else (2 if row['width_mm']==4000 else 1),status='HOLD')
    return heads,alts,list(piers.values()),stress,balance

def common(piers):
    stacks=defaultdict(list)
    by=defaultdict(list)
    for r in piers:by[r['pier']].append(r)
    for key,group in by.items():
        need(len(group)==len(set(r['layout']for r in group))==7,'common')
        line,band,span=key.split('_')
        stacks[line,span].append((float(band[1:].split('-')[0]),max(group,key=lambda r:r['gross_MPa'])))
    result=[]
    for stack in stacks.values():
        need(len(stack)==25,'height')
        gross=net=False
        for z,r in sorted(stack):
            gross=r['gross_MPa']>9 or (gross and r['gross_MPa']>=6.75)
            net=r['net_MPa']>9 or (net and r['net_MPa']>=6.75)
            result.append(dict(pier=r['pier'],floor=1+round(z/3.8),layout=r['layout'],model_sha256=r['model_sha256'],
                   case=r['stress_case'],cut=r['stress_cut'],seats=r['seats'],gross_MPa=r['gross_MPa'],net_MPa=r['net_MPa'],
                   gross_trigger=gross,net_trigger=net,status='HOLD'))
    need(len(result)==225 and sum(r['seats']for r in result)==200,'seats')
    return result

def run():
    files=[];heads=[];alts=[];piers=[];stress=[];allocation=[]
    reg=register()
    for name,digest in reg.items():
        combos,x=source_rows(name,digest)
        h,a,p,t,alloc=envelope(rd.Actions(combos),name,digest)
        need(x==source_rows(name,digest)[1],'inputs changed')
        files+=x;heads+=h;alts+=a;piers+=p;stress+=t;allocation+=alloc
        print(name,digest[:10],max(z['use']for z in h),flush=True)
    c=common(piers)
    for label,rows in [('Sources',files),('Allocation',allocation),('Stress',stress),('Headers',heads),('Alternates',alts),('Piers',piers),('CommonBoundaries',c),
                       ('Details',[detail(k) for k in range(1,26)])]:save(label,rows)
    print('Actions',len(files),'headers',len(heads),max(heads,key=lambda z:z['use']))
    print('Seat triggers',*[sum(r['seats']for r in c if r[q+'_trigger'])for q in ('gross','net')])

if __name__=='__main__':run()
