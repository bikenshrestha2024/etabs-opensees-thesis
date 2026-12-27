"""Isolated 235303 end and receiver sensitivity. kN, mm and kNm. See README.md."""
import csv
import sys
import json
import hashlib
from pathlib import Path
from math import pi, hypot, sqrt, isclose
from collections import defaultdict
from itertools import product

HERE=Path(__file__).resolve().parent
L=hypot(3000,3800)
G,S=3000/L,3800/L
T=1.1*1.25*.345*pi*386.4*20
C=T/1.1
ARM=.890
PIN=350
HOLE=351
B=528
GAP=3
EYE=220
EAR=125
STATES=(T,-C,0,-.3*C,-.54*C)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def lug(t,q,e=300,B=B,PIN=PIN,HOLE=HOLE):
    be=min(2*t+16,(B-HOLE)/2)
    a=e-HOLE/2
    r=dict(rupture_kN=.75*.45*2*t*be, shear_kN=.75*.6*.45*2*t*(a+PIN/2),
           bearing_kN=.75*1.8*.345*PIN*t, yield_kN=.9*.345*B*t)
    return dict(thickness=t,share=q,extension_mm=a-1.33*be,width_spare_mm=B-2*be-PIN,
                strength_index=q*T/min(r.values()),**r)


def pin(q):
    # Uniform bearing on each ear, point force on the centre eye at its equilibrium centroid.
    # Mmax over the split family and max shear are intentionally separate bounds.
    a=pi*PIN**2/4
    Z=a*PIN/8
    span=EYE+2*GAP+EAR
    moment=T*span/4
    normal=1000*moment/Z
    tau=4*q*T*1000/(3*a)
    return dict(share=q,bearing_offset_mm=(q-.5)*span,normal_MPa=normal,shear_MPa=tau,
                index=hypot(normal,sqrt(3)*tau)/(.9*345),moment_kNm=moment/1000)


def fit(half,standoff,length,r=255,e=300):
    low=(half+standoff+r*S+80)/G
    top=(1000+r*G+80)/S
    clear=L-low-top
    return dict(lower_offset_mm=low,top_offset_mm=top,clear_mm=clear,
                pin_distance_mm=clear-2*e,free_tube_mm=clear-2*length,
                margin_mm=.375*clear-length,
                pin_quarter_mm=.375*(clear-2*e)-(length-e),
                lower_to_slab_mm=low*S-r*G,
                top_to_return_mm=top*G-r*S-half-standoff)


def pair(a,b):
    return (a-b)*G,-(a+b)*S


def ends(h,v):
    return (v/2+ARM*h/6,v/2-ARM*h/6)


def girder(h,v,q):
    # Repeat previous girder method with 95 flanges and 70 webs for the 70:30 sensitivity.
    d,b,f,w=1500,250,95,70
    A=b*d-(b-2*w)*(d-2*f)
    W=A*6e-6*77
    Z=(b*d**3-(b-2*w)*(d-2*f)**3)/6/d
    ry=sqrt((d*b**3-(d-2*f)*(b-2*w)**3)/12/A)
    Fe=pi*pi*200000*(ry/6000)**2
    Fc=345*.658**(345/Fe) if 345/Fe<=2.25 else .877*Fe
    M=q*(1.5*abs(v)+ARM*abs(h)/2)+1.5*W*6/8
    R=q*(abs(v)/2+ARM*abs(h)/6)+.75*W
    P=q*abs(h)
    s=P*1000/A+M*1e6/Z
    t=R*1000/2/w/(d-2*f)
    n=P*1000/(.9*Fc*A)
    m=M*1e6/(.9*345*Z)
    return dict(q=q,weight_pair_kN=2*W,M_kNm=M,R_kN=R,N_kN=P,
                stress_index=hypot(s,sqrt(3)*t)/310.5,H1_proxy=n+8*m/9 if n>=.2 else n/2+m,
                fork_torsion_kNm=(2*q-1)*.425*hypot(h,v))


