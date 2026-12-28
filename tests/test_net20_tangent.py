"""Regression checks for signed modal reaction recovery.
[REF docs/source/tests/test_net20_tangent.py.md]
"""
import numpy as np
import pytest

from components.nbc105 import net20_tangent as t


def test_replace_current_axial_only_in_transverse_term():
    # Vertical column, 4 m. A gravity compression of 1000 kN contributes
    # 5 kN of transverse reaction for 20 mm of sway.
    axial = np.array([0., 0., 1.])
    relative = np.array([-.020, 0., -.005])
    assert np.allclose(t._increment(axial, 4, -1000, 0, relative), [5, 0, 0])
    assert np.allclose(t._increment(axial, 4, -1000, -200, relative), [4, 0, 0])
    assert np.allclose(t._increment(axial, 4, -1000, -1000, relative), 0)


class _Beam:
    def eleNodes(self, tag):
        return [1, 2]

    def nodeCoord(self, node):
        return [0, 0, 4 * (node - 1)]

    def eleForce(self, tag):
        return [0, 0, 1000, 0, 0, 0, 0, 0, -1000, 0, 0, 0]

    def nodeDisp(self, node):
        return [.020 * (node - 1), 0, 0, 0, 0, 0]


def test_modal_sign_and_action_reaction():
    ops = _Beam()
    correction = t.prepare(ops, [1], [10001], {10001})
    forces = np.zeros(12)
    reaction = np.zeros((1, 6))
    correction.apply(ops, [12], np.zeros(12), forces, reaction, -1)
    assert np.allclose(forces, [-5, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0, 0])
    assert np.allclose(forces[:6], reaction[0])


def test_reject_offsets():
    with pytest.raises(ValueError):
        t.instrument("ops.geomTransf('PDelta', 1, 0, 0, 1, '-jntOffset', 1)")


@pytest.mark.parametrize("sign", [-1, 1])
def test_production_spectrum_tangent_preserves_gravity_and_eliminates_only_hosts(sign):
    from components.response_spectrum.model_analysis import _spectrum_tangent
    from components.model.portable_linear import _recover_tangent
    ops = _Beam()
    ops.getEleLoadTags = lambda: []
    cfg = dict(geometric_transformation="PDelta", preload_completed=True,
               mode="elastic", damper_hosts={"frames": ["host"]})
    frames = [dict(source_object="column", solver_tag=10001),
              dict(source_object="host", solver_tag=10002)]
    assert _spectrum_tangent(ops, {}, [10001], [1], frames) is None
    data = _spectrum_tangent(ops, cfg, [10001], [1], frames)
    for _ in range(2):  # reuse the same preload for the second direction
        forces = np.zeros(12)
        reactions = np.zeros((1, 6))
        _recover_tangent(ops, data, [12], np.zeros(12), forces, reactions, sign)
        assert forces[0] == reactions[0, 0] == 5 * sign
        assert forces[6] == -5 * sign
    with pytest.raises(ValueError, match="conflicts"):
        _spectrum_tangent(ops, cfg, [10001, 10002], [1], frames)
    with pytest.raises(ValueError, match="mismatch"):
        _spectrum_tangent(ops, cfg, [], [1], frames)
    ops.getEleLoadTags = lambda: [10001]
    with pytest.raises(ValueError, match="nodal frame loads"):
        _spectrum_tangent(ops, cfg, [10001], [1], frames)
