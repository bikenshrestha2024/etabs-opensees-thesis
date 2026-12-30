"""Reconcile saved simultaneous wall actions. Reads completed results only.
[REF docs/source/docs/validation/20261230_REVIEW52/sizing52.py.md]
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / 'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
OUT = ROOT.parent / 'outputs'
DEST = OUT / 'Study52/Review'
SOURCES = ('OutriggerBeams/T1/Nonlinear_M0_M6', 'OutriggerBeams/T1/Nonlinear',
           'Study42/Trials', 'OutriggerBeams/B21/Nonlinear')


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(name, data):
    with (DEST / (name + '.csv')).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=data[0])
        w.writeheader()
        w.writerows(data)


def window(path, label, motion, previous):
    done = read(path / 'Finished.json')
    folder = path / done['run']
    assert sha(path/'Identity.json') == done['identity_sha256']
    assert sha(folder/'Completed.json') == done['completed_sha256']
    assert not (folder/'Failed.json').exists()
    info = read(folder/'SignedCuts/Receipt.json')
    binding = info['identity']
    assert binding == read(path/'Identity.json')['binding'] and binding['job'] == path.name
    assert sha(folder/'Inputs.json') == binding['inputs_sha256']
    digest = done.get('cuts', done.get('signed'))
    file = folder/'SignedCuts/Actions.f64'
    assert sha(file) == info['data_sha256'] == digest['data_sha256']
    raw = np.memmap(file, dtype='<f8', mode='r').reshape(-1, 9001)
    assert len(raw) == info['states'] == digest['states'] and digest['peak_matches'] == 375
    assert raw[0, 0] == 0 and np.all(np.diff(raw[:, 0]) > 0)
    assert abs(raw[-1, 0] - binding['duration_s']) < 1e-7 and np.isfinite(raw).all()
    t = raw[:, 0] + binding['start_s']
    a = raw[:, 1:].reshape(-1, 375, 24)
    assert info['channels'][6:9] == ['V_PLATE_kN', 'N_PLATE_kN', 'M_PLATE_kNm']
    diff = abs(a[:, :, 0] - a[:, :, 6] - a[:, :, 12] - a[:, :, 18])
    assert diff.max() < 1.e-6
    design = read(folder/'Reinforcement_Design.json')
    walls = {w['pier']: w for w in design['walls']}
    bases = sorted({w['z_m'] for w in walls.values()})
    names, heights = zip(*info['cuts'])
    assert len(set(zip(names, heights))) == 375 and len(walls) == 225 and set(names) == set(walls)
    floor = np.array([bases.index(walls[p]['z_m'])+1 for p in names])
    length, plate, net = np.array([(walls[p]['length_mm'], walls[p]['plate_mm'], walls[p]['net_mm'])
                                   for p in names]).T
    assert len(bases) == 25 and np.all(np.bincount(floor)[1:] == 15)
    assert np.all(plate+net == 600) and np.array_equal(plate, np.where(floor <= 5, 55, 36))
    v = 1e3 * abs(a[:, :, 6]) / length
    n = 1e3 * a[:, :, 7] / length
    m = 4e6 * abs(a[:, :, 8]) / length**2

    def interaction(mm, fy=345., factor=1.):
        b = .9 * fy * mm / factor
        x2 = b**2 - 3*v**2
        assert np.all(x2 > 0)
        return np.maximum(v / (.6*b), n**2/x2 + m/np.sqrt(x2))

    # Invert the project reference with simultaneous actions. No redistribution is assumed.
    stress = .5 * (m + np.sqrt(m*m + 4*n*n))
    req = np.maximum(np.sqrt(stress**2 + 3*v*v), v/.6).max(axis=0) / .9
    assert np.allclose(interaction(req/345).max(axis=0), 1)
    installed = interaction(plate)
    assert abs(installed.max() - float(previous)) < .000006, (path, installed.max(), previous)
    old = np.array([75,65,55,55,55,40]+[36]*19)[floor-1]
    grid = np.array([80,70,65,55,55,40,40]+[36]*18)[floor-1]
    selected = [installed, interaction(55), interaction(old), interaction(old,335,1.05),
                interaction(grid), interaction(grid,335,1.05)]
    output = []
    for j in range(1,26):
        ix = np.flatnonzero(floor == j)
        h = ix[req[ix].argmax()]
        i, k = np.unravel_index(installed[:,ix].argmax(), (len(raw),len(ix)))
        k = ix[k]
        p, q = np.unravel_index(abs(a[:,ix,0]).argmax(), (len(raw),len(ix)))
        q = ix[q]
        total, steel, concrete, link = map(float, a[p,q,::6])
        assert abs(total) > 1
        output.append(dict(trial=label, motion=motion, storey=j, states=len(t), installed_mm=plate[k],
                           reference=installed[i,k], pier=names[k], z_m=heights[k], time_s=round(t[i],8),
                           N_kN=a[i,k,7], M_kNm=a[i,k,8], V_kN=a[i,k,6],
                           uniform55=selected[1][:,ix].max(), prior_option=selected[2][:,ix].max(),
                           prior_stress=selected[3][:,ix].max(), grid_mm=grid[k],
                           grid_ref=selected[4][:,ix].max(), grid_stress=selected[5][:,ix].max(),
                           min345_mm=req[h]/345,
                           stress_min_mm=req[h]*1.05/335, req_pier=names[h], req_z_m=heights[h],
                           shear_pier=names[q], shear_z_m=heights[q], shear_time_s=round(t[p],8),
                           total_kN=total, steel_kN=steel, concrete_kN=concrete, link_kN=link,
                           steel_share=steel/total, rc_share=concrete/total, link_share=link/total,
                           max_closure_kN=diff[:,ix].max(), cuts_sha256=info['data_sha256']))
    return output


def main():
    if not __debug__:
        raise RuntimeError('Use standard Python so the evidence checks run.')
    DEST.mkdir(parents=True, exist_ok=True)
    reviewed = rows(REPORTS/'REVIEW_51/Reviews.csv')
    b21 = rows(OUT/'Study52/Checks/ClosedRuns.csv')[0]
    reviewed.append(dict(trial='M5 B21', motion='Gorkha XY', plate_NMV=b21['plate']))
    assert len({(r['trial'],r['motion']) for r in reviewed}) == 9
    data = []
    for row in reviewed:
        layout, variant = row['trial'].split()
        src = SOURCES[['Common', 'Original', 'L5R40', 'B21'].index(variant)]
        event, axis = row['motion'].rsplit(' ',1)
        suffix = '_'.join([layout, event.replace(' ','-'), axis, 'ULS_1'])
        path, = (OUT/src/'Runs').glob('*_'+suffix)
        data.extend(window(path, row['trial'], row['motion'], row['plate_NMV']))
    assert len(data) == 225 and len({r['cuts_sha256'] for r in data}) == 9
    levels = []
    for j in range(1,26):
        floor = [r for r in data if r['storey'] == j]
        peak = max(floor, key=lambda r:r['stress_min_mm'])
        c = [r for r in floor if r['trial'].endswith('Common')]
        # 5 mm grid is for a fixed-action comparison only, never an assigned section.
        proposed = max(peak['installed_mm'], 5*np.ceil(peak['stress_min_mm']/5))
        assert all(r['grid_mm'] == proposed and r['grid_stress'] <= 1 for r in floor)
        levels.append(dict(storey=j, installed_mm=peak['installed_mm'],
                           ref=max(r['reference'] for r in floor),
                           uniform55=max(r['uniform55'] for r in floor),
                           prior=max(r['prior_option'] for r in floor),
                           prior_stress=max(r['prior_stress'] for r in floor),
                           common_stress=max(r['prior_stress'] for r in c),
                           min345_mm=peak['min345_mm'], stress_min_mm=peak['stress_min_mm'],
                           grid_mm=proposed, grid_net_mm=600-proposed,
                           grid_ref=max(r['grid_ref'] for r in floor),
                           grid_stress=max(r['grid_stress'] for r in floor),
                           governor=peak['trial']+' '+peak['motion'], pier=peak['req_pier'],
                           z_m=peak['req_z_m'], min_share=min(r['steel_share'] for r in floor),
                           max_share=max(r['steel_share'] for r in floor)))
    save('WallActions', data)
    save('WallLevels52', levels)
    print('Accepted signed states incl. initial', sum(r['states'] for r in data if r['storey']==1))
    for r in levels:
        if r['storey'] <= 7 or r['grid_mm'] != r['installed_mm']:
            print(r['storey'], r['governor'], *(round(r[k],5) for k in
                  ('ref','uniform55','prior','prior_stress','min345_mm','stress_min_mm','grid_mm')))


if __name__ == '__main__':
    main()
