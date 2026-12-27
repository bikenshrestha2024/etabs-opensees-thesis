"""Small-duration research diagnostic. Does not release an earthquake suite or certify strength.
Run with python -B from the project root after the current layout has finished its gravity check.
Only writes below Depth650_4000/Smoke. Ground motion files stay private.
"""
import csv, json, math, hashlib, sys, os, time, argparse
from pathlib import Path
from collections import Counter
sys.dont_write_bytecode=True
os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
sys.path.insert(0,str(Path.cwd()))
from components.nonlinear_time_history import soil_c_nltha_suite as soil
from components.nonlinear_time_history import damped_outrigger as drv
from components.ui.opensees_studio_case import load_case
from components.ui.studio_device_workflow import _receipt
from components.ui.opensees_studio_inputs import _publish_samples
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.shared.shell_actions import FLOOR_SHELL
from tools.verify_matched_waveforms import read_checked_matched
ROOT=Path(__file__).resolve().parent
STUDY=ROOT.parent
EVENT="Northridge"
DT=.0025
DURATION=.12
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rd(f):return json.loads(f.read_bytes())
def save(f,v):f.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8')
def require(cond,err):
    if not cond:raise ValueError(err)
def rows(f):
    with f.open(encoding="utf-8-sig",newline="")as s:return list(csv.DictReader(s))
def pair():
    reg=soil.register_rows()
    files=[ROOT/'Pair'/reg[EVENT,k]['source_filename'] for k in ('A','B')]
    evidence=soil.verify_runner_pair(*files,registered_event=EVENT)
    require(evidence['runtime_dt_s']==.02 and evidence['runtime_duration_s']==39.96 and evidence['additional_spectral_scale']==1 and evidence['opensees_path_unit_factor']==9.81,'Motion clock or scale')
    data=[]
    for comp,path in zip('AB',files):
        checked,values=read_checked_matched(path,reg[EVENT,comp])
        digest=_publish_samples(ROOT/'Pair',values)
        samples=ROOT/'Pair'/(digest+'.txt')
        require(checked['status']=='SOURCE_REGISTER_MATCH' and len(values)==1999 and sha(samples)==digest,'Motion checksum')
        data.append(dict(component=comp,event=EVENT,source=str(path),source_sha256=checked['sha256'],dt=checked['dt_s'],npts=checked['samples'],duration=checked['end_time_s'],samples_path=str(samples),content_hash=digest))
    require(drv.analysis_clock(*data,DURATION,DT)==(DT,48,DURATION,39.96),'Trial clock changed')
    return evidence,data
