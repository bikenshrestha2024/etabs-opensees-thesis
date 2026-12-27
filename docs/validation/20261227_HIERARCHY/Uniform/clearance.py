"""Plan clearance to the fixed core openings and nominal weight increments."""
from pathlib import Path
import csv,json,sys,math
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
study,dest=map(Path,sys.argv[1:])
def row(p,label,w):
    points=p['nodes']
    wall=[]
    for s in p['shells']:
        if s['category']=='SHEAR WALL':
            nodes=[points[str(i)] for i in s['nodes']]
            if max(n[1] for n in nodes)-min(n[1] for n in nodes)<1e-6:
                xs,ys,zs=zip(*nodes)
                wall.append((min(xs),max(xs),round(min(ys)),min(zs),max(zs)))
    openings=[]
    for level in range(25):
        z=3.8*level+1
        for y in (6,12):
            runs=sorted((lo,hi) for lo,hi,y0,zb,zt in wall if y==y0 and zb<z<zt)
            gaps=[(round(a,5),round(b,5)) for (_,a),(b,_) in zip(runs,runs[1:]) if b-a>1.e-5]
            assert gaps==[(8,10),(14,16)]
            openings.extend((level+1,lo,hi,y)for lo,hi in gaps)
    def clear():return [s['end_m']-s['start_m']-sum(x or 0 for x in s['half_width_m']) for s in rd.beam_zones(p)]
    initial=clear()
    dwc=0
    beams,columns=[],[]
    for r in p['frames']:
        if r['category'] not in ('BEAM','COLUMN'):continue
        (x,y,z),(u,v,t)=[points[str(i)] for i in r['nodes']]
        if r['category']=='BEAM':
            beams.append((round(z/3.8),min(x,u)-(w/2 if x==u else 0),max(x,u)+(w/2 if x==u else 0),
                          min(y,v)-(w/2 if y==v else 0),max(y,v)+(w/2 if y==v else 0)))
            gamma=r['properties']['weight']
        else:
            old=r['physical_width_m']
            side=old if y not in (0,18) else (1.25 if x in (0,24) else 1.40)
            dwc+=abs(t-z)*(side**2-old**2)*r['properties']['weight']
            r['physical_depth_m']=r['physical_width_m']=side
            columns.append((round(max(z,t)/3.8),x-side/2,x+side/2,y-side/2,y+side/2))
    final=clear()
    def gap(rectangles):
        return min(math.hypot(max(a-hi,lo-b,0),max(c-y-.3,y-.3-d,0))
                   for level,lo,hi,y in openings for k,a,b,c,d in rectangles if level==k)
    return dict(layout=label,width_mm=round(w*1000),openings=len(openings),beam_plan_gap_m=round(gap(beams),5),
                column_plan_gap_m=round(gap(columns),5),min_clear_span_m=min(final),beam_clear_total_m=round(sum(final),3),
                preliminary_beam_delta_kN=round(gamma*(sum(final)*w-sum(initial)*.55),3),
                preliminary_column_delta_kN=round(dwc,3))
data=[]
for i in range(7):
    label=f'M{i}'
    text=(study/label/'OpenSees_Complete_Model_Data_V118.json').read_bytes()
    for w in (.65,.85,.90):
        data.append(row(json.loads(text),label,w))
with (dest/'Clearance.csv').open('w',newline='',encoding='utf8') as f:
    out=csv.DictWriter(f,fieldnames=data[0]);out.writeheader();out.writerows(data)
