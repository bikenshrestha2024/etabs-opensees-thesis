"""Isolated roof-live overlay on the verified U800 parent, never a source ETABS edit."""
import json,sys,csv,math,shutil
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from components.model import outrigger_layout as layout,damper_hosts
from components.model.assembly import prepare_complete_export
from components.model.run_all_checks import study_site_values,FOLDER,SITE
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file as sha

def read(p):return json.loads(p.read_bytes())

def build(study,target,name):
    src,dest=study/name,target/name
    with Path('docs/validation/20261227_UNIFORM800/Views/U800/Manifest.csv').open(encoding='utf-8-sig') as f:
        row,=[r for r in csv.DictReader(f) if r['layout']==name]
    parent,parent_cfg=row['model_sha256'],row['config_sha256']
    assert sha(src/layout.MODEL)==parent and sha(src/layout.CONFIG)==parent_cfg
    cfg=read(src/layout.CONFIG)
    assert cfg['outrigger_layout']['variant']==name and cfg['uniform_frame_trial']['use_column_faces']
    load=read(src/layout.LOADS)
    def at_roof(n):return math.isclose(load['coordinates'][str(n)][2],95.,abs_tol=1e-6)
    changes=[]
    assert not any(r['pattern']=='Roof Live' for r in load['applied_area_loads'])
    for r in load['applied_area_loads']:
        if r['pattern']!='Live' or not all(map(at_roof,r['node_names'])):continue
        assert r['value']==4 and math.isclose(r['total_force_raw_units'],-4*r['area_m2'])
        changes.append(r['object'])
        r.update(pattern='Roof Live',value=1.5,total_force_raw_units=-1.5*r['area_m2'],
                 note='Level 25 research overlay on the archived live component. Accessible flat roof.')
    assert len(set(changes))==len(changes)==14
    for n,b in load['nodal_loads'].items():
        if 'Live' in b and at_roof(n):
            assert 'Roof Live' not in b
            b['Roof Live']=b.pop('Live')*1.5/4.
    for field,expected in [('Live',46080.),('Roof Live',720.)]:
        assert math.isclose(-sum(b.get(field,0) for b in load['nodal_loads'].values()),expected)
    cfg['roof_trial']=dict(level=25,area_m2=480.,roof_live_kPa=1.5,reinforcement_trial_MPa=550,
                           loads_sha256=sha(src/layout.LOADS),parent=parent,objects=sorted(changes),
                           scope='Overlay for U800. Raw API fields preserve the ETABS evidence. Fe550 is checked after elastic analysis.')
    load['roof_trial']=cfg['roof_trial']
    dest.mkdir(exist_ok=False,parents=True)
    for fn in (layout.TOPOLOGY,layout.METADATA,layout.ASSIGNMENTS,layout.MATERIALS):
        if (src/fn).is_file():shutil.copyfile(src/fn,dest/fn)
    atomic_json(dest/layout.CONFIG,cfg)
    atomic_json(dest/layout.LOADS,load)
    _,report=prepare_complete_export(dest)
    if not report.get('elastic_assembled'):raise ValueError(str(report.get('assembly_errors'))[:1200])
    old,new=(read(p/layout.MODEL) for p in (src,dest))
    for key in ('nodes','frames','supports','shells','diaphragms'):assert old[key]==new[key],key
    assert math.isclose(new['total_downward_load_kN']-old['total_downward_load_kN'],-576.,abs_tol=1e-6)
    for key,forces in old['unfactored_patterns'].items():
        if key!='Live':assert forces==new['unfactored_patterns'][key]
    for key,target_load in [('Live',46080.),('Roof Live',720.)]:
        fv=new['unfactored_patterns'][key]
        assert math.isclose(-sum(f[2] for f in fv.values()),target_load)
        assert all((key=='Roof Live')==math.isclose(new['nodes'][n][2],95.) for n,f in fv.items() if abs(f[2])>1e-8)
    model,config=sha(dest/layout.MODEL),sha(dest/layout.CONFIG)
    receipt=read(src/layout.RECEIPT)
    receipt.update(model_sha256=model,roof_parent=parent)
    atomic_json(dest/layout.RECEIPT,receipt)
    if cfg['outrigger_layout']['damped']:
        review=read(damper_hosts.review_path(src,parent))
        assert review['identity']['model_sha256']==parent and review['identity']['config_sha256']==parent_cfg and not review['active']
        review['identity'].update(model_sha256=model,config_sha256=config)
        review['scope']='Unchanged host coordinates. Linear omission only. Recheck device forces.'
        path=damper_hosts.review_path(dest,model)
        path.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(path,review)
    damper_hosts.trial_hosts(dest,model,config,cfg)
    site=study_site_values(src)
    (dest/FOLDER).mkdir(exist_ok=True,parents=True)
    atomic_json(dest/FOLDER/SITE,site)
    assert study_site_values(dest)==site
    print('VERIFIED',name,model,flush=True)

if __name__=='__main__':
    assert __debug__
    for name in sys.argv[3:]:build(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),name)
