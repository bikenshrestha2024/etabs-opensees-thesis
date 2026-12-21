"""Restrained blocks and node coverage. [REF phase_tangent.py.md]"""

import csv

import numpy as np
import pytest
from scipy.sparse import csc_matrix, diags

from tools.kobe_recovery import phase_tangent as p


def test_estimates_and_original_units():
    x = p.diagnose(diags([1e-4, 2.0, 1e4]))
    assert x["raw"]["condition_1_lower"] == pytest.approx(1e8)
    assert x["scaled"]["condition_1_lower"] == pytest.approx(1.0)
    assert x["scaled"]["backward_error_inf"] < 1e-12
    assert x["energy"]["status"] == "positive"
    matrix = np.array([[5.0, 3.0], [2.0, 6.0]])
    result = p.diagnose(csc_matrix(matrix))
    assert result["relative_asymmetry_1"] > 0
    assert result["energy"]["status"] == "inconclusive"
    assert result["raw"]["backward_error_inf"] < 1e-14
    with pytest.raises(ValueError):
        p.diagnose(diags([-1.0, 1.0]))
    with pytest.raises(RuntimeError):
        p.diagnose(csc_matrix([[1.0, 1.0], [1.0, 1.0]]))


def test_scaled_energy_distinguishes_positive_diagonal_from_definiteness():
    # Positive diagonal and determinant, but two negative eigenvalues.
    unstable = np.full((3, 3), 2.0)
    np.fill_diagonal(unstable, 1.0)
    result = p.diagnose(csc_matrix(unstable))["energy"]
    assert result["status"] == "indefinite"
    assert result["rayleigh"] < 0
    for coupling in (1.0, 1.0 - 1e-13):
        mechanism = csc_matrix([[1.0, coupling], [coupling, 1.0]])
        assert p.energy_screen(mechanism)["status"] == "inconclusive"


def test_energy_screen_checks_reordered_blocks_and_original_units():
    chain = diags([[-1.0] * 12, [2.0] * 13, [-1.0] * 12], [-1, 0, 1])
    change = diags(np.logspace(-3, 3, 13))
    for matrix in (chain, change @ chain @ change):
        energy = p.diagnose(matrix)["energy"]
        assert energy["status"] == "positive"
        assert 0 < energy["min_pivot"] <= 1
        assert energy["factor_defect_1"] < 1e-12


def test_positive_pivots_cannot_hide_a_wrong_factor(monkeypatch):
    wrong = p.splu(diags([1.0, 1.0], format="csc"))
    monkeypatch.setattr(p, "splu", lambda *args, **kwargs: wrong)
    result = p.energy_screen(csc_matrix([[1.0, 0.2], [0.2, 1.0]]))
    assert result["min_pivot"] > 0
    assert result["factor_defect_1"] > 0.1
    assert result["status"] == "inconclusive"


def test_missing_is_not_zero_and_changes_fail(tmp_path):
    f = tmp_path / "nodes.csv"

    def save(entry):
        with f.open("w", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=["node", *p.CHANNELS])
            w.writeheader()
            w.writerow(
                {"node": 3, "wall_kPa": entry, "reaction_kN": 0, "reaction_kNm": 0}
            )

    save("")
    assert not p.samples(f)["wall_kPa"]
    save(0.0)
    assert p.samples(f)["wall_kPa"] == {3}
    for change in ("nan", "1.e-9"):
        save(change)
        with pytest.raises(ValueError):
            p.samples(f)


def test_owners_validate_one_to_one_and_stiffness(tmp_path):
    f = tmp_path / "eq.csv"
    head = ",".join("eq_" + key + ",K_" + key for key in p.AXES)
    row = "0,1" + ",," * 5
    f.write_text(head + "\n" + row + "\n" + row + "\n")
    with pytest.raises(ValueError, match="Repeated equation"):
        p.owners(f, [1])
    with pytest.raises(ValueError, match="Diagonal mismatch"):
        p.owners(f, [2])
