"""235303 coupling detail alternative. Tests geometry and frozen forces, no FE changes.

Run with the path of the Common550_CHS406x20_P36 directory as sole argument.
The reference hashes are from 235303. Units are mm, degrees, MPa, kN.
References and design limitations in README.md.
"""
import csv, json, hashlib, sys
from collections import defaultdict
from pathlib import Path
from math import ceil, cos, sin, tan, radians, pi, hypot, isclose

HERE=Path(__file__).resolve().parent
# Floors through, db, rows of two, angle, link bar, pitch, overlapping hoops
MENU=[(1,25,8,25,16,45,2),(8,32,9,21.25,12,40,4),
      (11,32,7,24,16,50,2),(15,32,5,27,16,50,2),
      (18,25,7,26.25,16,50,2),(20,32,3,30,16,50,1),
      (24,32,2,31.75,16,50,1),(25,32,6,10.25,16,50,2)]
def need(ok,key):
    if not ok:
        raise ValueError(str(key))

def area(db):
    return pi*db**2/4

def demand(v,n,angle):
    a=radians(angle)
    return 1000*(abs(v)/sin(a)+abs(n)/cos(a))/(1.74*500)

def bound(old,new):
    a,b=radians(old),radians(new)
    return max(sin(a)/sin(b),cos(a)/cos(b))

def side_gap(curtain,outer):
    return (282-curtain-outer)/2

def cover(deg,height,anchor):
    a=radians(deg)
    return 750-1000*tan(a)-height/(2*cos(a))-anchor*sin(a)

def cage(db,rows,h):
    pitch=db+max(db,25)
    # Radius inside bend = 2 tie diameters, assumed. Corner bar fits circular bend.
    edge=ceil(h+db/2+max(0,(2*h-db/2)*(1-2**-.5)))
    return 2*edge+pitch,2*edge+(rows-1)*pitch,pitch,edge

def barrier(x,z,x0,z0,run,c,s,depth):
    # Distance to a rectangular extended bar bundle plus a 16 mm head radius and a 25 mm work gap.
    dx,dz=x-x0,z-z0
    u,v=dx*c+dz*s,dz*c-dx*s
    return hypot(max(-u,u-run,0),max(abs(v)-depth/2,0))<=41.

