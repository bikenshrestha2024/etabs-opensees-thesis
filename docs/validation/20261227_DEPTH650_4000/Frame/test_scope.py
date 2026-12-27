"""Member scope invariants. Reject old receiver and host rows before design."""
import forces as f
from types import SimpleNamespace
assert f.LAYOUTS==tuple('M'+str(i)for i in range(7))
assert list(f.BRACES.values())==[0,20,0,56,36,112,72]
assert list(f.HOSTS.values())==[0,0,20,0,20,0,40]
cfg=dict(member_scope=dict(study="Depth650_4000",layout="M2",hardware_mass=False),
         outrigger_layout=dict(variant="M2",damped=True))
f.scope(cfg,"M2")
for fake in ({**cfg,"member_scope":dict(cfg["member_scope"],study="STALE")},{**cfg,"connection_weights":{}},{**cfg,"member_scope":dict(cfg["member_scope"],hardware_mass=True)},
             {**cfg,"outrigger_layout":dict(cfg["outrigger_layout"],damped=False)}):
    try:f.scope(fake,"M2")
    except AssertionError:pass
    else:raise RuntimeError("stale connection or FVD branch was accepted")
a={"frames":[{"object":str(i)}for i in range(5)]}
f.checked_places(a,{0:0,1:1,3:2},["2","4"])
for invalid in ({0:0,1:1,2:2,3:3},{0:0,1:1},{0:1,1:1,3:2}):
    try:f.checked_places(a,invalid,["2","4"])
    except AssertionError:pass
    else:raise RuntimeError("stale elastic output or duplicate rows were accepted")
print("PASS seven layouts, no fittings, host omission and force identities")

if '--assembled' in f.sys.argv:
    study=f.Path(__file__).resolve().parent.parent/'Cases'
    geometry=f.inputs(study,f.LAYOUTS)
    assert len(geometry)==7
    for j,r in enumerate(geometry):
        case=study/r['layout']
        config=f.json.loads((case/'OpenSees_Complete_Model_Config_V118.json').read_bytes())
        plan=config['outrigger_layout']
        assert plan['storeys']==([13] if j else []) and plan['cap']==(j>=5)
        assert plan['belt']==(j>=3) and plan['belt_storeys']==([13]if j>=3 else [])
        core=config['core_trial']
        assert core['wall_plate_mm']==36 and core['steel_round_mm']==[406.4,20.]
        assert core['resize']['slab_m']==.14 and core['columns_mm']==[1300,1300]
        assert config['roof_trial']['roof_live_kPa']==1.5
        assert core['wall_line_lengths_m']==dict(X=[12.,12.],Y=[6.,6.,6.])
    # No write to case data. Exercise stale stiffness/geometry rejection before design.
    data=f.json.loads((study/'M0'/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
    test=next(m for m in data['frames']if m['category']=='BEAM')
    for target,key,fake in [(test,'physical_width_m',.8),(test,'physical_depth_m',1.),
                            (test['properties'],'A',.8*1.05),(test['properties'],'Iy',.8*1.05**3/12)]:
        real=target[key]
        target[key]=fake
        try:f.geometry(data,'M0')
        except AssertionError:pass
        else:raise RuntimeError('Accepted old section')
        finally:target[key]=real
    print('PASS seven fresh model identities, sections, belts, cap, roof and stale-section rejection')
