"""Check the recorded ends and sections in completed trials. Reads saved data only.
[REF docs/source/docs/validation/20261230_REVIEW53/pins53.py.md]
"""
import csv
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parents[3]
REPORT = BASE / 'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
ENGINE = 'components/nonlinear_time_history/buckling_braces.py'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def saved(h, manifest, legs, name, fields):
    spec, = [e for e in manifest['native'] if e['file'] == name]
    assert spec['tags'] == [leg['tag'] for leg in legs]
    assert spec['source'] == [leg['source'] for leg in legs]
    assert spec['channels'] == fields.split()
    values = np.loadtxt(h / name)
    assert values.shape == (3, len(legs) * len(spec['channels']))
    assert np.isfinite(values).all()
    assert np.allclose(np.max(np.abs(values[:2]), axis=0), values[2], rtol=1e-5, atol=1e-10)
    return values[2].reshape(len(legs), -1)


def check(out):
    root = out / 'OutriggerBeams'
    paths = dict(Common=root/'T1/Nonlinear_M0_M6', Original=root/'T1/Nonlinear',
                 B21=root/'B21/Nonlinear', L5R40=out/'Study42/Trials')
    assert digest(BASE / ENGINE) == digest(root / 'B21/Engine' / ENGINE)
    result = []
    with (REPORT / 'REVIEW_52/Windows.csv').open(encoding='utf-8-sig') as handle:
        windows = [row for row in csv.DictReader(handle) if row['variant'] in paths]
    assert len(windows) == len({w['job'] for w in windows}) == 9
    for w in windows:
        job = paths[w['variant']] / 'Runs' / w['job']
        run = job / w['run']
        assert digest(job / 'Finished.json') == w['finished_sha256']
        assert digest(run / 'Inputs.json') == w['inputs_sha256']
        h = run / 'NONLINEAR_RC' / w['axis']
        manifest = json.loads((h/'Full_Recorder_Index.json').read_bytes())
        if w['layout'] in ('M0', 'M2'):
            assert not any(n['file'].startswith('Brace_Peak') for n in manifest['native'])
            continue
        legs = json.loads((h/'Buckling_Braces.json').read_bytes())['braces']
        assert len(legs) == len({leg['tag'] for leg in legs}) == {'M1':20,'M3':56,'M5':112}[w['layout']]
        assert all(len(e['elements']) == 4 and e['elements'][0] == e['tag']
                   and e['K'] == 1 and abs(e['camber_m']*1000-e['length_m'])<1e-8 for e in legs)
        forces = saved(h, manifest, legs, 'Brace_Peak_Local_Force.out',
                       'N_I Vy_I Vz_I T_I My_I Mz_I N_J Vy_J Vz_J T_J My_J Mz_J')
        section = saved(h, manifest, legs, 'Brace_Peak_Midspan_Force.out',
                        'N_tension_positive_kN Mz_kNm My_kNm T_kNm')
        i, j = forces[:,4:6], forces[:,10:12]
        diff = np.abs(j-section[:,[2,1]])
        result.append(dict(variant=w['variant'], layout=w['layout'], event=w['event'], axis=w['axis'],
                           legs=len(legs), foot_max_kNm=float(i.max()), middle_max_kNm=float(j.max()),
                           section_max_kNm=float(section[:,1:3].max()), max_diff_kNm=float(diff.max()),
                           middle_source=legs[j.max(axis=1).argmax()]['source'], head='Not independently recorded',
                           job=w['job'], finished_sha256=w['finished_sha256']))
    assert sum(r['legs'] for r in result) == 636
    return result


if __name__ == '__main__':
    output = Path(sys.argv[1])
    results = check(output)
    with (output/'Study53/Review/PinEnds53.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, list(results[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)
