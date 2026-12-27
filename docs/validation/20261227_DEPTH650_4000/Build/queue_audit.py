"""Reconcile one live or finished Depth650 batch without starting analysis or modifying the queue."""
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import quick_gui as study
from components.nonlinear_time_history import result_book, record_demands

HERE = Path(__file__).resolve().parent
QUEUE = study.root / 'Nonlinear_Queue'


def rows(name):
    with (HERE / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def finished(path, row, design, card):
    """Require evidence of the precise time segment and separate member checks."""
    folder = path / 'NONLINEAR_RC' / row['orientation']
    case = study.read(folder / 'Case_Summary.json')
    end = study.runner.outcome(study.read(path / 'Completed.json'))
    gate = case['completion_gate']
    check(gate == end['completion_gate'] and not gate['full_record_completed'], 'completion record')
    check(gate['accepted_channels_finite'] and gate['time_monotonic'] and gate['first_time_s'] == 0, 'channels')
    check(all(math.isclose(gate[x], float(row['duration_s']), abs_tol=1e-8)
              for x in ('achieved_time_s', 'requested_duration_s')), 'duration')
    check(0 < gate['min_accepted_step_s'] <= gate['max_accepted_step_s'] <= .002500001, 'steps')
    diag = case['diagnostics']
    check(diag['accepted_test_tolerance'] <= 1e-7 and not diag.get('relaxed_tolerance_steps')
          and diag['final_relaxed_tolerance'] is None, 'relaxed tolerance')
    check(case['model_sha256'] == row['model_sha256'] and case['orientation'] == row['orientation']
          and case['pair_id'] == row['event'], 'case identity')
    index = study.read(folder / 'Full_Recorder_Index.json')
    check(index['samples'] == gate['accepted_states'] == diag['accepted_steps'] + 1, 'recorder length')
    check(len(index['coupling_hinges']) == 100 and len(index['devices']) == len(card['devices']), 'recorder inventory')
    energy = study.read(folder / 'Energy_Balance.json')
    check(energy['status'] == case['energy_balance_status'] == 'PASS'
          and 0 <= energy['max_relative_error'] <= energy['tolerance'], 'energy balance')
    demands = record_demands.member_rows(result_book.load_run(path), study.read(path / 'Reinforcement_Design.json'))
    required = {k for k, v in record_demands.CHECKS.items() if not v.side
                and (not k.startswith('brace_') or int(design['brace_count']))
                and (not k.startswith('damper_') or int(design['devices']))}
    observed = Counter(r['check'] for r in demands)
    check(required <= set(observed), 'missing ' + ', '.join(sorted(required - set(observed))))
    check(observed['drift'] >= 50 and observed['coupling_turn'] >= 100 and
          observed['beam_shear'] >= 3300 and observed['column_shear'] >= 450, 'incomplete member coverage')
    check(all(math.isfinite(x['use']) and x['use'] >= 0 for x in demands), 'invalid ratio')
    worst = max((x for x in demands if x['check'] in required), key=lambda x: x['use'])
    flags = sum(x['use'] > 1 for x in demands if x['check'] in required)
    remark = sum(x['use'] > 1 for x in demands if x['check'] not in required)
    return dict(screen='EXCEEDS' if flags else 'MEMBER_SCREEN_ONLY', flags=flags, other_flags=remark,
                peak_use=worst['use'], governing=worst['check'], member=worst['member'])


def reconcile(batch):
    manifest = rows('QuickChecks.csv')
    designs = {r['layout']:r for r in rows('InstalledDesigns.csv')}
    motions = {(r['layout'], r['event'], r['axis']): r['source_sha256'] for r in rows('LinkedPairs.csv')}
    files = list(QUEUE.glob('Jobs_' + batch + '_*.json'))
    check(len(files)==1 and len(manifest)==133, 'ambiguous or incomplete queue')
    jobs = study.read(files[0])
    study.gui._verify_quick_jobs(jobs)
    status = study.read(QUEUE / batch / 'Status.json')
    keyed = {(j['layout'], j['pair'], j['direction'], j['part']): j for j in status['jobs']}
    check(len(keyed) == len(status['jobs']) == 133, 'missing or duplicated status rows')
    evidence = []
    for r, job in zip(manifest, jobs, strict=True):
        name, event, axis = r['layout'], r['event'], r['orientation']
        plan, design = job['plan'], designs[name]
        key = (name, event, axis, int(r['part']))
        check(key == (job['name'], plan['event'], plan['orientation'], plan['peak_part']), 'rank or part changed')
        item = keyed[key]
        check(item['model_sha256'] == job['model_sha256'] == design['model_sha256'] == r['model_sha256'], 'model')
        check(Path(job['root']).resolve() == (study.root / name).resolve(), 'case path')
        row = {k:r[k] for k in ('rank','layout','event','orientation','part','start_s','end_s','duration_s')}
        row.update(job=item['status'], screen='PENDING', reached_s='', flags='', other_flags='', peak_use='',
                   governing='', member='', evidence='', model_sha256=r['model_sha256'])
        evidence.append(row)
        if item['status'] == 'WAITING':
            continue
        if item['status'] == 'FAILED':
            row.update(screen='FAILED')
            continue
        try:
            log = Path(item['log'])
            check(log.resolve().is_relative_to((study.root / name).resolve()), 'wrong log')
            with log.open('rb') as stream:
                text = stream.read(50000).decode('utf-8', errors='replace')
            candidates = [Path(x[9:].strip()) for x in text.splitlines() if x.startswith('[OUTPUT] ')]
            check(len(candidates)==1, 'waiting for output directory')
            path = candidates[0]
            check(path.resolve().parent == study.runner.runs_folder(study.root / name).resolve(), 'output path')
            card = study.read(path / 'Inputs.json')
            expected = dict(plan, start_s=float(r['start_s']), duration_s=float(r['duration_s']))
            check(card['plan'] == expected and card['layout'] == name and
                  card['model_sha256'] == design['model_sha256'] and
                  card['config_sha256'] == design['config_sha256'], 'plan or source')
            check(len(card['records']) == 2 and
                  {x['component']:x['source_sha256'] for x in card['records']} ==
                  {k:motions[name,event,k] for k in 'AB'}, 'motion pair')
            check(len(card['devices']) == int(design['devices']), 'device count')
            if card['devices']:
                study.runner._verify_nominated_locations(study.load_case(study.root / name), name, card['devices'])
                check(all((x['parameters']['Cd'], x['parameters']['alpha'], x['parameters']['K'])
                          == (5200,.4,362478.46104403114) for x in card['devices']), 'device values')
            cfg = study.read(path / 'Nonlinear_RC_Config.json')
            check(cfg['record_start_s'] == expected['start_s'] and cfg['duration_s'] == expected['duration_s']
                  and cfg['requested_frame_cores'] == {'BEAM':True, 'COLUMN':True} and cfg['nonlinear_walls']
                  and cfg['full_recorders'] and cfg['dt_s'] == .0025 and cfg['convergence_tolerance'] == 1e-7
                  and cfg['inherent_damping_ratio'] == .025, 'nonlinear settings')
            check(hashlib.sha256((path / 'Reinforcement_Design.json').read_bytes()).hexdigest()
                  == cfg['expected_reinforcement_sha256'] == design['design_sha256'], 'bars')
            row.update(evidence='Plan, inputs and schedule matched')
            if item['status']=='DONE':
                row.update(finished(path, r, design, card), reached_s=r['duration_s'])
            elif (path / 'Control/Progress.json').exists():
                row.update(reached_s=study.read(path / 'Control/Progress.json').get('time_s',''))
        except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
            row.update(screen='REVIEW' if item['status']=='DONE' else 'VERIFYING',
                       evidence=(str(exc) if isinstance(exc, ValueError) and len(str(exc)) < 80
                                 and not any(c in str(exc) for c in (':','/',chr(92))) else type(exc).__name__))
    return status, evidence


if __name__ == '__main__':
    batch = sys.argv[1] if len(sys.argv)>1 else '20261227_182601'
    if len(batch)!=15 or batch[8]!='_' or not (batch[:8]+batch[9:]).isdigit():
        raise ValueError('Use the queue timestamp YYYYMMDD_HHMMSS')
    status, evidence = reconcile(batch)
    observed = datetime.fromtimestamp(status['updated'], timezone.utc).isoformat()
    with (HERE / 'QueueSnapshot.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['batch','updated_utc',*evidence[0]])
        writer.writeheader()
        writer.writerows(dict(x,batch=batch,updated_utc=observed) for x in evidence)
    print(observed, status['status'], Counter(r['job'] for r in evidence), Counter(r['screen'] for r in evidence))
    print('Review only. This ledger cannot release full records or qualify the FVDs.')
