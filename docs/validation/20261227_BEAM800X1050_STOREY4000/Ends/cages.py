"""Check transverse receiver diaphragm perforations against supplied bar centres.
A straight bar is assumed for the full 400 mm crossing. This does not allow
for tapering, dowel splices, threaded connectors, doglegs, ties or bends.
"""
from bearing import *
import math
def evaluate():
    source=BASE/'Frame'/'CandidateCoordinates.csv'
    groups=defaultdict(list)
    for r in read(source):
        groups[r['cage']].append(tuple(float(r[k])for k in ('x_mm','y_mm','diameter_mm')))
    assert {k:len(v)for k,v in groups.items()}==dict(A=20,B=28,C=48,D=56)
    rows=[]
    for label,pts in groups.items():
        coords=np.array(pts)
        for bore in (52,60,68,76):
            r=bore/2.
            bars=coords[:,:2]
            edge=650.-np.abs(bars).max()-r
            centre=np.linalg.norm(np.maximum(abs(bars)-170.,0.),axis=1).min()-r
            gap=min(np.linalg.norm(v-w)for v,w in combinations(bars,2))-bore
            clearance=(bore-coords[:,2].max())/2.
            area=1300**2-340**2-len(pts)*pi*r**2
            inertia=1300**4/12.-340**4/12.-pi*(r**4/4.*len(pts)+r**2*np.sum(bars**2,axis=0))
            assert np.allclose(bars.sum(axis=0),0)and np.isclose(np.prod(bars,axis=1).sum(),0)
            modulus=inertia.min()/650.
            # Remaining strip lower bound at any cut. Charge full hole width
            # whenever cut passes hole, and entire square for cuts within it.
            strips=[]
            for xx in bars.T:
                cuts=np.unique(np.r_[xx+r,xx-r,-170.,170.])
                for c in cuts:
                    strips.append(1300.-340.*(abs(c)<=170.)-bore*np.count_nonzero(abs(xx-c)<=r))
            width=min(strips)
            lo,hi=(MID-.2)*1000,(MID+.2)*1000
            pitch=60 if label=='D'else 75
            rows.append(dict(cage=label,bars=len(pts),diameter_max_mm=coords[:,2].max(),bore_mm=bore,
                min_radial_play_mm=clearance,outer_ligament_mm=edge,
                concrete_opening_ligament_mm=centre,min_hole_ligament_mm=gap,
                min_strip_lower_bound_mm=width,net_area_mm2=area,net_Z_mm3=modulus,
                crossing_mm=hi-lo,bottom_mm=lo,top_mm=hi,link_pitch_mm=pitch,
                link_planes_excluded_at_least=math.ceil((hi-lo)/pitch)-1,
                assumed_648_strip_ok=width>=648.,straight_bars_pass=min(clearance,edge,gap,centre)>0,
                source_sha256=sha(source),closed=False,
                exception='400 mm diaphragm interrupts prescribed transverse hoops. Need tested alternative confinement.'))
    save('Perforations',rows)
    for r in rows:
        if r['bore_mm']==52:print(r['cage'],*[r[k]for k in ('min_radial_play_mm','outer_ligament_mm','concrete_opening_ligament_mm','min_hole_ligament_mm','min_strip_lower_bound_mm','link_planes_excluded_at_least')])
    return {r['cage']:r for r in rows if r['bore_mm']==52}
if __name__=='__main__':
    evaluate()
