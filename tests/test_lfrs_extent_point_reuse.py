"""Differential geometry-extent tests, not native structural acceptance."""
import json
import random

from components.validation.response_checks import _lfrs_points, _lfrs_width, irregularity


def _reference(data, groups, nodes):
    """Original per-floor geometry traversal and ordered extrema."""
    widths = []
    for g in groups:
        pts = []
        for e in data.get('frames', []) + data.get('shells', []):
            if str(e.get('category')).upper() in ('COLUMN', 'BRACE', 'SHEAR WALL', 'SHEARWALL'):
                for n in e['nodes']:
                    xyz = nodes.get(str(n), nodes.get(n))
                    if abs(xyz[2]-g['master_xyz'][2]) < 1e-6:
                        pts.append(xyz)
        widths.append([max(v[a] for v in pts)-min(v[a] for v in pts)
                       for a in (0, 1)] if pts else [None, None])
    return widths


def test_exact_geometry_widths_and_boundary_cases():
    r = random.Random(8317)
    for _ in range(200):
        nodes = {str(j): [r.choice([0., -0., r.uniform(-12, 12)]),
                          r.uniform(-9, 9),
                          r.choice([3.8, 7.6, 11.4])+r.choice([-2e-6, -1e-6, 0, 1e-6, 2e-6])]
                 for j in range(30)}
        for j in range(0, 30, 4):
            nodes[j] = nodes.pop(str(j))
        data = {'frames': [{'category': r.choice(['column', 'BEAM', 'BRACE', None]),
                            'nodes': [r.randrange(30) for _ in range(2)]}
                           for _ in range(r.randrange(40))],
                'shells': [{'category': r.choice(['SHEAR WALL', 'shearwall', 'FLOOR']),
                            'nodes': [r.randrange(30) for _ in range(4)]}
                           for _ in range(r.randrange(40))]}
        groups = [{'master_xyz': [0, 0, z]} for z in
                  r.choices([3.8, 7.6, 11.4, 15.2, float('nan')], k=r.randrange(0, 10))]
        points = _lfrs_points(data, nodes) if groups else []
        actual = [_lfrs_width(points, g['master_xyz'][2]) for g in groups]
        assert json.dumps(actual) == json.dumps(_reference(data, groups, nodes))


def test_production_irregularity_uses_original_geometry_extent():
    data = {'nodes': {'1': [0., 0., 3.8], '2': [10., 4., 3.8],
                      '3': [0., 0., 7.6], '4': [5., 4., 7.6],
                      '5': [100., 100., 7.6]},
            'frames': [{'category': 'COLUMN', 'nodes': [1, 3]},
                       {'category': 'BRACE', 'nodes': [2, 4]},
                       {'category': 'BEAM', 'nodes': [4, 5]}],
            'shells': [], 'base_z_m': 0., 'nodal_mass': {},
            'diaphragms': [{'storey_number': 1, 'master_xyz': [0., 0., 3.8]},
                           {'storey_number': 2, 'master_xyz': [0., 0., 7.6]}]}
    result = irregularity(data)
    extent = [r for r in result['checks'] if r['check'].startswith('LFRS extent')]
    assert [(r['check'], r['value'], r['status']) for r in extent] == [
        ('LFRS extent X', 2., 'IRREGULAR'), ('LFRS extent Y', 1., 'PASS')]
    # Fresh geometry must be observed on the next operation.
    data['nodes']['4'][0] = 10.
    result = irregularity(data)
    extent = [r for r in result['checks'] if r['check'] == 'LFRS extent X']
    assert extent[0]['value'] == 1.
    assert extent[0]['status'] == 'PASS'
    assert irregularity({'nodes': {}, 'diaphragms': []})['overall'] == 'INCOMPLETE'
