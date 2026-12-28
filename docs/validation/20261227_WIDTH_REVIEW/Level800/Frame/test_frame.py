"""Deterministic checks of geometry and steel strength. No solved actions required."""
import sys
from pathlib import Path
_repo=Path.cwd()
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    _repo=Path(__file__).resolve().parents[3]/'kobe-y-drift-nltha-speed'
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    raise RuntimeError('Run from the project repository root')
sys.path.insert(0,str(_repo))
import design as d
from components.nbc105 import rc_section_design as rc
assert __debug__
for c in d.CAGES:
    g=d.points(c)
    assert len(g)==c.count and abs(sum(rc.bar_area(db) for x,y,db in g)-c.area)<1.e-6
    assert {(x,y,r) for x,y,r in g}=={(y,x,r) for x,y,r in g}=={(-x,y,r) for x,y,r in g}
    assert .01<=c.area/1300**2<=.04
    assert len(d.lanes((c,),40,25))>=(7 if c.name=='D' else 8)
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
    from direct import route
    picks=route(data)
    b=beams(p,a,m,data,picks)
    c,j=columns(p,a,m,b)
    assert len(b)==1786 and len(c)==450 and len(j)==900
    assert all(not r['reason'] for r in c)
    assert all(r['width_mm']==800 for r in b)
    assert abs(rc.torsion_moment(17,800,1000)-17*(1+1000/800)/1.7)<1.e-9
    for r in b:
        v=1.05*max(r['V_analysis_kN'],r['V_capacity_kN'],r.get('V_brace_pull_kN',0))
        tau=(v+1.6*r['T_kNm']/.80)*1000/(800*min(r['top_effective_mm'],r['bottom_effective_mm']))
        assert abs(tau-r['hoops']['stress_MPa'])<1.e-8
        assert r['reason']==('SECTION_TOO_SMALL_FOR_SHEAR' if tau>4. else '')
    print('PASS synthetic action regression on all 3300 beam segments, 450 columns and 900 joint directions. No design results written.')

if '--inputs' in sys.argv:
    from forces import receipt,sha
    import csv,json
    study=d.root.parent/'U800'
    with (study.parent/'Build/Weights.csv').open(encoding='utf-8-sig')as log:
        weights=list(csv.DictReader(log))
    assert [t['layout'] for t in weights]==['M'+str(i) for i in range(7)]
    for r in weights:
        name=r['layout']
        p=json.loads((study/name/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        receipt(study,name,p,r['model_sha256'])
        assert abs(p['total_downward_load_kN']-float(r['model_D_03L_kN']))<1.e-6
        for typ,count,size in [('BEAM',3300,(800/1000.,1.)),('COLUMN',450,(1.3,1.3))]:
            rows=[f for f in p['frames']if f['category']==typ]
            assert len(rows)==count and {(f['physical_width_m'],f['physical_depth_m'])for f in rows}=={size}
    print('PASS seven current model hashes, receiver mass and elevations, frame dimensions and total weight')
