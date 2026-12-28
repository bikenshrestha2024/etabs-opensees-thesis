"""U800 beam/column placement sensitivities. Never a clearance or release certificate."""
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import product, combinations
from math import hypot
from unittest.mock import patch
import numpy as np
from components.nbc105 import reinforcement_design as rd,rc_section_design as rc
from report import report,write
EDGE=rd.COVER["BEAM"]+rd.HOOP_ALLOWANCE
CEDGE=rd.COVER["COLUMN"]+rd.HOOP_ALLOWANCE
assert (EDGE,CEDGE)==(41.,56.)

@lru_cache(None)
def points(size,cage,edge):
    """Realize doubled column bars as separate rings, lining up internal rows."""
    db,n=cage.diameter,cage.per_side
    outer=size/2-edge-db/2
    pitch=db+max(40.,1.5*db)
    inner=outer-(cage.bundle-1)*pitch
    mid=np.linspace(-inner,inner,n)[1:-1]
    if cage.bundle==2:
        # Reserve central channels for crossing bars, preserve the outer clear gap.
        target=db+32.+2*25.+1.
        positions=[]
        for i,x in enumerate(mid,1):
            count=abs(i-(n-1)/2)
            permitted=inner-((n-1)/2-count)*pitch
            positions.append(float(np.sign(x)*max(abs(x),min(target*count,permitted))))
        mid=positions
    pts=[]
    for i in range(cage.bundle):
        bound=outer-i*pitch
        for x in (-bound,bound):
            pts.extend((x,v) for v in (-bound,*mid,bound))
            pts.extend((v,x) for v in mid)
        assert bound-abs(mid[0])<=300+1e-8
    if cage.corner:
        radius=inner-pitch
        assert cage.corner==1 and radius>0
        pts.extend(product((-radius,radius),repeat=2))
    assert len(set(pts))==len(pts)==cage.count
    separation=min(hypot(x-a,y-b) for (x,y),(a,b) in combinations(pts,2))
    assert separation>=pitch-1e-7,(cage,separation)
    assert set(pts)=={(y,x) for x,y in pts}
    return tuple(pts)

@lru_cache(None)
def curve(size,cage,edge,fck,fy):
    rows=Counter(y for _,y in points(size,cage,edge))
    return rc.interaction(size,size,[(size/2+y,n*rc.bar_area(cage.diameter))for y,n in sorted(rows.items())],fck,fy)

@lru_cache(None)
def lanes(block,diam,gap):
    """Exact one-dimensional greedy packing for equal diameter bars in a fixed strip."""
    lim=400-EDGE-diam/2
    spacing=diam+max(25.,diam)
    forbidden=sorted((x-(diam+d)/2-gap,x+(diam+d)/2+gap) for x,d in block)
    here=-lim
    coords=[]
    while here<=lim+1e-8:
        for a,b in forbidden:
            if a+1e-8<here<b-1e-8:here=b
        if here>lim+1e-8:break
        coords.append(here)
        here+=spacing
    if coords:
        assert min(abs(x-y)-(diam+d)/2 for x in coords for y,d in block)>=gap-1e-7
    return tuple(coords)

