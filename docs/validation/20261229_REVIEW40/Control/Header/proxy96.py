"""Isolated C36R40 M5, dedicated ULS TBI 96-mode proxy. Read-only unless explicitly requested.
Run from the project repository root. No queue, dispatcher or time-history capabilities.
"""
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import header as guard
from header import check, digest, read

MODEL = 'a7d57acecf3a4278ede51d0fbc09fd76ce78e4d144a23da462da14f2bead9918'
CONFIG = '301795b5afd8f10c93a523346aa74b0816fe845da44e524d9e828ff7509e2729'
OBJECTS = 'engineering/model_candidates/lintel_wall_objects.json'
PIN = {
    'components/model/lintel_demand_opensees.py':'123115c8cd6c9722e4f02dcfebe3ece3cc3ddfed16413c2b6cf90656cd24c97f',
    'components/model/lintel_beam_hinge.py':'91c1ac9acbcf03eb8bcf9c37f9c5f0606da7629d1b9c16a571df0fb8a04c9638',
    'components/model/assembly.py':'0ee39b3943417f0f9fffee0f5f83789a5a4717714ddc78783e8d4f1cf6c6895c',
    'components/model/run_all_checks.py':'d7d915d1adfc5e5c20c2bd5ccc2ae940e9ea58ca3adf03f7a035e8ec8fab299c',
    'components/model/headless_stage_runs.py':'a658e293947b4493cff17e75d1f1f813e0b8177fdcce4d297298801620699d56',
    'components/model/common_sections.py':'57c1a25668158facf8735cdf60a53b4042a460cb1467fc9acde433660447f6d4',
    OBJECTS:'a4d14564a223f3d62c6ae963759d5aa60d315f3614ead3437a5f077debfc7a52',
    'components/shared/eigen_solver.py':'8fd38635f1a13e751ba823008b1dc351d5f736a8e73ae13b959d2296d938977f',
    'components/response_spectrum/model_analysis.py':'aacce46fe82c82a1dada866960d7b756f233f23c97814c5e74e826336ebbf7b6',
    'components/nonlinear_time_history/wall_steel_plates.py':'ee6c3a0ac69c0fb4bae19949a49f78ea5ad063284a33beda82fb3afc74c84c0b',
}
OUT = (Path.cwd().parent / 'outputs').resolve()
ROOT = OUT / 'Study40/Control'
ENGINE = ROOT / 'Engine'
CASE = ROOT / 'Cases/M5'
DEST = OUT / 'Study40/Control/Header'
BASE = OUT / 'Study40/Control/Elastic/baselineReceipt.json'
LOCK = ROOT / 'Build/Elastic.lock'
MODES = 96

