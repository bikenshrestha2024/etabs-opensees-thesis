"""Resume the isolated elastic series only after its original scheduler exits.
Only the missing spectrum combinations may be recovered. Original receipts
remain immutable. A completed solver receipt does not approve any design.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import psutil
import study

root = study.root.resolve()
base = study.base.resolve()
case = root / 'Cases/M0'
engine = root / 'Engine'
assert __debug__ and root.name == 'Preview50' and root.parent.name == 'Study28'
assert case.resolve().is_relative_to(root) and engine.resolve().is_relative_to(root)
assert root != Path.cwd().resolve()
plan = engine / 'components/model/run_all_checks.py'
old = b'"{scratch}", "--publish", "--state", state, *site_args]'
new = b'"{scratch}", "--publish", "--modes", "96", "--state", state, *site_args]'
reason = 'MRSM needs at least 90% mass participation below 33 Hz'
lock = base / 'Review.lock'
watch = base / 'Recovery.lock'

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, data):
    temp = path.with_suffix('.part')
    with temp.open('x', encoding='utf8') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
    assert not path.exists()
    temp.rename(path)

def initial():
    assert not (base / 'SolvedM0.json').exists()
    assert not any((root / 'Cases' / ('M'+i) / '09_SOFTWARE_DIAGNOSTICS/Run_All_Checks').exists()
                   and list((root / 'Cases' / ('M'+i)).glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
                   for i in '123456')
    built = read(base / 'BuiltM0.json')
    for field, key in [('Model_Data','model_sha256'), ('Model_Config','config')]:
        assert sha(case / f'OpenSees_Complete_{field}_V118.json') == built[key]
    status, = case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json')
    first = read(status)
    assert first['model_sha256'] == built['model_sha256'] and first['config_sha256'] == built['config']
    assert len(first['jobs']) == len({j['key'] for j in first['jobs']}) == 13
    assert sha(plan) == '049f655b5c5fe14cb858f7c6b9a0cf37ea75795a7213742768574dece8530cbb'
    assert plan.read_bytes().count(old) == 1
    assert sha(engine / 'components/nbc105/linear_foundation_combinations.py') == 'ce27febdf44a2141640642ff58cfae5f95e3f876f86575c33e1cebf28081ca55'
    assert '"--modes", type=int, default=96' in (engine / 'components/model/headless_stage_runs.py').read_text(encoding='utf8')
    assert any(j['key']=='COMBINATIONS_ULS' and j['status']=='FAILED' and reason in str(j['results']) for j in first['jobs'])
    assert (status.parent / 'Site_Values.json').is_file()
    return status, first

def failed(first):
    assert first['status']=='FINISHED WITH ERRORS'
    missed = [j for j in first['jobs'] if j['status']!='DONE']
    assert 1 <= len(missed) <= 2
    for job in missed:
        state = job['state']
        assert state in ('ULS','SLS') and job['key']=='COMBINATIONS_'+state
        assert job['status']=='FAILED' and reason in str(job['results'])
        assert any(v.startswith('[ESM] saved ') for v in job['results'])
    return missed

def verify(receipt, state, first):
    assert receipt['method']=='MRSM' and receipt['limit_state']==state
    assert all(receipt[key]==first[key] for key in ('model_sha256','config_sha256'))
    modal = receipt['modal']
    assert modal['modes']==96 and 0 < modal['modes_recovered'] <= 96
    assert all(90 <= modal['mass_percent'][a] <= 100.0001 for a in 'XY')
    return modal['mass_percent']

def retry():
    status, first = initial()
    jobs = failed(first)
    original = sha(status)
    site = status.parent / 'Site_Values.json'
    evidence = root / 'Recovery96'
    evidence.mkdir(exist_ok=False)
    os.chdir(engine)
    for job in jobs:
        state = job['state']
        out = evidence / state
        log = evidence / (state+'.log')
        command = ['-m','components.nbc105.linear_foundation_combinations', case, out,
                   '--publish','--state',state,'--site',site,'--modes','96','--mrsm-only']
        study.pause(2.6)
        start = time.monotonic()
        if not study.call(command,log):
            raise RuntimeError(f'Check {log} before continuing')
        receipt = out / 'MRSM/Linear_Combination_Source.json'
        mass = verify(read(receipt),state,first)
        assert (receipt.parent / 'All_32_Support_Combination_Responses.csv').stat().st_size > 200
        assert '[MRSM] saved ' in log.read_text(encoding='utf8',errors='replace')
        print(state, 'Verified 96-mode combination coverage', mass, flush=True)
        job['original_attempt'] = dict(job)
        job.update(status='DONE', command=list(map(str, [sys.executable,'-B',*command])),
                   output=str(receipt), log=str(log), pid=None, started=None,
                   seconds=time.monotonic()-start, mass_percent=mass,
                   results=['ESM retained from first run. MRSM recovered with 96 modes.'],
                   receipt_sha256=sha(receipt))
    assert sha(status)==original and all(j['status']=='DONE' for j in first['jobs'])
    first.update(status='FINISHED', source_sha256=original, source_path=str(status),
                 recovery='COMBINATIONS MRSM only', design_acceptance='NOT_VERIFIED')
    save(base / 'SolvedM0.json',first)
    # Only the isolated job planner changes for future cases. Never change the
    # shared engine, a live run, the M0 export runtime or the original log.
    update = plan.with_suffix('.pending')
    assert not update.exists() and plan.resolve().is_relative_to(engine)
    code = plan.read_bytes().replace(old,new)
    compile(code,str(plan),'exec')
    update.write_bytes(code)
    update.replace(plan)
    print('Continue Preview50 M1 M5 M6 M2 M3 M4 in sequence',flush=True)
    study.run('solve','156234')

def wait(pid):
    if lock.exists():
        assert int(lock.read_text())==pid
        proc=psutil.Process(pid)
        assert any(a.lower().endswith('study.py') for a in proc.cmdline())
        assert proc.cmdline()[-2:]==['solve','0156234']
        print('Waiting for Preview50 scheduler',pid,flush=True)
        proc.wait()
    assert not lock.exists()

if __name__=='__main__':
    initial()
    if sys.argv[1:]==['--check']:
        print('Verified isolated engine, job plan, site, assembly and first ULS attempt')
    else:
        assert len(sys.argv)==2 and sys.argv[1].isdecimal()
        with watch.open('x') as f:
            f.write(str(os.getpid()))
        try:
            wait(int(sys.argv[1]))
            with lock.open('x') as f:
                f.write(str(os.getpid()))
            try:
                retry()
            finally:
                lock.unlink()
        finally:
            watch.unlink()
