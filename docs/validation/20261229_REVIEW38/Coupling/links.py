"""Individual link requirement and open congestion screens for the Fe500 option."""
import csv,sys,math
from pathlib import Path
folder=Path(sys.argv[1])
with (folder/'Bands.csv').open()as f:bands=list(csv.DictReader(f))
summary=[]
for s in bands:
    if s['cage']!='Fe500 sensitivity':continue
    b,h=float(s['width_mm']),float(s['height_mm'])
    d=float(s['db_mm'])
    pitch,link,cover=30.,12.,40.
    # One square link per adjacent pair of two-bar rows. Assume cover around each group.
    core=b*h
    gross=(b+2*cover)*(h+2*cover)
    least=min(b/4,8*d,100)
    area=max(.18*(gross/core-1),.05)*pitch*b*45/500
    capacity=math.pi*link**2/4
    summary.append(dict(low=s['low'],high=s['high'],link_mm=link,outer_side_mm=b,overlap_per_station=int(s['n_each'])//2-1,
        pitch_mm=pitch,limit_mm=least,Ash_mm2=area,provided_mm2=capacity,area_ratio=area/capacity,
        single_clear_mm=pitch-link,staggered_overlap_clear_mm=pitch/2-link,
        status='HOLD - neighbouring square hoops cannot share coincident legs. Verify a buildable alternative.'))
with (folder/'Links.csv').open('x',newline='',encoding='utf8')as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n');w.writeheader();w.writerows(summary)
