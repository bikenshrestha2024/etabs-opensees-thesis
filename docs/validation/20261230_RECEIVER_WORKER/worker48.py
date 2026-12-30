"""One isolated A/B M5 short window. No dispatcher. Default mode verifies inputs only."""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import tempfile
import sys
import time

if not __debug__ or os.name != 'nt':
    raise RuntimeError("Use Windows with assertions enabled")
import msvcrt
import psutil
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
APP = Path.cwd().resolve()
L5 = OUT/'Study42/Trials'
AD = OUT/'Study47/Adapter'
PROXY = OUT/'Study47/Proxy'
PAIR_PIN = "e114c7bbe68d3a4945ccf05c1e467e0413eaf7c4c10b66eedb98d14797381abb"
RUNTIME_PIN = "24927901459e884c8e4ab0d49d4e271daf36df9abf0cf83f9b5d91659887a4a3"
PREFLIGHT = {
    'A': '311a9c44c8d7ecf124db2cffa5ff07a470d8873027b6d070e4435e6c197b009c',
    'B': '2e6e47b302d1eb1b0541b74135316465bd3386101bfa547b7dfff51aba2b1df4'}
# These are independent pins of the *verified* unloaded TBI receipts. No auto-discovery.
REVIEWED = {}
LOCKS = (L5/'Continuation.lock', L5/'M5Batch.lock', L5/'BatchGate.lock',
         L5/'L5SingleCase.lock', L5.parent/'Kocaeli/SingleCase.lock', L5.parent/'Admission.lock')
