"""Isolated alternative for the frozen 235303 actions. All detail is preliminary."""
import csv
import sys
import json
from pathlib import Path
from math import hypot, sin, cos, tan, radians, pi, sqrt
from collections import defaultdict
from itertools import combinations
import numpy as np
from recheck import HERE, d, _out, CURRENT_STUDY
sys.path.insert(0,str(Path('docs/validation/20261227_TRANSFER_CHECK/TieOption').resolve()))
import bypass
import cells

def _drill(b):
    k=round((b['z_m']+1.5)/3.8)
    n,w,a=(5,137,16.6) if k<=9 else (4,138,19.5 if k<25 else 7.75)
    h=12
    edge=31
    p=49
    H=n*w+25*(n-1)
    r=radians(a)
    pitch=w-2*edge
    tail,bend,far=bypass._hook(w,h,24,edge)
    clear=d.cover(a,H,1728 if k==25 else 0)
    x_limit=1728*cos(r)+H*sin(r)
    hoop=max(.18*((w+80)*(H+80)/(n*w*w)-1),.05)*p*w*45/500/d.area(h)
    centre=183.5
    exposed=centre-w/2
    gap=min(exposed-85,282-centre-w/2)
    e=1728+.5*H*tan(r)
    pos=[]
    xmid=sum(b['opening_m'])*500
    ymid=float(b['wall_line'][1:])*1000
    zmid=k*3800-750
    for sign in (-1,1):
        for idx in range(n):
            for sx,sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
                v=(idx-(n-1)/2)*(w+25)+sx*pitch/2
                y=ymid+sign*(centre-300)+sy*pitch/2
                u=1000/cos(r)+e
                left=(xmid-u*cos(r)-sign*v*sin(r),zmid-sign*u*sin(r)+v*cos(r))
                right=(xmid+u*cos(r)-sign*v*sin(r),zmid+sign*u*sin(r)+v*cos(r))
                d.need((min(xmid-left[0],right[0]-xmid)-1000)/cos(r)>=1728-1.e-7,'embedment')
                pos.append((left,right,y,32))
    d.need(clear>=40 and x_limit<=1942 and hoop<=1 and min(tail,bend,far)>0 and gap>=25,'fit')
    old=2*b['diagonal_provided_mm2']*(2000/cos(radians(b['diagonal_angle_deg']))+2*b['anchorage_mm'])
    delta=(2*4*n*d.area(32)*(2000/cos(r)+2*e)-old)*7.85e-6
    return dict(beam=b['beam'],floor=k,cells=n,side=w,edge=edge,alpha_deg=a,outer_height=H,axis_extension=e,
                link=h,pitch=p,turn_radius=24,hook_clear=tail,bend_clear=bend,opposite_clear=far,
                net_hoop_index=hoop,anchorage_reach=x_limit,tip_or_jamb_margin=clear,
                diagonal_inboard=exposed,leaf_gap=gap,delta_kg=delta,release='HOLD'),pos

def _boundaries(m,group):
    masks=[d.mask(w,group) for w in m['walls']]
    points=[]
    for w in m['walls']:
        if not w['pier'].startswith('X'):
            continue
        k=round(w['z_m']/3.8)+1
        plane,_,span=w['pier'].split('_')
        lo,hi=(int(float(t)*1000) for t in span[1:].split('-'))
        z=int(w['end_zone_mm'])
        for edge,sg in ((lo,1),(hi,-1)):
            if edge in (6000,18000):
                continue
            qty=z//400
            diam=[28,32,32,28,32,32] if k<=5 else [20]*8
            area=2*sum(d.area(t) for t in diam)
            gross=400*1280
            core=2*d.area(310)
            use=max(.09*(gross/core-1),.024)*50*310*45/500/d.area(20)
            A=[(135-t/2)*np.array([cos(2*pi*i/len(diam)),sin(2*pi*i/len(diam))]) for i,t in enumerate(diam)]
            steel_gap=min(float(np.linalg.norm(A[a]-A[b]))-(diam[a]+diam[b])/2 for a,b in combinations(range(len(A)),2))
            strength=(.4*45*(core-area)+.67*500*area)*qty/1000
            push=w['end_zone_push_kN']
            d.need(push<=strength and use<=1 and min(steel_gap,30)>=25 and .008<=area/gross<=.04 and area/core<=.06,'spiral screen')
            xs=[edge+sg*(200+j*400) for j in range(qty)]
            yc=int(float(plane[1:])*1000)
            points.append(dict(pier=w['pier'],floor=k,jamb=edge,zone=z,modules=qty,
                  spiral_x=' '.join(map(str,xs)),spiral_y=f'{yc-440} {yc+440}',bar_sequence=' '.join(map(str,diam)),
                  per_module_area=area,per_module_gross_pct=100*area/gross,nominal_600_pct=100*area/(400*600),
                  nominal_net_pct=100*area/(400*564),core_only_pct=100*area/core,bar_clear=steel_gap,
                  spiral_ash_ratio=use,spiral_face_gap=40-15,concrete_core_only_strength_kN=strength,
                  saved_max_push_kN=push,core_push_index=push/strength,release='HOLD'))
    return masks,points

