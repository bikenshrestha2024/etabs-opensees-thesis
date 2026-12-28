"""One-time fallback for the isolated Taper17 linear queue. Requires Python 3.12.

From the checkout, after Study18/recover.py exits, run with no arguments.
Only if the dry run reports eligible, repeat with --execute M1 (or the
reported layout). Never start study.py or recover.py alongside this script.
No time-history actions. A failed review requires manual inspection.

[REF docs/source/components/model/run_all_checks.py.md]
[REF docs/source/components/model/headless_stage_runs.py.md]
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = OUT / 'Taper17'
BUILD = ROOT / 'Build'
ENGINE = ROOT / 'Engine'
DUAL = OUT / 'Dual17' / 'dual17.py'
ORDER = ('M1', 'M3', 'M5', 'M6', 'M2', 'M4')
STATES = ('ULS', 'SLS')
KEYS = {'GRAVITY', 'LOAD_PATH', 'IS_INITIAL'} | {
    f'{k}_{state}' for k in ('COMBINATIONS', 'RAYLEIGH', 'DRIFT', 'MODAL', 'MRSM') for state in STATES}
# These are the only two known failed startup attempts in the yet-to-run layouts.
STARTUP = {'M2': '9a5585cd5235c1bba5da0dcb5ca9d1f982b973d0a8efbd16f564d5066c3156be',
           'M6': 'd0178a6b1b190dccdd156bf484f125e0d056fe77016bd296077086ec0dda9fb7'}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe(path):
    need(path.is_absolute() and path.is_relative_to(OUT) and path.resolve() == path,
         f'Redirected or outside outputs: {path}')
    return path


def unique(folder, pattern):
    files = list(safe(folder).glob(pattern))
    need(len(files) == 1, f'Expected one {pattern} in {folder}')
    return safe(files[0])


def built(case):
    card = read(BUILD / f'Built{case.name}.json')
    need(card['layout'] == case.name and case == ROOT / 'Cases' / case.name, 'Case path mismatch')
    for suffix, key in (('Data', 'model_sha256'), ('Config', 'config')):
        need(sha(safe(case / f'OpenSees_Complete_Model_{suffix}_V118.json')) == card[key],
             f'{case.name} {suffix} changed')
    return dict(model_sha256=card['model_sha256'], config_sha256=card['config'])


def records(case):
    return sorted(case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json'))


def jobs_for(card, ids):
    jobs = {j['key']: j for j in card['jobs']}
    need(len(card['jobs']) == len(KEYS) and set(jobs) == KEYS, 'Missing or unexpected stages')
    need(all(card[k] == v for k, v in ids.items()), 'Model or configuration mismatch')
    return jobs


def modal(case, ids, state, modes):
    path = unique(case / '04_MODAL/RUNS' / state, '*/02_RESULTS/NBC105_Modal_V111.json')
    d = read(path)
    need(d['limit_state'] == state and d['model_sha256'] == ids['model_sha256']
         and d['model_config_sha256'] == ids['config_sha256']
         and d['returned_modes'] == d['requested_modes'] == modes == len(d['rows'])
         and modes >= 48 and d['target_directional_mass_percent'] == 90, 'Modal identity/count mismatch')
    mass = {a: d[f'cumulative_U{a}_percent'] for a in 'XY'}
    need(all(math.isfinite(x) and 0 <= x <= 100.0001 for x in mass.values()), 'Invalid modal mass')
    return path, d, mass


def spectrum(case, ids, state, modes, basis, mass):
    path = unique(case / '05_MRSM/RUNS' / state, '*/02_RESULTS/MRSM_Results_V132.json')
    gate = read(path.parents[1] / '06_REVIEW/SAVED_CASE_COMPLETENESS.json')
    need(gate['status'] == 'COMPLETE_SAVED_CASES_ONLY' and gate['case_count'] == 6
         and gate['limit_state'] == state and gate['model_sha256'] == ids['model_sha256'], 'MRSM incomplete')
    results = read(path)
    signs = {'0': 0, 'plus': 1, 'minus': -1}
    need(set(results) == {a + '_E' + e for a in 'XY' for e in signs}, 'MRSM axis/eccentricity mismatch')
    for key, v in results.items():
        need(v['limit_state'] == state and v['axis'] == key[0]
             and v['accidental_eccentricity_sign'] == signs[key[3:]]
             and v['support_case'] == 'PHYSICAL_32' and v['modal_support_recovery'] == 'GRAVITY_TANGENT'
             and v['model_sha256'] == ids['model_sha256'] and len(v['modal_rows']) == modes
             and v['modal_numeric_sha256'] == basis['modal_numeric_sha256']
             and v['implementation_sha256'] == basis['implementation_sha256']
             and v['mass_participation_percent'] >= 90
             and math.isclose(v['mass_participation_percent'], mass[key[0]], abs_tol=1e-7),
             f'{case.name} {state} {key} MRSM identity/coverage mismatch')
    return path


def mode_count(job):
    cmd = job.get('command', [])
    return int(cmd[cmd.index('--modes') + 1]) if '--modes' in cmd else job.get('modes', 48)


def inspect_attempt(case, attempt, require_failure):
    ids = built(case)
    card = read(safe(attempt))
    need(Path(card['export']) == case and records(case)[-1] == attempt and not (attempt.parent / 'STOP').exists(),
         'Wrong, superseded or cancelled attempt')
    jobs = jobs_for(card, ids)
    bad = {k for k, j in jobs.items() if j['status'] != 'DONE'}
    need(bad <= {'MRSM_ULS', 'MRSM_SLS'} and all(jobs[k]['status'] == 'FAILED' for k in bad)
         and card['status'] == ('FINISHED WITH ERRORS' if bad else 'FINISHED')
         and bool(bad) == require_failure, 'Not a terminal modal-coverage-only failure or expected success')
    plan = {}
    for state in STATES:
        mj, rj = jobs['MODAL_' + state], jobs['MRSM_' + state]
        n = mode_count(mj)
        path, m, mass = modal(case, ids, state, n)
        need(mode_count(rj) == n and Path(mj['output']) == path.parents[1], 'Unexpected modal run')
        static = safe(attempt.parent / ('DRIFT_' + state) / 'ESM_Drift_and_PDelta.json')
        d = read(static)
        need(d['limit_state'] == state and all(d[k] == v for k, v in ids.items())
             and str(static) in rj['command'], 'Mismatched static reference')
        if rj['status'] == 'DONE':
            result = spectrum(case, ids, state, n, m, mass)
            need(Path(rj['output']) == result.parents[1], 'Unexpected MRSM run')
            continue
        folder = case / '05_MRSM/RUNS' / state
        log = unique(folder, '*/01_LOGS/MRSM_Run_V132.log')
        tail = log.read_text(errors='replace').strip().splitlines()[-1]
        match = re.fullmatch(r'ValueError: ([XY]) modal mass is below 90 percent; increase modes\.', tail)
        need(match and mass[match[1]] < 90 and n < 240 and str(log) in '\n'.join(rj['results'])
             and not list(folder.glob('*/02_RESULTS/MRSM_Results_V132.json')), 'Unconfirmed MRSM failure')
        for run in (path.parents[1], log.parents[1]):
            need(list(run.parent.iterdir()) == [run], 'Extra outputs in the failed state')
        plan[state] = (n, static, sha(static), mass)
    return card, plan


def inspect_solved(case):
    ids = built(case)
    record = read(BUILD / f'Solved{case.name}.json')
    jobs = jobs_for(record, ids)
    need(all(j['status'] == 'DONE' for j in jobs.values()), 'Incomplete receipt')
    for state in STATES:
        n = mode_count(jobs['MODAL_' + state])
        path, m, mass = modal(case, ids, state, n)
        result = spectrum(case, ids, state, n, m, mass)
        for stage, file in (('MODAL', path), ('MRSM', result)):
            job = jobs[stage + '_' + state]
            need(mode_count(job) == n and Path(job['output']) in (file, file.parents[1]), 'Wrong receipt path')
            if 'sha256' in job:
                need(job['sha256'] == sha(file), 'Receipt digest mismatch')


def idle():
    import psutil
    for marker in ('recover.pid', 'elastic48.pid'):
        pid = int((OUT / 'Study18' / marker).read_text().strip())
        if psutil.pid_exists(pid):
            try:
                # A stale PID recycled by a non-controller is not an active study.
                args = psutil.Process(pid).cmdline()
            except psutil.NoSuchProcess:
                continue
            need(args and not any(Path(a).name.lower() in ('recover.py', 'continue48.py') for a in args),
                 f'Prior controller PID {pid} is still active')
    for p in psutil.process_iter(['pid', 'name', 'cmdline']):
        if p.pid == os.getpid() or not (p.info['name'] or '').lower().startswith('python'):
            continue
        args = p.info['cmdline']
        need(args, f'Cannot verify Python process {p.pid}')
        cmd = ' '.join(args).lower().replace('\\', '/')
        # Treat unqualified script names as busy too. Never signal or modify a process.
        conflict = any(Path(a).name.lower() in ('recover.py', 'continue48.py', 'study.py', 'resume20.py')
                       for a in args) or ('taper17' in cmd and any(x in cmd for x in
                       ('run_all_checks', 'headless_stage_runs', 'quarter17', 'check.py', 'dual17', 'components.', '/runs/')))
        need(not conflict, f'Potential active controller or stage PID {p.pid}')
    for name in ('M0', *ORDER):
        for f in records(ROOT / 'Cases' / name):
            need(read(f)['status'] in ('FINISHED', 'FINISHED WITH ERRORS'), f'Nonterminal or interrupted {f}')


def fresh(case):
    prior = records(case)
    need(not prior or (len(prior) == 1 and sha(prior[0]) == STARTUP.get(case.name)), 'Review prior attempt')
    for stage in ('04_MODAL', '05_MRSM'):
        need(not list((case / stage / 'RUNS').glob('*')), f'Existing {stage} output')
    need(not (BUILD / f'Solved{case.name}.json').exists(), 'Receipt already exists')


def terminal_error(case, attempt):
    # A restricted process list can hide user-owned workers. Require the
    # controller itself to have recorded this exact exit after the status.
    stem = OUT / 'Study18' / 'recover'
    err, log = stem.with_suffix('.err'), stem.with_suffix('.log')
    need(min(err.stat().st_mtime_ns, log.stat().st_mtime_ns) >= attempt.stat().st_mtime_ns,
         'No current controller exit evidence')
    need(err.read_text(errors='replace').strip().endswith(
        f'RuntimeError: {case.name} failed, check the stage log before continuing')
        and log.read_text(errors='replace').strip().endswith(str(ROOT / f'{case.name}_solve.log') + ' False'),
        'Missing matching failed controller exit')


def preflight():
    need(__debug__ and sys.version_info[:2] == (3, 12), 'Use standard Python 3.12 without -O')
    idle()
    need(hashlib.sha256(b''.join((BUILD / f'BuiltM{i}.json').read_bytes() for i in range(7))).hexdigest()
         == '0bfb3b91f7fdf50df460df6c84baee1d4bc04e55d95a0451f94b7bab0a828475', 'Study changed')
    for p, digest in (
        (BUILD / 'study.py', 'db4e61869c4fbe8579e441e94283d3727b290e88035deaddb498ee9b1195880b'),
        (DUAL, '177144dc95b040c742053cd94d53dc8c6589cf8c65394ef51e36e64a778dac50'),
        (ENGINE / 'components/model/headless_stage_runs.py', '3f984d67cd25f17165f97e0fd0a515b88c18d03993b5eb41df2505ec8ce3e054'),
        (ENGINE / 'components/model/run_all_checks.py', '049f655b5c5fe14cb858f7c6b9a0cf37ea75795a7213742768574dece8530cbb')):
        need(sha(safe(p)) == digest, f'Review changed controller or reader {p}')
    inspect_solved(ROOT / 'Cases/M0')
    pending = []
    for name in ORDER:
        case = ROOT / 'Cases' / name
        built(case)
        if (BUILD / f'Solved{name}.json').exists():
            need(not pending, 'Out-of-order solved layouts')
            inspect_solved(case)
        elif not pending:
            attempts = records(case)
            need(attempts, 'No failed layout to restore')
            terminal_error(case, attempts[-1])
            _, plan = inspect_attempt(case, attempts[-1], True)
            print('Eligible', name, plan, flush=True)
            pending.append(case)
        else:
            fresh(case)
            pending.append(case)
    need(pending, 'All layouts already solved')
    return pending


def ready(ram=3.25):
    import psutil
    count = 0
    while count < 3:
        free = psutil.virtual_memory().available / 2**30
        disk = shutil.disk_usage(ROOT).free / 2**30
        count = count + 1 if free >= ram and disk >= 18 else 0
        if count < 3:
            time.sleep(10 if count else 30)
    idle()


def archive(case, stage, state, n, destination):
    need(state in STATES and stage in ('04_MODAL', '05_MRSM') and case.name in ORDER, 'Unsafe archive')
    source = safe(case / stage / 'RUNS' / state)
    target = safe(destination / f'first{n}' / stage / 'RUNS' / state)
    need(source.is_dir() and not target.exists() and source.is_relative_to(ROOT / 'Cases' / case.name)
         and target.is_relative_to(HERE / case.name), 'Unexpected source or existing archive')
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)  # Windows, same volume. Preserve raw records on any later failure.


def retry(case, ids, state, plan, dest, call):
    previous, static, digest, mass = plan
    need(min(mass.values()) < 90, 'No coverage gap')
    ready()
    need(ids == built(case) and sha(static) == digest, 'Input changed')
    for stage in ('04_MODAL', '05_MRSM'):
        archive(case, stage, state, previous, dest)
    for n in (96, 160, 240):
        if n <= previous:
            continue
        args = [case, '--state', state, '--modes', str(n)]
        module = ['-m', 'components.model.headless_stage_runs']
        ready(3.25 if n == 96 else 4.25)
        need(ids == built(case) and sha(static) == digest, 'Input changed')
        need(call([*module, 'MODAL', *args], dest / f'{state}_modal{n}.log'), 'Modal retry failed')
        path, m, masses = modal(case, ids, state, n)
        print(case.name, state, n, masses, flush=True)
        if min(masses.values()) < 90:
            archive(case, '04_MODAL', state, n, dest)
            continue
        ready(3.25 if n == 96 else 4.25)
        need(ids == built(case) and sha(static) == digest, 'Input changed')
        need(call([*module, 'MRSM', *args, '--static', static], dest / f'{state}_spectrum{n}.log'),
             'MRSM retry failed')
        result = spectrum(case, ids, state, n, m, masses)
        need(ids == built(case) and sha(static) == digest, 'Input changed')
        return [dict(key='MODAL_' + state, status='DONE', output=str(path), sha256=sha(path), modes=n, mass=list(masses.values())),
                dict(key='MRSM_' + state, status='DONE', output=str(result), sha256=sha(result), modes=n, static_sha256=digest)]
    raise RuntimeError('Insufficient modal mass after 240 modes. Review the archive.')


# Only this subprocess modifies its command list. Stage records store explicit counts.
LINEAR = """
from components.model import run_all_checks as rc
original = rc.make_jobs
def make(*args, **kwargs):
    jobs = original(*args, **kwargs)
    selected = [j for j in jobs if j['stage'] in ('MODAL', 'MRSM')]
    assert len(selected) == 4 and len(jobs) == 13
    for j in selected:
        assert '--modes' not in j['command']
        j['command'] += ['--modes', '96' if j['state'] == 'ULS' else '48']
    return jobs
