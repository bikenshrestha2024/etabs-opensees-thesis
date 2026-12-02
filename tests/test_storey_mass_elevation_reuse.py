"""Exact source-mass screening regression; not native mass-matrix acceptance."""
import json
import random

from components.validation.response_checks import (
    _mass_elevations, _storey_mass, irregularity,
)


def _original(data, groups, nodes):
    masses = []
    for g in groups:
        lower = max([float(data['base_z_m'])] + [
            q['master_xyz'][2] for q in groups
            if q['master_xyz'][2] < g['master_xyz'][2]-1e-7])
        masses.append(sum(float(m) for n, m in data.get('nodal_mass', {}).items()
                          if lower+1e-7 < nodes.get(str(n), nodes.get(n))[2]
                          <= g['master_xyz'][2]+1e-7))
    return masses


def test_mass_sums_exact_in_source_order():
    rng = random.Random(8317)
    for _ in range(200):
        nodes = {str(j): [0., 0., rng.choice(
            [0., 3.8, 7.6, 11.4, float('nan'), float('inf')])
            + rng.choice([-1e-7, 0., 1e-7, 2e-7])] for j in range(50)}
        for j in range(0, 50, 4):
            nodes[j] = nodes.pop(str(j))
        data = {'base_z_m': 0., 'nodal_mass': {
            j: rng.choice([0., -0., rng.uniform(-10, 20),
                           str(rng.random()), float('nan')]) for j in range(50)}}
        groups = [{'master_xyz': [0., 0., z]} for z in sorted(rng.choices(
            [0., 3.8, 7.6, 11.4, 15.2], k=rng.randrange(10)))]
        elevations = _mass_elevations(data, nodes)
        actual = []
        for g in groups:
            lower = max([float(data['base_z_m'])] + [
                q['master_xyz'][2] for q in groups
                if q['master_xyz'][2] < g['master_xyz'][2]-1e-7])
            actual.append(_storey_mass(elevations, data['nodal_mass'].values(),
                                       lower, g['master_xyz'][2]))
        assert json.dumps(actual) == json.dumps(_original(data, groups, nodes))


def test_mass_screen_fresh_elevations_and_bounds():
    data = {'base_z_m': 0.,
            'nodes': {'1': [0., 0., 3.8], '2': [0., 0., 7.6],
                      '3': [0., 0., 0.]},
            'nodal_mass': {'1': 10., '2': 20., '3': 'outside-storey'},
            'diaphragms': [
                {'storey_number': 1, 'master_xyz': [0., 0., 3.8]},
                {'storey_number': 2, 'master_xyz': [0., 0., 7.6]}]}
    report = irregularity(data)
    row = next(r for r in report['checks'] if r['check'] == 'Mass irregularity')
    assert row['value'] == 2.
    assert row['status'] == 'IRREGULAR'
    data['nodal_mass']['2'] = 10.
    report = irregularity(data)
    row = next(r for r in report['checks'] if r['check'] == 'Mass irregularity')
    assert row['value'] == 1.
    assert row['status'] == 'PASS'
    data['nodes']['2'][2] = 3.8
    report = irregularity(data)
    row = next(r for r in report['checks'] if r['check'] == 'Mass irregularity')
    assert row['value'] is None
    assert row['status'] == 'NOT EVALUATED'
    assert irregularity({'nodes': {}, 'diaphragms': [],
                         'nodal_mass': {'missing': 1.}})['overall'] == 'INCOMPLETE'