def audit(p,b,c,label,dest):
    bynode=defaultdict(list)
    for r in c:
        f=p["frames"][r["segment"]]
        for node in f["nodes"]:bynode[node].append(rc.saved_cage(r))
    details=[]
    cross=[]
    catalog=set()
    for row in c:catalog.add(rc.saved_cage(row))
    rows=[]
    for key in sorted(catalog,key=lambda cage:(cage.area,cage.per_side)):
        for k,(u,v) in enumerate(points(1300,key,CEDGE),1):
            rows.append(dict(per_side=key.per_side,diameter_mm=key.diameter,rings=key.bundle,corner=key.corner,
                       number=k,x_mm=round(u,6),y_mm=round(v,6),reference='centre',status='HOLD'))
    write(dest,'ColumnCoordinates_'+label+'.csv',rows)
    for node,pair in rd._joints(p,b).items():
        x,y,z=p["nodes"][str(node)]
        cages=bynode[node]
        assert len(cages) in (1,2)
        assert set(pair)=={0,1}
        for face in ('top','bottom'):
            clearance=[]
            for left,right in product(pair[0].values(),pair[1].values()):
                xf,yf=rc.Face(*left[face]),rc.Face(*right[face])
                xlevels=xf.positions(EDGE+left.get('inward_mm',0))
                ylevels=yf.positions(EDGE+right.get('inward_mm',0))
                for (u,_),(v,_) in product(xlevels,ylevels):
                    clearance.append((abs(u-v)-(xf.diameter+yf.diameter)/2,left['beam'],right['beam']))
            gap,xb,yb=min(clearance)
            cross.append(dict(node=node,storey=round(z/3.8),face=face,X=xb,Y=yb,min_XY_mm=gap,status='HOLD'))
        for axis,sides in pair.items():
            block=tuple(sorted({(xy[1-axis],cg.diameter)for cg in cages for xy in points(1300,cg,CEDGE)}))
            for face in ("top","bottom"):
                fs=[rc.Face(*r[face])for r in sides.values()]
                need=max(r.get(face+"_outer",f.count//f.layers) for r,f in zip(sides.values(),fs))
                db=max(f.diameter for f in fs)
                limit=400-EDGE-db/2
                standard=min(abs(u-v)-(db+d)/2 for u in np.linspace(-limit,limit,need) for v,d in block)
                opt0=lanes(block,db,0)
                opt25=lanes(block,db,25)
                attempt=opt25 if len(opt25)>=need else opt0
                details.append(dict(node=node,x_m=x,y_m=y,storey=round(z/3.8),axis='XY'[axis],face=face,
                   beams=' '.join(str(r['beam'])for r in sides.values()),outside_joint=len(fs)==1,
                   match_open=len({(tuple(r[face]),r.get(face+"_outer",r[face][0]//r[face][2]),r.get("inward_mm",0)) for r in sides.values()})>1,column_change=len(set(cages))>1,
                   db_mm=db,tracks=need,regular_min_mm=round(standard,3),tracks_at_zero=len(opt0),tracks_at_25=len(opt25),
                   clash_remains=len(opt0)<need,short_25=len(opt25)<need,
                   trial_xverse_mm=' '.join(f'{z:.3f}' for z in attempt[:need])if len(attempt)>=need else '',
                   trial_gap_mm=25 if len(opt25)>=need else 0 if len(opt0)>=need else '',status="HOLD"))
    assert len(details)==1800 and len(cross)==900
    write(dest,'Crossings_'+label+'.csv',cross)
    if label in ('ShiftX','ShiftY','Priority300'):assert min(r['min_XY_mm'] for r in cross)>=32-1e-8
    write(dest,'Lanes_'+label+'.csv',details)
    return dict(trial=label,joint_axis_faces=len(details),regular_conflicts=int(sum(r['regular_min_mm']<0 for r in details)),
        through_crossings=len(cross),cross_conflicts=sum(r['min_XY_mm']<0 for r in cross),min_cross_mm=min(r['min_XY_mm']for r in cross),
        geometric_clashes=sum(r['clash_remains'] for r in details),below_25=sum(r['short_25'] for r in details),
        unequal_opposing_bars=sum(r['match_open'] for r in details),terminal=sum(r['outside_joint'] for r in details),
        column_changes=len({r['node']for r in details if r['column_change']}),status='HOLD')

def axis_of(p,s):
    return int(np.argmax(np.abs(p['frames'][s['segments'][0]]['basis'][0][:2])))

@lru_cache(None)
def compact(width,edge):
    """One or two equal rows. Prefer fewer tracks and larger bars through the joint."""
    source=rc.beam_faces_unshifted(width,EDGE)
    found=set(f for f in source if f.count//f.layers<=7 and f.diameter>=25.)
    for f in source:
        if f.count%2==0 and 3<=f.count//2<=7 and f.diameter>=25.:
            found.add(rc.Face(f.count,f.diameter,2))
    # Retain the larger T32 options as a fallback and report remaining clashes.
    found.update(f for f in source if f.diameter==32 and f.layers==2)
    return tuple(sorted(found,key=lambda f:(f.area,f.count//f.layers,f.layers,f.diameter)))

def trial(p,a,m,inside):
    spans=rd.beam_zones(p,a.pulls)
    outside=[s for s in spans if axis_of(p,s)!=inside]
    with patch.object(rd,'beam_zones',lambda *_:outside):
        outer=rd.design_beams(p,a,m)
    offset=defaultdict(int)
    for r in outer:
        if r['zone']=='MIDDLE':continue
        start=r['zone']=='START'
        end=p['frames'][r['segments'][0 if start else -1]]['nodes'][0 if start else 1]
        for key in ('top','bottom'):
            f=rc.Face(*r[key])
            offset[end]=max(offset[end],f.positions(EDGE)[-1][0]+f.diameter/2+32-EDGE)
    grouped=defaultdict(list)
    shifts={}
    for s in spans:
        if axis_of(p,s)!=inside:continue
        left=p['frames'][s['segments'][0]]['nodes'][0]
        right=p['frames'][s['segments'][-1]]['nodes'][1]
        delta=max(offset[left],offset[right])
        grouped[delta].append(s)
        shifts[s['beam']]=delta
    for delta,subset in grouped.items():
        # Conservative effective depth in both directions. The horizontal menu is independent.
        with patch.object(rd,'beam_zones',lambda *_:subset),patch.dict(rd.COVER,BEAM=rd.COVER['BEAM']+delta):
            outer+=rd.design_beams(p,a,m)
    for r in outer:
        r['inward_mm']=shifts.get(r['beam'],0.)
    return outer

def priority(p,a,m,b):
    """Route high-shear spans first. Other spans bypass at a greater inset."""
    spans={s['beam']:s for s in rd.beam_zones(p,a.pulls)}
    nodes={k:{p['frames'][s['segments'][0]]['nodes'][0],p['frames'][s['segments'][-1]]['nodes'][1]}for k,s in spans.items()}
    axes={k:axis_of(p,s)for k,s in spans.items()}
    needs=defaultdict(float)
    for r in b:
        lower=(1.05*max(r['V_analysis_kN'],r.get('V_brace_pull_kN',0))+2*r['T_kNm'])/3.2
        needs[r['beam']]=max(needs[r['beam']],lower)
    blocked={n for k in spans if not axes[k] and needs[k]>800 for n in nodes[k]}
    first_y={k for k in spans if axes[k] and needs[k]>800 and not nodes[k]&blocked}
    occupied={n for k in first_y for n in nodes[k]}
    tier={k:(0 if k in first_y else 2) if axes[k] else int(bool(nodes[k]&occupied)) for k in spans}
    result=[]
    requires=defaultdict(float)
    for level in (0,1,2):
        groups=defaultdict(list)
        for k,s in spans.items():
            if tier[k]==level:groups[max(requires[n,axes[k]]for n in nodes[k])].append(s)
        for delta,subset in groups.items():
            assert delta<=256+1e-8
            with patch.object(rd,'beam_zones',lambda *_:subset),patch.dict(rd.COVER,BEAM=rd.COVER['BEAM']+delta):
                batch=rd.design_beams(p,a,m)
            for r in batch:
                r['inward_mm']=delta
                if r['zone']=='MIDDLE':continue
                start=r['zone']=='START'
                index=r['segments'][0 if start else -1]
                n=p['frames'][index]['nodes'][0 if start else 1]
                key=(n,1-axes[r['beam']])
                for face in ('top','bottom'):
                    f=rc.Face(*r[face])
                    requires[key]=max(requires[key],f.positions(EDGE+delta)[-1][0]+f.diameter/2+32-EDGE)
            result.extend(batch)
    return result

def assess(p,a,m,tuned,dest,store):
    assert rd.BUCKLED_SHARE==.30 and rd.MESH_MOMENT==rd.MESH_SHEAR==1.05
    raw=dest/'Raw'
    results=[]
    with patch.object(rc,'column_curve',curve):
        for name in ('Rings300','ShiftX','ShiftY','Priority300'):
            if name=='Rings300':b=tuned
            else:
                with patch.object(rc,'beam_faces_unshifted',rc.beam_faces,create=True),patch.object(rc,'beam_faces',compact):
                    b=priority(p,a,m,tuned) if name=='Priority300' else trial(p,a,m,'XY'.index(name[-1]))
            c,j=rd.design_columns(p,a,m,b)
            store(raw,name,b,c,j)
            r=audit(p,b,c,name,dest)
            r['peak_shift_mm']=max(s.get('inward_mm',0.) for s in b)
            results.append(r)
            print(r,flush=True)
            write(dest,'Routes.csv',results)
    report(dest)
