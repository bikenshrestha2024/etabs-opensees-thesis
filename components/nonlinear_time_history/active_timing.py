"""Read active nonlinear time without editing worker records.

[REF docs/source/components/nonlinear_time_history/active_timing.py.md]
"""
from __future__ import annotations

from collections import deque
from datetime import datetime
import json
import math
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from . import step_performance

_events = ()
_valid = os.name != "nt"
_refresh = 0.
_history = {}
_observed = {}


def _windows_events():
    # System times in event 1 are UTC, including across timezone or DST changes.
    query = "*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and (EventID=1)]]"
    cmd = [str(Path(os.environ['SystemRoot'])/'System32'/'wevtutil.exe'), 'qe', 'System',
           '/q:'+query, '/rd:true', '/c:128', '/f:xml', '/e:Events']
    data = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
                                   timeout=3)
    periods = []
    for event in ET.fromstring(data).findall('{*}Event'):
        values = {node.get('Name'): node.text for node in event.findall('{*}EventData/{*}Data')}
        try:
            start, end = (datetime.fromisoformat(values[k].replace('Z', '+00:00')).timestamp()
                          for k in ('SleepTime', 'WakeTime'))
        except (AttributeError, ValueError, KeyError, OverflowError):
            continue
        if 0 < start < end:
            periods.append((start, end))
    return tuple(sorted(periods))


def _sleep():
    global _events, _refresh, _valid
    if os.name == 'nt' and time.time() >= _refresh:
        _refresh = time.time()+60
        try:
            _events = _windows_events()
            _valid = True
        except (OSError, KeyError, ValueError, subprocess.SubprocessError, ET.ParseError):
            _valid = False
    return _events if _valid else None


def _merge(spans):
    out = []
    for a, b in sorted(spans):
        if not math.isfinite(a) or not math.isfinite(b) or b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1] = out[-1][0], max(b, out[-1][1])
        else:
            out.append((a, b))
    return out


def _overlap(start, end, spans):
    return sum(max(0., min(end, b)-max(start, a)) for a, b in spans)


def _holds(control, state):
    """Remember a live acknowledgement also when an older Studio releases the worker."""
    run = state.get('run_id')
    if not run:
        return []
    begin, held = _observed.setdefault((control, run), (None, []))
    stamp = state.get('updated')
    if isinstance(stamp, (float, int)):
        if state.get('status') == 'PAUSED_LIVE':
            begin = stamp
        elif begin is not None and stamp >= begin:
            held.append((begin, stamp))
            begin = None
        _observed[control, run] = begin, held
    spans = held + ([(begin, time.time())] if begin is not None else [])
    try:
        for line in (control/'StudioPauses.jsonl').read_text(encoding='utf8').splitlines():
            identity, a, b = json.loads(line)
            if identity == run:
                spans.append((float(a), float(b)))
    except (OSError, ValueError, TypeError):
        pass
    return _merge(spans)


def _deductions(rows, origin, end, sleeps, holds):
    """Only sleep inside the paid clock. Control waits already sit outside that clock."""
    sleeping = _merge((max(a, origin), min(b, end)) for a, b in sleeps)
    if not sleeping:
        return 0., 0.
    paid_sleep = sum(b-a-_overlap(a, b, holds) for a, b in sleeping)
    # Locate the recorder phase of the affected step. CSV flushes can lag 19 steps.
    recorded = 0.
    cursor = origin
    for r in rows:
        cursor += r['solver_s']
        stop = cursor + r['recording_s']
        for a, b in sleeping:
            low, high = max(a, cursor), min(b, stop)
            if high > low:
                recorded += high-low-_overlap(low, high, holds)
        cursor = stop
        if cursor >= sleeping[-1][1]:
            break
    return max(0., paid_sleep-recorded), max(0., recorded)


def _recent(key, count, motion, spent):
    # Pair two cumulative active snapshots. No time is charged for a manual
    # pause even if the viewer was closed when the worker resumed.
    samples = _history.setdefault(key, deque(maxlen=101))
    if samples and (count < samples[-1][0] or motion < samples[-1][1] or spent < samples[-1][2]):
        samples.clear()
    if not samples or count != samples[-1][0]:
        samples.append((count, motion, spent))
    while samples and count-samples[0][0] > 100:
        samples.popleft()
    n, t, seconds = samples[0]
    if count-n >= 20 and motion > t and spent > seconds:
        return count-n, motion-t, spent-seconds
    return count, motion, spent


def measure(folder, pace, rows=None):
    """Read one accepted snapshot, excluding control waits and Windows sleep.

    [REF docs/source/components/nonlinear_time_history/active_timing.py.md]
    """
    folder = Path(folder)
    control = folder.parent.parent/'Control'
    try:
        state = json.loads((control/'Progress.json').read_bytes())
    except (OSError, ValueError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    paused = state.get('status') == 'PAUSED_LIVE' or (control/'PAUSE').exists()
    holds = _holds(control, state)
    path = folder/step_performance.NAME
    timer = folder/'Transient_Performance.json'
    count = (pace.get('accepted_rows') or 0)-1
    motion = float(pace.get('physical_time_s') or 0.)
    solver = float(pace.get('solver_and_recovery_s') or 0.)
    recording = float(pace.get('capture_s') or 0.) + float(pace.get('csv_s') or 0.)
    if count <= 0 or motion <= 0 or solver+recording <= 0:
        return None
    try:
        stat = path.stat()
        origin = getattr(stat, 'st_birthtime', stat.st_ctime)
        end = timer.stat().st_mtime
    except OSError:
        return None
    if rows is None:
        rows = step_performance.read(folder)
    sleeps = _sleep()
    if sleeps is None and not state.get('run_id'):
        return None  # Older imported histories have no local clock identity.
    if sleeps is None:
        # Avoid a false wall-clock ETA when the Windows event log is unavailable.
        return dict(paused=paused, ready=False, reason="Windows sleep log unavailable")
    lost_solver, lost_recording = _deductions(rows, origin, end, sleeps, holds)
    # If the most recent rows are buffered, their phases are unknown. Account
    # for the total once, then refine the split when the step table catches up.
    lost = lost_solver+lost_recording
    spent = solver+recording-lost
    if not math.isfinite(spent) or spent <= 0:
        return dict(paused=paused, ready=False)
    recording = min(spent, max(0., recording-lost_recording))
    key = (folder, state.get('run_id'), origin)
    steps, advanced, recent = _recent(key, count, motion, spent)
    # Imported, uncontrolled histories have no manual holds. Retain their
    # original recent-step estimate when no sleep intersects the record.
    if not state.get('run_id') and not lost and rows:
        sample = rows[-100:]
        duration = sum(r['dt_s'] for r in sample)
        cost = sum(r['solver_s']+r['recording_s'] for r in sample)
        if duration > 0 and cost > 0:
            steps, advanced, recent = len(sample), duration, cost
    return dict(paused=paused, ready=True, elapsed_s=spent, accepted_s=motion,
                solver_s=spent-recording, recording_s=recording, sleep_s=lost,
                seconds=recent/steps, rate=advanced/recent, sample_steps=steps)
