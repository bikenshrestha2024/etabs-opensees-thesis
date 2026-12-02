"""Exact modal floor-shear regression; mocked eigenvectors, not native acceptance."""
import random

from components.response_spectrum.model_analysis import (
    _prepare_floor_shear_masses, _modal_floor_shear_forces,
)


def _original(data, floor_members, ops, mode, dof, gamma, Sa):
    force_by_level = []
    for members in floor_members:
        f = 0.
        for n in members:
            m = float(data['nodal_mass'].get(str(n), 0.))
            f += m*ops.nodeEigenvector(n, mode, dof)*gamma*Sa
        force_by_level.append(f)
    return force_by_level


class _MockOps:
    def __init__(self, values):
        self.values = values
        self.calls = []

    def nodeEigenvector(self, n, mode, dof):
        self.calls.append((n, mode, dof))
        return self.values[n, mode, dof]


def test_exact_shear_and_eigenvector_query_order():
    for i in range(200):
        r = random.Random(8317+i)
        nf = r.randrange(1, 10)
        members = [[r.randrange(30) for _ in range(r.randrange(20))]
                   for _ in range(nf)]
        data = {'nodal_mass': {
            str(n): r.choice([0., -0., str(r.uniform(-25, 25)), r.uniform(-25, 25)])
            for n in range(30) if n % 7}}
        values = {(n, 1, dof): r.choice([0., -0., r.uniform(-.2, .2)])
                  for n in range(30) for dof in (1, 2)}
        old, new = _MockOps(values), _MockOps(values)
        prepared = _prepare_floor_shear_masses(data, members)
        for dof in (1, 2):
            for gamma in (0., -0., -.8, 1.):
                a = _original(data, members, old, 1, dof, gamma, 1.25)
                b = _modal_floor_shear_forces(prepared, new, 1, dof, gamma, 1.25)
                assert [v.hex() for v in a] == [v.hex() for v in b]
        assert old.calls == new.calls


def test_missing_masses_and_fresh_source_state():
    data = {'nodal_mass': {'1': '2.0'}}
    members = [[1, 2, 1], []]
    values = {(1, 1, 1): .5, (2, 1, 1): 10.}
    old = _prepare_floor_shear_masses(data, members)
    assert old == (((1, 2.), (2, 0.), (1, 2.)), ())
    assert _modal_floor_shear_forces(old, _MockOps(values), 1, 1, 1., 1.) == [2., 0.]
    data['nodal_mass']['1'] = 4.
    fresh = _prepare_floor_shear_masses(data, members)
    assert _modal_floor_shear_forces(fresh, _MockOps(values), 1, 1, 1., 1.) == [4., 0.]
    assert _prepare_floor_shear_masses(data, []) == ()
