"""Continue a Taper17 run only after the 48-mode controller exits.
Run from the checkout. Preserve the 40 and 48 mode files. Only M0's failed ULS
stage uses an independent modal retry. All layouts retain their own identities.
"""
from pathlib import Path
import sys, json, time, os, hashlib, psutil
root=Path(__file__).resolve().parents[1]/'Taper17'
sys.path.insert(0,str(root/'Build'))
import study as s
assert root==s.root and __debug__
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):
    tmp=p.with_suffix('.partial')
    tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    assert not p.exists()
    tmp.rename(p)
def wait():
    pid=int((Path(__file__).parent/'elastic48.pid').read_text())
    if psutil.pid_exists(pid):
        p=psutil.Process(pid)
        assert any('continue48.py'in a for a in p.cmdline())
        print('Waiting for the end of the SLS stages',pid,flush=True)
        p.wait()
    for proc in psutil.process_iter(['cmdline']):
        argv=' '.join(proc.info['cmdline']or [])
        if 'components.model.run_all_checks' in argv and 'Taper17'in argv and 'M0'in argv and proc.name().lower().startswith('python'):
            raise RuntimeError('Existing scheduler')
def archive(kind,n):
    folder=case/kind/'RUNS/ULS'
    dst=root/f'M0_first{n}'/kind/'RUNS/ULS'
    assert folder.resolve().is_relative_to(case) and dst.resolve().is_relative_to(root) and not dst.exists()
    dst.parent.mkdir(parents=True,exist_ok=True)
    folder.rename(dst)
def retry():
    state=read(attempt/'Status.json')
    assert {j['key']for j in state['jobs']if j['status']!='DONE'}=={'MRSM_ULS'}
    assert state['model_sha256']==built['model_sha256'] and state['config_sha256']==built['config']
    stat=attempt/'DRIFT_ULS/ESM_Drift_and_PDelta.json'
    assert read(stat)['model_sha256']==built['model_sha256'] and read(stat)['config_sha256']==built['config']
    prev,=(case/'04_MODAL/RUNS/ULS').rglob('NBC105_Modal_V111.json')
    assert read(prev)['returned_modes']==48 and read(prev)['cumulative_UY_percent']<90
    failed,=(case/'05_MRSM/RUNS/ULS').rglob('MRSM_Run_V132.log')
    assert 'modal mass is below 90 percent' in failed.read_text(errors='ignore')
    archive('04_MODAL',48)
    archive('05_MRSM',48)
    module='components.model.headless_stage_runs'
    stages={}
    for n in (96,160,240):
        s.pause(2.3 if n<=96 else 3.0)
        args=[case,'--state','ULS','--modes',str(n)]
        assert s.call(['-m',module,'MODAL',*args],root/f'M0_modal{n}.log')
        path,=(case/'04_MODAL/RUNS/ULS').rglob('NBC105_Modal_V111.json')
        data=read(path)
        assert data['model_sha256']==built['model_sha256'] and data['returned_modes']==n
        mass=[data['cumulative_U'+a+'_percent']for a in 'XY']
        print('Modes',n,'mass',mass,flush=True)
        if min(mass)<90:
            archive('04_MODAL',n)
            continue
        stages['MODAL_ULS']=dict(key='MODAL_ULS',status='DONE',output=str(path),sha256=sha(path),modes=n,mass=mass)
        s.pause(2.3 if n<=96 else 3.0)
        assert s.call(['-m',module,'MRSM',*args,'--static',stat],root/f'M0_spectrum{n}.log')
        result,=(case/'05_MRSM/RUNS/ULS').rglob('MRSM_Results_V132.json')
        vals=read(result)
        assert set(vals)=={a+'_E'+e for a in 'XY'for e in ('0','minus','plus')}
        assert all(v['model_sha256']==built['model_sha256'] and len(v['modal_rows'])==n for v in vals.values())
        stages['MRSM_ULS']=dict(key='MRSM_ULS',status='DONE',output=str(result),sha256=sha(result),modes=n,static_sha256=sha(stat))
        break
    assert len(stages)==2,'Modal mass insufficient'
    orig=read(case/'09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/20261228_222242_771221/Status.json')
    jobs={j['key']:j for src in (orig,state)for j in src['jobs']}
    jobs.update(stages)
    assert len(jobs)==13 and all(j['status']=='DONE'for j in jobs.values())
    write(done,dict(combined=True,model_sha256=built['model_sha256'],config_sha256=built['config'],
        jobs=list(jobs.values()),independent_uls=list(stages),design_acceptance=False))
if __name__=='__main__':
    wait()
    os.chdir(root/'Engine')
    case=root/'Cases/M0';built=read(s.base/'BuiltM0.json')
    assert sha(case/'OpenSees_Complete_Model_Data_V118.json')==built['model_sha256']
    assert sha(case/'OpenSees_Complete_Model_Config_V118.json')==built['config']
    attempt=case/'09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/20261228_224805_471477'
    done=s.base/'SolvedM0.json'
    if not done.exists():retry()
    assert 'independent_uls'in read(done)
    dual=root.parent/'Dual17/dual17.py'
    raw=dual.read_text(encoding='utf8')
    mark='    if not jobs:'
    if 'independent_uls' not in raw:
        assert raw.count(mark)==1
        raw=raw.replace(mark,"""    receipt=study/'Build'/('Solved'+name+'.json')
    if receipt.exists() and 'independent_uls'in load(receipt):
        record=load(receipt)
        assert all(record[k]==ids[k] for k in ('model_sha256','config_sha256'))
        for step in record['jobs']:
            if step['key'] in record['independent_uls']:
                assert sha(Path(step['output']))==step['sha256']
                jobs[step['key']]=(step,receipt)
    if not jobs:""")
        old="(48 if 'Taper17' in root.parts else 40)"
        assert raw.count(old)==2
        raw=raw.replace(old,"(next(j['modes'] for j in load(root.parents[1]/'Build/SolvedM0.json')['jobs'] if j['key']=='MODAL_ULS') if 'Taper17' in root.parts and root.name=='M0' and state=='ULS' else "+old+")")
        dual.write_text(raw,encoding='utf8')
    for check in [[root.parent/'Dual17'/'quarter17.py',root,'M0'],[root.parent/'Cage17'/'check.py',root,'M0'],[dual,root]]:
        s.pause(1.9)
        if not s.call(check,root/'M0_review.log'):print('Review failed',check,flush=True)
    s.run('solve','135624')