def inspect(name, *, solved):
    case=load_case(STUDY/'Cases'/name)
    require(case.can_launch_analyses,'unlaunchable')
    from components.model.common_sections import require_current, STOREY_MM
    require_current(case.root)
    p=case.payload
    cfg=rd(case.config_path)
    study=cfg['member_scope']
    require(study['study']=='Depth650_4000' and study['layout']==name and study['hardware_mass']==False and 'connection_weights' not in cfg,'Wrong member model')
    require(cfg['outrigger_layout']['variant']==name and cfg['outrigger_layout']['damped']==(name=='M2'),'Wrong layout')
    require(len(p['diaphragms'])==25 and all(math.isclose(y,sum(STOREY_MM[:x])/1000,abs_tol=1e-8) for x,y in enumerate(sorted(v['master_xyz'][2]-p['base_z_m'] for v in p['diaphragms']),1)),'Storey levels')
    require(len(PROJECT_PRIMARY_32)==32 and set(PROJECT_PRIMARY_32).issubset(set(map(int,p['supports']))),'Supports')
    require(Counter(r['properties']['section']for r in p['frames']if r['category']!='BRACE')=={'Beam 650*1050':2964,'Beam 700*1050':16,'Beam 750*1050':144,'Beam 800*1050':32,'Beam 850*1050':32,'Beam 800*1150':16,'Beam 900*1150':40,'Beam 1100*1150':56,'Col 1300*1300':450},'Member schedule')
    require(len(p['shells'])==10400 and FLOOR_SHELL=='ShellDKGQ','Floor shells')
    require(sum(s['properties'].get('thickness')==.14 and s['properties']['material']=='M45' for s in p['shells'])==7000,'Floor schedule')
    require(sum(s['properties'].get('steel_plate_m')==.036 and s['properties']['thickness']==.6 and s['properties']['material']=='M45' for s in p['shells'])==3200,'Plated wall schedule')
    require(all(cfg[k]['Live']==.3 and cfg[k]['Roof Live']==0 for k in ['mass_factors','gravity_factors']),'Gravity profile')
    for key,val in {'Roof Live':0.,'Live':13824.,'Partition':18000.,'Wall':26100.,'Floor Finish':18000.}.items():
        require(math.isclose(p['gravity_by_pattern_kN'][key],val,abs_tol=1e-6),key)
    stages=[]
    if solved:
        status=rd(sorted(case.root.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))[-1])
        require(status['model_sha256']==case.model_sha256 and len(status['jobs'])==13 and any(r['key']=='GRAVITY' and r['status']=='DONE'for r in status['jobs']),'Missing gravity stage')
        stages=[s['key'] for s in status['jobs'] if s['status']=='DONE']
        src,=[row for row in rows(STUDY/'Build'/'SourceWeights.csv') if row['layout']==name]
        require(src['model_sha256']==case.model_sha256 and math.isclose(float(src['model_D_03L_kN']),p['total_downward_load_kN'],abs_tol=1e-5),'Preload mismatch')
    devices=[]
    if solved:require(len(stages)==13,'Incomplete checks')
    receipt=None
    if name=='M2':
        receipt=_receipt(case)
        # Only the exact nominated devices in this unsized, paired startup study.
        # Existing response grids refer to different geometries. They cannot qualify this building.
        from components.ui.opensees_studio_inputs import _identity
        from components.model.damper_hosts import trial_hosts
        review=rd(receipt)
        require(review['identity']==_identity(case) and review['layout']==name and review['grid']==[] and review['active'] is False,'Expected the unsized Depth650_4000 nomination')
        devices=[dict(leg,kind='FVD',tag=drv.DEVICE_TAG_BASE+i,nominal_cd=5200.,cd_factor=1.) for i,leg in enumerate(review['proposed'],1)]
        hosts=trial_hosts(case.root,case.model_sha256,case.config_sha256,cfg)
        require(sorted(str(d['source_frame']) for d in devices)==sorted(hosts),'Host mismatch')
        tags=drv.host_element_tags(p,devices)
        require(len(set(tags))==len(devices)==20 and len(set(x['tag']for x in devices))==20,'Expected 20 unique damper legs')
        require(sum(r['category']=='BRACE'for r in p['frames'])==20,'Unexpected steel legs')
        for d in devices:
            u=d['parameters']
            require(math.isclose(u['K'],362478.46104403114) and u['Cd']==5200 and u['alpha']==.4 and u.get('LGap',0)==0,'FVD parameters')
            i,j=[p['nodes'][str(d[x])]for x in ('node_i','node_j')]
            require(math.isclose(math.dist(i,j),math.hypot(3.,3.8)) and sorted([i[2],j[2]])==[48.,51.8],'Non-current FVD coordinates')
    else:
        require(name=='M0' and not any(r['category']=='BRACE' for r in p['frames']),'Not the undamped base')
    return case,devices,dict(layout=name,model_sha256=case.model_sha256,config_sha256=case.config_sha256,nomination_sha256=sha(receipt) if receipt else None,device_sizing='Not performed. Candidate properties only.',
        hardware_mass=False,preload_kN=p['total_downward_load_kN'],registered_stages=len(stages),
        PDelta=True,physical_supports=32,dt_s=DT,requested_s=DURATION,devices=devices,source_version=sha(Path(drv.__file__)))
