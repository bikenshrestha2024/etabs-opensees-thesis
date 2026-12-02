"""Exact MRSM floor-edge geometry regression; not a native solver test."""
import random

import pytest

from components.response_spectrum.model_analysis import (
    _prepare_floor_edges, _modal_floor_edge_drifts,
)


def _reference(data, groups, axis, ops, dof, response_sign):
    """Original floor edge traversal and arithmetic."""
    edges = []
    for index, g in enumerate(groups):
        lower = groups[index-1] if index else None
        h = g['master_xyz'][2]-(lower['master_xyz'][2] if lower else data['base_z_m'])
        pts = [data['nodes'][str(n)] for n in g['slave_node_tags']
               if str(n) in data['nodes']]
        perp = 1 if axis == 'X' else 0
        for position in (min(p[perp] for p in pts), max(p[perp] for p in pts)):
            sign = -1 if axis == 'X' else 1
            upper_u = ops.nodeDisp(g['master_tag'], dof)+sign*ops.nodeDisp(g['master_tag'], 6)*(position-g['master_xyz'][perp])
            lower_u = (ops.nodeDisp(lower['master_tag'], dof)+sign*ops.nodeDisp(lower['master_tag'], 6)*(position-lower['master_xyz'][perp])) if lower else 0.
            edges.append((upper_u-lower_u)/h*response_sign)
    return edges


class _MockOps:
    def __init__(self, values):
        self.values = values
        self.mode = 0
        self.calls = []

    def nodeDisp(self, tag, dof):
        self.calls.append((tag, dof))
        return self.values[self.mode, tag, dof]


def _fixture(seed, nfloors, npts, nmodes):
    rng = random.Random(seed)
    data = {'nodes': {}, 'base_z_m': 0.}
    groups = []
    for i in range(nfloors):
        g = {'master_tag': 100000+i,
             'master_xyz': [rng.uniform(-2, 2), rng.uniform(-2, 2), 3.8*(i+1)],
             'slave_node_tags': []}
        for j in range(npts):
            n = i*npts+j
            g['slave_node_tags'].append(n)
            data['nodes'][str(n)] = [rng.uniform(-12, 12), rng.uniform(-9, 9), 3.8*(i+1)]
        groups.append(g)
    values = {(mode, g['master_tag'], dof): rng.uniform(-.2, .2)
              for mode in range(nmodes) for g in groups for dof in (1, 2, 6)}
    return data, groups, values


def test_edge_drift_exact_and_query_order():
    for i in range(100):
        data, groups, values = _fixture(8317+i, 1+i%12, 1+i%15, 3)
        for g in groups:
            g['slave_node_tags'].append(99999999)
        original, optimized = _MockOps(values), _MockOps(values)
        for axis, dof in (('X', 1), ('Y', 2)):
            props = _prepare_floor_edges(data, groups, axis)
            for mode in range(3):
                original.mode = optimized.mode = mode
                for sign in (1., -1.):
                    a = _reference(data, groups, axis, original, dof, sign)
                    b = _modal_floor_edge_drifts(props, axis, optimized, dof, sign)
                    assert [v.hex() for v in a] == [v.hex() for v in b]
            assert original.calls == optimized.calls


def test_rebuild_after_geometry_changes_and_empty_floor():
    data, groups, values = _fixture(42, 2, 3, 1)
    before = _prepare_floor_edges(data, groups, 'X')
    data['nodes']['0'][1] = -1000.
    after = _prepare_floor_edges(data, groups, 'X')
    assert before != after
    expected = _reference(data, groups, 'X', _MockOps(values), 1, -1.)
    actual = _modal_floor_edge_drifts(after, 'X', _MockOps(values), 1, -1.)
    assert [v.hex() for v in expected] == [v.hex() for v in actual]
    groups[0]['slave_node_tags'] = []
    with pytest.raises(ValueError) as old:
        _reference(data, groups, 'X', _MockOps(values), 1, 1.)
    with pytest.raises(ValueError) as new:
        _prepare_floor_edges(data, groups, 'X')
    assert str(old.value) == str(new.value)
    assert _prepare_floor_edges(data, [], 'Y') == ()
