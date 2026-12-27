"""Reassemble from the corrected U800 sources. Clear structural dimension in metres.
Run from project root. New case directory only. Parent is never rewritten."""
import os
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
import sys,math,json,csv,shutil
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from components.model import outrigger_layout as L
from components.model.assembly import prepare_complete_export
from components.model.input_identity import geometry_sha256
from components.model.run_all_checks import study_site_values,FOLDER,SITE
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file as sha
from components.nbc105.clause_05_dynamic_characteristics import effective_wall_area_m2
from components.inputs.grouped_wall_aw import pier_wall_areas
from components.model.core_trial import node_derived_pier_layout
root=Path(__file__).resolve().parents[1]
H=4.0
heights=[3800 if i in (13,25) else 4000 for i in range(1,26)]
def level(i):return sum(heights[:i])/1000
def read(p): return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def moved(c):
    x,y,z=c
    i=round(z/3.8)
    assert min(abs(z-3.8*i),abs(z-3.8*i+1.5))<1e-6,c
    return [x,y,round(level(i)-(1.5 if z<3.8*i-.5 else 0),6)]
def build(name,sub):
    assert name in [f'M{i}' for i in range(7)] and Path(sub).name==sub
    src=root.parent/'Level800/U800'/name
    dest=root/sub/name
    row,=[r for r in rows(src.parents[1]/'Frame/Sources.csv')if r['layout']==name]
    parent=sha(src/L.MODEL)
    assert parent==row['model_sha256'] and sha(src/L.CONFIG)==row['config_sha256']
    cfg=read(src/L.CONFIG)
    assert cfg['outrigger_layout']['damped']==(name in ('M2','M4','M6')) and cfg['roof_trial']['reinforcement_trial_MPa']==550
    old=read(src/L.MODEL)
    plan=cfg['elastic_wall_edge_plan']
    assert plan['geometry_sha256']==geometry_sha256(old)
    plan['parent_geometry_sha256']=plan.pop('geometry_sha256')
    plan['new_nodes']={k:moved(x) for k,x in plan['new_nodes'].items()}
    top=read(src/L.TOPOLOGY)
    for v in top['node_map']:v['coordinates_m']=moved(v['coordinates_m'])
    for v in top['rigid_diaphragm_groups']:v['master_xyz']=moved(v['master_xyz'])
    loads=read(src/L.LOADS)
    loads['coordinates']={k:moved(v)for k,v in loads['coordinates'].items()}
    from components.model.common_sections import _widths
    widths=read(root/'ScreenWidths.json')
    depths=read(root/'Depths.json')
    cfg['beam_widths_mm']=widths
    cfg['beam_depths_mm']=depths
    cfg['storey_heights_mm']=heights
    cfg['frame_property_overrides']={key:dict(assigned_section=f'Beam {w}*{depths[key]}',width_m=w/1000,depth_m=depths[key]/1000)
                                      for key,w in widths.items() if (w,depths[key])!=(650,1050)}
    assert _widths(cfg)==widths
    assert set(widths)=={str(f['object'])for f in old['frames']if f['category']=='BEAM'}
    cfg['section_overrides']['Beam 600*800'].update(width_m=.65,depth_m=1.05,assigned_section='Beam 650*1050')
    cfg['roof_trial']['scope']='Depth650_4000, Fe550, accessible roof, D + L gravity. Preserved raw fields document original geometry only.'
    ct=cfg['core_trial']
    ct['resize']['beam_m']=[.65,1.05]
    ct['storey_height_m']=H
    ct['aw_m2']={k:effective_wall_area_m2(inputs,level(25))for k,inputs in [('X',[(4.8,12.)]*2),('Y',[(3.6,6.)]*3)]}
    cfg['height_study']=dict(parent=parent,name='Beam 650 × 1050 mm with scheduled transfer beams',storey_height_m=H,storey_heights_mm=heights,clear_under_beam_m=2.95,clear_under_deep_beam_m=2.65,clear_under_header_m=2.30,
        scope='Direct linear comparison. Retain applied 7 and 4 kN/m line assignments. Taller infill weight to confirm.')
    cfg.pop('connection_weights',None)
    cfg['member_scope']=dict(study='Depth650_4000',layout=name,hardware_mass=False,
        interface='Idealized joints and compatible steel and concrete wall deformations. No local anchorage or receiver approval.')
    dest.mkdir(parents=True,exist_ok=False)
    for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS):
        if (src/fn).is_file():shutil.copyfile(src/fn,dest/fn)
    atomic_json(dest/L.TOPOLOGY,top)
    atomic_json(dest/L.LOADS,loads)
    cfg['roof_trial']['loads_sha256']=sha(dest/L.LOADS)
    for stage in range(2):
        atomic_json(dest/L.CONFIG,cfg)
        _,rep=prepare_complete_export(dest)
        if not rep.get('elastic_assembled'):raise ValueError(str(rep.get('assembly_errors'))[:950])
        d=read(dest/L.MODEL)
        nodes=d['nodes']
        assert d['supports']==old['supports'] and nodes.keys()==old['nodes'].keys()
        for k,v in old['nodes'].items():
            assert math.dist(moved(v),nodes[k])<1.e-6,(k,v,nodes[k])
        for k in ('frames','shells'):
            assert all((x['category'],x['object'],x['nodes'])==(y['category'],y['object'],y['nodes']) for x,y in zip(d[k],old[k],strict=True))
        for frame in d['frames']:
            cat=frame['category']
            assert math.isclose(math.dist(*[nodes[str(n)]for n in frame['nodes']]),frame['length'],abs_tol=1e-7)
            if cat=='COLUMN': assert math.isclose(frame['length'],heights[round(max(nodes[str(n)][2]for n in frame['nodes'])/4)-1]/1000)
            if cat=='BEAM': assert frame['physical_depth_m']==depths[str(frame['object'])]/1000 and frame['physical_width_m']==widths[str(frame['object'])]/1000
            if cat=='BRACE':
                if frame['properties'].get('round_m') == [.4064,.02]:
                    assert math.isclose(frame['length'],math.hypot(3,3.8))
                else:
                    assert cfg['outrigger_layout']['damped'] and frame['properties']['section']=='400*400*20 SHS'
                    assert math.isclose(frame['length'],math.hypot(6,3.8))
        for k in old['unfactored_patterns']:
            if k!='Self Weight':assert old['unfactored_patterns'][k]==d['unfactored_patterns'][k],k
        digest=geometry_sha256(d)
        if stage==0:plan['geometry_sha256']=digest
        else:assert digest==plan['geometry_sha256']
    layout=node_derived_pier_layout(d,digest)
    assert len(layout['openings'])==100
    actual=pier_wall_areas(layout,{str(obj):.6 for p in layout['piers']for obj in p['source_objects']},level(25))
    assert all(math.isclose(ct['aw_m2'][k],val)for k,val in actual.items())
    receipt=read(src/L.RECEIPT)
    receipt.update(model_sha256=sha(dest/L.MODEL),height_parent=parent)
    atomic_json(dest/L.RECEIPT,receipt)
    site=study_site_values(src)
    site.update(aw_x_m2=actual['X'],aw_y_m2=actual['Y'])
    (dest/FOLDER).mkdir(exist_ok=True,parents=True)
    atomic_json(dest/FOLDER/SITE,site)
    assert all(math.isclose(study_site_values(dest)[k],site[k])for k in ('aw_x_m2','aw_y_m2'))
    print('VERIFIED',name,sha(dest/L.MODEL),actual,d['total_downward_load_kN'],flush=True)
if __name__=='__main__':
    assert __debug__
    build(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'Cases')
