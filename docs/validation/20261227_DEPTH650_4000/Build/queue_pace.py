"""Show the pace of a Studio batch from recorded solver timings without opening histories."""
import csv
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path.cwd()))
from components.nonlinear_time_history import active_timing

HERE = Path(__file__).resolve().parent
PATTERN = re.compile(r'\[EXPLORATORY PROGRESS\].*?t=([\d.]+)/([\d.]+)s \| wall=([\d.]+)s.*?bisections=(\d+).*?relaxed_steps=(\d+).*?solver_s=([\d.]+) \| capture_s=([\d.]+)')


def key(row):
    return (row['layout'],row.get('pair',row.get('event')),row.get('direction',row.get('orientation')),int(row['part']))


def merged(queue, manifest):
    """Newest quick check queue, with one row per interval. An interval finished by a stopped queue stays finished."""
    folder, state, found = None, None, {}
    for path in sorted(Path(queue).glob('*/Status.json')):
        try:
            status = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        for row in status['jobs']:
            k = key(row)
            if k not in manifest or row.get('model_sha256') != manifest[k]['model_sha256']:
                continue
            folder, state = path.parent, status
            if found.get(k, {}).get('status') != 'DONE':
                found[k] = row
    if not manifest or set(found) != set(manifest):
        raise ValueError(f'{len(manifest)-len(found)} quick checks are in no queue')
    return folder, state, [found[k] for k in manifest]


def summary(queue):
    with (HERE/'QuickChecks.csv').open(encoding='utf8',newline='') as f:
        manifest = {key(r):r for r in csv.DictReader(f)}
    if len(manifest)!=133:
        raise ValueError('Incomplete list of quick checks')
    folder, state, jobs = merged(queue, manifest)
    counts = Counter(r['status'] for r in jobs)
    remaining = sum(float(manifest[key(job)]['duration_s']) for job in jobs if job['status'] not in ('DONE','FAILED'))
    speeds, active = [], []
    for job in jobs:
        if job['status'] != 'RUNNING':
            continue
        layout = job['layout']
        row = dict(layout=layout,pair=job['pair'],axis=job['direction'],part=job['part'],stage='setup')
        active.append(row)
        log = Path(job['log'])
        with log.open(encoding='utf8',errors='replace') as source:
            dirs = [Path(x[9:].strip()) for x in source.read(50000).splitlines() if x.startswith('[OUTPUT] ')]
        paused = len(dirs)==1 and (dirs[0]/'Control'/'PAUSE').exists()
        with log.open('rb') as f:
            f.seek(max(log.stat().st_size-200000,0))
            samples = [tuple(map(float,match.groups())) for match in PATTERN.finditer(f.read().decode('utf8','replace'))]
        if not samples:
            continue
        t,target,wall,splits,relaxed,solver,capture=samples[-1]
        if abs(target-float(manifest[key(job)]['duration_s'])) > .001 or not wall or not t:
            raise ValueError('Window duration or time mismatch')
        remaining -= t
        timing = None
        if len(dirs) == 1:
            data = dirs[0]/'NONLINEAR_RC'/row['axis']
            try:
                clock = json.loads((data/'Transient_Performance.json').read_bytes())
                if abs(clock['target_time_s']-target) <= .001:
                    timing = active_timing.measure(data, clock)
            except (OSError, KeyError, TypeError, ValueError):
                pass  # The worker can be between truncate and write. Wait for its next sample.
        paused = paused or bool(timing and timing['paused'])
        row.update(stage='paused' if paused else 'transient',accepted_s=t,target_s=target,
                   wall_s=wall,halvings=int(splits),relaxed_steps=int(relaxed))
        if not timing or not timing['ready']:
            row['timing_note'] = (timing or {}).get('reason', 'Waiting for the active timer')
            continue
        rate = timing['accepted_s']/timing['elapsed_s']
        if not paused and timing['elapsed_s'] >= 60:
            speeds.append(rate)
        row.update(elapsed_s=timing['elapsed_s'],solver_s=timing['solver_s'],recording_s=timing['recording_s'],
                   sleep_s=timing['sleep_s'],remaining_minutes=None if paused else round(max(0,target-t)/timing['rate']/60,1))
    result = dict(batch=folder.name,updated_utc=datetime.fromtimestamp(state['updated'],timezone.utc).isoformat(),
                  status=state['status'],counts=dict(counts),parallel_limit=state['workers'],active=active,
                  outstanding_motion_s=round(remaining,3))
    if (speeds and len(speeds)==len(active) and state['status']=='RUNNING'
            and not state.get('held') and not (folder/'HOLD').exists()):
        # Whole-run active rates include adaptive recovery. Future setup and reporting are unknown.
        result.update(motion_s_per_hour=round(3600*sum(speeds),3),
                      transient_days_at_current_pace=round(remaining/sum(speeds)/86400,2))
    return result


if __name__=='__main__':
    report=summary(HERE.parent/'Cases'/'Nonlinear_Queue')
    print(json.dumps(report,indent=2))
    if '--snapshot' in sys.argv:
        (HERE/'Pace.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
