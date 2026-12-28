"""Reassemble from the corrected U800 sources. Clear structural dimension in metres.
Run from project root. New case directory only. Parent is never rewritten."""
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
def read(p): return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def moved(c):
    x,y,z=c
    i=round(z/3.8)
    assert min(abs(z-3.8*i),abs(z-3.8*i+1.5))<1e-6,c
    return [x,y,round(H*i-(1.5 if z<3.8*i-.5 else 0),6)]
def build(name,sub):
    assert name in ('M0','M1','M3','M5') and Path(sub).name==sub
    src=root.parent/'Level800/U800'/name
    dest=root/sub/name
    row,=[r for r in rows(src.parents[1]/'Frame/Sources.csv')if r['layout']==name]
    parent=sha(src/L.MODEL)
    assert parent==row['model_sha256'] and sha(src/L.CONFIG)==row['config_sha256']
    cfg=read(src/L.CONFIG)
    assert not cfg['outrigger_layout']['damped'] and cfg['roof_trial']['reinforcement_trial_MPa']==550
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
    cfg['section_overrides']['Beam 600*800'].update(depth_m=1.05,assigned_section='Beam 800*1050')
    ct=cfg['core_trial']
    ct['resize']['beam_m']=[.8,1.05]
    ct['storey_height_m']=H
    ct['aw_m2']={k:effective_wall_area_m2(inputs,H*25)for k,inputs in [('X',[(4.8,12.)]*2),('Y',[(3.6,6.)]*3)]}
    cfg['height_study']=dict(parent=parent,name='Beam 800 × 1050 mm',storey_height_m=H,clear_under_beam_m=2.95,clear_under_header_m=2.50,
        scope='Direct linear comparison. Retain applied 7 and 4 kN/m line assignments. Taller infill weight to confirm.')
    studs=[[r['pier'],int(r['node']),float(r['net_kN'])]for r in rows(root/'Plate/NodeMass.csv')]
    rec=[]
    for r in rows(root/'Ends/Mass.csv'):
        if r['layout']==name:
            n=int(r['node'])
            assert math.isclose(moved(old['nodes'][str(n)])[2],float(r['z_m']),abs_tol=1e-7)
            rec.append([str(n),n,float(r['added_kN'])])
    ref,=[r for r in rows(root/'Ends/Summary.csv')if r['layout']==name]
    assert ref['parent_sha256']==parent and len(rec)==int(ref['nodes'])
    stud_total=sum(float(r['net_kN'])for r in rows(root/'Plate/Mass.csv'))
    cfg['connection_weights']=dict(layout=name,parent=parent,studs=studs,studs_kN=stud_total,receiver=rec,receiver_kN=float(ref['added_kN']),
       storey_height_m=H,beam_depth_m=1.05,side_elevation_m=3.11,head_elevation_m=2.605,role='Preliminary receiver and stud mass only')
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
            if cat=='COLUMN': assert math.isclose(frame['length'],H)
            if cat=='BEAM': assert frame['physical_depth_m']==1.05 and frame['physical_width_m']==.8
            if cat=='BRACE':assert math.isclose(frame['length'],math.hypot(3,H)) and frame['properties']['round_m']==[.4064,.02]
        for k in old['unfactored_patterns']:
            if k!='Self Weight':assert old['unfactored_patterns'][k]==d['unfactored_patterns'][k],k
        digest=geometry_sha256(d)
        if stage==0:plan['geometry_sha256']=digest
        else:assert digest==plan['geometry_sha256']
    layout=node_derived_pier_layout(d,digest)
    assert len(layout['openings'])==100
    actual=pier_wall_areas(layout,{str(obj):.6 for p in layout['piers']for obj in p['source_objects']},25*H)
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
