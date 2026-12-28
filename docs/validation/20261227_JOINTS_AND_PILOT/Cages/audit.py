"""Independent line clearance audit of the proposed diagonal bar CSV, without any section-strength credit."""
from collections import defaultdict
from math import hypot,sqrt,pi
from itertools import combinations
from diagonal_fit import read,write,need

def distance(p,l,r):
    x,z=p
    a,b=l
    u,v=r[0]-a,r[1]-b
    t=max(0,min(1,((x-a)*u+(z-b)*v)/(u*u+v*v)))
    return hypot(x-a-t*u,z-b-t*v)

def cross(p,l,r):
    return (p[0]-l[0])*(r[1]-l[1])-(p[1]-l[1])*(r[0]-l[0])

def gap(i,j):
    a,b,y,d=i
    c,e,yy,dd=j
    if cross(a,c,e)*cross(b,c,e)<0 and cross(c,a,b)*cross(e,a,b)<0:
        delta=0.
    else:
        delta=min(distance(a,c,e),distance(b,c,e),distance(c,a,b),distance(e,a,b))
    return hypot(delta,yy-y)-(d+dd)/2

def main():
    bars=read('Straight_bars')
    groups=defaultdict(list)
    for b in bars:
        groups[b['beam']].append(((float(b['x_left']),float(b['z_left'])),(float(b['x_right']),float(b['z_right'])),float(b['y']),float(b['db'])))
    need(len(groups)==100 and len(bars)==2448,'incomplete proposed schedule')
    count=0
    closest=1e6
    owning=None
    records=[]
    for i,(k,items) in enumerate(groups.items()):
        clearance=min(gap(a,b) for a,b in combinations(items,2))
        need(clearance+1e-6>=max(25,items[0][3]),k)
        records.append(dict(beam=k,bars=len(items),diameter=items[0][3],minimum_clear=clearance,scope="straight longitudinal diagonal steel"))
        for k2,others in list(groups.items())[:i]:
            # Lower bound via AABB of each bundle. Exact line distances for all close pairs.
            x0=min(a[0] for a,b,y,d in items)
            x1=max(b[0] for a,b,y,d in items)
            z0=min(min(a[1],b[1]) for a,b,y,d in items)
            z1=max(max(a[1],b[1]) for a,b,y,d in items)
            y0=min(y for a,b,y,d in items)
            y1=max(y for a,b,y,d in items)
            bounds=[(x0,x1),(y0,y1),(z0,z1)]
            xs=[x for a,b,y,d in others for x in (a[0],b[0])]
            zs=[z for a,b,y,d in others for z in (a[1],b[1])]
            ys=[y for a,b,y,d in others]
            dist=sqrt(sum(max(0,lo-max(v),min(v)-hi)**2 for (lo,hi),v in zip(bounds,[xs,ys,zs])))-32
            if dist<closest:
                clear=min(gap(a,b) for a in items for b in others)
                if clear<closest:
                    closest=clear
                    owning=k+' / '+k2
            count+=1
    need(count==4950 and closest>=32,'overlap between members')
    write('Clearance_audit',records)
    print('Between headers',owning,closest,'minimum within header',min(r["minimum_clear"] for r in records))
    # Equal areas in the two curtains. Use 20 interrupted grid spaces horizontally, 23 vertically.
    # The phase of the actual trim grid must be confirmed before fabrication.
    A=pi*20**2/4
    trim=[]
    for w in read('Pier_masks'):
        axis,_,extent=w['pier'].split('_')
        if not axis.startswith("X"):
            continue
        add=20*A
        zone=float(w['zone'])
        ratio=float(w['boundary_pct'])+100*add/(zone*600)
        trim.append(dict(pier=w['pier'],jambs=2 if extent=='X10-14' else 1,floor=w['floor'],
            vertical_area_each_jamb_both_faces=add,vertical_extra_each_face="10D20",horizontal_area_each_edge_both_faces=23*A,
            horizontal_extra_each_face="12D20",horizontal_embed_past_edge_mm=720,existing_pct=w['boundary_pct'],
            all_additional_verticals_in_zone_pct=ratio,conditional_over6=ratio>6,
            release="HOLD. Confirm interruption grid, existing trim, edge distribution and sill."))
    need(sum(q['jambs'] for q in trim)==200,'jamb coverage')
    write('Opening_trim',trim)
    print('Conditional over 6% if all additional verticals in boundary',sum(r['conditional_over6'] for r in trim),max(r['all_additional_verticals_in_zone_pct'] for r in trim))

if __name__=='__main__':
    main()
