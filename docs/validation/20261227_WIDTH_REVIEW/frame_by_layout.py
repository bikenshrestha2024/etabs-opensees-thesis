"""Replay corrected Level750 and Level800 saved actions with fixed common cages.

The two shear screens differ only in the brace reaction assigned to each end.
Capacity shear stays active for all layouts. V and T are independent design
maxima within one layout. No equilibrium history, resizing or solver runs.
Column utilization here is biaxial P-M-M only. Beam shear here is the 4 MPa
concrete ceiling; links and detailing are separate from this comparison.
"""
from collections import defaultdict
import argparse
import csv
import json
from pathlib import Path

from directions import (HERE, actions, close, column_directions, family, inputs,
                        need, np, rc, rd, schedules, table)

def beam_rows(width, name, p, a, place, common, bars, cuts):
    active = rd.brace_pulls(p, place)
    need(name != 'M0' or not active, 'Unexpected brace force for M0')
    spans = rd.beam_zones(p, {q['apex'] for q in common.values() if 'apex' in q})
    need(len(spans) == len(common) == 750, 'Missing beams')
    families = np.array([family(n)[0] for n in a.names])
    shear = (np.abs(a.frame_g[..., 2]) + np.abs(a.frame_e[..., 2])).max(axis=2)
    tor = (np.abs(a.frame_g[..., 3]) + np.abs(a.frame_e[..., 3])).max(axis=2)
    for s in spans:
        beam = s['beam']
        q = common[beam]
        close(s['end_m'] - s['start_m'], 6., 'Beam length')
        close(6. - sum(s['half_width_m']), q['clear'], 'Clear length')
        need(s.get('apex_node') == q.get('apex'), 'Beam apex')
        idx = [place[i] for i in s['segments']]
        g = a.shear_gravity[idx]
        simple = np.abs(g[:, :, 2] - (g[-1, 1, 4] - g[0, 0, 4]) / 6.)
        force = active.get(q.get('apex'), 0.)
        if force:
            close(force, q['force'], 'Brace pull')
        first, last = [bars[beam, z] for z in ('START', 'END')]
        h, r = 'hog_resistance_kNm', 'sag_resistance_kNm'
        sway = 1.4 * max(float(first[h]) + float(last[r]),
                         float(last[h]) + float(first[r])) / q['L']
        for kind in dict.fromkeys(s['zones']):
            b = bars[beam, kind]
            close(sway, b['sway_kN'], 'Unchanged beam strengths')
            chosen = [k for k, v in enumerate(s['zones']) if v == kind]
            need([s['segments'][k] for k in chosen] == cuts[beam, kind], 'Zone mismatch')
            loc = [idx[k] for k in chosen]
            gravity = float(simple[chosen].max())
            capacity = gravity + sway
            pull = larger = 0.
            if force:
                arm = max(q['left'], q['right'])
                end = {'START': q['right'], 'END': q['left'], 'MIDDLE': arm}
                pull = force * end[kind] / q['clear'] + simple.max()
                larger = force * arm / q['clear'] + simple.max()
            d = min(float(b['top_d_mm']), float(b['bottom_d_mm']))
            def stress(v, t, reaction):
                return (1.05 * max(v, capacity, reaction) + 1600. * t / width) * 1000. / (width*d)
            V, T = shear[:, loc].max(axis=1), tor[:, loc].max(axis=1)
            v, t = V.max(), T.max()
            tau, upper = stress(v, t, pull), stress(v, t, larger)
            values, cases = rd.zone_actions(p, a, place, s, kind)
            need(abs(values[:, 0]).max() < 1e-9, 'Beam carries axial force')
            moment = 1.05 * values[:, 1]
            twist = rc.torsion_moment(values[:, 2], width, 1000)
            usage = np.maximum((moment + twist) / float(b[h]), (twist - moment) / float(b[r]))
            flex = usage.max()
            for key, x in [('tau_MPa', tau), ('max_pull_tau_MPa', upper), ('flexure', flex),
                           ('analysis_kN', v), ('T_kNm', t), ('capacity_kN', capacity), ('pull_kN', pull)]:
                need(x <= float(b[key]) + 1e-7, f'{name} {beam} {kind} {key} {x} > {b[key]}')
            row = dict(width_mm=width, layout=name, storey=int(b['storey']), beam=beam, zone=kind,
                       V_kN=v, V_source=a.names[V.argmax()], T_kNm=t, T_source=a.names[T.argmax()],
                       d_mm=d, gravity_kN=gravity, sway_kN=sway, capacity_kN=capacity,
                       pull_kN=pull, max_pull_kN=larger, tau_MPa=tau, max_pull_tau_MPa=upper,
                       flexure=flex, flexure_case=a.names[cases[usage.argmax()]])
            for f in ['ESM', 'MRSM', 'FRAME25', 'GRAVITY']:
                mask = families == f
                row[f + '_MPa'] = stress(V[mask].max(), T[mask].max(), pull)
                row[f + '_flexure'] = usage[mask[cases]].max()
            yield row

