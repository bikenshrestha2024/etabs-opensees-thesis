"""Trial only. From the repository root run python cells.py path/to/current/study."""
import sys
from pathlib import Path
from collections import defaultdict
from math import sin,cos,tan,radians,sqrt,hypot
import csv

ROOT = Path(__file__).resolve().parent
CAGES = Path('docs/validation/20261227_JOINTS_AND_PILOT/Cages')
sys.path.insert(0, str(CAGES.resolve()))
import diagonal_fit as d

# Through, number of 4-bar cells, hoop outer side, clear between cells, link, pitch, slope.
MENU = [(1,4,124,40,10,45,20.75),(9,5,124,25,10,45,18.25),
        (10,4,138,25,12,50,19.5),(16,3,138,25,12,50,24),
        (24,2,138,25,12,50,27.75),(25,4,138,25,12,50,7.75)]

def _detail(b):
    k=round((b['z_m']+1.5)/3.8)
    _,n,w,g,h,p,a=next(r for r in MENU if k<=r[0])
    H=n*w+(n-1)*g
    r=radians(a)
    return dict(beam=b['beam'],floor=k,cells=n,outer_width=w,outer_height=H,
                between=g,links_mm=h,pitch=p,alpha_deg=a,axis_extension=1728+H/2*tan(r))

def _out(name,rows):
    with (ROOT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)

def _hook(w,h):
    # Conservative radial bound on engagement for a rounded corner and distance to each straight extension.
    # At the near corner one 135 degree arc is traced from the bottom toward +45 degrees.
    # The remaining quarter bends wrap the other three bars. The second return is the reflected path.
    edge={10:28,12:31}[h]
    radius=2.5*h
    bar=16
    outer=3*h
    extent=max(65,6*h)
    bend=2*h-bar-sqrt(2)*abs(outer-edge)
    x=outer-radius/sqrt(2)
    y=outer+radius/sqrt(2)
    a=extent/sqrt(2)
    clear=[]
    for xx in (edge,w-edge):
        for yy in (edge,w-edge):
            u=min(a,max(0,(xx-x+yy-y)/2))
            clear.append(hypot(x+u-xx,y+u-yy)-bar-h/2)
    opposite=w-h*1.5-y-a
    parallel=2*radius-h
    return edge,bend,min(clear),opposite,parallel

def _test(b,r):
    n,w,g,h,p,a,H=[r[key] for key in ('cells','outer_width','between','links_mm','pitch','alpha_deg','outer_height')]
    edge,bend,tail,far,pair=_hook(w,h)
    d.need(min(bend,tail,far,pair)>=0,'hook and bar intersection')
    ang=radians(a)
    curtain=b['wall_bar_face_mm']+5
    clear=(282-curtain-w)/2
    use=b['diagonal_needed_mm2']*d.bound(b['diagonal_angle_deg'],a)/(4*n*d.area(32))
    gross=(w+80)*(H+80)
    ratio=lambda core: max(.18*(gross/core-1),.05)*45/500*p*w/d.area(h)
    outer=ratio(w*H)
    strict=ratio(w*w*n)
    limit=min((w+80)/4,100)
    tip=d.cover(a,H,1728 if r['floor']==25 else 0)
    end=1728*cos(ang)+H*sin(ang)
    new_kg=2*4*n*d.area(32)*(2000/cos(ang)+2*r['axis_extension'])*7.85e-6
    old_kg=2*b['diagonal_provided_mm2']*(2000/cos(radians(b['diagonal_angle_deg']))+2*b['anchorage_mm'])*7.85e-6
    d.need(b['seat_lengths_mm']==[2000,2000] and b['span_m']==2 and b['wall_plate_mm']==36 and b['fck_MPa']==45,'changed input')
    d.need(min(clear,g,p-2*h)>=25 and w-2*edge-32>=32 and outer<=1 and p<=limit and tip>=40 and end<=1942 and use<=.95,'geometry or capacity '+b['beam'])
    r.update(bars_per_diagonal=n*4,db=32,area_per_diagonal_mm2=4*n*d.area(32),angle_bound_ratio=use,
        area_change_mm2=4*n*d.area(32)-b['diagonal_provided_mm2'],straight_change_kg=new_kg-old_kg,
        bar_inset_mm=edge,corner_bend_gap=bend,hook_to_bar_gap=tail,hook_to_far_leg=far,
        tail_length=max(65,6*h),clear_to_leaf_faces=clear,min_closure_gap=p-2*h,margin=tip,
        seat_depth=end,cross_plate_gap=2000-end-18,pitch_limit=limit,
        hoop_use_outer=outer,hoop_use_excluding_gaps=strict,
        max_pitch_excluding_gaps=p/strict,clear_if_rounded_down=int(p/strict)-2*h,
        hoop_use_isolated_cell=max(.18*((w+80)**2/w**2-1),.05)*45/500*p*w/d.area(h),
        release='HOLD')
    # Two columns in each independent cell, identical mirrored leaves along y.
    yc=float(b['wall_line'][1:])*1000
    xc=sum(b['opening_m'])*500
    zc=3800*r['floor']-750
    bars=[]
    for sign in (-1,1):
        for j in range(n):
            for col in (-1,1):
                for row in (-1,1):
                    v=(j-(n-1)/2)*(w+g)+row*(w/2-edge)
                    yy=yc-sign*(300-curtain-clear-w/2)+col*(w/2-edge)
                    U=1000/cos(ang)+r['axis_extension']
                    left=xc-U*cos(ang)-sign*v*sin(ang)
                    right=xc+U*cos(ang)-sign*v*sin(ang)
                    z0=zc-sign*U*sin(ang)+v*cos(ang)
                    z1=zc+sign*U*sin(ang)+v*cos(ang)
                    d.need((min(xc-left,right-xc)-1000)/cos(ang)>=1728-1e-6 and max(z0,z1)+16<=95000-40,'anchorage')
                    bars.append(((left,z0),(right,z1),yy,32))
    return bars