rc.make_jobs = make
raise SystemExit(rc.main())
"""


def reader_text():
    # Compile an audit-only copy. Keep Dual17 and its original CSVs unmodified.
    text = DUAL.read_text(encoding='utf8')
    legacy = ("(next(j['modes'] for j in load(root.parents[1]/'Build/SolvedM0.json')['jobs'] "
              "if j['key']=='MODAL_ULS') if 'Taper17' in root.parts and root.name=='M0' "
              "and state=='ULS' else (48 if 'Taper17' in root.parts else 40))")
    need(text.count(legacy) == 2, 'Dual17 mode reader changed')
    text = text.replace(legacy, "verified_counts[(root.name, state)]")
    return text.replace("if step['key'] in record['independent_uls']:",
                        "if step['key'] in record['independent_uls'] + record.get('independent_sls', []):")


def review(case, dest, call):
    inputs = safe(ROOT / 'Frame/Common/Inputs')
    need(not (inputs / f'{case.name}_quarter.npz').exists(), 'Existing quarter solution')
    source = inputs / 'Sources.csv'
    if source.is_file():
        shutil.copyfile(source, dest / 'Sources_before.csv')
    for path in (DUAL.parent / 'quarter17.py', OUT / 'Cage17/check.py'):
        ready()
        need(call([path, ROOT, case.name], dest / 'review.log'), f'Check failed: {path.name}')
    with (OUT / 'Cage17' / case.name / 'FrameChecks.csv').open(encoding='utf-8-sig', newline='') as f:
        row, = csv.DictReader(f)
    need(row['model_sha256'] == built(case)['model_sha256'] and int(row['sets']) == 41
         and row['quarter_sha256'] == sha(inputs / f'{case.name}_quarter.npz'), 'Frame check identity')
    counts = {}
    for layout in ('M0', *ORDER):
        receipt = BUILD / f'Solved{layout}.json'
        if receipt.exists():
            for job in read(receipt)['jobs']:
                if job['key'].startswith('MODAL_'):
                    counts[layout, job['key'][6:]] = mode_count(job)
    reader = dest / 'review_dual.py'
    reader.write_text('verified_counts = ' + repr(counts) + '\n' + reader_text(), encoding='utf-8')
    ready()
    need(call([reader, ROOT, dest / 'Dual'], dest / 'review.log'), 'Dual17 verification failed')


def continue_layouts(cases):
    os.chdir(ENGINE)
    sys.path.insert(0, str(BUILD))
    import study
    need(study.root == ROOT and study.base == BUILD, 'Wrong study')
    for index, case in enumerate(cases):
        name = case.name
        ready()
        ids = built(case)
        receipt = safe(BUILD / f'Solved{name}.json')
        dest = safe(HERE / name)
        need(not receipt.exists() and not dest.exists(), 'Review existing results first')
        dest.mkdir()
        if index:
            fresh(case)
            old = records(case)
            reg = Path('engineering/model_candidates/lintel_wall_objects.json')
            need(sha(case / 'OpenSees_Runtime_V118' / reg) == sha(ENGINE / reg), 'Lintel register mismatch')
            ok = study.call(['-c', LINEAR, case, '--stages', 'GRAVITY', 'IS_INITIAL', 'COMBINATIONS',
                             'RAYLEIGH', 'MODAL', 'DRIFT', 'MRSM', '--workers', '1', '--update-case-code'],
                            dest / 'solve.log')
            current = records(case)
            need(len(current) == len(old) + 1 and current[:-1] == old, 'Unexpected attempts')
        else:
            ok = False
        attempt = records(case)[-1]
        status_hash = sha(attempt)
        original, plan = inspect_attempt(case, attempt, not ok)
        jobs = jobs_for(original, ids)
        extra = {}
        for state, arguments in plan.items():
            replaced = retry(case, ids, state, arguments, dest, study.call)
            extra['independent_' + state.lower()] = [j['key'] for j in replaced]
            jobs.update({j['key']: j for j in replaced})
        need(sha(attempt) == status_hash and ids == built(case) and all(j['status'] == 'DONE' for j in jobs.values()),
             'Attempt changed or incomplete')
        if plan:
            extra.setdefault('independent_uls', [])
        output = dict(**ids, combined=bool(plan), jobs=list(jobs.values()), original_status=str(attempt),
                      original_status_sha256=status_hash, design_acceptance=False, **extra)
        temp = receipt.with_suffix('.partial')
        with temp.open('x', encoding='utf8') as f:
            json.dump(output, f, indent=2)
        temp.rename(receipt)
        inspect_solved(case)
        review(case, dest, study.call)
        print(name, 'numerical stages and audit completed. Design acceptance remains open.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', choices=ORDER, help='Exact eligible first layout. Default is read-only.')
    args = parser.parse_args()
    if not args.execute:
        pending = preflight()
        print('Dry run. Sequence:', *(p.name for p in pending))
        return
    need(os.name == 'nt', 'Windows execution only')
    import msvcrt
    with safe(HERE / 'controller.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        pending = preflight()
        need(pending[0].name == args.execute, 'First eligible layout differs from request')
        continue_layouts(pending)


if __name__ == '__main__':
    main()