def summary(width, name, floor, rows, cols):
    need(rows and cols, 'Missing floor')
    counts = {r['column'] for r in cols}
    out = dict(width_mm=width, layout=name, storey=floor, beam_zones=len(rows),
               beam_over=sum(x['tau_MPa'] > 4. for x in rows),
               beam_peak_MPa=max(x['tau_MPa'] for x in rows),
               beam_max_over=sum(x['max_pull_tau_MPa'] > 4. for x in rows),
               beam_max_peak_MPa=max(x['max_pull_tau_MPa'] for x in rows),
               beam_flexure=max(x['flexure'] for x in rows),
               columns=len(counts), column_over=len({x['column'] for x in cols if x['exceeds']}),
               column_peak=max(x['bending_use'] for x in cols))
    for f in ('MRSM', 'ESM', 'FRAME25', 'GRAVITY'):
        out['column_' + f.lower()] = max(x['bending_use'] for x in cols if x['family'] == f)
    for f in ('MRSM', 'ESM', 'FRAME25', 'GRAVITY'):
        out['beam_' + f.lower() + '_MPa'] = max(x[f + '_MPa'] for x in rows)
        out['beam_' + f.lower() + '_over'] = sum(x[f + '_MPa'] > 4. for x in rows)
    return out

def evaluate(width, root, layouts):
    study = root / f'Level{width}'
    frame = study / 'Frame'
    src = {r['layout']: r for r in inputs(study, width)}
    columns, curves, _ = schedules(frame, width)
    common = {q['beam']: q for q in json.loads((frame/'Demand.json').read_bytes())}
    bars = {(r['beam'], r['zone']): r for r in table(frame/'Beams.csv')}
    cuts = {(r['beam'], r['zone']): r['segments'] for r in json.loads((frame/'Recheck.json').read_bytes())[0]}
    rd.BUCKLED_SHARE = .30
    need(rd.BRACE_FY == 345, 'Brace grade')
    for name in layouts:
        p, a, place, near = actions(study, width, src[name])
        a.signed.extend([True]*16)
        a.adjacent = {i: 2.75 for i in near}
        need(len(a.signed) == len(a.names) == 41 and (name != 'M0' or not near), 'Cases')
        rows = list(beam_rows(width, name, p, a, place, common, bars, cuts))
        need(len(rows) == len({(r['beam'],r['zone']) for r in rows}) == 1786, 'Zone coverage')
        cols = list(column_directions(width, name, columns, curves, p, a, place, near))
        total = summary(width, name, 'ALL', rows, cols)
        need(total['columns'] == 450, 'Column coverage')
        print(width, name, ' '.join(f'{k}={total[k]:.7g}' for k in list(total)[4:14]), flush=True)
        floors = [summary(width, name, i, [r for r in rows if r['storey'] == i],
                          [c for c in cols if int(c['storey']) == i]) for i in range(1,26)]
        for k in ['beam_zones','beam_over','beam_max_over','columns','column_over']:
            need(sum(x[k] for x in floors) == total[k], 'Floor coverage')
        del p, a, cols
        yield total, floors, rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--output', type=Path, default=HERE)
    parser.add_argument('--all', action='store_true', help='Include M2, M4 and M6')
    args = parser.parse_args()
    data = defaultdict(list)
    layouts = ['M0','M1','M3','M5'] + (['M2','M4','M6'] if args.all else [])
    for width in [750,800]:
        for total, floors, rows in evaluate(width, args.root.resolve(), layouts):
            data['FrameByLayout'].append(total)
            data['FrameByFloor'].extend(floors)
            data['FrameByZone'].extend(rows)
    for stem, rows in data.items():
        with (args.output / (stem + '.csv')).open('w', encoding='utf-8', newline='') as file:
            w = csv.DictWriter(file, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

if __name__ == '__main__':
    main()
