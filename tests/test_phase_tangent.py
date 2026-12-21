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
    matrix = np.array([[5.0, 3.0], [2.0, 6.0]])
    result = p.diagnose(csc_matrix(matrix))
    assert result["relative_asymmetry_1"] > 0
    assert result["raw"]["backward_error_inf"] < 1e-14
    with pytest.raises(ValueError):
        p.diagnose(diags([-1.0, 1.0]))
    with pytest.raises(RuntimeError):
        p.diagnose(csc_matrix([[1.0, 1.0], [1.0, 1.0]]))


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
