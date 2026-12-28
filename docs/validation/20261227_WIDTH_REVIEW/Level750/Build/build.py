"""Build the direct analysis from the locked U800 Fe550 layout set."""
import json,sys,csv,math,shutil
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from components.model import outrigger_layout as layout,damper_hosts
from components.model.assembly import prepare_complete_export
from components.model.run_all_checks import study_site_values,FOLDER,SITE
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file as sha

def read(p):return json.loads(p.read_bytes())

def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def build(study,target,name):
    src,dest=study/name,target/name
    base=target.parent
    pinned=Path('docs/validation/20261227_U800_ROOF/Views/U800/Manifest.csv')
    row,=[r for r in rows(pinned) if r['layout']==name]
    parent,parent_cfg=row['model_sha256'],row['config_sha256']
    assert sha(src/layout.MODEL)==parent and sha(src/layout.CONFIG)==parent_cfg
    cfg=read(src/layout.CONFIG)
    assert cfg['roof_trial']['roof_live_kPa']==1.5 and cfg['roof_trial']['reinforcement_trial_MPa']==550
    assert cfg['outrigger_layout']['variant']==name and cfg['uniform_frame_trial']['use_column_faces']
    assert 'connection_weights' not in cfg
    data=read(src/layout.MODEL)
    plates=rows(base/'Plate/Mass.csv')
    studs=[[a["pier"],int(a["node"]),float(a["net_kN"])] for a in rows(base/'Plate/NodeMass.csv')]
    rec=[]
    for a in rows(base/'Ends/Mass.csv'):
        if a['layout']==name:
            node=int(a['node'])
            assert math.isclose(data['nodes'][str(node)][2],float(a['z_m']),abs_tol=1.e-6)
            rec.append([str(node),node,float(a['added_kN'])])
    ref,=[a for a in rows(base/'Ends/Summary.csv') if a['layout']==name]
    assert ref['parent_sha256']==parent and len(rec)==int(ref['nodes'])
    assert len(plates)==225 and len(studs)>0
    for pier in plates:
        assert math.isclose(sum(f for k,n,f in studs if k==pier['pier']),float(pier['net_kN']),abs_tol=1.e-7)
    add=sum(float(a['net_kN']) for a in plates)+float(ref['added_kN'])
    cfg['connection_weights']=dict(layout=name,parent=parent,studs=studs,studs_kN=sum(float(a['net_kN']) for a in plates),
        receiver=rec,receiver_kN=float(ref['added_kN']),side_elevation_m=2.91,head_elevation_m=2.455,role="Vertical receiver mass correction. Connection stiffness remains unqualified.")
    cfg['core_trial']['resize']['beam_m']=[.75,1.]
    cfg['section_overrides']['Beam 600*800']=dict(assigned_section='Beam 750*1000',width_m=.75,depth_m=1.)
    cfg['beam_width_comparison']={'parent_sha256':parent,'width_mm':750,'depth_mm':1000,'columns_mm':1300}
    add-=.05*3687.5*24.992618
    dest.mkdir(exist_ok=False,parents=True)
    for fn in (layout.TOPOLOGY,layout.METADATA,layout.ASSIGNMENTS,layout.MATERIALS,layout.LOADS):
        if (src/fn).is_file():shutil.copyfile(src/fn,dest/fn)
    atomic_json(dest/layout.CONFIG,cfg)
    _,report=prepare_complete_export(dest)
    if not report.get('elastic_assembled'):raise ValueError(str(report.get('assembly_errors'))[:1200])
    old,new=data,read(dest/layout.MODEL)
    for key in ('nodes','supports','shells','diaphragms'):assert old[key]==new[key],key
    assert math.isclose(new['total_downward_load_kN']-old['total_downward_load_kN'],add,abs_tol=1e-6)
    for key,forces in old['unfactored_patterns'].items():
        if key!='Self Weight':assert forces==new['unfactored_patterns'][key]
    assert len({f['object'] for f in new['frames'] if f['category']=='BEAM'})==750
    for before,f in zip(old['frames'],new['frames'],strict=True):
        if f['category']!='BEAM':
            assert before==f
            continue
        assert all(before[k]==f[k] for k in ('object','nodes','category','basis','length','release_i','release_j'))
        assert f['physical_width_m']==.75 and f['physical_depth_m']==1.
        p=f['properties']
        assert math.isclose(p['A'],.75) and math.isclose(p['E'],before['properties']['E'])
        assert math.isclose(p['Iy'],.75/12) and math.isclose(p['Iz'],.75**3/12)
    for n,v in new['nodal_mass'].items():
        def fz(z):return z['unfactored_patterns']['Self Weight'].get(n,[0,0,0])[2]
        assert math.isclose(fz(old)-fz(new),9.81*(v-old['nodal_mass'][n]),abs_tol=1.e-7)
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
