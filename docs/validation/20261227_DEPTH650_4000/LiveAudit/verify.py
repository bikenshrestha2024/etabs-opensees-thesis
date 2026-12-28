"""Static records only. No solver, response files, logs or progress files."""
import csv
import hashlib
import json
import math
from pathlib import Path
import runpy

if not __debug__:
    raise RuntimeError('Checks require Python assertions')
D=Path(__file__).resolve().parent
ROOT=D.parent
OLD=ROOT/'WallAudit'
INPUTS={'M0':'4aef5f4faa8afe5664ddbd7082bca8432871a28463b4f4be56f2b5390fdc3cba',
        'M1':'be346c2b307ba7a09c5ff5504ae5a7b77965c5db47506bd564823a81e6b10ba2'}
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def records(p):
    with p.open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def check(name,prior,bars0,installed0):
    case=ROOT/'Cases'/name
    candidates=case/'07_NONLINEAR_TIME_HISTORY'/'DAMPED_OUTRIGGER'
    folder,=[f.parent for f in candidates.glob(name+'_Loma-Prieta_XY_ULS_*/Inputs.json') if sha(f)==INPUTS[name]]
    base=folder/'NONLINEAR_RC'
    xy=base/'XY'
    binding=read(folder/'Inputs.json')
    config=read(folder/'Nonlinear_RC_Config.json')
    plan=binding['plan']
    assert plan['peak_window'] and plan['peak_part']==1 and plan['event']==config['pair_id']=='Loma Prieta'
    assert plan['orientation']=='XY' and config['orientations']==['XY'] and config['limit_state']=='ULS'
    assert plan['start_s']==config['record_start_s']==4.355 and plan['duration_s']==config['duration_s']==5.5
    assert plan['dt_s']==config['dt_s']==.0025 and plan['reinforcement']=='DESIGNED' and config['all_members_nonlinear']
    assert plan['wall_boundaries']=='ALL_ENDS' and plan['beam_core']==plan['column_core']=='CONFINED'
    assert plan['coupling_beams']=='HINGE' and plan['braces']=='BUCKLING' and not binding['devices']
    orig=[v for v in records(ROOT/'Build/LinkedPairs.csv') if v['event']==plan['event'] and v['layout']==name]
    assert [(v['axis'],int(v['samples'])) for v in orig]==[('A',7996),('B',7997)]
    for v,w in zip(orig,binding['records'],strict=True):
        assert v['axis']==w['component'] and v['source_sha256']==w['source_sha256']
        assert w['dt']==.005 and math.isclose((int(v['samples'])-1)*.005,w['duration'])
    model=sha(case/prior['MODEL'])
    cfg=sha(case/prior['CONFIG'])
    assert model==binding['model_sha256']==(ROOT/'Done'/name).read_text().strip()==sha(base/'isolated_model'/prior['MODEL'])
    assert cfg==binding['config_sha256']==sha(base/'isolated_model'/prior['CONFIG'])
    raw=read(case/prior['MODEL'])
    bars=read(folder/'Reinforcement_Design.json')
    installed=read(xy/'Designed_Reinforcement_In_Model.json')
    assert bars['model_sha256']==model==config['expected_model_sha256'] and binding['layout']==name
    assert all(v['model_sha256']==model for v in orig)
    assert bars['config_sha256']==cfg==raw['config_sha256'] and bars['steel_fy_MPa']==550
    assert installed['design_sha256']==config['expected_reinforcement_sha256']==sha(folder/'Reinforcement_Design.json')
    assert sha(xy/'Designed_Reinforcement_In_Model.json')==sha(base/'isolated_model/Designed_Reinforcement_In_Model.json')
    for source,digest in bars['mapped_from'].items():
        assert sha(ROOT/source)==digest
    for group in ('beams','columns','walls','coupling_beams','joints'):
        assert bars[group]==bars0[group]
    normalize=lambda item:{k:v for k,v in item.items()if k!='design_sha256'}
    assert normalize(installed)==normalize(installed0)
    prior['frames'](bars,installed,raw)
    _,owners,openings,indices,ends=prior['geometry'](raw,bars)
    zones=read(folder/'Wall_Boundary_Zones.json')
    assert zones['model_sha256']==model and config['expected_boundary_sha256']==sha(folder/'Wall_Boundary_Zones.json')
    assert {v['id']:set(v['source_shell_indices'])for v in zones['pier_coverage']}=={k:set(v)for k,v in owners.items()}
    assert {v['shell_index']for v in zones['panels']}==ends
    mapping=read(xy/'Research_Material_Assignment_V161.json')['wall_boundary_mapping']
    assert mapping['manifest_sha256']==config['expected_boundary_sha256']
    assert set(map(int,mapping['mapped_panels']))==ends
    assert all(v['regions']==['BOUNDARY']*5 for v in mapping['mapped_panels'].values())
    assert {int(i):v for i,v in installed['wall_plate_m_by_shell'].items()}==dict.fromkeys(indices,.036)
    for i in indices:
        tag=installed['wall_panels_by_shell'][str(i)][int(i in ends)]
        assert installed['wall_edge_panels_by_shell'][str(i)]==[tag,tag]
    native=read(xy/'Nonlinear_Member_Inventory.json')
    groups={q['category']:q['types'] for q in native['members']}
    assert groups['WALL']=={'E_SFI_MVLEM3d':3200} and native['other_elements']['ASDShellQ4']==3200
    assert groups['COUPLING BEAM']=={'ZeroLength':100} and not native['problems']
    target=read(xy/'Wall_Coupling_Targets.json')
    assert {i for i,t,pts in target['walls']}==set(indices)
    for i,tag,pts in target['walls']:
        coords=raw['shells'][i]['nodes']
        assert pts==[coords[0],coords[1],coords[3],coords[2]]
    assert set(target['hinges'])==set(openings.values())
    assert sha(folder/'Coupling_Beam_Strength.json')==config['coupling_beam_demand_sha256']
    demand={v['object']:v['vu_kN'] for v in read(folder/'Coupling_Beam_Strength.json')['lintels']}
    for row in bars['coupling_beams']:
        n,dia=row['diagonal_bars']
        v=1.74*n*math.pi*dia**2/4*.550*math.sin(math.radians(row['diagonal_angle_deg']))
        assert math.isclose(demand[openings[row['beam']]],v)
    braces=read(xy/'Buckling_Braces.json')['braces']
    assert len(braces)==(20 if name=='M1' else 0)
    assert {v['source']for v in braces}=={v['brace']for v in bars['braces']}
    assert groups['STEEL BRACE']==({'ForceBeamColumn3d':20} if braces else {})
    for v in braces:
        assert v['round'] and not v['ribs_m'] and v['width_m']==.4064 and v['wall_m']==.020
        assert math.isclose(v['length_m'],math.hypot(3,3.8)) and len(v['elements'])==4
    return dict(layout=name,static_source_checks=len(bars['mapped_from']),bars_match_prior=True,
        rc_segments=len(installed['frame_section']),hinges=len(openings),pier_storeys=len(owners),
        concrete_panels=len(indices),P36_panels=len(indices),confined_panels=len(ends),
        web_panels=len(indices)-len(ends),braces=len(braces),model_sha256=model,config_sha256=cfg,
        design_sha256=installed['design_sha256'],boundaries_sha256=mapping['manifest_sha256'],
        installation_sha256=sha(xy/'Designed_Reinforcement_In_Model.json'),inputs_sha256=INPUTS[name])


if __name__=='__main__':
    for item in records(OLD/'SHA256.csv'):
        assert item['sha256']==sha(OLD/item['file'])
    prior=runpy.run_path(str(OLD/'audit.py'))
    reference=ROOT/'Smoke'/prior['RUNS']['M0']
    evidence={r['file']:r['sha256']for r in records(OLD/'Artifacts.csv')}
    files=[reference/'Reinforcement_Design.json',reference/'NONLINEAR_RC/XY/Designed_Reinforcement_In_Model.json']
    for f in files:
        assert sha(f)==evidence[f.relative_to(ROOT).as_posix()]
    results=[check(name,prior,*map(read,files)) for name in INPUTS]
    with (D/'Installed.csv').open('w',encoding='utf8',newline='')as f:
        writer=csv.DictWriter(f,list(results[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)
    print('M0 and M1 fixed installation and input records verified. No response checks.')