def _plan(study,points):
    boxes=[]
    for p in points:
        if p['floor']!=1:
            continue
        x0=p['jamb']
        step=1 if int(p['spiral_x'].split()[0])>x0 else -1
        x1=x0+step*p['zone']
        yc=sum(map(int,p['spiral_y'].split()))/2
        for side in (-1,1):
            ys=[yc+side*y for y in (300,640)]
            boxes.append((min(x0,x1),max(x0,x1),min(ys),max(ys)))
    result=[]
    for i in range(7):
        r=json.loads((study/f'M{i}'/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        for kind in ('BEAM','COLUMN','BRACE'):
            pairs=[]
            for f in r['frames']:
                if f['category']!=kind:
                    continue
                (x,y),(X,Y)=[tuple(1000*q for q in r['nodes'][str(tag)][:2]) for tag in f['nodes']]
                width=f['physical_width_m']*500
                for a,b,c,e in boxes:
                    gap=max(a-max(x,X)-width,min(x,X)-b-width,c-max(y,Y)-width,min(y,Y)-e-width)
                    pairs.append((round(gap,5),f['object']))
            result.append(dict(layout=f'M{i}',kind=kind,frame_pieces=len(pairs)//len(boxes),prisms=len(boxes),
                        min_axis_box_gap=min(pairs)[0] if pairs else '',at=min(pairs)[1] if pairs else '',
                        potential_hits=sum(t[0]<=0 for t in pairs),release='HOLD'))
    return result

def _main():
    study=Path(sys.argv[1]).resolve()
    d.need(study.name==CURRENT_STUDY,'study')
    base=d.gather(study)
    with (HERE/'Header_actions.csv').open(encoding='utf8') as f:
        uses=list(csv.DictReader(f))
    d.need(len(uses)==700,'replay')
    grouped=defaultdict(list)
    bars={}
    trial=[]
    original=[]
    for b in base['coupling_beams']:
        original.append(d.diagonal(b))
        r,pos=_drill(b)
        cases=[t for t in uses if t['beam']==b['beam']]
        d.need({t['layout'] for t in cases}=={f'M{i}' for i in range(7)} and all(float(t['angle'])==r['alpha_deg'] for t in cases),'identity')
        governing=max(cases,key=lambda t:float(t['use']))
        r.update(governing=governing['layout'],use=float(governing['use']),old_side_mm=original[-1]['old_side_gap'],
                 old_roof_margin=original[-1]['old_end_outer_cover'] if r['floor']==25 else '')
        grouped[b['wall_line'],r['floor']].append((b,r))
        bars[b['beam']]=pos
        trial.append(r)
    print('within and between',cells._audit(bars))
    print('prior',sum(t['old_side_mm']<25 for t in trial),sum(t['floor']==25 and t['old_roof_margin']<40 for t in trial))
    for v in ('hook_clear','bend_clear','net_hoop_index','anchorage_reach','tip_or_jamb_margin','leaf_gap','use'):
        print(v,min(t[v] for t in trial),max(t[v] for t in trial))
    print('delta',sum(t['delta_kg'] for t in trial),'over .95',sum(t['use']>.95 for t in trial))
    masks,points=_boundaries(base,grouped)
    print('studs',sum(r['studs_retained'] for r in masks),max(r['steel_only_use'] for r in masks))
    print('spiral',max(t['spiral_ash_ratio'] for t in points),max(t['core_push_index'] for t in points),min(t['bar_clear'] for t in points))
    plan=_plan(study,points)
    print('potential',sum(t['potential_hits'] for t in plan))
    short=[]
    for w in base['walls']:
        if w['length_mm']!=2000:
            continue
        match=[t for t in points if t['pier']==w['pier']]
        d.need(len(match)==1,'jamb or pier missing')
        short.append(dict(pier=w['pier'],storey=match[0]['floor'],nominal_length_mm=2000,
                    nominal_thickness_mm=600,actual_plate_mm=36,local_ratio=2000/600,
                    whole_line_ratio=w['wall_length_mm']/600,extended_jamb_ratio=2000/1280,
                    if_4_required_max_thickness=500,end_zone_required=w['end_zone_required'],
                    case=w['case'],status='HOLD local length interpretation and critical opening plane'))
    d.need(len(short)==100 and len(points)==200,'coverage')
    _out('Short.csv',short)
    line=sum(t['modules'] for t in points if t['floor']==1)
    d.need(line==12,'projection count')
    vol=2*.34*.4*line*95
    slab_portion=2*.34*.4*line*.14*25
    coil=2*line*95000*hypot(pi*290,50)/50*d.area(20)*7.85e-6
    vertical=sum(t['modules']*(t['per_module_area']-(12*d.area(32) if t['floor']<=5 else 18*d.area(16)))*3800*7.85e-6 for t in points)
    _out('Quantities.csv',[dict(gross_m3=vol,gross_kN=vol*24.992618,possible_slab_overlap_m3=slab_portion,
        spiral_kg=coil,change_in_vertical_kg=vertical,change_in_diagonal_kg=sum(t['delta_kg'] for t in trial),release='HOLD')])
    _out('End_returns.csv',points)
    _out('Diagonals.csv',trial)
    _out('Grid.csv',masks)
    _out('Plan.csv',plan)

if __name__=='__main__':
    _main()