def _audit(headers):
    import audit
    from itertools import combinations
    def box(arr):
        return [(min(t),max(t)) for t in ([k[0] for p,q,_,_ in arr for k in (p,q)],
            [k[1] for p,q,_,_ in arr for k in (p,q)],[y for _,_,y,_ in arr])]
    def apart(a,b):
        return sqrt(sum(max(0,u-z,w-v)**2 for (u,v),(w,z) in zip(a,b)))-32
    boxes={k:box(v) for k,v in headers.items()}
    closest=1e10
    inner=min(audit.gap(a,b) for group in headers.values() for a,b in combinations(group,2))
    for left,right in combinations(headers,2):
        if apart(boxes[left],boxes[right])>=closest:
            continue
        closest=min(closest,min(audit.gap(a,b) for a in headers[left] for b in headers[right]))
    d.need(min(closest,inner)>=32-1.e-6,'bar orientation')
    return inner,closest

def _jambs(m,grouped,headers):
    strips={(s['pier'],int(s['jamb_x_mm'])):s for s in d.read('Trim_strips')}
    result=[]
    for wall in m['walls']:
        line,_,span=wall['pier'].split('_')
        if not line.startswith('X'):
            continue
        lo,hi=[int(float(s)*1000) for s in span[1:].split('-')]
        k=round(wall['z_m']/3.8)+1
        count,db=wall['end_bars']
        link=int(wall['end_hoops']['hoop_mm'])
        zone=wall['end_zone_mm']
        for edge,sgn in ((lo,1),(hi,-1)):
            key=(wall['pier'],edge)
            if key not in strips:
                continue
            s=strips[key]
            xs=[abs(edge-int(v)) for v in s['trial_main_x_per_face'].split()+s['extra_x_per_face'].split()]
            loc=[40+link+db/2+i*(db+max(25,db)) for i in range(count//2)]
            to_web=min(xs)-max(loc)-10-db/2
            d.need(max(loc)<zone and to_web>=25 and len(s['extra_x_per_face'].split())==10,'jamb')
            nominal_margin=zone-max(loc)-db/2
            old_area=count*d.area(db)
            if db==32:
                db=36
                count=10 if zone==400 else 20
            elif zone==400:
                db=20
                count=12
            # Protect a 2-link-diameter bend radius at the jamb. Keep outer y of the bars at 65 mm.
            from math import ceil
            inset=ceil(40+link+db/2+max(0,(2*link-db/2)*(1-2**-.5)))
            farcentre=(zone-db/2-10)
            loc=[round(inset+i*(farcentre-inset)/(count//2-1)) for i in range(count//2)]
            d.need(min(v-u-db for u,v in zip(loc,loc[1:]))>=max(25,db),'vertical row pitch')
            # Reserve 40 mm cover to the outer link along x. Min x is set by this round corner.
            to_web=min(xs)-max(loc)-10-db/2
            d.need(max(loc)+db/2<=zone and to_web>=25 and count*d.area(db)>=old_area,'jamb alternative')
            curtain=65+db
            nearest=min(r['clear_to_leaf_faces']+(b['wall_bar_face_mm']+5)-curtain for b,r in grouped[line,k])
            # A 160 mm stud projecting into a 282 mm leaf could overlap a 101 mm curtain in y.
            # Recheck the actual transverse position before placing any heads.
            d.need(nearest>=25,'curtain gap')
            # Vertical positions refer to midspace of the horizontal slots.
            # A conservative projected conflict test for two end legs spanning a whole leaf.
            # The brace/end-plate outline and any intermediate crossties have not been released.
            probes=[]
            for lv in (k-1,k,k+1):
                for b,r in grouped[line,lv]:
                    if edge not in [v*1000 for v in b['opening_m']]:
                        continue
                    a=radians(r['alpha_deg'])
                    for side in (-1,1):
                        height=3800*(lv-k+1)-750+side*1000*tan(a)
                        probes.append((height,side,a,r,b))
            from math import hypot
            from math import floor
            stand=[]
            phase=[0]*100
            intersections=[]
            import audit
            def hits(x,z,rows,b,side):
                sign=side*(1 if edge==1000*b['opening_m'][1] else -1)
                centre=float(b['wall_line'][1:])*1000
                for a,c,y,db0 in rows:
                    if (y-centre)*sign>=0:
                        continue
                    if audit.distance((edge+sgn*x,z+3800*(k-1)),a,c)<(link+db0)/2:
                        return True
                return False
            for x in [min(loc)-(db+link)/2,max(loc)+(db+link)/2]:
                for _,side,a,r,b in probes:
                    sign=side*(1 if edge==1000*b['opening_m'][1] else -1)
                    mid=float(b['wall_line'][1:])*1000
                    clash=set()
                    for first,last,yy,db0 in headers[b['beam']]:
                        if (yy-mid)*sign>=0:
                            continue
                        xp=edge+sgn*x
                        d.need(first[0]<=xp<=last[0],'crossing extent')
                        z0=first[1]+(xp-first[0])*sign*tan(a)-3800*(k-1)
                        dz=(link+db0)/2/cos(a)
                        for z in range(max(0,floor(z0-dz)+1),min(3800,ceil(z0+dz))):
                            clash.add(z)
                    for z in clash:
                        phase[z%100]+=1
                for z in range(50,3800,100):
                    for height,side,a,r,b in probes:
                        u=x*cos(a)+(z-height)*side*sin(a)
                        v=(z-height)*cos(a)-x*side*sin(a)
                        if hypot(max(0,u-r['axis_extension']),max(0,abs(v)-r['outer_height']/2)) < 25+link/2:
                            stand.append((x,z,side))
                            if hits(x,z,headers[b['beam']],b,side):
                                intersections.append((x,z,side))
            d.need(phase[50]==len(set(intersections)),'independent check')
            # Keep the whole end leg inside 40 mm top and bottom cover in this bounded trial.
            trial=min(range(40+link//2,61-link//2),key=lambda j:phase[j])
            result.append(dict(pier=wall['pier'],floor=k,jamb=edge,zone=zone,end_db=db,link=link,centre_mm=' '.join(str(int(t)) for t in loc),
                original_area=old_area,alternative_area=count*d.area(db),new_pct=100*count*d.area(db)/zone/600,
                initial_edge_margin=nominal_margin,face_to_cell=nearest,last_centre_margin=zone-max(loc),bar_edge_margin=zone-max(loc)-db/2,
                clear_to_web=to_web,extra_area_per_face=10*d.area(20),
                full_leaf_exclusions=len(set(stand)),straight_hits=len(set(intersections)),best_bounded_phase=trial,hits_at_best_phase=phase[trial],min_hits_any_phase=min(phase),release='HOLD'))
    d.need(len(result)==200,'jamb coverage')
    return result

def _main():
    m=d.gather(Path(sys.argv[1]))
    grouped=defaultdict(list)
    records=[]
    headers={}
    for b in m['coupling_beams']:
        r=_detail(b)
        headers[b['beam']]=_test(b,r)
        records.append(r)
        grouped[b['wall_line'],r['floor']].append((b,r))
    print('Bar clearances',_audit(headers))
    _out('Cells',records)
    print('Peak ratios',*(max(r[v] for r in records) for v in ('angle_bound_ratio','hoop_use_outer','hoop_use_excluding_gaps','hoop_use_isolated_cell')))
    jambs=_jambs(m,grouped,headers)
    print('Boundary legs',sum(x['full_leaf_exclusions'] for x in jambs),sum(x['straight_hits'] for x in jambs),min(x['straight_hits'] for x in jambs))
    print('Phase bounds',sum(x['hits_at_best_phase'] for x in jambs),sum(x['min_hits_any_phase'] for x in jambs),min(x['min_hits_any_phase'] for x in jambs))
    _out('Jambs',jambs)
    masks=[d.mask(w,grouped) for w in m['walls']]
    _out('Pier_masks',masks)
    print('Number of studs',sum(x['studs_retained'] for x in masks),'peak steel ratio',max(x['steel_only_use'] for x in masks))

if __name__ == '__main__':
    _main()
