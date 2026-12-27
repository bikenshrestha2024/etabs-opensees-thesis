"""Overlay the unchanged U700 end hardware on the two alternate frames."""
from pathlib import Path
import math
import csv
import sys
from trial import END, HEAD, TOE, RADIUS, G, S, L, W, CENTRE, geometry, read

def probe(w,h,col,role):
    # Preserve the 70 mm external sleeve and 150 mm column head projection.
    # The wall and its two offsets do not move. Side girder axes stay fixed.
    column=role=='Column'
    toe=col/2+TOE-600 if column else 420.
    head=col/2+HEAD-600 if column else 750.
    foot=(toe+RADIUS*S+80)/G
    upper=max((h+RADIUS*G+80)/S,(head+RADIUS*S)/G)
    nominal=(h+RADIUS*G+80)/S
    spare=(L-foot-upper)*.375-END
    if col==1200 and h==1000:
        ref=geometry(600,toe-600,head-600)
        assert math.isclose(spare,ref['middle_margin_mm'])
    return dict(b_mm=w,h_mm=h,c_mm=col,at=role,
        side_clear_mm=CENTRE-W/2-w/2,soffit_clear_mm=1050-h,
        nominal_return_mm=nominal*G-RADIUS*S-head,extra_setback_mm=upper-nominal,
        mid_margin_mm=spare,shorten_each_end_at_least_mm=max(0,-spare),
        shift_side_girder_each_mm=max(0,(w-700)/2),drop_crosshead_mm=max(0,h-1000),
        RC_weight_change_kN=24.992618*((3750-1250*(col-1200)/2000)*w*h/1e6-3750*.7+450*3.8*((col/1000)**2-1.2**2)),
        disposition='GEOMETRY_ONLY' if w==700 and h==1000 else 'REJECT_UNCHANGED_HARDWARE')

if __name__=='__main__':
    p=Path(sys.argv[1])
    grid=[(700,1000,1200)]+[tuple(int(r[k]) for k in ('beam_width_mm','beam_depth_mm','column_mm')) for r in read(p)]
    result=[probe(*sizes,role) for sizes in grid for role in ('Column','Wall')]
    with Path(__file__).with_name('Alternatives.csv').open('w',encoding='utf8',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=result[0],lineterminator='\n')
        w.writeheader()
        w.writerows(result)
