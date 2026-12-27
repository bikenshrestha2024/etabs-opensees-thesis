"""Reconcile one live or finished Depth650 batch without starting analysis or modifying the queue."""
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import queue_pace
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


def plateau(ratio):
    """A coupling beam whose hinges yield carries its strength and rounding. The rotation of its hinges decides."""
    return 1. if 1 < ratio <= 1.001 else ratio


def finished(path, row, design, card):
    """Require evidence of the precise time segment and separate member checks."""
    folder = path / 'NONLINEAR_RC' / row['orientation']
    case = study.read(folder / 'Case_Summary.json')
    end = study.runner.outcome(study.read(path / 'Completed.json'))
    gate = case['completion_gate']
    check(gate == end['completion_gate'] and not gate['full_record_completed']
          and gate['status']=='TRUNCATED_DIAGNOSTIC' and end['status']=='COMPLETED_TRUNCATED_TRIAL', 'completion record')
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
    check(index['status']=='COMPLETE' and not index['unread_elements'] and not index['unavailable_responses']
          and math.isclose(index['through_s'],gate['achieved_time_s'],abs_tol=1e-8),'incomplete recorder')
    check(len(set(index['coupling_hinges'].values()))==100 and len(set(index['wall_shell_tags'].values()))==3200,
          'wall or coupling inventory')
    tags = sorted(d['tag'] for d in card['devices'])
    check(sorted(index['devices'])==tags,'damper inventory')
    if tags:
        with (folder/'Device_Demand_Summary.csv').open(encoding='utf-8-sig',newline='') as stream:
            devices = list(csv.DictReader(stream))
        check(sorted(int(x['element_tag']) for x in devices)==tags and
              all(int(x['samples'])==index['samples'] and
                  all(math.isfinite(float(x[k])) and float(x[k])>=0 for k in
                      ('peak_force_kN','peak_velocity_m_s','peak_displacement_m')) for x in devices),'device coverage')
    with (folder/'Coupling_Beam_Checks.csv').open(encoding='utf-8-sig',newline='') as stream:
        coupling = list(csv.DictReader(stream))
    check(len(coupling)==100 and {x['beam'] for x in coupling}==set(index['coupling_hinges']),'coupling beam IDs')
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
    demands = [x for x in demands if x['check'] != 'coupling_shear']      # the table below holds every beam with its hinge plateau
    required.add('coupling_shear')
    demands.extend(dict(check='coupling_shear',member=x['beam'],use=plateau(float(x['shear_ratio']))) for x in coupling)
    check(all(math.isfinite(x['use']) and x['use'] >= 0 for x in demands), 'invalid ratio')
    worst = max((x for x in demands if x['check'] in required), key=lambda x: x['use'])
    flags = sum(x['use'] > 1 for x in demands if x['check'] in required)
    remark = sum(x['use'] > 1 for x in demands if x['check'] not in required)
    return dict(screen='EXCEEDS' if flags else 'MEMBER_SCREEN_ONLY', flags=flags, other_flags=remark,
                peak_use=worst['use'], governing=worst['check'], member=worst['member'])


def _fingerprint(path,axis):
    """Bind the saved screen to its numerical evidence including offloaded history."""
    data=path/'NONLINEAR_RC'/axis
    files=[path/f for f in ('Inputs.json','Completed.json','Reinforcement_Design.json','Nonlinear_RC_Config.json')]
    files.extend(f for f in data.rglob('*') if f.is_file() and
                 f.suffix in ('.out','.csv','.json') and f.name!='Member_History_GitHub.json')
    check(all(f.is_file() for f in files),'Missing screen evidence')
    def sha(p):
        with p.open('rb') as stream:
            return hashlib.file_digest(stream,'sha256').hexdigest()
    return {p.relative_to(path).as_posix():sha(p) for p in sorted(files)}


def _screen_or_receipt(path,row,design,card):
    data=path/'NONLINEAR_RC'/row['orientation']
    if (data/'Member_History.f32').exists() or not (data/'Member_History_GitHub.json').exists():
        return finished(path,row,design,card)
    ref=study.read(data/'Member_History_GitHub.json')
    label='window_%02d_%s'%(int(row['rank']),row['layout'])
    proof=study.read(HERE/'Published'/(label+'.json'))
    check(proof['archive']==ref['archive']==study.read(HERE/'Verified'/(label+'.json'))
          and proof['archive']['model']==row['model_sha256'] and proof['plan']==card['plan']
          and proof['screen']==ref['screen'] and proof['member_sha256']==ref['sha256']
          and hashlib.sha256(json.dumps(_fingerprint(path,row['orientation']),sort_keys=True).encode()).hexdigest()
              ==proof['screen_evidence_sha256'],'Offloaded result or evidence changed')
    return proof['screen']


