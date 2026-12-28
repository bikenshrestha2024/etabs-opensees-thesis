"""Isolated M6 Loma Prieta replay. No building solve or change to a queue.

From the project Git checkout run with Python -B path/to/replay.py --case PATH --output PATH.
PATH for --case is Depth650_4000/Cases/M6. Only the two completed M6 folders below are read.
Replays FE end chord rotation histories on individual RC beam segments adjoining FVD apexes.
A conditional constitutive sensitivity. No inference of redistributed building or FVD forces.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Do not disable replay provenance or validation assertions.")
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import psutil
if sys.platform=='win32':
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
else:
    psutil.Process().nice(10)
sys.path.insert(0,str(Path.cwd()))
import numpy as np
import openseespy.opensees as ops
from components.model import beam_axial_release
from components.nonlinear_time_history.designed_reinforcement import DesignedModel, beam_section

def replay(i, ratio, y, model, design, sd, row, ramp=10):
    e = model['frames'][i]
    p, L, tag = e['properties'], e['length'], i+100001
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1,0.,0.,0.)
    ops.node(2,L,0.,0.)
    ops.fix(1,1,1,1,1,0,0)
    ops.fix(2,1,1,1,1,0,0)
    # One uncoupled elastic DOF keeps the reduced equation count nonzero.
    ops.node(3,0.,0.,0.)
    ops.fix(3,0,1,1,1,1,1)
    ops.uniaxialMaterial("Elastic",1,1.)
    ops.element("zeroLength",1,1,3,"-mat",1,"-dir",1)
    ops.geomTransf("PDelta",tag,0.,0.,1.)
    saved = next(t for t in sd['layouts'] if t['section_tag']==sd['frame_section'][str(i)])
    dm = DesignedModel(ops,design)
    sec = dm.section(*beam_section(row,design['cover_mm']['BEAM']),saved['torsion_factor'],confined=True)
    assert dm.bar_law()==sd['steel_law']
    for k,v in dm.rows[0].items():
        if not k.endswith('_tag'): assert v==saved[k], (k,v,saved[k])
    beam_axial_release.integrate(ops,tag,sec,ratio,modulus=p["E"],area=p["A"])
    ops.element("forceBeamColumn",tag,1,2,tag,tag,"-iter",30,1e-10)
    # End chord rotations about local z and y. Torsion is elastic and uncoupled.
    turns=y[:,8:12]
    for k,(node,dof) in enumerate(((1,6),(2,6),(1,5),(2,5)),1):
        loading=np.r_[np.linspace(0,turns[0,k-1],ramp+1),turns[1:,k-1]]
        ops.timeSeries('Path',k,'-dt',1.0,'-values',*loading, '-useLast')
        ops.pattern('Plain',k,k)
        ops.sp(node,dof,1.)
    ops.constraints('Transformation')
    ops.numberer('Plain')
    ops.system('BandGeneral')
    ops.test('NormDispIncr',1e-12,15)
    ops.algorithm('Newton')
    ops.integrator('LoadControl',1.)
    ops.analysis('Static')
    if ops.analyze(ramp-1)!=0: raise RuntimeError("gravity path")
    result=[]
    for j,theta in enumerate(turns):
        if ops.analyze(1)!=0: raise RuntimeError((i,j,ratio))
        basic=ops.eleResponse(tag,"chordRotation")
        assert max(abs(np.r_[0.,theta,0.]-basic))<1e-11
        force=np.array(ops.eleResponse(tag,'localForce'))[[6,2,4,10]]
        ends=[ops.eleResponse(tag,"section",k,"deformation")[:3] for k in (1,5)]
        result.append([*force,*ends[0],*ends[1]])
    ops.wipe()
    return np.stack(result)

RUNS={'XY':'M6_Loma-Prieta_XY_ULS_1798396240309321700_22908',
      'YX':'M6_Loma-Prieta_YX_ULS_1798410015055772200_29596'}
MODEL='96df06ad3e3cd561bded46034b7b044849b87c7f648fe65c6f68f52b5e1c747b'
DESIGN='1ac036ef7179b27ef60e1d1693051cff7f7cc385605575b206f14c9a754e67d5'
CHANNELS=['N','VY','VZ','T','MY_I','MZ_I','MY_J','MZ_J','theta_z_I','theta_z_J',
          'theta_y_I','theta_y_J','EPS_I','KZ_I','KY_I','EPS_J','KZ_J','KY_J','lengthening_m']
FORCES=['N_kN','Vz_kN','My_i_kNm','My_j_kNm']

def load(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def write(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def metrics(a,layout,sd):
    # Fibre coordinates in local y, z. Compression is negative. Symmetric cages.
    eps=a[:,[4,7]]
    kz=abs(a[:,[5,8]])
    ky=abs(a[:,[6,9]])
    coords=layout["fibre_points_m"]
    dist=lambda key:kz*coords[key][0]+ky*coords[key][1]
    yield_eps=sd["steel_fy_MPa"]/sd["steel_E_MPa"]
    return dict(Ncomp_kN=max(0.,-a[:,0].min()),Ntens_kN=max(0.,a[:,0].max()),
                Vz_kN=abs(a[:,1]).max(),My_i_kNm=abs(a[:,2]).max(),My_j_kNm=abs(a[:,3]).max(),
                My_kNm=abs(a[:,2:4]).max(),
                end_bar_strain_to_yield=(abs(eps)+dist("STEEL")).max()/yield_eps,
                end_core_strain_to_eps_cu=max(0.,(dist("CORE")-eps).max())/layout["eps_cu"])

def run(case,model,ori):
    base=case/'07_NONLINEAR_TIME_HISTORY'/'DAMPED_OUTRIGGER'/RUNS[ori]
    sub=base/'NONLINEAR_RC'/ori
    c=load(base/'Nonlinear_RC_Config.json')
    summary=load(sub/'Case_Summary.json')
    gate=load(sub/'Accepted_History_Completion_Gate.json')
    sd=load(sub/'Designed_Reinforcement_In_Model.json')
    design=load(base/'Reinforcement_Design.json')
    assert c["pair_id"]=="Loma Prieta" and c["orientations"]==[ori] and c["limit_state"]=="ULS"
    assert c["expected_model_sha256"]==summary["model_sha256"]==MODEL
    assert sd['design_sha256']==c["expected_reinforcement_sha256"]==sha(base/'Reinforcement_Design.json')==DESIGN
    assert summary["status"]=="COMPLETED_TRUNCATED_TRIAL" and gate['time_monotonic'] and gate['accepted_channels_finite']
    inventory=load(sub/'Nonlinear_Member_Inventory.json')['beam_axial']
    with (sub/'Member_States.csv').open(encoding='utf-8-sig') as f:
        native={int(t['element']):t for t in csv.DictReader(f) if t['category']=='BEAM'}
    assert inventory['released_beams']==inventory['beams']==3300
    assert c['beam_axial_stiffness_ratio']==inventory['ratio']==1e-5
    assert sd['steel_fy_MPa']==550 and sd['frame_cores_confined']['BEAM']
    mount=load(sub/'Supplemental_FVD_Installation.json')
    assert mount['host_policy']=='REPLACE' and len(mount['devices'])==40
    apices={}
    for item in mount['devices']:
        apices.setdefault(item['node_j'],[]).append(item)
    assert len(apices)==20 and all(len(v)==2 for v in apices.values())
    fixed={n:t['storey_number'] for t in model['diaphragms'] for n in t['slave_node_tags']}
    rows={i:t for t in design['beams'] for i in t['segments']}
    index=load(sub/'Member_History_Index.json')
    g=next(t for t in index['groups'] if t['category']=='BEAM')
    assert g['channels']==CHANNELS and index['step_s']==.02
    arr=np.memmap(sub/index['data'],mode='r',dtype='<f4').reshape(-1,index['columns'])
    start=1+g['first']
    a=arr[:,start:start+len(g['tags'])*len(CHANNELS)].reshape(len(arr),-1,len(CHANNELS))
    time=arr[:,0].astype(float)
    assert time[0]==0 and abs(time[-1]-gate['achieved_time_s'])<1e-5 and np.all(np.diff(time)>0)
    output=[]
    samples=[]
    for apex,pair in sorted(apices.items()):
        level=pair[0]['storey']
        axis=pair[0]['axis']
        assert level in (13,25) and level==pair[1]['storey'] and axis==pair[1]['axis']
        indices=[i for i,e in enumerate(model['frames']) if e['category']=='BEAM' and apex in e['nodes']]
        assert len(indices)==2
        xyz=lambda j:np.array(model['nodes'][str(j)])
        midpoint=(xyz(pair[0]['node_i'])+xyz(pair[1]['node_i']))/2
        np.testing.assert_allclose(xyz(apex)-midpoint,[0.,0.,3.8],atol=1e-9)
        for i in indices:
            tag=100001+i
            e=model['frames'][i]
            row=rows[i]
            layout=next(v for v in sd['layouts'] if v['section_tag']==sd['frame_section'][str(i)])
            assert all(fixed[n]==level for n in e['nodes']) and e['length']==1.5
            assert abs(e['basis'][0]['XY'.index(axis)])==1 and e['basis'][2][2]==1
            assert not e['release_i'] and not e['release_j']
            assert layout['width_mm']<=layout['depth_mm'] and layout['core_confined']
            k=g['tags'].index(tag)
            assert g['members'][k]==row['beam']==e['object']
            y=a[:,k,:].astype(float)
            assert np.isfinite(y).all()
            assert max(abs(y[:,1]))<1e-3 and max(abs(y[:,[5,7]]).ravel())<1e-3
            assert native[tag]['member']==row['beam'] and int(native[tag]['storey'])==level
            ref=y[:,[0,2,4,6,12,13,14,15,16,17]]
            low=replay(i,1e-5,y,model,design,sd,row)
            high=replay(i,1.,y,model,design,sd,row)
            assert np.isfinite(low).all() and np.isfinite(high).all()
            data=dict(earthquake='Loma Prieta',direction=ori,layout='M6',level=level,axis=axis,apex=apex,
                      fvd_1=pair[0]['tag'],fvd_2=pair[1]['tag'],beam=e['object'],element=tag,
                      i_node=e['nodes'][0],j_node=e['nodes'][1],length_m=e['length'],
                      width_mm=layout['width_mm'],depth_mm=layout['depth_mm'],fck_MPa=layout['fck_MPa'],
                      section=layout['section_tag'],steel_fy_MPa=sd['steel_fy_MPa'],core_eps_cu=layout['eps_cu'],
                      native_peak_shear_kN=float(native[tag]['shear_kN']),
                      native_peak_moment_kNm=float(native[tag]['moment_kNm']),
                      native_bar_strain_to_yield=float(native[tag]['yield_ratio']),
                      native_bar_state=native[tag]['state'],
                      frame_E_kN_m2=e['properties']['E'],area_m2=e['properties']['A'],
                      samples=len(y),start_s=c['record_start_s'],end_s=c['record_start_s']+time[-1],
                      peak_release_growth_mm=1000*abs(y[:,18]).max())
            for name,series in [('recorded',ref),('soft',low),('held',high)]:
                data.update({name+'_'+k:v for k,v in metrics(series,layout,sd).items()})
            for n,channel in enumerate(FORCES):
                diff=abs(low[:,n]-ref[:,n])
                data['replay_error_pct_'+channel]=100*diff.max()/abs(ref[:,n]).max()
                data['held_abs_peak_t_s_'+channel]=c['record_start_s']+time[abs(high[:,n]).argmax()]
            for channel in ('Vz_kN','My_kNm'):
                data['held_over_soft_'+channel]=data['held_'+channel]/data['soft_'+channel]
            output.append(data)
            samples.append(np.column_stack([np.full(len(time),tag),time,y[:,8:12],ref,low,high]))
    assert len(output)==40 and len(set(t['element'] for t in output))==40
    provenance=dict(run_folder=base.name,accepted_states=gate['accepted_states'],samples=len(time),
                    nominal_step_s=c['dt_s'],sample_period_s=index['step_s'],record_start_s=c['record_start_s'],
                    duration_s=time[-1],files_sha256={p.name:sha(p) for p in (
                    base/'Nonlinear_RC_Config.json',sub/'Designed_Reinforcement_In_Model.json',
                    sub/'Member_History_Index.json',sub/index['data'],sub/'Supplemental_FVD_Installation.json',
                    sub/'Member_States.csv',sub/'Nonlinear_Member_Inventory.json',
                    sub/'Case_Summary.json',sub/'Accepted_History_Completion_Gate.json')})
    return output,np.vstack(samples),provenance

def summarize(rows,ori,level):
    batch=[r for r in rows if r['direction']==ori and level in ('Both',r['level'])]
    arr=lambda k:np.array([r[k] for r in batch])
    data=dict(earthquake='Loma Prieta',layout='M6',direction=ori,storey=level,
              segments=len(batch),apexes=len(set(r['apex'] for r in batch)),
              native_segments_at_yield=sum(arr('native_bar_strain_to_yield')>=1),
              native_worst_bar_ratio=max(arr('native_bar_strain_to_yield')),
              max_signed_error_pct_of_peak=max(v for r in batch for k,v in r.items() if k.startswith('replay_error')))
    for c in ('Vz_kN','My_kNm'):
        data['median_held_over_soft_'+c]=np.median(arr('held_over_soft_'+c))
    for prefix in ('soft','held'):
        for c in ('Ncomp_kN','Vz_kN','My_kNm','end_bar_strain_to_yield','end_core_strain_to_eps_cu'):
            k=prefix+'_'+c
            row=max(batch,key=lambda r:r[k])
            data[k]=row[k]
            data[k+'_element']=row['element']
    for c,ref in [('Ncomp_kN','recorded_Ncomp_kN'),('Vz_kN','recorded_Vz_kN'),('My_kNm','recorded_My_kNm'),
                  ('Vz_kN','native_peak_shear_kN'),('My_kNm','native_peak_moment_kNm'),
                  ('end_bar_strain_to_yield','native_bar_strain_to_yield')]:
        data['max_peak_error_pct_vs_'+ref]=100*max(abs(arr('soft_'+c)/arr(ref)-1))
    return data

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    home=args.output.resolve()
    assert not home.is_relative_to(args.case.resolve())
    home.mkdir(parents=True,exist_ok=True)
    path=args.case/'OpenSees_Complete_Model_Data_V118.json'
    assert sha(path)==MODEL
    model=load(path)
    provenance=dict(model_sha256=MODEL,design_sha256=DESIGN,opensees_version=ops.version(),
                    series_columns=['element','elapsed_s',*CHANNELS[8:12]]+
                    [p+'_'+n for p in ('recorded','soft','held') for n in [*FORCES,*CHANNELS[12:18]]],
                    source_hash={k:sha(Path(k)) for k in (
                    "components/model/beam_axial_release.py","components/nonlinear_time_history/designed_reinforcement.py")})
    rows=[]
    series={}
    for ori in RUNS:
        batch,series[ori],provenance[ori]=run(args.case,model,ori)
        rows.extend(batch)
        for k in ('soft_Ncomp_kN','held_Ncomp_kN','soft_Vz_kN','held_Vz_kN','soft_My_kNm','held_My_kNm',
                  'soft_end_bar_strain_to_yield','held_end_bar_strain_to_yield','held_end_core_strain_to_eps_cu'):
            worst=max(batch,key=lambda t:t[k])
            print(ori,k,round(worst[k],5),worst['element'],worst['level'])
        print(ori,'worst signed error normalized to channel peak (%)',
              max(v for t in batch for k,v in t.items() if k.startswith('replay_error')))
    write(home/'M6_Loma_Prieta_Axial_replay.csv',rows)
    write(home/'M6_Loma_Prieta_Axial_summary.csv',[summarize(rows,ori,s) for ori in RUNS for s in ('Both',13,25)])
    np.savez_compressed(home/'M6_Loma_Prieta_Axial_samples.npz',**series)
    (home/'M6_Loma_Prieta_Axial_sources.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':
    main()
