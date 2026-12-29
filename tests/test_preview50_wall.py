"""Offline Preview50 wall mapping checks. No OpenSees session is started."""

import numpy as np
import pytest

from tools.preview50_wall.recover import _areas, _cqc, _named_geometry, _pair, _recover


def test_coincident_layers_count_one_strip():
    rc, plate = (1, 2, 3, 4), (1, 2, 3, 4)
    assert _pair({12: rc, 8000007: plate}, {12}) == [(12, 8000007)]
    shape = _areas([(6, 7.2), (7.2, 12)], 6, 12, 55)
    assert shape == pytest.approx((3.6, 3.27, 0.33, 10.8))
    with pytest.raises(ValueError):
        _areas([(6, 7.2), (6, 7.2), (7.2, 12)], 6, 12, 55)
    with pytest.raises(ValueError):
        _areas([(6, 7.2), (7.3, 12)], 6, 12, 55)


@pytest.mark.parametrize(
    "layers",
    [
        {12: (1, 2, 3, 4)},
        {12: (1, 2, 3, 4), 8000007: (1, 4, 3, 2)},
        {12: (1, 2, 3, 4), 8000007: (1, 2, 3, 4), 8000008: (1, 2, 3, 4)},
    ],
)
def test_refuse_missing_reversed_or_duplicate_plate(layers):
    with pytest.raises(ValueError):
        _pair(layers, {12})


def test_recover_centre_from_separate_family_before_cqc():
    centre = np.array(
        [[1.0, 2.0, 3.0, 4.0, 5.0, 6.0], [-1.0, -3.0, -2.0, 4.0, 1.0, 6.0]]
    )
    other = 0.1 * centre
    family = {"SHELLMITC4": centre, "SHEAR WALL": other, "TOTAL": centre + other}
    signed = _recover(family)
    np.testing.assert_allclose(signed, [[3.0, 2.0, -4.0], [-2.0, -3.0, -4.0]])
    rho = np.array([[1.0, 0.5], [0.5, 1.0]])
    np.testing.assert_allclose(_cqc(signed, rho, 2.0), 2 * np.sqrt([7.0, 7.0, 48.0]))
    family["TOTAL"] = other
    with pytest.raises(ValueError):
        _recover(family)


def test_reject_another_line_or_already_corrected_input():
    actual = {
        "axis": "Y",
        "plane_m": 6,
        "start_m": 6,
        "end_m": 12,
        "gross_m2": 3.6,
        "gross_I_m4": 10.8,
    }
    original = {
        "axis": "Y",
        "cx_m": "6",
        "cy_m": "9",
        "length_m": "6",
        "area_m2": "7.2",
        "inertia_m4": "21.6",
    }
    _named_geometry(original, actual)
    for bad in ({"cx_m": "18"}, {"area_m2": "3.6"}, {"inertia_m4": "10.8"}):
        with pytest.raises(ValueError):
            _named_geometry(original | bad, actual)
