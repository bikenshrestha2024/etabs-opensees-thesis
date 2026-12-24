"""The cheaper way of storing the damping matrix must give the same damping forces.

[REF docs/source/components/nonlinear_time_history/damping_regions.py.md]
"""
import numpy as np
import pytest

ops = pytest.importorskip("openseespy.opensees")

from components.nonlinear_time_history.damping_regions import apply_structural_rayleigh
from tests.verify_damping_regions import build

SHELL, COLUMN, HEAVY_SHELL = 30, 1, 31
ALPHA, BETA = .3, .004


def damping_forces():
    """Nodal damping forces for one fixed velocity field, which is removed again."""
    noise = np.random.default_rng(4)
    nodes = ops.getNodeTags()
    before = {n: ops.nodeVel(n) for n in nodes}
    for n in nodes:
        for dof, value in enumerate(noise.normal(size=6), 1):
            ops.setNodeVel(n, dof, float(value), "-commit")
    ops.reactions("-rayleigh")
    out = np.array([ops.nodeReaction(n) for n in nodes])
    for n, values in before.items():
        for dof, value in enumerate(values, 1):
            ops.setNodeVel(n, dof, value, "-commit")
    return out


def history(**choice):
    """Roof motion of the small frame, with the column yielding."""
    build(gravity=True)
    audit = apply_structural_rayleigh(ops, ALPHA, BETA, **choice)
    out = []
    for _ in range(300):
        assert ops.analyze(1, .005) == 0
        out.append((*ops.nodeDisp(100), *ops.nodeDisp(13), ops.testIter()))
    return np.array(out), audit


def test_elastic_slab_and_massless_members_get_the_same_damping_forces():
    build()
    apply_structural_rayleigh(ops, ALPHA, BETA)
    usual = damping_forces()
    build()
    audit = apply_structural_rayleigh(ops, ALPHA, BETA, elastic_shells=[SHELL])
    assert abs(usual).max() > 100
    np.testing.assert_allclose(damping_forces(), usual, rtol=0, atol=1e-12 * abs(usual).max())
    assert audit["storage"]["form"] == "CONSTANT_SLAB_STIFFNESS_AND_NODAL_MASS"
    assert audit["storage"]["elastic_shells"] == 1
    assert audit["storage"]["largest_relative_difference"] <= 1e-12


def test_the_building_motion_and_the_iterations_stay_the_same():
    usual, _ = history()
    cheaper, _ = history(elastic_shells=[SHELL])
    assert abs(usual[:, 0]).max() > 1e-4
    np.testing.assert_allclose(cheaper, usual, rtol=0, atol=1e-12)


def test_the_trial_velocity_is_removed_again():
    build()
    apply_structural_rayleigh(ops, ALPHA, BETA, elastic_shells=[SHELL])
    assert not np.any([ops.nodeVel(n) for n in ops.getNodeTags()])


def test_a_slab_with_its_own_mass_keeps_the_usual_form():
    def model(**choice):
        build()
        ops.section("ElasticMembranePlateSection", 9, 3e7, .2, .2, 2.5)
        ops.element("ShellMITC4", HEAVY_SHELL, 11, 12, 13, 14, 9)
        audit = apply_structural_rayleigh(ops, ALPHA, BETA, **choice)
        return damping_forces(), audit

    usual, _ = model()
    kept, audit = model(elastic_shells=[SHELL, HEAVY_SHELL])
    assert audit["storage"]["form"] == "USUAL"
    assert audit["storage"]["largest_relative_difference"] > 1e-6
    np.testing.assert_array_equal(kept, usual)


def test_only_elastic_shells_can_use_the_constant_stiffness():
    build()
    with pytest.raises(ValueError, match="slab shell"):
        apply_structural_rayleigh(ops, ALPHA, BETA, elastic_shells=[COLUMN])
