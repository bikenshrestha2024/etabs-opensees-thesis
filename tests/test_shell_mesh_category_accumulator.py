"""Exact shell diagnostic category-statistics regression on synthetic geometry.

[REF docs/source/components/model/shell_mesh_quality.py.md]
"""
import json
import math
import random

from components.model.shell_mesh_quality import audit_shell_mesh_quality, ASPECT_THRESHOLDS


def _reference_categories(nodes, shells):
    """Retain the original category accumulation and finalization."""
    nodes = {int(k): [float(x) for x in v] for k, v in nodes.items()}
    categories = {}
    for cell in shells:
        xyz = [nodes[int(n)] for n in cell['nodes']]
        edges = [math.dist(xyz[k], xyz[(k+1) % 4]) for k in range(4)]
        lo, hi = min(edges), max(edges)
        aspect = hi/lo if lo > 0 else math.inf
        row = categories.setdefault(str(cell.get('category')), dict(
            cell_count=0, min_edge_m=math.inf, max_edge_m=0., max_aspect_ratio=0.,
            total_area_m2=0., **{f'cells_aspect_gt_{t}': 0 for t in ASPECT_THRESHOLDS},
            _widths=[], _heights=[]))
        row['cell_count'] += 1
        row['min_edge_m'] = min(row['min_edge_m'], lo)
        row['max_edge_m'] = max(row['max_edge_m'], hi)
        row['max_aspect_ratio'] = max(row['max_aspect_ratio'], aspect)
        row['total_area_m2'] += float(cell.get('area', 0.) or 0.)
        for t in ASPECT_THRESHOLDS:
            if aspect > t:
                row[f'cells_aspect_gt_{t}'] += 1
        if str(cell.get('category')) == 'SHEAR WALL':
            row['_widths'].append(edges[0])
            row['_heights'].append(edges[3])
    for row in categories.values():
        widths = row.pop('_widths')
        heights = row.pop('_heights')
        if widths:
            row['wall_width_min_m'] = min(widths)
            row['wall_width_max_m'] = max(widths)
            row['wall_vertical_extent_min_m'] = min(heights)
            row['wall_vertical_extent_max_m'] = max(heights)
            distinct = sorted({round(h, 4) for h in heights})
            row['wall_vertical_extent_distinct_m'] = distinct[:25]
            row['wall_vertical_extent_distinct_count'] = len(distinct)
        for key in ('min_edge_m', 'max_edge_m', 'max_aspect_ratio', 'total_area_m2'):
            if math.isfinite(row[key]):
                row[key] = round(row[key], 9)
    return dict(sorted(categories.items()))


def test_shell_categories_match_original():
    rng = random.Random(1928)
    for _ in range(200):
        nodes = {i: [rng.uniform(-20, 20) for _ in range(3)] for i in range(30)}
        shells = [
            {'nodes': [rng.randrange(30) for _ in range(4)],
             'category': rng.choice(['SHEAR WALL', 'FLOOR', None, 'OTHER']),
             'area': rng.choice([None, 0., -0., rng.uniform(0, 10)])}
            for _ in range(rng.randrange(100))]
        expected = _reference_categories(nodes, shells)
        actual = audit_shell_mesh_quality(nodes, shells, wall_max_cell_size_m=1.)
        assert json.dumps(actual['categories']) == json.dumps(expected)
        wall = expected.get('SHEAR WALL')
        assert actual['wall_max_cell_size_satisfied'] == (
            wall['max_edge_m'] <= 1. * (1+1e-6) if wall else None)


def test_hanging_node_diagnostic_retained():
    nodes = {1: [0., 0., 0.], 2: [2., 0., 0.], 3: [2., 0., 1.],
             4: [0., 0., 1.], 5: [1., 0., 1.], 6: [1., 0., 2.],
             7: [0., 0., 2.]}
    shells = [{'nodes': [1, 2, 3, 4], 'category': 'SHEAR WALL', 'area': 2.},
              {'nodes': [4, 5, 6, 7], 'category': 'SHEAR WALL', 'area': 1.}]
    actual = audit_shell_mesh_quality(nodes, shells, wall_max_cell_size_m=1.)
    assert actual['hanging_node_count'] == 1
    assert actual['hanging_node_sample'] == [5]
    assert actual['wall_max_cell_size_satisfied'] is False
    assert json.dumps(actual['categories']) == json.dumps(_reference_categories(nodes, shells))
