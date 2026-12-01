"""Differential accidental-torsion source-property tests, not native acceptance."""
import random

import pytest

from components.response_spectrum.model_analysis import _floor_eccentricity_properties


def _reference(data, groups, members, axis, sign, mode, eigen):
    torque = 0.
    for g, ns in zip(groups, members):
        floor_nodes = [data['nodes'][str(n)] for n in g['slave_node_tags']
                       if str(n) in data['nodes']]
        breadth = (max(v[1 if axis == 'X' else 0] for v in floor_nodes)
                   - min(v[1 if axis == 'X' else 0] for v in floor_nodes))
        mass = sum(float(data['nodal_mass'].get(str(n), 0.)) for n in ns)
        torque += sign*.05*breadth*mass*eigen(g['master_tag'], mode, 6)
    return torque


def test_exact_torque_and_query_order():
    rng = random.Random(1928)
    for _ in range(30):
        groups, members, nodes, masses = [], [], {}, {}
        for i in range(rng.randrange(1, 15)):
            ns = list(range(i*10+1, i*10+11))
            groups.append({'master_tag': 10000+i, 'slave_node_tags': ns + [-1]})
            members.append(tuple(ns[::-1]))
            for n in ns:
                nodes[str(n)] = [rng.uniform(-12, 12), rng.uniform(-9, 9), 3.8*(i+1)]
                if n % 3:
                    masses[str(n)] = rng.choice([0., 1e16, rng.uniform(0, 50)])
        data = {'nodes': nodes, 'nodal_mass': masses}
        for axis in ('X', 'Y'):
            prepared = _floor_eccentricity_properties(data, groups, members, axis)
            for sign in (1, -1):
                for mode in (1, 2, 40):
                    calls = []
                    def eigen(tag, mode, dof):
                        calls.append((tag, mode, dof))
                        return (-1)**tag * (mode + dof) * .001234567891
                    expected = _reference(data, groups, members, axis, sign, mode, eigen)
                    before = list(calls)
                    calls.clear()
                    actual = 0.
                    for tag, breadth, mass in prepared:
                        actual += sign*.05*breadth*mass*eigen(tag, mode, 6)
                    assert actual.hex() == expected.hex()
                    assert calls == before


def test_fresh_geometry_and_mass_and_invalid_empty_floor():
    data = {'nodes': {'1': [0., 0., 3.8], '2': [6., 4., 3.8]},
            'nodal_mass': {'1': 2., '2': 3.}}
    groups = [{'master_tag': 99, 'slave_node_tags': [1, 2]}]
    members = [(1, 2)]
    assert _floor_eccentricity_properties(data, groups, members, 'X') == ((99, 4., 5.),)
    data['nodes']['2'][1] = 8.
    data['nodal_mass']['2'] = 4.
    assert _floor_eccentricity_properties(data, groups, members, 'X') == ((99, 8., 6.),)
    groups[0]['slave_node_tags'] = []
    with pytest.raises(ValueError):
        _floor_eccentricity_properties(data, groups, members, 'X')
