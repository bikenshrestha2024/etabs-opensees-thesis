"""Paired M6 P36 Loma Prieta windows, isolated from the Studio queue.
Run from project root. Inspect checks inputs through the solver call boundary.
Watch waits for sustained headroom before a single low-priority held run.
"""
from pathlib import Path
import datetime, hashlib, json, os, shutil, sys, time
from unittest.mock import patch
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
os.environ.pop('KMP_DUPLICATE_LIB_OK',None)
import psutil
ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'Depth650_4000'
M6 = BASE/'Cases/M6'
sys.path.insert(0,str(Path.cwd()))
for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
if os.name=='nt':
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
def load(p):
    return json.loads(p.read_bytes())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def log(*args):
    print(datetime.datetime.now().isoformat(timespec='seconds'),*args,flush=True)
def headroom():
    return psutil.virtual_memory().available/2**30,shutil.disk_usage(ROOT).free/2**30
def wait_for_memory(di):
    enough=0
    check=0
    while enough<3:
        ram,disk=headroom()
        enough=enough+1 if ram>=4.25 and disk>=18 else 0
        if check%10==0 or enough:
            log(di,'waiting',round(ram,2),'GiB available, need 4.25 GiB free for three samples',enough)
        if enough<3:time.sleep(30)
        check+=1
class Inspected(BaseException):
    pass
def compare(di,inspect):
    from components.nonlinear_time_history import damped_outrigger as runner, building_exploratory as building
    origin=runner.runs_folder(M6)
    originals=[p for p in origin.glob('M6_Loma-Prieta_'+di+'_ULS_*') if (p/'Completed.json').is_file() and load(p/'Inputs.json')['plan']['beam_axial']==1.e-5]
    old,=originals
    card=load(old/'Inputs.json')
    ref=load(old/'Nonlinear_RC_Config.json')
    assert card['plan']['peak_window'] and card['plan']['peak_part']==1 and card['plan']['event']=='Loma Prieta'
    assert ref['beam_axial_stiffness_ratio']==1.e-5 and ref['dt_s']==.0025 and ref['convergence_tolerance']==1.e-7
    assert len(card['devices'])==40 and card['layout']=='M6'
    plan=dict(card['plan'],beam_axial=1.)
    target=ROOT/('Preflight' if inspect else 'Held')/di
    assert not target.is_symlink() and target.resolve().is_relative_to(ROOT)
    if not inspect and target.exists():raise RuntimeError('Existing attempt. Inspect before repeating.')
    target.mkdir(parents=True,exist_ok=True)
    shutil.copytree(origin/'Coupling_Beam_Demand',target/'Coupling_Beam_Demand',dirs_exist_ok=inspect)
    solve=building.run
    def paired(config):
        out=Path(config['output_dir']).parent
        assert out.parent.resolve()==target.resolve() and Path(config['live_control_folder']).parent==out
        new=load(out/'Inputs.json')
        assert new==dict(card,plan=plan),[k for k in new if new[k]!=card.get(k)]
        cfg=load(out/'Nonlinear_RC_Config.json')
        paths={'output_dir','live_control_folder','reinforcement_design','wall_boundary_manifest'}
        changed={k for k in set(cfg)|set(ref) if cfg.get(k)!=ref.get(k)}
        assert cfg['beam_axial_stiffness_ratio']==1 and changed-paths=={'beam_axial_stiffness_ratio'},changed
        for k in ['reinforcement_design','wall_boundary_manifest']:
            assert sha(Path(cfg[k]))==sha(Path(ref[k]))
        for p,r in zip(('x_path','y_path'),sorted(new['records'],key=lambda x:x['component']),strict=True):
            assert sha(Path(cfg[p]))==r['source_sha256']
        evidence=dict(layout='M6',event='Loma Prieta',orientation=di,source=old.name,
            model_sha256=card['model_sha256'],config_sha256=card['config_sha256'],baseline=sha(old/'Nonlinear_RC_Config.json'),
            trial=sha(out/'Nonlinear_RC_Config.json'),changed_parameters=sorted(changed-paths),
            ratios=[1.e-5,1.],start_s=plan['start_s'],duration_s=plan['duration_s'],dt_s=ref['dt_s'],tolerance=ref['convergence_tolerance'],
            fvd_count=40,preflight_only=inspect)
        (target/'Identity.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf8')
        log(di,'matched inputs',sorted(changed-paths))
        if inspect:raise Inspected
        assert {k:v for k,v in evidence.items() if k not in ('trial','preflight_only')}=={k:v for k,v in load(ROOT/'Preflight'/di/'Identity.json').items() if k not in ('trial','preflight_only')}
        ram,disk=headroom()
        if ram<3.5 or disk<18:wait_for_memory(di)
        return solve(config)
    with patch.object(runner,'runs_folder',lambda root:target),patch.object(building,'run',paired):
        try:runner.run(M6,plan,expected_model_sha256=card['model_sha256'])
        except Inspected:
            if not inspect:raise
            return
        assert not inspect
    out,=target.glob('M6_Loma-Prieta_*')
    assert (out/'Completed.json').is_file()
    log(di,'completed',out.name)
if __name__=='__main__':
    assert __debug__ and (Path.cwd()/'components/model').is_dir()
    mode,=sys.argv[1:]
    assert mode in ('inspect','watch')
    from components.nonlinear_time_history.batch_execution import _native_worker_environment
    worker_env=_native_worker_environment()
    for key in ('MKL_THREADING_LAYER','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        assert worker_env[key]==os.environ[key],key
    if mode=='watch':
        # Refuse overlapping launches, even before the first output folder exists.
        with (ROOT/'WatchOnce.json').open('x') as marker:
            json.dump(dict(pid=os.getpid(),started=psutil.Process().create_time(),MKL=os.environ['MKL_THREADING_LAYER']),marker)
    for d in ('XY','YX'):
        if mode=='watch':
            prior=load(ROOT/'Preflight'/d/'Identity.json')
            assert prior['preflight_only'] and prior['orientation']==d
            original=load(ROOT.parent/'Study18'/'Preflight'/d/'Identity.json')
            assert {k:v for k,v in original.items() if k!='trial'}=={k:v for k,v in prior.items() if k!='trial'}
            wait_for_memory(d)
        compare(d,mode=='inspect')
