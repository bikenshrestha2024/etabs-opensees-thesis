"""Test column P–M–M reserve on all 287 load groups. No change to adopted cages.

Each alternative is evaluated as a sectional sensitivity. This does not change
the assigned through-bars, the anchorage, joint forces or confinement. Results
above 4% are ineligible under the retained NBC 105 Annex A §4.2.2 check.
"""
from types import SimpleNamespace
import itertools,math
import numpy as np
from collections import Counter
from design import CAGES,points,rc
from audit import write

def cages():
    # E moves material to the perimeter. Use symmetric layers and at least
    # 40 mm outside a 10 mm tie. A dense pattern may rule out beam transit.
    q=np.linspace(-584.,584.,15)
    r=[-380.,-286.,-193.,-98.,0.,98.,193.,286.,380.]
    e=[(x,y,32.) for x in q for y in q if max(abs(x),abs(y))==584.]
    e.extend((x,y,40. if min(abs(x),abs(y))==380. else 25. if min(abs(x),abs(y))in (193.,286.) else 32.)
             for x in r for y in r if max(abs(x),abs(y))==380.)
    d=points(CAGES[-1])
    f=[(x,y,40.)for x,y,db in d]
    g=f+[(x,y,32.)for x,y in itertools.product((-274.,274.),repeat=2)]
    h=f+[(i,j,25.)for i,j in itertools.product((-145.,0.,145.),repeat=2)if i or j]
    for tag,bars in (('D',d),('E',e),('F',f),('G',g),('H',h)):
        assert min(650-max(abs(x),abs(y))-db/2 for x,y,db in bars)>=50.
        assert min(math.hypot(x-u,y-v)-(a+b)/2-max(40.,1.5*max(a,b))
                   for (x,y,a),(u,v,b)in itertools.combinations(bars,2))>=-1e-7
        assert {(round(x,5),round(y,5),a)for x,y,a in bars}=={(round(-y,5),round(x,5),a)for x,y,a in bars}
        area=sum(rc.bar_area(db)for x,y,db in bars)
        curve=rc.interaction(1300,1300,[(650+y,rc.bar_area(db))for x,y,db in bars],45,550)
        yield tag,bars,SimpleNamespace(area=area),curve

def section_trials():
    """Recalculate alternate dimensions only at held actions. Never change the model."""
    for side,inner in [(1350,25),(1375,40),(1400,40)]:
        def coord(z):
            return math.copysign(abs(z)+(side-1300)/2,z) if abs(z)>=374 else z
        bars=[(coord(x),coord(y),40.)for x,y,_ in points(CAGES[-1])]
        bars.extend((x,y,inner)for x,y in itertools.product((-145.,145.),repeat=2))
        assert min(side/2-max(abs(x),abs(y))-db/2 for x,y,db in bars)>=50.
        assert min(math.hypot(x-u,y-v)-(a+b)/2-max(40.,1.5*max(a,b))
                   for (x,y,a),(u,v,b)in itertools.combinations(bars,2))>=-1.e-7
        area=sum(rc.bar_area(db)for x,y,db in bars)
        assert .01<=area/side**2<=.04
        section=rc.interaction(side,side,[(side/2+y,rc.bar_area(db))for x,y,db in bars],45,550)
        yield str(side),bars,SimpleNamespace(area=area,side=side),section

def lanes(bars,width,db,gap):
    blocked=sorted((x-(r+db)/2-gap,x+(r+db)/2+gap)for x,y,r in bars)
    n=0;limit=width/2-41-db/2;x=-limit
    while x<=limit:
        for lo,hi in blocked:
            if lo<x<hi:x=hi
        if x>limit:return n
        x+=db+max(25,db)
        n+=1
    return n

def observe(store,layout,p,a,m,cols):
    # Compare only flagged columns and those actually assigned D.
    selected=[r for r in cols if r['cage']=='D' or r['reason']]
    if not selected:return
    at=[m[int(r['segment'])]for r in selected]
    terms=[]
    for i,label in enumerate(a.names):
        if not label.startswith(('ESM_ULS_','MRSM_ULS_')):gain=np.ones(len(at))
        else:gain=np.array([a.adjacent.get(k,1.)for k in at])
        g,e=a.frame_g[i,at],a.frame_e[i,at]
        for scale in ([np.ones(len(at)),gain] if max(gain)>1 else [gain]):
            for sign in itertools.product((-1.,1.),repeat=3):
                if a.signed[i] and len(set(sign))>1:continue
                data=g[:,:,[0,4,5]]+e[:,:,[0,4,5]]*scale[:,None,None]*np.array(sign)
                terms.append((label,data))
    tensor=np.asarray([t[1]for t in terms])
    for tag,bars,c,curve in itertools.chain(cages(),section_trials()):
        from levels import H
        size=getattr(c,'side',1300)
        scores=np.empty(tensor.shape[:-1])
        for height in (3800,4000):
            index=[j for j,r in enumerate(selected)if H(r['storey'])==height]
            if not index:continue
            q=tensor[:,index]
            scores[:,index]=rc.column_use(c,-q[...,0],q[...,1],q[...,2],size=size,edge=56,fck=45,fy=550,height_mm=height,curve=curve)
        for j,r in enumerate(selected):
            if tag=='H' and not (float(r['N_kN'])<0 and float(r['bending_use'])>1.): continue
            k,z=np.unravel_index(scores[:,j].argmax(),scores[:,j].shape)
            key=(r['column'],tag)
            u=float(scores[k,j,z])
            if key in store and store[key]['PM_ratio']>=u:continue
            N,My,Mz=tensor[k,j,z]
            area=c.area
            store[key]=dict(column=r['column'],storey=r['storey'],assigned=r['cage'],option=tag,
                bars=len(bars),bar_count=' + '.join(f'{n}x{int(db)}'for db,n in sorted(Counter(d for x,y,d in bars).items())),
                steel_mm2=area,size_mm=size,ratio=area/size**2,within_4pct=area<=.04*size**2,
                layout=layout,critical=terms[k][0],end=z,axial_compression_kN=-N,My_kNm=My,Mz_kNm=Mz,
                PM_ratio=u,PM_over=u>1.,projected_40mm_lanes_900_width_25gap=lanes(bars,900,40,25),
                assigned_PM=float(r['bending_use']),tension_anchorage='HOLD',status='HELD_ACTIONS_RESOLVE_REQUIRED' if size>1300 else 'SENSITIVITY_ONLY' if area<=67600 else 'OUTSIDE_4_PERCENT')
def report(folder,store):
    if not store:return
    ordered=sorted(store.values(),key=lambda r:(int(r['storey']),int(r['column']),r['option']))
    for r in ordered:
        if r['option']=='D' and r['assigned']=='D':assert math.isclose(r['PM_ratio'],r['assigned_PM'],rel_tol=1.e-8)
    sizes=[r for r in ordered if r['size_mm']>1300]
    write(folder/'ColumnOptions.csv',[r for r in ordered if r['size_mm']==1300])
    write(folder/'ColumnSectionTrials.csv',sizes)
    write(folder/'SectionTrialCoordinates.csv',[dict(option=tag,x_mm=x,y_mm=y,diameter_mm=d)
        for tag,bars,c,curve in section_trials()for x,y,d in bars])
    write(folder/'OptionCoordinates.csv',[dict(option=tag,x_mm=x,y_mm=y,diameter_mm=d)
        for tag,bars,c,curve in cages()for x,y,d in bars])
