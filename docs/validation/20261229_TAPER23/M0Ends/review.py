"""Recheck the M0 wall ends using concurrent ESM forces and audit the M5 and M6 controls.

Run offline under outputs/Study23/M0Ends, with the original model and study inputs.
Only the two factors on My change. Torsion, geometry, strength and forces stay fixed.
"""
from collections import defaultdict
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import os
import psutil

if not __debug__:
    raise RuntimeError('Enable assertions for the source checks.')
if os.name == 'nt':
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

here = Path(__file__).resolve().parent
out = here.parents[1]
archive = out.parent/'kobe-y-drift-nltha-speed/docs/validation/20261229_TAPER22'
inputs = {'M0': out/'Study21/Elastic', 'M5': archive/'Taper', 'M6': archive/'M6'}
factors = {'raw': 1.0, 'selector_1p005': 1.005, 'review_1p05': 1.05}


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(name, data):
    with (here/name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(data)


def model_members(model, key):
    """Stream the top-level V118 list by indentation, avoiding whole-model allocation."""
    with model.open(encoding='utf-8') as f:
        for line in f:
            if line == f'  "{key}": [\n':
                break
        else:
            raise ValueError(key)
        buf = []
        for line in f:
            if line.startswith('  ]'):
                assert not buf
                return
            buf.append(line)
            if line.startswith('    }'):
                yield json.loads(''.join(buf).rstrip().rstrip(','))
                buf = []
        raise ValueError('Unterminated model list')


def signed_sources(layout, method, leaf, model):
    for rec in read(inputs[layout]/'Sources.csv'):
        if rec['layout'] != layout or not rec['action'].startswith(method+'_') or not rec['path'].endswith('/'+leaf):
            continue
        path = out/'Taper17/Cases'/layout/rec['path']
        assert sha(path) == rec['sha256']
        for attr in ('model_sha256', 'config_sha256'):
            assert rec[attr] == model[attr]
        for row in read(path):
            yield rec, row


def beams(layout, method, expected, n_cases):
    model, = (r for r in read(inputs[layout]/'Models.csv') if r['layout'] == layout)
    mp = out/'Taper17/Cases'/layout/'OpenSees_Complete_Model_Data_V118.json'
    cage = out/'Cage17'/layout
    sp = cage/'CandidateSections.json.gz'
    assert sha(mp) == model['model_sha256'] and sha(sp) == model['sections_sha256']
    targets = {(r['beam'], r['zone']): r for r in read(cage/'Beams.csv') if float(r['strength_use']) > 1}
    assert set(targets) == expected
    segments = {}
    for s in json.loads(gzip.decompress(sp.read_bytes()))['beams']:
        if (s['beam'], s['zone']) in targets:
            idx, = s['segments']
            assert s['Mr_hogging_kNm'] == s['Mr_sagging_kNm']
            segments[idx] = s
    ends = {}
    columns = set()
    walls = defaultdict(set)
    for i, fr in enumerate(model_members(mp, 'frames')):
        if fr['category'] == 'COLUMN':
            columns.update(fr['nodes'])
        if i in segments:
            s = segments[i]
            assert str(fr['object']) == s['beam']
            ends[str(100001+i)] = (s, fr['nodes'][0 if s['zone'] == 'START' else 1])
    for wall in model_members(mp, 'shells'):
        if wall['category'] == 'SHEAR WALL':
            for node in wall['nodes']:
                walls[node].add(str(wall['object']))
    assert len(ends) == len(targets)
    signed = []
    for rec, r in signed_sources(layout, method, 'Native_Member_Actions.csv', model):
        if r['tag'] not in ends:
            continue
        s, node = ends[r['tag']]
        assert r['scope'] == 'CONCURRENT_SIGNED_STATIC_ACTIONS' and r['combination'] == rec['action']
        assert r['object'] == s['beam'] and walls[node] and node not in columns
        M = float(r['My_kNm'])
        T = float(r['T_kNm'])
        mr = s['Mr_hogging_kNm']
        twist = abs(T)*(1+s['depth_mm']/s['width_mm'])/1.7
        ratios = {k: (v*abs(M)+twist)/mr for k, v in factors.items()}
        signed.append(dict(layout=layout, method=method, beam=s['beam'], zone=s['zone'], node=node,
                           z_m=s['z_m'], wall_shells=' '.join(sorted(walls[node])), action=rec['action'],
                           tag=r['tag'], cut=r['cut'], station_m=r['station_m'], My_kNm=M, T_kNm=T,
                           width_mm=s['width_mm'], depth_mm=s['depth_mm'], Mr_kNm=mr,
                           equivalent_torsion_kNm=twist, **ratios,
                           moment_factor_at_unity=(mr-twist)/abs(M) if M else '',
                           source_sha256=rec['sha256'], model_sha256=model['model_sha256'],
                           section_sha256=model['sections_sha256']))
    assert len(signed) == n_cases*2*len(ends)
    control = []
    for loc, orig in sorted(targets.items()):
        rows = [r for r in signed if (r['beam'], r['zone']) == loc]
        assert len({(r['action'],r['cut']) for r in rows}) == n_cases*2
        winner = max(rows, key=lambda r: r['review_1p05'])
        assert all(winner[k] == max(r[k] for r in rows) for k in factors)
        assert math.isclose(winner['review_1p05'], float(orig['moment_use']), rel_tol=1e-12)
        assert winner['action'].replace('_POS_', '_PM_').replace('_NEG_', '_PM_') == orig['critical_flex']
        control.append(winner)
    if layout == 'M6':
        for name, results in [('Signed', signed), ('Governing', control)]:
            old = {(r['tag'], r['action'], r['cut']):r for r in read(inputs[layout]/'Ends'/(name+'.csv'))}
            assert len(results) == len(old)
            for r in results:
                orig = old[r['tag'], r['action'], r['cut']]
                assert orig['source_sha256'] == r['source_sha256']
                assert all(math.isclose(float(orig[k]),r[k],rel_tol=1e-12) for k in factors)
    else:
        write('Signed.csv', signed)
        write('Governing.csv', control)
    return [dict(layout=layout, method=method, comparison=k, signed_cuts=len(signed), locations=len(control),
                 peak=max(r[k] for r in control), above_one=sum(r[k] > 1 for r in control),
                 governing=max(control, key=lambda r:r[k])['beam']+' '+max(control, key=lambda r:r[k])['zone'],
                 model_sha256=model['model_sha256']) for k in factors]


def coupling():
    layout = 'M5'
    folder = inputs[layout]
    model, = (r for r in read(folder/'Models.csv') if r['layout'] == layout)
    secs = {r['beam']:r for r in read(folder/'Coupling.csv') if r['layout'] == layout}
    pairs = defaultdict(list)
    for rec, r in signed_sources(layout, 'ESM_ULS', 'Native_Wall_Section_Actions.csv', model):
        if r['kind'] != 'COUPLING_BEAM':
            continue
        assert r['scope'] == 'CONCURRENT_SIGNED_STATIC_ACTIONS' and r['combination'] == rec['action']
        assert float(secs[r['member']]['span_m']) == float(r['length_m'])
        pairs[r['member'], r['cut'], rec['grouped']].append(
            tuple(abs(float(r[k])) for k in ('P_kN','V_in_kN','M_in_kNm')))
    assert len(pairs) == 1600 and len(secs) == 100
    controls = defaultdict(list)
    for (member, cut, case), pair in pairs.items():
        assert len(pair) == 2
        sec = secs[member]
        theta = math.radians(float(sec['angle_deg']))
        length = float(sec['span_m'])
        area = float(sec['steel_mm2'])
        def use(v):
            n, shear, moment = v
            return (n/math.cos(theta)+max(shear,2*moment/length)/math.sin(theta))/(.87*2*550*area/1000)
        controls[member, 'signed_ratio'].append(max(map(use, pair)))
        controls[member, 'bound_ratio'].append(use(tuple(map(max, zip(*pair)))))
    checked = [r for r in read(folder/'CouplingStatic.csv') if r['layout'] == layout]
    assert len(checked) == len(controls) == 200
    for r in checked:
        k = r['controls']
        assert math.isclose(float(r[k]), max(controls[r['member'],k]), rel_tol=1e-12)
    summary = []
    for k in ('signed_ratio','bound_ratio'):
        vals = {beam:max(arr) for (beam,key),arr in controls.items() if key == k}
        summary.append(dict(layout=layout,method='ESM_ULS',comparison=k,signed_cuts=len(pairs)*2,
                            locations=len(vals),peak=max(vals.values()),above_one=sum(v > 1 for v in vals.values()),
                            governing=max(vals,key=vals.get),model_sha256=model['model_sha256']))
    return summary


if __name__ == '__main__':
    first = beams('M0','ESM_ULS',{('298','END'),('306','START')},16)
    more = coupling() + beams('M6','ESM_SLS',{('795','END'),('798','START'),('799','START'),('802','END')},8)
    write('Audit.csv', first+more)
    for r in first+more:
        print(r['layout'],r['comparison'],r['peak'],r['above_one'],r['governing'])