def setup():
    for k in list(os.environ):
        if k.startswith('OPENSEES_'):
            del os.environ[k]
    for k in ('OMP_NUM_THREADS','OMP_THREAD_LIMIT','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
              'NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        os.environ[k] = '1'
    os.environ.update(guard.SWITCHES, MKL_THREADING_LAYER='SEQUENTIAL', MKL_DYNAMIC='FALSE',
                      PYTHONDONTWRITEBYTECODE='1', OPENSEES_LINTEL_BEAM_HINGE='TBI')
    import psutil
    local = psutil.Process()
    if sys.platform == 'win32':
        local.nice(psutil.IDLE_PRIORITY_CLASS)
    else:
        os.nice(19)
    if hasattr(local, 'cpu_affinity'):
        local.cpu_affinity([local.cpu_affinity()[-1]])
    sys.path.insert(0, str(ENGINE))

def inputs(*, locked=False):
    for p in (CASE, ENGINE, DEST, ROOT/'Build', BASE.parent):
        check(p.is_dir() and p.resolve() == p, 'Missing or redirected isolated folder')
    for s in ('Depth650_4000','Study33/TrialF'):
        check((OUT/s/'Cases/Nonlinear_Queue/PAUSE_STARTS').is_file(),'Pause markers required')
    check(LOCK.exists() == locked, 'Elastic lock mismatch')
    for fn, expected in PIN.items():
        check(digest(ENGINE/fn) == expected, 'Engine fingerprint mismatch at '+fn)
    check(digest(CASE/'OpenSees_Runtime_V118'/OBJECTS) == PIN[OBJECTS], 'Case object mismatch')
    for key, value in [('Data', MODEL), ('Config', CONFIG)]:
        check(digest(CASE/('OpenSees_Complete_Model_'+key+'_V118.json')) == value, 'M5 input mismatch')
    cfg = read(CASE/'OpenSees_Complete_Model_Config_V118.json')
    core = cfg['core_trial']
    check((cfg['member_scope']['study'], cfg['member_scope']['layout']) == ('C36R40','M5')
          and cfg['outrigger_layout']['damped'] is False, 'Wrong study, layout or FVD state')
    check(len(core['plate_by_object_mm']) == 275 and set(core['plate_by_object_mm'].values()) == set(core['plate_schedule_mm']) and core['plate_schedule_mm'] == [55]*0+[36]*25
          and len(core['beam_shell_objects']) == 100 and core['chs_basis'] == 'CHS_IS800_PIN_V1',
          'Wrong plate, header or brace assignment')
    check(read(DEST/'TBI_ULS.json') == guard.TBI, 'Wrong spectrum specification')

def validate_modal(d):
    check((d['model_sha256'],d['model_config_sha256']) == (MODEL,CONFIG), 'ULS modal identity mismatch')
    support = d['selected_support_case_verification']
    check(d['limit_state'] == 'ULS' and d['gravity_profile'] == 'SEISMIC_SOURCE'
          and d['seismic_mass_policy'] == 'SOURCE_DISTRIBUTED'
          and support['selected_profile'] == 'PHYSICAL_32' and support['actual_supports'] == 32,
          'Modal state, mass or supports mismatch')
    check(d['requested_modes'] == d['returned_modes'] == len(d['rows']) == MODES
          and d['modes_at_or_above_33_Hz'] == [], 'Modal count or frequency cutoff mismatch')
    ratios = {a:d['cumulative_U'+a+'_percent'] for a in 'XY'}
    check(all(guard.finite(ratios[a]) and 90 <= ratios[a] <= 100.0001
              and d['U'+a+'_90_percent_reached'] is True
              and 1 <= d['first_mode_reaching_target'][a] <= MODES for a in 'XY'), 'Modal coverage below 90%')
    return ratios

def modal_gate():
    check(BASE.is_file(), 'ULS baseline receipt pending')
    previous = read(BASE)
    check((previous['model_sha256'],previous['config_sha256']) == (MODEL,CONFIG), 'Wrong baseline identity')
    jobs = previous['jobs']
    check(previous['status'] == 'FINISHED' and len(jobs) == 3 and all(j['status']=='DONE' for j in jobs)
          and {j['key'] for j in jobs} == {'GRAVITY','LOAD_PATH','MODAL_ULS'}, 'Incomplete baseline stages')
    status = sorted(CASE.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))
    check(all(read(p)['status']=='FINISHED' for p in status) and sum(digest(p)==digest(BASE) for p in status)==1,
          'Active job or unverified M5 baseline')
    name = Path(next(j for j in jobs if j['key']=='MODAL_ULS')['output']).name
    check(re.fullmatch(r'[a-zA-Z0-9_-]+', name), 'Invalid modal output tag')
    modal = CASE/'04_MODAL/RUNS/ULS'/name/'02_RESULTS/NBC105_Modal_V111.json'
    check(modal.is_file() and modal.resolve()==modal,'Missing or redirected modal file')
    return dict(baseline_sha256=digest(BASE), modal_sha256=digest(modal), modal_mass_pct=validate_modal(read(modal)))

def context():
    from components.model import run_all_checks as rc
    from components.model import lintel_beam_hinge as lh
    from components.model import lintel_demand_opensees as ld
    for mod in (rc, lh, ld):
        check(Path(mod.__file__).resolve() == ENGINE/'components/model'/Path(mod.__file__).name,'Engine import mismatch')
    site = rc.study_site_values(CASE)
    check(all(site[k] == guard.TBI[k] for k in ('soil','Z','I','rmu','omegau','omegas')), 'Site mismatch')
    check(lh.linear_coupling_beams(CASE) == 'TBI', 'Non-TBI hinge')
    ctx = guard.model(CASE)
    check(ctx[-1].resolve()==ctx[-1] and ctx[-1].is_relative_to(CASE), 'Unsafe receipt path')
    return ctx

