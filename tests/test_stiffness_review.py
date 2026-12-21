"""Kobe coupled transfer and stiffness. [REF stiffness_review.py.md]"""

import numpy as np
import pytest
from scipy.sparse import diags

from tools.kobe_recovery import stiffness_review as sr


def test_transformed_masses_and_between_floor_force():
    # One diaphragm equation per storey, plus a between-floor node at 1.5 m.
    eq, heights = np.array([0, 1, 2]), np.array([1.0, 2.0, 1.5])
    mass = diags([2.0, 4.0, 8.0])
    rhs, shear, total = sr.reference(mass, eq, heights, heights[:2])
    assert total == 14
    assert rhs[0] == pytest.approx(0.01 * 9.81 * 14 * 2 / 22)
    assert rhs[2] / rhs[0] == pytest.approx(6.0)
    assert shear == pytest.approx([sum(rhs), rhs[1] + rhs[2]])
    with pytest.raises(ValueError):
        sr.reference(mass, [1, 1, 2], heights, heights[:2])
    with pytest.raises(ValueError):
        sr.reference(diags([0.0, 0.0, 0.0]), eq, heights, heights[:2])


def test_soft_storey_and_no_silent_skipping():
    floor = np.arange(1, 6)
    shear = np.array([5, 4, 3, 2, 1])
    u = np.cumsum(shear / np.array([1, 2, 2, 2, 2]))
    review = sr.profile("X", floor, u, shear)
    assert review["flagged_storeys"] == [1]
    assert review["rows"][0]["ratio_to_above"] == pytest.approx(0.5)
    with pytest.raises(ValueError, match="drift"):
        sr.profile("X", floor, u * 0, shear)


def test_reaction_sign_mm_and_nonmonotonic_clock():
    u = np.array([0, 1, -1, 1, -1, 0.0])
    result = sr.history(np.arange(6), 1000 * u, -9 * u)
    assert result["n_half_cycles"] == 3
    assert result["min_stiffness"] == pytest.approx(9.0)
    with pytest.raises(ValueError):
        sr.history(np.zeros(6), 1000 * u, -9 * u)


def test_signed_projection_requires_closure():
    t = np.arange(4)
    u = np.array([0, 1, -1, 0.0])
    cycles = sr.history(t, 1000 * u, 2 * u)["cycles"]
    sr.split_cycles(cycles, t, {"first": 4 * u, "second": -6 * u})
    assert cycles[0]["contribution_kN_per_m"] == {"first": 4.0, "second": -6.0}
    with pytest.raises(ValueError, match="projection"):
        sr.split_cycles(cycles, t, {"first": 4 * u})


def test_base_station_isnt_an_extra_support():
    record = {
        "xyz": [0, 0, 0],
        "fixed": [],
        "tied": [],
        "parents": [],
        "load": [0] * 6,
        "reaction": [0] * 6,
    }
    nodes = {
        1: dict(record, fixed=list(range(1, 7))),
        2: dict(record, parents=[1], tied=list(range(1, 7))),
    }
    snap = sr.snapshot(nodes, {})
    assert list(snap["fixed"]) == [1]
    assert snap["mp"] == [{"retained": 1, "constrained": 2, "dofs": list(range(1, 7))}]
    nodes[2]["parents"] = [1, 3]
    with pytest.raises(ValueError):
        sr.snapshot(nodes, {})