def test(name,run,orientation):
    import openseespy.opensees as ops
    evidence,data=pair()
    c,dev,info=inspect(name,solved=run)
    if orientation=='YX':data=data[::-1]
    plan=drv.make_plan(event=EVENT,orientation=orientation,limit_state='ULS',duration_s=DURATION,dt_s=DT,cd=5200. if dev else None,
        level='ELASTIC_TOWER',host_policy='REPLACE',damping_percent=2.5,modes=40,tolerance=1e-7)
    print(name,c.model_sha256,'units g, factor 9.81',len(dev),'FVDs',flush=True)
    if not run:return
    target=ROOT/(name+'_'+orientation+'_'+str(time.time_ns()))
    target.mkdir(exist_ok=False)
    print('OUTPUT',target,flush=True)
    info.update(orientation=orientation,pair=evidence,level='ELASTIC_TOWER',solver=ops.version(),scope='Numerical startup. Elastic tower with P-Delta. Only FVDs nonlinear in this version.',
        score='No demand or design acceptance',plan={k:plan[k]for k in ['event','duration_s','dt_s','limit_state','method','host_policy','damping_percent','modes','tolerance']})
    save(target/'Evidence.json',info)
    os.chdir(target)
    r=drv.run_elastic_tower(c,plan,dev,data,target)
    save(target/'Partial.json',r)
    require(r['status']=='COMPLETED_TRUNCATED_TRIAL'and r['accepted_steps']==48 and r['accepted_s']==DURATION and r['devices']==r['hosts_removed']==len(dev),'Step count or replacement')
    grav=rd(target/'Gravity.json')
    require(grav['gravity_frozen'],'Gravity did not converge')
    modal=rd(target/'Modal.json')
    require(len(modal['periods_s'])==40 and len(modal['removed_hosts'])==len(dev),'Modal domain')
    for history in ('Story_and_Base_History.csv','Device_History.csv'):
        saved=rows(target/history)
        require(len(saved)==48 and all(math.isclose(float(r['time_s']),i*DT,abs_tol=1e-9)for i,r in enumerate(saved,1)),'Clock in '+history)
        require(all(math.isfinite(float(x))for row in saved for x in row.values()),'Nonfinite history')
    for item in r['device_peaks']:
        forces=[float(x[str(item['tag'])+'_force_kN']) for x in saved]
        strokes=[float(x[str(item['tag'])+'_piston_stroke_m']) for x in saved]
        work=sum(.5*(f+g)*(s-t)for f,g,s,t in zip(forces,[0]+forces,strokes,[0]+strokes))
        require(math.isclose(max(map(abs,forces)),item['force_kN']) and math.isclose(max(map(abs,strokes))*1e3,item['stroke_mm']) and math.isclose(work,item['energy_kJ'],abs_tol=1e-8),'Device readback')
    require(sha(c.model_path)==c.model_sha256 and sha(c.config_path)==c.config_sha256,'Changed during solve')
    save(target/'Verified.json',dict(info,completed=r['accepted_s'],steps=r['accepted_steps'],modal=modal,energy_balance=r['energy_balance'],readback='finite and synchronized',
        peak_force_kN=max((x['force_kN']for x in r['device_peaks']),default=None),peak_stroke_mm=max((x['stroke_mm']for x in r['device_peaks']),default=None),
        work_kJ=sum(x['energy_kJ']for x in r['device_peaks']),drift_screen=r['drift_screen'],base_shear_peak_kN=r['base_shear_peak_kN'],iterations=r['iterations'],subdivisions=r['subdivisions']))
    print('READBACK OK',name,r['accepted_steps'],r['accepted_s'],r['energy_balance'],flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('layout',choices=['M0','M2'])
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--orientation',choices=['XY','YX'],default='XY')
    args=parser.parse_args()
    test(args.layout,args.run,args.orientation)