def validate(ctx, path):
    result = guard.verify_raw(ctx, path)
    check(result['nmodes'] == MODES and min(result['periods_s']) > 1/33, 'Bad proxy modal coverage')
    check(result['damper_hosts'] == {'status':'NOT_A_DAMPED_LAYOUT','frames':[]}, 'M5 damper-host mismatch')
    return dict(study='C36R40', layout='M5', scope='Dedicated unloaded TBI ULS CQC shear proxy only',
                model_sha256=MODEL, config_sha256=CONFIG, receipt_sha256=digest(path), modes=MODES,
                proxy_mass_ratio=result['effective_modal_mass_ratio'], first_90=result['first_mode_at_90_percent'],
                max_hz=1/min(result['periods_s']), headers=len(result['lintels']),
                peak_kN=max(row['vu_kN'] for row in result['lintels']))

def resources():
    check(sys.platform=='win32', 'Commit guard requires Windows')
    class Mem(ctypes.Structure):
        _fields_ = [('size',ctypes.c_uint32),('load',ctypes.c_uint32)] + [
            (k,ctypes.c_uint64) for k in ('phys','free','commit','commitFree','virt','vfree','extended')]
    m = Mem()
    m.size = ctypes.sizeof(m)
    check(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)), 'Memory probe failed')
    check(m.free >= 4.25 * 2**30 and m.commitFree >= 5 * 2**30 and shutil.disk_usage(DEST).free >= 18 * 2**30,
          'Insufficient RAM, commit or disk headroom')

def execute(ctx, base):
    from components.model.lintel_demand_opensees import run_lintel_demand
    from threadpoolctl import threadpool_limits
    target = ctx[-1]
    for i in range(3):
        if i:
            time.sleep(15)
        resources()
    inputs()
    check(modal_gate()==base and not target.exists(), 'Baseline changed or receipt exists')
    with LOCK.open('x',encoding='ascii') as lock:
        lock.write('M5 TBI ULS 96 dedicated proxy')
    try:
        with tempfile.TemporaryDirectory(dir=DEST) as scratch, threadpool_limits(limits=1):
            inputs(locked=True)
            check(modal_gate()==base and not target.exists(), 'Baseline changed or receipt exists')
            resources()
            result = run_lintel_demand(CASE, guard.TBI, basis='TBI', nmodes=MODES,
                                       axes=('X','Y'), scratch_dir=scratch)
            data = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)
            check(not re.search(r'[A-Za-z]:[/\\]|/(?:home|Users)/|\\\\\\\\', data), 'Non-portable receipt')
            candidate = Path(scratch)/'candidate.json'
            candidate.write_text(data+'\n',encoding='utf-8')
            info = validate(ctx,candidate)
            inputs(locked=True)
            check(modal_gate()==base and target.resolve()==target,'Changed baseline or destination')
            target.parent.mkdir(exist_ok=True,parents=True)
            # Keep the solved input if the final publication is blocked by the filesystem.
            # Windows rename is atomic on this volume and refuses an existing destination.
            recovery = DEST / ('Verified_' + target.name)
            with recovery.open('xb') as stream:
                stream.write(candidate.read_bytes())
            check(validate(ctx,recovery)==info,'Recovery copy changed receipt')
            candidate.rename(target)
            check(validate(ctx,target)==info,'Publication changed receipt')
            return info
    finally:
        LOCK.unlink()

def main():
    parser=argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run-m5-tbi96',action='store_true',help='Allow one dedicated M5 solve after all gates')
    args=parser.parse_args()
    setup()
    inputs()
    ctx=context()
    base=modal_gate()
    if ctx[-1].is_file():
        info=validate(ctx,ctx[-1])
    elif args.run_m5_tbi96:
        info=execute(ctx,base)
    else:
        print('READY for dedicated M5 proxy only. No demand receipt yet. No solve requested.')
        return
    print(json.dumps({**base,**info}, sort_keys=True,allow_nan=False))

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        msg = str(exc) if isinstance(exc,ValueError) else type(exc).__name__
        if '\\' in msg or '://' in msg or '/' in msg and msg.startswith('/'):
            msg=type(exc).__name__
        print('HOLD',msg,file=sys.stderr)
        sys.exit(2)