GIB = 2**30


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def module(name, path, expected):
    require(path.resolve() == path and sha(path) == expected, 'Unverified module '+str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def prior_done(target):
    """An unverified reservation is never an invitation to resume or start another job."""
    receipt = target/'Finished.json'
    require(target.resolve() == target and receipt.is_file(), 'Outstanding reservation '+target.name)
    f = json.loads(receipt.read_bytes())
    run = target/f['run']
    gate = f['gate']
    require(run.resolve().parent == target and sha(run/'Completed.json') == f['completed_sha256']
            and gate['status']=='TRUNCATED_DIAGNOSTIC' and not gate['full_record_completed']
            and gate['time_monotonic'] and gate['accepted_channels_finite']
            and gate['accepted_states'] > 1, 'Unverified completion '+target.name)


def collision(args):
    names = {Path(v).name.lower() for v in args}
    return bool(names & {'runner.py','other.py','continuation.py','m5_batch.py','isolated.py','proxy96.py',
                         'batch46.py','elastic_pair.py','l5_gate.py','nonlinear_run.py','run_trials.py',
                         'proxy47.py','worker48.py','nonlinear_demand.py','run_all_checks.py',
                         'building_exploratory.py','run_nonlinear_rc.py','run_demand.py','follow46.py'}
                or any('outriggerbeams' in v.lower() or 'headless_stage_runs' in v.lower() for v in args))


def idle(base, reserved=None):
    base.holds()
    for root in (HERE,HERE.parent,AD,PROXY,PROXY.parent,OUT/'Study46',OUT/'Study46/BuildPair'):
        require(not any((root/k).exists() for k in ('STOP','Pause','PAUSE_STARTS')), 'Hold in '+str(root))
    for root in (L5/'Runs',HERE/'Runs'):
        for folder in root.glob('*'):
            if folder != reserved:
                prior_done(folder)
    for p in psutil.process_iter(['name','cmdline']):
        if p.pid == os.getpid() or not (p.info['name'] or '').lower().startswith('python'):
            continue
        args = p.info['cmdline']
        require(args, 'Unknown interpreter '+str(p.pid))
        require(not collision(args), f'Occupied by {p.pid} born {p.create_time()}')
    for path in HERE.glob('*.admission.json'):
        folder=HERE/'Runs'/path.name.removesuffix('.admission.json')
        require(folder==reserved or (folder/'Finished.json').is_file(), 'Pending reservation '+path.name)
    for location in (OUT/'OutriggerBeams').glob('*/Nonlinear/Runs/*'):
        require((location/'Finished.json').is_file(),'Independent trial pending '+location.name)
    for file in (OUT/'Study46/BuildPair/EA').glob('*/Elastic/*Resources.json'):
        entry = base.read(file)
        pid = entry['pid']
        require(not psutil.pid_exists(pid) or psutil.Process(pid).create_time() != entry['started'],
                'Elastic controller still active')
    require(psutil.Process().username() == psutil.Process(base.read(OUT/'Study36/DispatcherPaused.json')['dispatcher']).username(),
            'Different process owner')


def headroom(job, sample):
    require(not any(sample[k] for k in ('workers','elastic','C36')), 'Concurrent analysis')
    p = job['plan']
    steps = math.ceil(p['duration_s']/p['dt_s'])+1
    # Additional allowance for subdivisions, native output and temporary ZIP staging.
    extra = 2*(2*steps*(93616+50000)+int(145035232*p['duration_s']/7.5)+200*1024**2)
    require(sample['disk'] > 18 + extra/GIB, 'Disk gate including staging')
    require(sample['ram'] > 5 and sample['commit'] > 6, 'Memory headroom')


def check_files(pair, label, job, arm):
    pair.sources()
    pair.checked(HERE/'runtime48.py',RUNTIME_PIN)
    pair.checked(AD/'pair47.py',PAIR_PIN)
    pair.checked(arm.case/pair.DATA,job['model_sha256'])
    pair.checked(arm.case/pair.CFG,job['config_sha256'])
    pair.checked(PROXY/label/'Verified.json',REVIEWED[label])
    pair.checked(arm.header,arm.pin['header'])


def input_set(pair, base, key):
    label = key[3]
    pair.guard()
    pair.sources()
    base.holds()
    built = pair.model_sources(label)
    file = pair.checked(AD/f'Preflight{label}.json',PREFLIGHT[label])
    receipt = pair.read(file)
    jobs = pair.motion_jobs(label)
    require(receipt['variant']==label and receipt['adapter_sha256']==PAIR_PIN
            and receipt['handoff']=={name:pair.digest(job) for name,job in jobs.items()}
            and not receipt['enable'] and not receipt['solver_run'], 'Held plan mismatch')
    job = jobs[key]
    parent, records = base.select('L5R40'+key[4:])
    require(pair.digest(parent)==job['parent_job_sha256'] and job['plan']==parent['plan']
            and not job['enable'] and parent['layout']=='M5','Parent or motion mismatch')
    arm = pair.arm_profile(label,built)
    physical = pair.trace(label,arm)
    require(all(receipt[k]==v for k,v in physical.items()), 'Assigned sections changed')
    return label,job,records,arm


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('job')
    choices = parser.add_mutually_exclusive_group()
    choices.add_argument('--inspect',action='store_true')
    choices.add_argument('--resources',action='store_true')
    choices.add_argument('--run-one',action='store_true')
    args = parser.parse_args()
    require(HERE==APP.parent/'outputs/Study48/Worker' and sys.executable and
            Path(sys.executable).resolve()==Path('D:/condaenvs/etabs_env312/python.exe').resolve(), 'Wrong host')
    key=args.job
    require(re.fullmatch(r'R46[AB]_M5_[A-Za-z0-9-]+_(XY|YX)_ULS_[12]',key), 'Unsupported identifier')
    pair=module('pair47',AD/'pair47.py',PAIR_PIN)
    pair.guard()
    pair.sources()
    base=module('baseline42',L5/'runner.py',pair.PINS['Study42/Trials/runner.py'])
    scratch=HERE/'Scratch'
    require(scratch.resolve()==scratch,'Scratch link')
    scratch.mkdir(exist_ok=True)
    for field in ('MPLCONFIGDIR','TEMP','TMP','TMPDIR'):
        os.environ[field]=str(scratch)
    tempfile.tempdir=str(scratch)
    label,job,records,arm=input_set(pair,base,key)
    runtime = module('runtime48',HERE/'runtime48.py',RUNTIME_PIN)
    if not (args.inspect or args.resources or args.run_one):
        runtime._assignment(arm,job)
        contract=runtime._source_contract(pair,arm)
        require(len(contract['support_tags'])==32 and len(set(contract['support_tags']))==32
                and contract['weight_kN']>0 and contract['braces']==112,'Baseline mismatch')
        ordered=runtime._oriented(pair,job,records)
        runtime._offline()
        print('Verified physical inventory and motion',key,'weight kN',contract['weight_kN'],
              'components',[r['component'] for r in ordered],flush=True)
        print('OFFLINE',key,pair.digest(job),'reviewed proxy',label in REVIEWED,'solver_run',False)
        return
    require(label in REVIEWED, 'Awaiting independent unloaded TBI review')
    pair.PROXY_PINS = dict(REVIEWED)
    pair.bind_proxy(arm,label)
    script = sha(Path(__file__))
    check_files(pair,label,job,arm)
    trial = HERE/'Runs'/key
    dry = HERE/'Inspection'/key
    for path in (trial,dry):
        require(path.resolve()==path,'Linked target')
    require(not trial.exists() and not (HERE/(key+'.admission.json')).exists(),'One use only')
    def ready():
        require(sha(Path(__file__))==script, 'Worker changed')
        check_files(pair,label,job,arm)
        base.holds()
        if not args.inspect:
            idle(base,trial)
            headroom(job,base.sample())
    if args.inspect:
        require(not dry.exists(), 'Already inspected')
        return runtime.execute(pair,arm,label,job,records,dry,True,ready,script)
    require((dry/'Identity.json').is_file(),'No prior solver-boundary inspection')
    with ExitStack() as stack:
        for path in LOCKS:
            require(path.is_file() and path.resolve()==path,'Missing or linked lock')
            handle=stack.enter_context(path.open('rb'))
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        samples=[]
        for i in range(3):
            if i:
                time.sleep(30)
            idle(base)
            item=base.sample()
            headroom(job,item)
            samples.append(item)
        require(not trial.exists() and pair.motion_jobs(label)[key]==job,'Job changed')
        if args.resources:
            return
        require(args.run_one, 'Explicit job request required')
        ready()
        reservation=HERE/(key+'.admission.json')
        require(reservation.resolve()==reservation,'Linked reservation')
        receipt=dict(job_sha256=pair.digest(job),worker_sha256=script,runtime_sha256=RUNTIME_PIN,
                     pid=os.getpid(),created=psutil.Process().create_time(),samples=samples,
                     inspection_sha256=sha(dry/'Identity.json'),proxy_sha256=REVIEWED[label])
        with reservation.open('x',encoding='utf-8') as f:
            json.dump(receipt,f,sort_keys=True,allow_nan=False)
        return runtime.execute(pair,arm,label,job,records,trial,False,ready,script)


if __name__ == '__main__':
    main()
