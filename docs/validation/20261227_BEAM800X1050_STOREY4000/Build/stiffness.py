"""M0 static stiffness at identical 1,000 kN inverted triangles. No gravity or mass."""
import os, sys, csv, shutil, tempfile
from pathlib import Path
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
from build import L, read, root, sha, atomic_json, prepare_complete_export
from components.nbc105 import esm_drift_pdelta as static
import openseespy.opensees as ops
import numpy as np

def reference(src, path):
    # For this unloaded tangent comparison, keep the original storey geometry.
    # The M0 hardware inventory contains only nonstructural point weights.
    path.mkdir(parents=True)
    for fn in (L.METADATA,L.ASSIGNMENTS,L.MATERIALS,L.TOPOLOGY,L.LOADS):
        if (src/fn).is_file():shutil.copyfile(src/fn,path/fn)
    cfg=read(src/L.CONFIG)
    assert cfg['outrigger_layout']['variant']=='M0' and not cfg['connection_weights']['receiver']
    del cfg['connection_weights']
    cfg['section_overrides']['Beam 600*800'].update(depth_m=1.05,assigned_section='Beam 800*1050')
    cfg['core_trial']['resize']['beam_m']=[.8,1.05]
    atomic_json(path/L.CONFIG,cfg)
    _,rep=prepare_complete_export(path)
    assert rep.get('elastic_assembled'),rep.get('assembly_errors')

def solve(path,local,height,depth):
    d=read(path/L.MODEL)
    assert {f['physical_depth_m'] for f in d['frames']if f['category']=='BEAM'}=={depth}
    assert not any(f['category']=='BRACE' for f in d['frames'])
    groups=sorted(d['diaphragms'],key=lambda g:g['master_xyz'][2])
    assert np.allclose([g['master_xyz'][2]for g in groups],height*np.arange(1,26))
    masters=[int(g['master_tag'])for g in groups]
    coords={int(n):v for n,v in d['nodes'].items()}
    coords.update({int(g['master_tag']):g['master_xyz'] for g in groups})
    static.stage_existing_model_sources(path,local,expected_fingerprints=static.source_file_fingerprints(path))
    b=static.build_complete_model(local,mode='elastic',preload=False,limit_state='ULS',first_order=True,damper_hosts=[])
    static.require_runtime_support_case('PHYSICAL_32',b)
    supports=sorted(static.solver_reaction_support_tags(b,'PHYSICAL_32'))
    for j,ax in enumerate('XY'):
        loads={n:np.eye(6)[j]*(i+1)*1000/325 for i,n in enumerate(masters)}
        u,f=static._solve(ops,supports,coords,loads,masters,pdelta=False)
        assert abs(f[j]-1000)<.001 and u[-1,j]>0 and len(u)==25
        yield dict(layout='M0',axis=ax,storey_mm=round(1000*height),beam_mm=round(1000*depth),
                   lateral_kN=1000,balanced_kN=f[j],roof_mm=1000*u[-1,j],K_kN_m=1000/u[-1,j],
                   max_drift_pct=100*abs(np.diff(np.r_[0.,u[:,j]])).max()/height,source_sha256=sha(path/L.MODEL))
    ops.wipe()

if __name__=='__main__':
    assert __debug__
    os.environ.update(OPENSEES_GRAVITY_PROFILE='SEISMIC_SOURCE',OPENSEES_SUPPORT_CASE='PHYSICAL_32',
        OPENSEES_SEISMIC_MASS_POLICY='SOURCE_DISTRIBUTED',OPENSEES_GRAVITY_GUI_MODE='',OPENSEES_LINTEL_FY_MPA='550')
    previous=root.parent/'Level800/U800/M0'
    current=root/'Cases/M0'
    assert read(current/L.CONFIG)['height_study']['parent']==sha(previous/L.MODEL)
    with tempfile.TemporaryDirectory(dir=root,prefix='static_') as d:
        alt=Path(d)/'check/M0'
        if len(sys.argv)>1:
            alt=Path(sys.argv[1])
            assert read(alt/L.CONFIG)["core_trial"]["resize"]["beam_m"]==[.8,1.05]
        else:reference(previous,alt)
        rows=[]
        for i,(p,h,b) in enumerate([(previous,3.8,1.),(alt,3.8,1.05),(current,4.,1.05)]):
            rows.extend(solve(p,Path(d)/str(i)/'M0',h,b))
    with (root/'Build/Stiffness.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for r in rows: print(r)