def write(name,rows):
    with (HERE/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as out:
        tab=csv.DictWriter(out,list(rows[0]))
        tab.writeheader()
        tab.writerows(rows)

def read(name):
    with (HERE/(name+".csv")).open(encoding='utf-8-sig') as src:
        return list(csv.DictReader(src))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def gather(study):
    ref=read('Sources')
    need(len(ref)==7 and [r["layout"] for r in ref]==[f"M{i}" for i in range(7)],'layouts')
    for i,r in enumerate(ref):
        folder=study/r['layout']
        archive=folder/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN'
        q=archive/'20261226_235303/Reinforcement_Design.json'
        need(max(archive.glob('*/Reinforcement_Design.json'))==q,'Newer schedule detected')
        m=json.loads(q.read_bytes())
        need(sha(q)==r['schedule'] and sha(folder/'OpenSees_Complete_Model_Data_V118.json')==m['model_sha256']==r['model'],r)
        need(not m['approved'] and m['steel_fy_MPa']==500 and m['cover_mm']['WALL']==40,'inputs')
        if not i:
            first=m
        need(all(first[k]==m[k] for k in ('walls','coupling_beams')),'not common')
    need(len(first['coupling_beams'])==100 and len(first['walls'])==225,'count')
    return first

def diagonal(b):
    k=round((b['z_m']+1.5)/3.8)
    _,db,rows,deg,h,pitch,sets=next(r for r in MENU if k<=r[0])
    old=b['diagonal_angle_deg']
    need(isclose(demand(b['diagonal_V_kN'],b['diagonal_N_kN'],old),b['diagonal_needed_mm2'],rel_tol=1e-8),b['beam'])
    need(b['span_m']==2 and isclose(b['depth_m'],1.5) and b['wall_plate_mm']==36 and b['seat_lengths_mm']==[2000,2000] and b["fck_MPa"]==45,'beam geometry')
    W,H,p,edge=cage(db,rows,h)
    face=b["wall_bar_face_mm"]
    gap=side_gap(face,W)
    y=face+gap+W/2
    a=radians(deg)
    L=54*db
    # At any parallel bar offset u, the face crossing station changes by u tan(a).
    # Add this half-height offset at each end for a common end plane.
    extend=L+H/2*tan(a)
    furthest=extend*cos(a)+H*sin(a)/2
    tip=cover(deg,H,L)
    leg=max(W,2*edge+ceil((rows-1)/sets)*p)
    ash=max(.18*((W+80)*(H+80)/W/H-1),.05)*pitch*leg*45/500
    pitchmax=min((W+80)/4,(H+80)/4,8*db,100)
    req=b['diagonal_needed_mm2']*bound(old,deg)
    use=req/(2*rows*area(db))
    face_cover=cover(deg,H,0)
    ok=gap>=max(25,db) and face_cover>=40 and (k!=25 or tip>=40) and furthest<=1942 and use<=.95 and ash<=area(h) and leg<=300 and pitch<=pitchmax
    return dict(beam=b['beam'],floor=k,old_side_gap=side_gap(face,b['diagonal_cage_mm'][0]),
        old_centre_top_cover=cover(old,0,b['anchorage_mm']),old_end_outer_cover=cover(old,b['diagonal_cage_mm'][1],b['anchorage_mm']),
        bars_each=2*rows,bar_mm=db,columns=2,rows=rows,alpha_deg=deg,pitch_between_bars=p,
        bar_edge_centre=edge,outer_width=W,outer_height=H,curtain_face=face,clear_each=gap,axis_from_near_face=y,
        face_cover=face_cover,roof_tip_cover=tip if k==25 else "",min_development=L,axis_extension=extend,
        distance_into_wall=furthest,clear_to_cross_plate=2000-furthest-18,
        links_mm=h,link_spacing=pitch,link_overlap_sets=sets,longest_leg=leg,spacing_limit=pitchmax,ash_need=ash,ash_have=area(h),
        max_envelope_area=req,area_have=2*rows*area(db),frozen_use_upper=use,geometry_and_frozen_actions=ok,
        longitudinal_delta_kg=2*7.85e-6*(2*rows*area(db)*(2000/cos(a)+2*extend)-b['diagonal_provided_mm2']*(2000/cos(radians(old))+2*b['anchorage_mm'])),
        release='HOLD')

def place(b,r):
    pos=[]
    a=radians(r['alpha_deg'])
    x=sum(b['opening_m'])*500
    z=r['floor']*3800-750
    y=float(b['wall_line'][1:])*1000
    H=r['outer_height']
    for sign in (1,-1):
        for col in (0,1):
            yy=y-sign*(300-r['axis_from_near_face'])+(col-.5)*r['pitch_between_bars']
            for row in range(r['rows']):
                v=(row-(r['rows']-1)/2)*r['pitch_between_bars']
                # u,v local to diagonal, u=0 vertical plane through the span centre for the group axis
                U=1000/cos(a)+r['axis_extension']
                p=dict(beam=b['beam'],floor=r['floor'],slope=sign,column=col+1,row=row+1,db=r['bar_mm'],y=yy)
                for side,ext in ((-1,'left'),(1,'right')):
                    xx=x+side*U*cos(a)-sign*v*sin(a)
                    zz=z+sign*side*U*sin(a)+v*cos(a)
                    p['x_'+ext]=xx
                    p['z_'+ext]=zz
                    p['embed_'+ext]=(abs(xx-x)-1000)/cos(a)
                    need(p['embed_'+ext]>=r['min_development']-1e-7 and zz+r['bar_mm']/2<95000-40 and abs(xx-x)<3000-40,'bar endpoint')
                pos.append(p)
    return pos

def mask(w,group):
    line,_,run=w['pier'].split('_')
    x1,x2=map(float,run[1:].split('-'))
    k=round(w['z_m']/3.8)+1
    L=int(w['length_mm'])
    H=2300 if L<6000 else 3800
    pitch={2000:100,4000:90,6000:150}[L]
    zone=int(w['end_zone_mm'])
    xs=(sorted(2000+t*v for v in range(250,1151,90) for t in (-1,1)) if L==4000
        else list(range(zone+50,L-zone-49,pitch)))
    zs=list(range(250,H-240,pitch))
    probes=[]
    for lv,sign in ((k-1,1),(k,-1)):
        for b,r in group[line,lv]:
            left,right=b['opening_m']
            if right!=x1 and left!=x2:
                continue
            a=radians(r['alpha_deg'])
            z0=(lv-k+1)*3800-750+sign*1000*tan(a)
            probes.append((0 if right==x1 else L,z0,r['axis_extension'],(1 if right==x1 else -1)*cos(a),sign*sin(a),r['outer_height']))
    excluded=[(x,z) for x in xs for z in zs if any(barrier(x,z,*p) for p in probes)]
    count=2*(len(xs)*len(zs)-len(excluded))
    expected=.6*345*1.1*36*L/1000
    unit=.75*.65*450*area(19)/1000
    return dict(pier=w['pier'],floor=k,zone=zone,bars_total_each_end=w['end_bars'][0],db=w['end_bars'][1],
        boundary_pct=100*w['end_ratio'],over_practical_4pct=w['end_ratio']>.04,within_gross_range=.008<=w['end_ratio']<=.06,
        clear_each_wall_leaf=282,grid_x=' '.join(map(str,xs)),grid_z=' '.join(map(str,zs)),omit_each_face=' '.join('%d/%d'%pair for pair in excluded),
        studs_retained=count,steel_only_use=expected/(count*unit),release='HOLD')

def main(study):
    m=gather(study)
    parts=[diagonal(b) for b in m['coupling_beams']]
    group=defaultdict(list)
    bars=[]
    for b,r in zip(m['coupling_beams'],parts):
        group[b['wall_line'],r['floor']].append((b,r))
        bars.extend(place(b,r))
    walls=[mask(w,group) for w in m['walls']]
    write('Diagonal_trial',parts)
    write('Straight_bars',bars)
    write('Pier_masks',walls)
    print('Worst frozen use',max(r['frozen_use_upper'] for r in parts),'face gap',min(r['clear_each'] for r in parts),'minimum roof cover',min(r['roof_tip_cover'] for r in parts if r['floor']==25))
    print('Stud count',sum(w['studs_retained'] for w in walls),'shank use',max(w['steel_only_use'] for w in walls),'minimum plate distance',min(r['clear_to_cross_plate'] for r in parts))
    print('Changed steel kg',sum(r['longitudinal_delta_kg'] for r in parts),'bars',len(bars),'failed floors',sorted({r['floor'] for r in parts if not r['geometry_and_frozen_actions']}))
    need(all(r['geometry_and_frozen_actions'] for r in parts) and all(w['within_gross_range'] and w['steel_only_use']<=1 for w in walls),'trial failure')
    need(sum(r['old_side_gap']<25 for r in parts)==60 and sum(w['over_practical_4pct'] for w in walls)==45,'baseline')

if __name__=='__main__':
    main(Path(sys.argv[1]))
