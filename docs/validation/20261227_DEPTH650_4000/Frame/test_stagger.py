"""Independent clearance and shifted-depth regression for unequal beam joints."""
import json
from collections import defaultdict
from itertools import product
from run import HERE, f
from audit import read,close
from levels import LEVELS,H
import direct,design,stagger
from math import hypot,pi,isclose

def clearances(folder):
    zones={(r['beam'],r['zone']):r for r in read(folder,'Beams')}
    seen=defaultdict(list)
    demands=json.loads((folder/'Demand.json').read_bytes())
    for q in demands:
        for i in (0,1):
            r=zones[q['beam'],direct.S[i]]
            seen[q['nodes'][i]].append((q['axis'],r))
    report=[]
    for node,items in seen.items():
        dims={int(r['depth_mm']) for axis,r in items}
        if len(dims)<2:continue
        assert dims=={1050,1150}
        for side in ('top','bottom'):
            ranges={0:[],1:[]}
            for axis,r in items:
                D=int(r['depth_mm'])
                low=41+float(r['inward_mm'])
                db=float(r[side+'_diameter_mm'])
                pitch=db+max(25,db)+float(r[side+'_extra_gap_mm'])
                assert low-float(r['tie_mm'])>=25
                for j in range(1+int(float(r[side+'_inner'])>0)):
                    x=low+j*pitch
                    lo=x if side=='top' else D-x-db
                    ranges[axis].append((lo,lo+db,r['beam']))
            gap,a,b=min((max(u-y,x-v),a,b)for x,y,a in ranges[0]for u,v,b in ranges[1])
            report.append(dict(node=node,level=r['storey'],side=side,beam_x=a,beam_y=b,gap_mm=gap,below25=gap<25))
    assert len(report)==56
    saved=read(folder,'Crossings')+read(folder,'WallCrossings')
    for r in report:
        check,=[s for s in saved if int(s['node'])==r['node'] and s['face']==r['side']]
        close(check['gap_mm'],r['gap_mm'])
    f.save(folder/'DepthTransition.csv',report)
    print(folder, 'minimum gap',min(r['gap_mm']for r in report), 'below 25 mm',sum(r['below25']for r in report))

if __name__=='__main__':
    import sys
    assert LEVELS[13]==51.8 and LEVELS[25]==99.6
    assert all(abs((LEVELS[i]-LEVELS[i-1])*1000-H(i))<1e-6 for i in range(1,26))
    assert isclose(.7*345e3*pi*.3864*.02*3.8/hypot(3,3.8),4601.91840558301)
    for delta,layer in product((0,-4),(0,1)):
        for j,k in product((0,1),repeat=2):
            first=delta+j*(130-delta if not layer else 80)
            second=65+k*(130 if not layer else 80)
            d=abs(first-second if not layer else (1150-first)-(1050-second))
            assert d-40>=25
    print('PASS independent 3.80 m imbalance and four-layer projected crossings')
    for folder in sys.argv[1:]:clearances(HERE/folder)
