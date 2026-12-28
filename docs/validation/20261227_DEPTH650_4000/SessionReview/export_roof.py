"""Extract signed top-floor translations from completed diagnostic windows only."""
import argparse
import csv
import math
from pathlib import Path
import sys
from review_session import check, load, rows, write


def roof(job, study, expected):
    with Path(job['log']).open('rb') as f:
        root, = [Path(s[9:].strip()) for s in f.read(50000).decode('utf8', 'replace').splitlines()
                 if s.startswith('[OUTPUT] ')]
    check(root.resolve().is_relative_to((study/'Cases'/job['layout']).resolve()), 'wrong source')
    inputs = load(root/'Inputs.json')
    check(inputs['model_sha256'] == job['model_sha256'], 'model mismatch')
    plan = inputs['plan']
    source = root/'NONLINEAR_RC'/job['direction']/'Building_Nonlinear_history.csv'
    points = []
    with source.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
        cols = [header.index(k) for k in ('time_s', 'Storey_25_UX_m', 'Storey_25_UY_m')]
        for row in reader:
            t, x, y = (float(row[i]) for i in cols)
            check(all(map(math.isfinite, (t, x, y))), 'nonfinite data')
            check(t > points[-1]['window_s'] if points else t == 0, 'time axis')
            points.append(dict(window_s=t, record_s=plan['start_s']+t, X_mm=x*1000, Y_mm=y*1000))
    check(len(points) == int(expected['accepted_steps'])+1, 'sample count')
    check(math.isclose(points[-1]['window_s'], plan['duration_s'], abs_tol=1e-8), 'duration')
    for axis in ('X', 'Y'):
        peak = max(abs(p[axis+'_mm']) for p in points)
        check(abs(peak-float(expected['top_'+axis+'_mm'])) <= 0.050001, 'peak mismatch')
    return points


def export(study, review, published):
    sys.path.insert(0, str(study/'Build'))
    import queue_pace
    plans = {queue_pace.key(p): p for p in rows(study/'Build/QuickChecks.csv')}
    _, _, jobs = queue_pace.merged(study/'Cases/Nonlinear_Queue', plans)
    results = rows(published)
    selected = {(r['layout'], r['event'], r['axis'], int(r['part'])) for r in rows(review/'Completed.csv')}
    series = {}
    for j in jobs:
        key = queue_pace.key(j)
        if key not in selected:
            continue
        check(j['status'] == 'DONE', 'incomplete job')
        case, event, axis, part = key
        matches = [r for r in results if (r['layout'], r['event'], r['direction']) == key[:3]
                   and int(r.get('part', 1)) == part]
        check(len(matches) == 1, 'need a unique published row including the interval number')
        name = f"{case}_{event.replace(' ', '_')}_{axis}_{part}.csv"
        series[name] = roof(j, study, matches[0])
    check(len(series) == len(selected) > 0, 'missing completed history')
    (review/'Roof').mkdir()
    for name, points in series.items():
        write(review/'Roof'/name, points)
    print('Verified', len(series), 'histories and', sum(map(len, series.values())), 'samples including time zero')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    for param in ('study', 'review', 'published'):
        cli.add_argument('--'+param, required=True, type=Path)
    args = cli.parse_args()
    export(args.study.resolve(), args.review.resolve(), args.published.resolve())
