"""Optimistic independent section screen at the controlling minimum-depth location.

This is a finite menu. It does not establish impossibility across other details.
"""
from functools import lru_cache
from itertools import product
import json, math
from audit import HERE,read,write,close
from beam_screen import capacity
from design import Face,depth

def mixed_upper(folder,critical,span,q,dmin):
    # Intersection of the 800 mm beam width with projected exclusion strips of
    # the through-column cages. End bars can use each gap independently.
    level=critical['storey']
    node=span['nodes'][1 if critical['zone']=='END' else 0]
    lanes=[r for r in read(folder,'Lanes') if int(r['node'])==node and span['beam'] in r['beams'].split()]
    assert len(lanes)==2 and lanes[0]['cages']==lanes[1]['cages']
    names=lanes[0]['cages'].split()
    xy='y_mm'if span['axis']==0 else'x_mm'
    rods={(float(r[xy]),float(r['diameter_mm']))for r in read(folder,'ColumnCoordinates')if r['cage'] in names}
    free=[(-365,365)]
    for x,d in sorted(rods):
        lo,hi=x-d/2-25,x+d/2+25
        free=[(u,v) for a,b in free for u,v in [(a,min(b,lo)),(max(a,hi),b)] if v>u]
    widths=[v-u for u,v in free]
    assert widths==[202.,130.,202.]
    diameters=(12,14,16,18,20,22,25,28,32,36,40)
    beta=.07
    # For each face, area-weighted centroid <= y_limit implies
    # sum(A) <= sum(A * (1 - beta * (y - y_limit))) for beta >= 0.
    # An inner layer contributes a nonpositive term, so dropping it is generous.
    y_limit=1050-dmin
    outer_edge=35
    inside=outer_edge+min(diameters)+25+min(diameters)/2
    assert 1-beta*(inside-y_limit)<=0
    @lru_cache(None)
    def score(remaining,previous=0):
        val=0.
        for d in diameters:
            width=d+(max(25,d,previous) if previous else 0)
            if width>remaining:continue
            val=max(val,math.pi*d*d/4*(1-beta*(outer_edge+d/2-y_limit))+score(remaining-width,d))
        return val
    area=sum(map(score,widths))
    # About the compression edge in pure bending, concrete compression is
    # adverse. Generously allow every steel bar to act at full design tension.
    # The near face can contribute at most area*y_limit, and the far face
    # at most area*(1050-41). All six side bars have a mean lever of 525 mm.
    matching=[r for r in read(folder,'Beams') if r['beam']==critical['beam'] and r['zone']==critical['zone']]
    row,=matching
    assert int(row['side_each'])==3 and float(row['side_mm'])==16
    upper=.87*550*(area*(1050-41+y_limit)+6*math.pi*8**2*525)/1e6
    return dict(beam=critical['beam'],zone=critical['zone'],floor=level,
        cages=lanes[0]['cages'],node=node,free_strip_mm=' '.join(map(str,widths)),
        accepted_diameters_mm=' '.join(map(str,diameters)),max_face_centroid_mm=y_limit,
        coefficient_per_mm=beta,steel_area_upper_per_face_mm2=area,moment_upper_kNm=upper,
        hog_demand_kNm=q['A'],sag_demand_kNm=q['B'],insufficient=upper<max(q['A'],q['B']))

def main():
    folder=HERE/'Common/AnnexB'
    critical=max(read(folder,'CriticalDepth'),key=lambda q:float(q['minimum_required_d_mm']))
    dmin=float(critical['minimum_required_d_mm'])
    beam,end=critical['beam'],critical['zone']
    span=next(q for q in json.loads((folder/'Demand.json').read_bytes()) if q['beam']==beam)
    q=span['zone'][end];other=span['zone']['START' if end=='END'else 'END']
    minimum=1.4*max(q['A']+other['B'],q['B']+other['A'])/span['L']+q['gravity']
    close((1.05*max(minimum,q['V'],q['pull'])+2*q['T'])/3.2,dmin)
    bound=mixed_upper(folder,critical,span,q,dmin)
    write(folder/'MixedCageLimit.csv',[bound])
    print(bound,flush=True)
    edge=25+10
    faces=[]
    for d in (16,20,25,28,32,36,40):
        pitch=d+max(25,d)
        fit=1+(800-2*edge-d)//pitch
        for out in range(2,fit+1):
            for more in range(0,out+1):
                f=Face(out+more,d,out,edge-41)
                if depth(f)>=dmin:faces.append(f)
    results=[]
    for grade in (45,50):
        # Do not filter out poorly detailed combinations. They provide a generous
        # search over equal-diameter layers on each face and unconstrained lanes.
        trials=[(max(q['A']/capacity(t,c,800,grade),q['B']/capacity(c,t,800,grade)),t,c)for t,c in product(faces,repeat=2)]
        ratio,t,c=min(trials,key=lambda item:item[0])
        results.append(dict(grade_MPa=grade,beam=beam,zone=end,floor=critical['storey'],minimum_required_d_mm=dmin,
              face_edge_allowance_mm=edge,largest_feasible_diameter_mm=max(f.diameter for f in faces),
              hog_demand_kNm=q['A'],sag_demand_kNm=q['B'],pairs=len(trials),meeting_flexure=sum(r<=1 for r,_,_ in trials),
              best_top_n=t.count,best_top_d_mm=t.diameter,best_bottom_n=c.count,best_bottom_d_mm=c.diameter,
              best_hog_kNm=capacity(t,c,800,grade),best_sag_kNm=capacity(c,t,800,grade),best_ratio=ratio))
        print(grade,beam,end,len(trials),ratio,flush=True)
    write(folder/'BeamCageLimit.csv',results)

if __name__=='__main__':main()
