"""Show the pace of a Studio batch from recorded solver timings without opening histories.

[REF docs/source/components/ui/queue_pace.py.md]
"""
import csv
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import time

from components.nonlinear_time_history import active_timing

PATTERN = re.compile(r'\[EXPLORATORY PROGRESS\].*?t=([\d.]+)/([\d.]+)s \| wall=([\d.]+)s.*?bisections=(\d+).*?relaxed_steps=(\d+).*?solver_s=([\d.]+) \| capture_s=([\d.]+)')


def key(row):
    """Identify one layout and interval across successive batches.

    [REF docs/source/components/ui/queue_pace.py.md]
    """
    return (row['layout'],row.get('pair',row.get('event')),row.get('direction',row.get('orientation')),int(row['part']))


def merged(queue, manifest):
    """Newest quick check queue, with one row per interval. An interval finished by a stopped queue stays finished.

    [REF docs/source/components/ui/queue_pace.py.md]
    """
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


def summary(queue, build):
    """Merge the 133 intervals and estimate active solving time from saved clocks.

    [REF docs/source/components/ui/queue_pace.py.md]
    """
    with (build/'QuickChecks.csv').open(encoding='utf8',newline='') as f:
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
            if paused:
                row['stage'] = 'paused'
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
    result = dict(batch=folder.name,held=bool(state.get('held') or (folder/'HOLD').exists()),
                  updated=state['updated'],updated_utc=datetime.fromtimestamp(state['updated'],timezone.utc).isoformat(),
                  status=state['status'],counts=dict(counts),parallel_limit=state['workers'],active=active,
                  outstanding_motion_s=round(remaining,3))
    if (speeds and len(speeds)==len(active) and state['status']=='RUNNING'
            and not result['held']):
        # Whole-run active rates include adaptive recovery. Future setup and reporting are unknown.
        result.update(motion_s_per_hour=round(3600*sum(speeds),3),
                      transient_days_at_current_pace=round(remaining/sum(speeds)/86400,2))
    return result


def banner(cases):
    """Describe the same quick-check batch in either Studio and in the desktop launcher.

    [REF docs/source/components/ui/queue_pace.py.md]
    """
    build = cases.parent / "Build"
    queue = cases / "Nonlinear_Queue"
    if not (build / "QuickChecks.csv").is_file() or not any(queue.glob("*/Status.json")):
        return "Active time   ·   Waiting for the quick checks"
    try:
        report = summary(queue, build)
        folder = queue / report["batch"]
        counts = Counter(report["counts"])
        parts = [f"Quick checks   {counts['DONE']}/133 complete", f"{counts['RUNNING']} running",
                 f"{counts['WAITING']} waiting", f"{counts['FAILED']} failed"]
        active = report["active"]
        if report["status"] != "RUNNING":
            parts.append(report["status"])
            gate = folder / "NorthridgeGate.json"
            if gate.is_file():
                parts.append("Full Northridge " + json.loads(gate.read_bytes())["status"])
        elif report["held"]:
            parts.append("Queue on hold")
        elif any(r["stage"] == "paused" for r in active):
            parts.append("Estimate suspended while a worker is paused")
        elif time.time() - report["updated"] > 90:
            parts.append("No recent supervisor update")
        elif "motion_s_per_hour" in report:
            parts.extend([f"{report['motion_s_per_hour']:.1f} s motion/hour",
                          f"~{report['transient_days_at_current_pace']:.1f} active days left"])
        elif pending := [r["layout"] for r in active if r["stage"] == "setup"]:
            parts.append(f"Waiting for {', '.join(pending)} to start recording")
        else:
            parts.append(next((r["timing_note"] for r in active if r.get("timing_note")),
                              "Measuring the first minute of active time"))
        limit = folder / "Parallel.json"
        if report["status"] == "RUNNING" and limit.is_file():
            requested = json.loads(limit.read_bytes())
            if requested.get("batch") == folder.name:
                parts.append(f"Up to {requested['workers']} workers if resources allow")
        parts.append(f"{shutil.disk_usage(cases).free/2**30:.1f} GiB free")
        published = sum(1 for _ in (build / "Published").glob("window_*.json"))
        parts.append(f"{published} windows on GitHub")
        return "   ·   ".join(parts)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        return "Quick check timing unavailable — " + str(exc)[:95]
