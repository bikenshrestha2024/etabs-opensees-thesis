# M2 first-storey boundary reinforcement sensitivity

Run from the code root with the A480 case path adjusted to the local study. This uses the same paired wall actions and hoop checks as the anchored replay. The existing 1200 × 600 mm end zones and web bars remain fixed. Two extra D25 bars per end bring the boundary steel ratio to 1.909%. The computed boundary resistance rises from 17005.78 to 17317.00 kN against 17016.45 kN. Both major and minor interaction ratios were below unity at 0.924897 and 0.467469. Minimum computed clear spacing along the end was 51.05 mm. Recheck intersections, full axial envelope and transverse restraint before use. This local calculation leaves the registered cages unchanged.

```python
from collections import defaultdict
from components.nbc105 import anchored_review as h
from components.nbc105.size480_detail import wall_actions, curves
from pathlib import Path
root=Path('../outputs/A480').resolve()
review=max(root.glob('Linear_review/20*/Review.html')).parent
case,fresh,a,*_=h.b.extract(root,review,'M2')
h.source(case,'M2')
tables=defaultdict(list)
h.core('M2',fresh,a,tables)
walls=wall_actions(fresh,a)
for saved in tables['WallCages']:
    if saved['use']<=1: continue
    row=saved.copy()
    assert (row['zone_mm'],row['count'],row['db'],row['nx'],row['ny'])==(1200,26,25,12,3)
    w,n,m=next(action for action in walls if action[0]['pier']==row['pier'])
    area=h.rc.bar_area(25)
    row.update(count=28,nx=13,total_mm2=row['total_mm2']+4*area,
               ratio=28*area/(600*1200),web_pitch=row['web_mean_mm'],
               end_capacity_kN=(.4*45*(600*1200-28*area)+.67*500*28*area)/1000)
    _,minor=curves(1200,25,13,3,row['web_db'],row['web_cells'])
    row['minor']=max(h.rc.use(w["M_out_of_plane_kNm"],h.rc.moment_capacity(minor,[min(n),max(n)])))
    # Retain the earlier horizontal steel demand as a lower bound.
    shear=h.D.rc_wall_shear_design(thickness_mm=600,wall_length_mm=6000,fck_mpa=45,fy_mpa=500,
            vertical_ratio=row["total_mm2"]/(600*6000),horizontal_spacing_mm=100.,
            factored_shear_kn=w["V_kN"],rectangular=True)
    row['horizontal_needed_mm2_m']=max(row['horizontal_needed_mm2_m'],10*shear['required_horizontal_mm2'])
    h.cages.recheck([dict(layout='M2',wall=walls)],[row])
    print(row['pier'],row['use'],row['major'],row['minor'],row['ratio'],row['clear_mm'],row['end_capacity_kN'])
```