def ring(b,t,Hx,Hy,N,slots):
    outer=b+2*t
    area=outer**2-b**2-slots*550*t
    Z=(outer**4-b**4)/6/outer
    a=1000*N/area
    if slots:
        return dict(area_mm2=area,axial_only=a/310.5,gross_stress=None)
    shear=1000*hypot(Hx,Hy)/(2*t*b)
    normal=a+1000*(Hx+Hy)*ARM*1000/Z
    return dict(area_mm2=area,axial_only=a/310.5,gross_stress=hypot(normal,sqrt(3)*shear)/310.5)


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def write(name,rows):
    with (HERE/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(previous,connections,study):
    old=previous/'Steel'
    source=json.loads((previous/'source.json').read_text(encoding='utf8'))
    check(source['schedule']=='20261226_235303','schedule')
    check(len(source['models'])==7,'missing layout')
    for r in table(old/'Inputs.csv'):
        check(digest(connections/r['file'])==r['sha256'],r['file'])
    braces=connections/'Brace'
    cases=table(braces/'Sources.csv')
    check(len(set((i['layout'],i['case']) for i in cases))==343,'case ids')
    feet={}
    for r in table(braces/'Joints.csv'):
        if r['joint']!='Apex':
            for a in r['leg_ids'].split('|'):
                feet[r['layout'],a]=(r['node'],r['joint'])
    widths={(r['layout'],r['node']):float(r['section'].split()[1].split('*')[0])
            for r in table(braces/'ColumnBounds.csv')}
    legs=table(braces/'BraceLegs.csv')
    heads=table(braces/'ApexCages.csv')
    check(len(legs)==296 and len(heads)==148,'leg count')
    ww=[]
    for a,b in product(STATES, repeat=2):
        h,v=pair(a,b)
        for q in (.5,.6,.7,.8):
            ww.append(dict(left=a,right=b,H=h,V=v,**girder(h,v,q)))
    weight=ww[0]['weight_pair_kN']
    check(len(ww)==100,'load cases')
    multi=[lug(t,q,280,480,260,261) for t,q in [(70,.4),(46,.28),(90,.56)]]
    # Internal pin probe under three eye force paths in independent simple spans.
    # A point centroid must remain inside its eye. This is an assumed pressure model.
    tests=[]
    for before,after in [(61,83),(83,83),(83,61)]:
        for q in (.3,.4,.5,.6,.7):
            offset=(1-q)*after-q*before
            span=before+after
            M=.4*T*q*(1-q)*span
            n=M*1000*32/pi/260**3
            v=.4*T*max(q,1-q)*1000*4/3/(pi*260**2/4)
            tests.append(dict(left_mm=before,right_mm=after,share_left=q,
                offset_mm=offset,inside_eye=abs(offset)<35,
                pressure_margin_mm=35-abs(offset)-.4*T/(2*.75*1.8*.345*260),
                stress_probe=hypot(n,sqrt(3)*v)/310.5))
    lugs=[lug(EYE,1)]+[lug(EAR,q) for q in (.5,.6,.7)]
    pins=[pin(q) for q in (.5,.6,.7)]
    geometry=[]
    layouts=[]
    receivers=[]
    for i,nref in enumerate([0,20,0,56,36,112,72]):
        m='M'+str(i)
        root=study/m
        file=root/'OpenSees_Complete_Model_Data_V118.json'
        config=root/'OpenSees_Complete_Model_Config_V118.json'
        schedule=max((root/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN').glob('*/Reinforcement_Design.json'))
        check([digest(o) for o in [file,config,schedule]]==source['models'][m],m+' model')
        check(schedule.parent.name==source['schedule'],m+' design')
        sc=[s for s in cases if s['layout']==m]
        check(len(sc)==49,m+' incomplete')
        for s in sc:
            check(digest(study/Path(s['input'].replace(chr(92),'/')))==s['sha256'],m+' '+s['case'])
        model=json.loads(file.read_bytes())
        active=[u for u in legs if u['layout']==m]
        check(len(active)==nref,m+' wrong leg count')
        frames={r['object']:r for r in model['frames'] if r['category']=='BRACE'}
        pts=model['nodes']
        nodes=defaultdict(list)
        for leg in active:
            tag=leg['brace']
            r=frames[tag]
            low,top=map(str,r['nodes'])
            node,role=feet[m,tag]
            check(low==node and isclose(1000*r['length'],L) and
                  r['properties']['round_m']==[.4064,.02],(m,tag))
            ap=next(a for a in heads if a['layout']==m and a['node']==top and tag in a['leg_ids'].split('|'))
            foot=pts[low]
            apex=pts[top]
            upper=next(s.split(':')[0] for s in ap['supports'].split('|')
                       if pts[s.split(':')[0]][:2]==foot[:2])
            axis=0 if abs(foot[0]-apex[0])>1e-4 else 1
            check(isclose(abs(foot[axis]-apex[axis]),3) and isclose(apex[2]-foot[2],3.8),tag)
            b=600 if role=='Wall' else widths[m,node]
            for level,joint in [('foot',low),('head',upper)]:
                nodes[level,joint,role,b].append((tag,axis))
            g=fit(b/2,70,665)
            toe,head=(70,120) if role=='Column' else (120,180)
            small=fit(b/2,toe,610,270,280)
            geometry.append(dict(layout=m,brace=tag,foot=low,top=top,upper=upper,role=role,width=b,
                tension_kN=leg['tension_kN'],compression_kN=leg['compression_kN'],
                multi_margin_mm=small['margin_mm'],multi_free_mm=small['free_tube_mm'],
                multi_pin_mm=small['pin_distance_mm'],multi_return_mm=small['top_to_return_mm']+toe-head,
                flush_margin_mm=fit(b/2,0,665)['margin_mm'],**g))
        for (level,joint,role,b),ends_at_node in nodes.items():
            slot_count=len({r['object'] for r in model['frames'] if r['category']=='BEAM'
                            and int(joint) in r['nodes']}) if level=='head' else 0
            count=len(ends_at_node)
            if level=='head':
                H=max(abs(v['H']) for v in ww)
                N=max(abs(r) for v in ww for r in ends(v['H'],v['V']))+.75*weight
            else:
                H,N=T*G,T*S
            hx,hy=[sum(a==k for _,a in ends_at_node)*H for k in (0,1)]
            net=ring(b,70,hx,hy,count*N,slot_count)
            gross=ring(b,70,hx,hy,count*N,0)
            receivers.append(dict(layout=m,node=joint,level=level,role=role,legs=count,width_mm=b,
                 Hx_bound=hx,Hy_bound=hy,V_bound=count*N,beam_intrusions=slot_count,
                 gross_probe=gross['gross_stress'],net_axial_probe=net['axial_only'],
                 stepped=ring(b,(120 if level=='head' else 70) if role=='Column' else (180 if level=='head' else 120),hx,hy,count*N,0)['gross_stress'],
                 note='Wall placeholder only' if role=='Wall' else 'Closed ring assumption'))
        fitrows=[g for g in geometry if g['layout']==m]
        support=[r for r in receivers if r['layout']==m]
        col=[r for r in support if r['role']=='Column']
        layouts.append(dict(layout=m,cases=len(sc),legs=len(active),
              saved_use=max((float(r['saved_use']) for r in active),default=None),
              flush_conflicts=sum(g['flush_margin_mm']<0 for g in fitrows),
              sleeve_conflicts=sum(g['margin_mm']<0 for g in fitrows),
              worst_margin_mm=min((g['margin_mm'] for g in fitrows),default=None),
              net_ring_length_mm=min((g['free_tube_mm'] for g in fitrows),default=None),
              wall_interfaces=len(support)-len(col),column_interfaces=len(col),
              multi_min_mm=min((g['multi_margin_mm'] for g in fitrows),default=None),
              stepped_column_peak=max((r['stepped'] for r in col),default=None),
              ring_peak=max((r['gross_probe'] for r in col),default=None),
              upper_column_slots=sum(r['beam_intrusions'] for r in col),
              extra_girders_kN=weight*len(active)/2,decision='HOLD' if active else 'NO CHS'))
    for name,rr in [('Legs',geometry),('Layouts',layouts),('Interfaces',receivers),('Lugs',lugs),
                    ('Multiple',multi),('Centroids',tests),('Pins',pins),('Girders',ww)]:
        write(name,rr)
    print('Checked all seven model, configuration and design hashes and all 343 actions.')
    print(len(geometry),'CHS,',len(receivers),'interfaces')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
