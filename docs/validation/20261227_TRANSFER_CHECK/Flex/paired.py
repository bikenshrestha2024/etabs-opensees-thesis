"""NBC 105:2025 §2.2.4(D) comparison on saved ULS reference actions. [REF README.md]"""
import csv, json, sys, hashlib, os, tempfile, math, time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import linear_foundation_combinations as design
from components.model.common_sections import CURRENT_STUDY
from components.model.story_mass_operator import storey_index_lookup,story_lumped_mass_plan
import openseespy.opensees as ops

anchor=Path('docs/validation/20261227_JOINTS_AND_PILOT/source.json')
def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _save(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def _loads(case,ecc):
    root=case.root
    target=json.loads(anchor.read_bytes())['models'][root.name]
    assert root.parent.name==CURRENT_STUDY and [case.model_sha256,case.config_sha256]==target[:2]
    path=max((root/'03_ESM/RUNS/LINEAR_FOUNDATION_ULS/ESM_ULS_E_X_POS_PARALLEL_XEminus').glob('*/02_RESULTS/Linear_Combination_Source.json'))
    meta=json.loads(path.read_bytes())
    assert [meta['model_sha256'],meta['config_sha256']]==target[:2] and meta['limit_state']=='ULS' and meta['coupling_beam_basis']=='TBI'
    ledger=root/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
    assert _sha(ledger)==meta['story_weight_sha256']
    stories=design.read_story_csv(ledger)
    site=meta['site']
    data=case.payload
    groups=sorted(data['diaphragms'],key=lambda g:g['master_xyz'][2])
    assert len(groups)==25
    mapper=storey_index_lookup([g['master_xyz'][2] for g in groups])
    plan=story_lumped_mass_plan(data)['horizontal_mass_by_master']
    coords={int(n):np.array(x,float) for n,x in data['nodes'].items()}
    coords.update({int(g['master_tag']):np.array(g['master_xyz'],float) for g in groups})
    floor=[];xy=[];mass={}
    for i,g in enumerate(groups):
        nodes=sorted(map(int,g['slave_node_tags']))
        points={tuple(coords[n][:2].round(6)):n for n in nodes}
        assert len(nodes)==len(points) and not set(nodes).intersection(mass)
        floor.append(nodes);xy.append(points)
        mass.update({n:0. for n in nodes})
    for key,value in data['nodal_mass'].items():
        if not value or data['supports'].get(key,[0])[0]:continue
        xyz=coords[int(key)]
        floor_i=mapper(xyz[2])
        n=xy[floor_i][tuple(xyz[:2].round(6))]
        assert np.linalg.norm(coords[n][:2]-xyz[:2])<1e-6
        mass[n]+=value
    result={};audit=[]
    for k,axis in enumerate('XY'):
        basis=meta['esm_axes'][axis]
        esm=design.calculate_esm(stories,period_s=basis['adopted_s'],soil_type=site['soil'],zoning_factor_z=site['Z'],importance_factor_i=site['I'],
            limit_state='ULS',r_mu=site['rmu'],omega_u=site['omegau'],omega_s=site['omegas'],diagnostic_reference=True)
        assert abs(esm['base_shear_kN']-basis['base_shear_kN'])<1.e-6
        loads={}
        for i,(g,row,nodes) in enumerate(zip(groups,esm['stories'],floor,strict=True)):
            tag=g['master_tag']
            assert row['master_node_tag']==tag
            masses=np.array([mass[n] for n in nodes])
            total=masses.sum()
            assert abs(total-plan[tag]['mass'])<1e-7 and abs(total*design.GRAVITY_M_S2-row['seismic_weight_kN'])<.01
            centroid=masses@np.array([coords[n][:2] for n in nodes])/total
            error=np.linalg.norm(centroid-coords[tag][:2])
            assert error<=.001
            force=row['lateral_force_kN']
            perp=np.array([coords[n][1-k] for n in nodes])
            width=float(np.ptp(perp))
            y=perp-centroid[1-k]
            var=(masses@(y**2))/total
            values=masses/total*force*(1+ecc*width*y/var)
            assert values.min()>=0 and abs(values@y-ecc*width*force)<1e-6
            assert abs(values.sum()-force)<1e-7
            for n,val in zip(nodes,values,strict=True):
                if val>0:
                    v=np.zeros(6);v[k]=val;loads[n]=v
            audit.append(dict(layout=root.name,axis=axis,ecc=ecc,width_m=width,level=i+1,nodes=len(nodes),mass_t=total,force_kN=force,
                centroid_offset_mm=1000*error,period_s=basis['adopted_s'],V_kN=basis['base_shear_kN'],esm_sha256=_sha(path)))
        result[axis]=loads
    return coords,groups,floor,result,audit

def _solve(root,out,ecc):
    start=time.monotonic()
    out.mkdir(exist_ok=True,parents=True)
    case=design.load_case(root)
    coords,groups,floor,loads,audit=_loads(case,ecc)
    _save(out/'forces.csv',audit)
    os.environ.update(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",OPENSEES_GRAVITY_GUI_MODE="",OPENSEES_LINTEL_BEAM_HINGE="TBI")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        local=Path(tmp)/'model'
        design.stage_existing_model_sources(root,local,expected_fingerprints=design.source_file_fingerprints(root))
        assembled=design.build_complete_model(local,mode='elastic',preload=False,limit_state='ULS',first_order=True,
            damper_hosts=design.hosts_for_case(case),element_map_output=Path(tmp)/'map.json')
        design.require_seismic_build_report(assembled)
        design.require_runtime_support_case('PHYSICAL_32',assembled)
        supports=sorted(design.solver_reaction_support_tags(assembled,'PHYSICAL_32'))
        assert len(case.payload['supports'])==76
        assert len(supports)==32 and assembled['lintel_basis']=='TBI'
        steps=[]
        slaves=[n for f in floor for n in f]
        masters={int(g['master_tag']) for g in groups}
        print('MPC',len(ops.getConstrainedNodes()),len(ops.getRetainedNodes()),len(slaves),len(masters),flush=True)
        assert set(ops.getConstrainedNodes())==set(slaves)
        assert set(ops.getRetainedNodes())==masters
        assert all(set(ops.getConstrainedNodes(g['master_tag']))==set(nodes) for g,nodes in zip(groups,floor,strict=True))
        assert not masters.intersection(n for e in ops.getEleTags() for n in ops.eleNodes(e))
        elements=sorted(ops.getEleTags())
        assert len(slaves)==9425
        assert all(abs(s['properties']['thickness']-.14)<1e-9 for s in case.payload['shells'] if s['category']=='FLOOR')
        assert json.loads(case.config_path.read_bytes())['slab_bending_factor']==.25
        both={}
        for rigid in (True,False):
            if not rigid:
                design._clean_state(ops)
                for n in slaves: ops.remove('mp',n)
                for n in masters: ops.fix(n,1,1,0,0,0,1)
                assert not ops.getConstrainedNodes() and not ops.getRetainedNodes()
                assert sorted(ops.getEleTags())==elements
            for k,axis in enumerate('XY'):
                forces=loads[axis]
                reactions,_=design._solve_static(ops,supports,coords,forces)
                applied=design._resultant(np.array(list(forces.values())),np.array([coords[n] for n in forces]))
                restored=design._resultant(reactions,np.array([coords[n] for n in supports]))
                residual=applied+restored
                field=np.array([ops.nodeDisp(n)[:2] for n in slaves])
                assert np.isfinite(field).all()
                both[rigid,axis]=field
                err=0.
                if rigid:
                    for g,nodes in zip(groups,floor,strict=True):
                        master=g['master_tag']
                        u,v,_,_,_,r=ops.nodeDisp(master)
                        for n in nodes:
                            dx,dy=coords[n][:2]-coords[master][:2]
                            err=max(err,abs(ops.nodeDisp(n,1)-u+r*dy),abs(ops.nodeDisp(n,2)-v-r*dx))
                    assert err<1e-8
                print('STATE',root.name,rigid,axis,time.monotonic()-start,field[:,k].min(),field[:,k].max(),residual,flush=True)
                steps.append(dict(layout=root.name,ecc=ecc,rigid=rigid,axis=axis,nodes=len(slaves),loads=len(forces),
                    elements=len(elements),supports=len(supports),constraints=len(ops.getConstrainedNodes()),
                    max_force_error_kN=max(abs(residual[:3])),max_moment_error_kNm=max(abs(residual[3:])),
                    rigid_error_m=err if rigid else '',model_sha256=case.model_sha256,config_sha256=case.config_sha256,opensees=ops.version()))
        _save(out/'steps.csv',steps)
        levels=np.array([i+1 for i,nodes in enumerate(floor) for n in nodes])
        np.savez_compressed(out/'node_response.npz',tags=np.array(slaves),levels=levels,xyz=np.array([coords[n] for n in slaves]),
            **{('rigid' if r else 'flex')+ax:field for (r,ax),field in both.items()})
        ops.wipe()

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    output=Path(sys.argv[2]).resolve()
    for label in sys.argv[3:] or ['centre','plus','minus']:
        _solve(root,output/label/root.name,{'centre':0.,'plus':.05,'minus':-.05}[label])
