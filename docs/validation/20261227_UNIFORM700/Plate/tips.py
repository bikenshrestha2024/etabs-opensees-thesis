"""Vertical bar-tip alternative on fixed wall geometry, lengths in mm, stresses in MPa."""
from transfer import here,old,need,d,read,save,np
from collections import defaultdict
from math import sin,cos,pi,radians,sqrt,hypot

def slot(case):
    V,N=np.array([[float(t['shear_or_2M_kN']),float(t['axial_kN'])] for t in case]).T
    a=np.radians(np.arange(14.,18.00001,.002))
    c,s=np.cos(a),np.sin(a)
    needs=1000*(V[:,None]/s+N[:,None]/c)/(1.74*500)
    ratio=needs.max(axis=0)/(16*d.area(36))
    i=np.argmin(abs(ratio-1))
    results=[]
    for dt in (8,10,12,16):
        p=36+dt+50 # Minimum local diagonal row spacing
        h=7*p+72
        margin=100*c-p
        cover=750-1000*s/c-.5*h/c
        reach=1944*c
        valid=(margin>=0)&(reach<=1942)&(cover>=40)&(ratio<=1)
        if valid.any():
            at=np.where(valid)[0][0]
        else:
            at=np.argmin(abs(ratio-1)) if ratio[0]>1 else 0
        results.append(dict(beam=case[0]['beam'],level=case[0]['storey'],wall_tie=dt,minimum_angle=round(np.degrees(a[at]),4),
              max_angle=round(np.degrees(a[valid][-1]),4) if valid.any() else '',fits=bool(valid.any()),
              old_load_ratio=ratio[at],clearance_each_side=margin[at]/2,cover=cover[at],individual_reach=reach[at],
              common_reach=reach[at]+h*s[at],stagger_along_axis=h*s[at]/c[at],
              max_tie_long_side_for_100_pitch=d.area(dt)*150/107.48076923076924,release='HOLD'))
    return results

def hoop(w,t,edge,p):
    # Four two-row cages with pair spacing p and two bars through each leaf.
    h=p+2*edge
    H=7*p+2*edge
    R=2*t
    ash=max(.18*((w+80)*(H+80)/(4*w*h)-1),.05)*(25+2*t)*h*.09
    curve=R-18-hypot(R+t-edge,R+t-edge)
    reach=3*t+(2.5*t+max(65,6*t))/sqrt(2)
    return dict(width=w,tie=t,edge=edge,rows=p,stack=H,side=h,pitch=25+2*t,ash_index=ash/d.area(t),
                end_gap=w-reach-1.5*t,corner_gap=curve,between=w-2*edge-36,intercell=p-2*edge,
                leaf_gap=(282-85-w)/2,release='HOLD')
groups=defaultdict(list)
for r in read(old/'Header_actions.csv'):
    if 2<=int(r['storey'])<=8:groups[r['beam']].append(r)
need(len(groups)==28 and all(len(v)==7 for v in groups.values()),'historical rows')
rows=[item for group in groups.values() for item in slot(group)]
save('IndividualTips',rows)
for dt in (8,10,12,16):
    subset=[r for r in rows if r['wall_tie']==dt]
    print(dt,sum(t['fits'] for t in subset),min(t['clearance_each_side'] for t in subset))
    if dt==10:print(min(subset,key=lambda t:t['clearance_each_side']))
rows=[hoop(w,t,e,p) for w in range(139,148) for t in (12,14) for e in range(31,39) for p in (94,96,98,102)]
save('TipHoops',rows)
for t in (12,14):
    trials=[q for q in rows if q['tie']==t and q['corner_gap']>=0 and q['intercell']>=25 and q['between']>=36 and q['rows']==96]
    print(t,min(v['ash_index'] for v in trials),max(v['end_gap'] for v in trials))
