import math
import pytest
from components.sections import fvd_outrigger_integration as m


def test_vertical_damper_is_identity():
    assert m.diagonal_cd(1000.0, 0.5, 1.0, 1) == pytest.approx(1000.0)
    assert m.diagonal_k(1000.0, 1.0, 1) == pytest.approx(1000.0)


def test_diagonal_projection_reproduces_vertical_force():
    # n diagonals at cos_phi must give the vertical force C_v v^alpha for relative vertical velocity v
    alpha, cos_phi, n, cv, v = 0.5, 0.5351, 4, 37124.8, 0.07
    cd = m.diagonal_cd(cv, alpha, cos_phi, n)
    vertical_force = n * cd * (v * cos_phi) ** alpha * cos_phi
    assert vertical_force == pytest.approx(cv * v ** alpha, rel=1e-12)


def test_diagonal_stiffness_projection():
    k = m.diagonal_k(1.0e6, 0.5351, 4)
    assert 4 * k * 0.5351 ** 2 == pytest.approx(1.0e6)


def test_cosine_and_guards():
    assert m.diagonal_cosine_to_vertical(6.0, 0.0, 3.8) == pytest.approx(3.8 / math.hypot(6.0, 3.8))
    with pytest.raises(ValueError):
        m.diagonal_cosine_to_vertical(0, 0, 0)
    with pytest.raises(ValueError):
        m.diagonal_cd(1.0, 1.5, 0.5, 1)
