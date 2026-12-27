"""Verify both internal and cross-face spacings independently of the selection path."""
from audit import read,HERE,close
import json
from floor12 import corner

def check(folder):
    data=json.loads((folder/'Demand.json').read_bytes())
    actual={(r['beam'],r['zone']):r for r in read(folder,'Beams')}
    by_node={}
    for q in data:
        for i in (0,1):
            if not corner(q,i):continue
            end=actual[q['beam'],('START','END')[i]]
            assert int(end['storey'])==12
            w=float(end['width_mm'])
            tie=float(end['tie_mm'])
            shift=float(end['inward_mm'])
            assert 41+shift-tie>=25
            assert shift==(-4 if q['axis']==0 else 53)
            node=q['nodes'][i]
            for side in ('top','bottom'):
                d=float(end[side+'_diameter_mm'])
                n,j=[int(end[side+k]) for k in ('_outer','_inner')]
                assert n>=j and n*d+(n-1)*max(d,25)<=w-82
                if q['axis']==0:assert d==32
                out=by_node.setdefault((node,side),[])
                y=41+shift
                out.append((y,y+d,q['axis']))
                if j:
                    inner=y+d+max(d,25)+float(end[side+'_extra_gap_mm'])
                    assert inner-y-d>=max(d,25)
                    out.append((inner,inner+d,q['axis']))
                    assert inner+d<float(end['depth_mm'])/2
    assert len(by_node)==8
    known=read(folder,'WallCrossings')
    for (node,side),layers in by_node.items():
        layers.sort()
        assert len(layers)>=2
        gap=min(y2-z1 for y1,z1,a in layers for y2,z2,b in layers if a!=b and y2>y1)
        assert gap>=25
        r,=[r for r in known if int(r['node'])==node and r['face']==side]
        close(gap,r['gap_mm'])
    return len(by_node)

if __name__=='__main__':
    print('Reconstructed',check(HERE/'Detail/AnnexB'),'orthogonal crossings on the selected schedule')
