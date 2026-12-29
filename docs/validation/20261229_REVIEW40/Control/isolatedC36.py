"""Isolated thesis validation, M5 only. No production commands or time-history launch."""
import csv,ctypes,hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
import psutil
if not __debug__ or sys.platform!='win32':
    raise RuntimeError("Use the original Windows environment with assertions")
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',
                  MKL_THREADING_LAYER='SEQUENTIAL',OPENSEES_LINTEL_FY_MPA='550',PYTHONDONTWRITEBYTECODE='1')
repo=Path.cwd()
out=(repo.parent/'outputs').resolve()
root=out/'Study40/Control'
dest=out/'Study40/Control/Elastic'
case=root/'Cases/M5'
engine=root/'Engine'
assert case.resolve()==case and engine.resolve()==engine and case.is_dir()
def sha(f):
    with f.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def check():
    for f in ('Depth650_4000','Study33/TrialF'):
        assert (out/f/'Cases/Nonlinear_Queue/PAUSE_STARTS').is_file()
    assert sha(engine/'components/model/run_all_checks.py')=='d7d915d1adfc5e5c20c2bd5ccc2ae940e9ea58ca3adf03f7a035e8ec8fab299c'
    assert sha(engine/'components/model/common_sections.py')=='57c1a25668158facf8735cdf60a53b4042a460cb1467fc9acde433660447f6d4'
    assert sha(engine/'components/model/headless_stage_runs.py')=='a658e293947b4493cff17e75d1f1f813e0b8177fdcce4d297298801620699d56'
    for fn,digest in [('Data','a7d57acecf3a4278ede51d0fbc09fd76ce78e4d144a23da462da14f2bead9918'),
                      ('Config','301795b5afd8f10c93a523346aa74b0816fe845da44e524d9e828ff7509e2729')]:
        assert sha(case/('OpenSees_Complete_Model_'+fn+'_V118.json'))==digest
    cfg=read(case/'OpenSees_Complete_Model_Config_V118.json')
    assert cfg['member_scope']['study']=='C36R40' and cfg['member_scope']['layout']=='M5'
    core=cfg['core_trial']
    assert core['plate_schedule_mm']==[55]*0+[36]*25 and set(core['plate_by_object_mm'].values())==set(core['plate_schedule_mm']) and len(core['plate_by_object_mm'])==275
    assert len(core['beam_shell_objects'])==100 and core['chs_basis']=='CHS_IS800_PIN_V1'
    lintel=Path('engineering/model_candidates/lintel_wall_objects.json')
    assert sha(engine/lintel)==sha(case/'OpenSees_Runtime_V118'/lintel)
    assert not (root/'Build/Elastic.lock').exists()
def resources():
    class Mem(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ('phys','free','commit','commitFree','virt','vfree','extended')]
    m=Mem();m.size=ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    v=[round(t/2**30,4)for t in [m.free,m.commitFree,shutil.disk_usage(dest).free]]
    print('Available RAM, commit, disk (GiB)',*v,flush=True)
    return v
def receipt():
    return set(case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
def run():
    check()
    dest.mkdir(parents=True,exist_ok=True)
    assert len(sys.argv)==2 and sys.argv[1] in ('baseline','spectrum')
    phase=sys.argv[1]
    first=phase=='baseline'
    before=receipt()
    if first:assert not before
    else:
        assert len(before)==1
        prior=read(next(iter(before)))
        assert prior['status']=='FINISHED' and all(r['status']=='DONE'for r in prior['jobs'])
        assert {r['key']for r in prior['jobs']}=={'GRAVITY','LOAD_PATH','MODAL_ULS'}
    stages=['GRAVITY','MODAL']if first else ['IS_INITIAL','COMBINATIONS','RAYLEIGH','DRIFT','MRSM']
    log=dest/(phase+'.log')
    assert not log.exists()
    checks=[]
    for i in range(3):
        if i:time.sleep(15)
        ram,head,disk=resources()
        if ram<(3.0 if first else 4.25) or head<5 or disk<18:raise SystemExit(2)
        checks.append((ram,head,disk))
    check()
    assert receipt()==before
    cmd=[sys.executable,'-B','-m','components.model.run_all_checks',str(case),'--stages',*stages,'--states','ULS','--workers','1']
    with log.open('xb') as stream:
        with (dest/(phase+'Resources.json')).open('x') as fp:json.dump(checks,fp)
        print('Starting isolated M5',stages,flush=True)
        subprocess.run(cmd,cwd=engine,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.IDLE_PRIORITY_CLASS,check=True)
    status,=receipt()-before
    data=read(status)
    check()
    assert data['model_sha256']==read(root/'Build/BuiltM5.json')['model_sha256']
    assert data['status']=='FINISHED' and all(r['status']=='DONE' for r in data['jobs'])
    assert {r['key']for r in data['jobs']}==({'GRAVITY','LOAD_PATH','MODAL_ULS'} if first else {'IS_INITIAL','COMBINATIONS_ULS','RAYLEIGH_ULS','DRIFT_ULS','MRSM_ULS'})
    (dest/(phase+'Receipt.json')).write_bytes(status.read_bytes())
    print('Verified',phase,flush=True)
if __name__=='__main__':run()