def intervals(batch, manifest):
    """State of the newest quick check queue and the job of every interval. An interval finished by a stopped queue counts."""
    folder, state, merged = queue_pace.merged(QUEUE, {queue_pace.key(r): r for r in manifest})
    check(batch in (None, folder.name), 'not the newest quick check queue')
    models = {queue_pace.key(r): r['model_sha256'] for r in manifest}
    listed = {}
    for path in sorted(QUEUE.glob('Jobs_*.json')):
        for job in study.read(path):
            plan = job['plan']
            key = (job['name'], plan['event'], plan['orientation'], int(plan.get('peak_part') or 0))
            if models.get(key) == job['model_sha256']:
                listed[key] = job
    check(set(listed) == set(models), 'intervals without a job')
    return dict(state, batch=folder.name, jobs=merged), [listed[key] for key in models]


def reconcile(batch=None):
    manifest = rows('QuickChecks.csv')
    designs = {r['layout']:r for r in rows('InstalledDesigns.csv')}
    motions = {(r['layout'], r['event'], r['axis']): r['source_sha256'] for r in rows('LinkedPairs.csv')}
    check(len(manifest)==133, 'incomplete list of quick checks')
    status, jobs = intervals(batch, manifest)
    study.gui._verify_quick_jobs(jobs)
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
                  [(x['component'],x['source_sha256']) for x in card['records']] ==
                  [(k,motions[name,event,k]) for k in ('AB' if axis=='XY' else 'BA')], 'motion pair')
            check(len(card['devices']) == int(design['devices']), 'device count')
            if card['devices']:
                study.runner._verify_nominated_locations(study.load_case(study.root / name), name, card['devices'])
                check(all((x['parameters']['Cd'], x['parameters']['alpha'], x['parameters']['K'])
                          == (5200,.4,362478.46104403114) and not x['parameters'].get('LGap',0) for x in card['devices']), 'device values')
            cfg = study.read(path / 'Nonlinear_RC_Config.json')
            check(cfg['orientations']==[axis] and cfg['pair_id']==event and cfg['expected_model_sha256']==r['model_sha256']
                  and cfg['supplemental_fvd']==dict(devices=card['devices'],host_policy='REPLACE'),'motion and devices')
            check(cfg['record_start_s'] == expected['start_s'] and cfg['duration_s'] == expected['duration_s']
                  and cfg['requested_frame_cores'] == {'BEAM':True, 'COLUMN':True} and cfg['nonlinear_walls']
                  and cfg['full_recorders'] and cfg['dt_s'] == .0025 and cfg['convergence_tolerance'] == 1e-7
                  and cfg['inherent_damping_ratio'] == .025, 'nonlinear settings')
            check(hashlib.sha256((path / 'Reinforcement_Design.json').read_bytes()).hexdigest()
                  == cfg['expected_reinforcement_sha256'] == design['design_sha256'], 'bars')
            row.update(evidence='Plan, inputs and schedule matched')
            if item['status']=='DONE':
                row.update(_screen_or_receipt(path, r, design, card), reached_s=r['duration_s'])
            elif (path / 'Control/Progress.json').exists():
                row.update(reached_s=study.read(path / 'Control/Progress.json').get('time_s',''))
        except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
            row.update(screen='REVIEW' if item['status']=='DONE' else 'VERIFYING',
                       evidence=(str(exc) if isinstance(exc, ValueError) and len(str(exc)) < 80
                                 and not any(c in str(exc) for c in (':','/',chr(92))) else type(exc).__name__))
    return status, evidence


if __name__ == '__main__':
    status, evidence = reconcile(sys.argv[1] if len(sys.argv)>1 else None)
    batch = status['batch']
    observed = datetime.fromtimestamp(status['updated'], timezone.utc).isoformat()
    with (HERE / 'QueueSnapshot.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['batch','updated_utc',*evidence[0]])
        writer.writeheader()
        writer.writerows(dict(x,batch=batch,updated_utc=observed) for x in evidence)
    print(observed, status['status'], Counter(r['job'] for r in evidence), Counter(r['screen'] for r in evidence))
    print('Review only. This ledger cannot release full records or qualify the FVDs.')
