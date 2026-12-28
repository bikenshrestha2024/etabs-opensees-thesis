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
    assert len(d.lanes((c,),40,25,900))>=(7 if c.name=='D' else 8)
a=d.Face(8,40,8,0)
b=d.Face(8,40,6,0)
assert d.depth(a)==989 and d.depth(b)==969
assert d.strength(a,a,900)>d.strength(a,b,900)>d.strength(b,b,900)
assert abs(d.strength(a,a,900)-float(rc.moment_capacity(rc.beam_curve(900,1050,rc.Face(8,40,1),rc.Face(8,40,1),41,45,550),0)))<1.e-7
print("PASS projected lane availability, bar count, steel ratio, symmetry, depth and independent Fe550 section comparison")

if '--integration' in sys.argv:
    import json
    import numpy as np
    from recheck import beams,columns,demands,rd
    from forces import geometry
    def synthetic(layout):
        import forces as current
        filename='OpenSees_Complete_Model_Data_V118.json'
        model=json.loads((d.root.parent/'Cases'/layout/filename).read_bytes())
        geometry(model,layout)
        return model
    p=synthetic('M0')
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
    for i in (1,3,5):
        q=synthetic(f'M{i}')
        indices={k:k for k,f in enumerate(q['frames'])if f['category']=='BRACE'}
        a.pulls.update(rd.brace_pulls(q,indices))
    data=demands(p,a,m)
    from run import pick_lines as route
    picks=route(data)
    b=beams(p,a,m,data,picks)
    c,j=columns(p,a,m,b)
    assert len(b)==sum(len(x['zone'])for x in data) and len(c)==450 and len(j)==900
    assert all(not r['reason'] for r in c)
    assert all(r['width_mm'] in range(650,1101,50)for r in b)
    assert abs(rc.torsion_moment(17,900,1050)-17*(1+1050/900)/1.7)<1.e-9
    from run import confinement
    import tempfile
    with tempfile.TemporaryDirectory(dir=d.root) as test_dir:
        # Exercise downstream audit and route logic on synthetic forces.
        # The mock model and records exist only in this temporary directory.
        from forces import save
        from unittest.mock import patch
        import verify
        t=Path(test_dir)
        write=t/'Synthetic'
        write.mkdir()
        case=t/'Cases/M0'
        case.mkdir(parents=True)
        (case/'OpenSees_Complete_Model_Data_V118.json').write_text(json.dumps(p),encoding='utf8')
        (write/'Demand.json').write_text(json.dumps(data),encoding='utf8')
        (write/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j])),encoding='utf8')
        save(write/'Sources.csv',[dict(layout='M0',folders=49,groups=41,config_sha256='test',model_sha256='test',quarter_sha256='test')])
        confinement(write,b,c)
        with patch.object(verify,'receipt',return_value='test'),patch.object(verify,'sha',return_value='test'):
            import contextlib,io
            with contextlib.redirect_stdout(io.StringIO()):
                verify.verify(t/'Cases',write)
        assert (write/'ColumnConfinement.csv').is_file() and (write/'WallEnds.csv').is_file()
        import audit
        zones={(r['beam'],r['zone']):r for r in audit.read(write,'Beams')}
        checks=[r for q in data if 'apex'in q for r in audit.sweep(q,zones)]
        assert len(checks)==56*3*len(audit.PULLS)
        assert all(r['both_MPa']>=r['local_MPa'] for r in checks)
        assert all(r['mechanism_use']<=1. for r in checks if r['variant']=='nominal_30')
        tension=dict(N_kN=-31000.,My_kNm=660,Mz_kNm=500,column='demo',storey=2,case='synthetic',bending_use=2,reason='synthetic')
        trial=audit.tension_bound(tension)
        assert not trial['over_one_axis_bound'] and trial['over_project_linear_bound']
        assert trial['lower_square_side_one_axis_mm']<1300<trial['lower_square_side_linear_mm']
        for v in zones.values():
            for alt in (False,True):
                s=audit.section_screen(v,alt)
                assert (s['b_required_at_current_d_mm']>float(v['width_mm']))==s['over_4_MPa']
        assert audit.tension_bound(tension|dict(N_kN=-32500.))['over_one_axis_bound']
        assert audit.tension_bound(tension|dict(N_kN=100.)) is None


        import direct,redetail,test_stagger
        with patch.object(direct,'route',redetail.router(write)):
            detail=route(data)
        assert len(detail)==750 and all(detail.values())
        bb=beams(p,a,m,data,detail)
        cc,jj=columns(p,a,m,bb)
        (write/'Recheck.json').write_text(json.dumps(rd._clean([bb,cc,jj])),encoding='utf8')
        with patch.object(verify,'receipt',return_value='test'),patch.object(verify,'sha',return_value='test'):
            with contextlib.redirect_stdout(io.StringIO()):
                verify.verify(t/'Cases',write)
        test_stagger.clearances(write)
        import by_layout
        rows=audit.read(write,'Beams')
        cols=audit.read(write,'Columns')
        book=dict(beam=rows,column=cols)
        for row,raw in zip(rows,bb,strict=True):
            if 'apex_node' in raw:row['apex_node']=raw['apex_node']
        results=dict(beam_V_kN=np.array([[float(r['analysis_kN'])for r in rows]]),
                     beam_T_kNm=np.array([[float(r['T_kNm'])for r in rows]]),
                     beam_flexure=np.array([[float(r['flexure'])for r in rows]]),
                     column_PM=np.array([[float(r['bending_use'])for r in cols]]))
        with patch.object(rd,'brace_pulls',return_value=a.pulls):
            by_layout.per_layout(book,'synthetic',p,a,m,write,results)
        by_layout.finish(book,write)
        assert book['individual'][0]['apexes']==56
        audit.close(book['individual'][0]['shear_MPa'],max(float(x['tau_MPa'])for x in rows))
        assert all(float(r['gap_mm'])>=25 for r in audit.read(write,'DepthTransition'))
    assert {r['depth_mm'] for r in b}=={1050,1150}
    assert len(a.pulls)==56
    for r in b:
        v=1.05*max(r['V_analysis_kN'],r['V_capacity_kN'],r.get('V_brace_pull_kN',0))
        tau=(v+1600*r['T_kNm']/r['width_mm'])*1000/(r['width_mm']*min(r['top_effective_mm'],r['bottom_effective_mm']))
        assert abs(tau-r['hoops']['stress_MPa'])<1.e-8
        assert r['reason']==('SECTION_TOO_SMALL_FOR_SHEAR' if tau>4. else '')
    print('PASS synthetic action regression on all 3300 beam segments, 450 columns and 900 joint directions. No design results written.')
