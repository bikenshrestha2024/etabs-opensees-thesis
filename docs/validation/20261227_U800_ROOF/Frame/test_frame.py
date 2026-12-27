"""Deterministic checks of geometry and steel strength. No solved actions required."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import design as d
from components.nbc105 import rc_section_design as rc
assert __debug__
for c in d.CAGES:
    g=d.points(c)
    assert len(g)==c.count and abs(sum(rc.bar_area(db) for x,y,db in g)-c.area)<1.e-6
    assert {(x,y,r) for x,y,r in g}=={(y,x,r) for x,y,r in g}=={(-x,y,r) for x,y,r in g}
    assert .01<=c.area/1300**2<=.04
    assert len(d.lanes((c,),40,0))>=(7 if c.name=='D' else 8)
a=d.Face(8,40,8,0)
b=d.Face(8,40,6,0)
assert d.depth(a)==939 and d.depth(b)==919
assert d.strength(a,a)>d.strength(a,b)>d.strength(b,b)
assert abs(d.strength(a,a)-float(rc.moment_capacity(rc.beam_curve(800,1000,rc.Face(8,40,1),rc.Face(8,40,1),41,45,550),0)))<1.e-7
print("PASS projected lane availability, bar count, steel ratio, symmetry, depth and independent Fe550 section comparison")

if '--integration' in sys.argv:
    import json
    import numpy as np
    from recheck import beams,columns,demands,rd
    p=json.loads((d.root.parent/'U800/M0/OpenSees_Complete_Model_Data_V118.json').read_bytes())
    a=object.__new__(rd.Actions)
    a.names=['ULS_GRAVITY','ESM_ULS_SYNTHETIC']
    a.signed=[True,True]
    m={i:i for i in range(len(p['frames']))}
    a.frame_g=np.zeros((2,len(m),2,6))
    a.frame_e=np.zeros_like(a.frame_g)
    a.frame_e[1,:,:,4]=1150
    a.frame_g[:,:,:,2]=140
    for i,f in enumerate(p['frames']):
        if f['category']=='COLUMN':a.frame_g[:,i,:,0]=-4600
    a.shear_gravity=a.frame_g[0]
    a.pulls={}
    rd.MESH_SHEAR=rd.MESH_MOMENT=1.05
    rd.BUCKLED_SHARE=.30
    rd.FY=550.
    for i in range(1,7):
        q=json.loads((d.root.parent/f'U800/M{i}/OpenSees_Complete_Model_Data_V118.json').read_bytes())
        indices={k:k for k,f in enumerate(q['frames'])if f['category']=='BRACE'}
        a.pulls.update(rd.brace_pulls(q,indices))
    data=demands(p,a,m)
    picks=d.search(data)
    b=beams(p,a,m,data,picks)
    c,j=columns(p,a,m,b)
    assert len(b)==1786 and len(c)==450 and len(j)==900
    assert all(not r['reason'] for r in b+c)
    print('PASS synthetic action regression on all 3300 beam segments, 450 columns and 900 joint directions. No design results written.')
