"""Independent connector arithmetic and coupon checks. [REF docs/source/components/nbc105/p28_connectors.py.md]"""

import math

import numpy as np
import pytest

from components.nbc105 import p28_connectors as c


def test_properties():
    assert c.V == pytest.approx(0.65 * 0.75 * math.pi * 19**2 / 4 * 450 / 1000)
    assert c.P == pytest.approx(0.75 * 0.75 * math.pi * 19**2 / 4 * 450 / 1000)
    assert c.expected(2000) == pytest.approx(12751.2)
    assert c._index(0.48, 56.64) < 1 < c._index(0.48, 113)
    for width in c.h.WIDTHS:
        x, z = c.proposed(width)
        assert np.diff(x).min() >= 76
        assert np.diff(z).min() >= 76
        assert c.H - z[-1] + z[0] >= 76
        if width == 4000:
            assert np.min(abs(x - 2000)) >= 55


def test_plane_stress_patch():
    w = 80
    height = 93
    e = 200000
    nu = 0.3
    k = c._q4(w, height, e, nu)
    assert np.allclose(k, k.T)
    assert np.allclose(k @ np.array([0, 0, 0, w, -height, w, -height, 0]), 0)
    shear = np.array([0, 0, 0, 0, height, 0, height, 0])
    assert shear @ k @ shear == pytest.approx(w * height * e / (2 * (1 + nu)))


def test_redistributed_coupon():
    x, z = c.proposed(2000)
    m = np.ones((2, len(z), len(x)), bool)
    m[0, 12:17, 8:16] = False
    info = c.coupon(2000, x, z, m, redistribute=True)
    assert info["mean_use"] < 1 < info["use"]
    assert info["redistributed_peak_slip_mm"] > info["peak_slip_mm"]
    assert info["redistributed_studs"] > 0
    assert c.coupon(2000, x, z, m[::-1])["peak_stud_kN"] == pytest.approx(
        info["peak_stud_kN"]
    )
    with pytest.raises(ValueError):
        c.coupon(2000, x, z, m, k=0)


def test_reservations():
    x, z = c.proposed(2000)
    g = {"a": (6100, 6100, 480), "b": (8100, 6100, 480), "height": 200, "width": 110}
    mask = c.mask_for(("", 0, 2000, 6000, 6000, 0), x, z, [g])
    assert mask[0].all() and not mask[1].all()
    assert not mask[1, np.argmin(abs(z - 480)), 4]
    thinned = c._economy(mask)
    assert not np.any(thinned & ~mask)
    assert thinned.sum() < mask.sum()
    assert len(c._pattern(thinned).split("|")) == 2


def test_uniform_tributary_and_panel_mapping(tmp_path):
    x = np.array([500.0, 1500.0])
    z = np.array([950.0, 2850.0])
    mask = np.ones((2, 2), dtype=bool)
    assert c.tributary(2000, x, z, mask)[0] == pytest.approx(c.expected(2000) / 8)
    panels = [
        {
            "panel": "test",
            "pattern": "B00",
            "axis": "X",
            "u_start_mm": 6000,
            "wall_axis_mm": 12000,
            "z_start_mm": 3800,
            "retained": 8,
        }
    ]
    c._ifc(tmp_path, {"B00": (2000, x, z, np.stack([mask, mask]))}, panels)
    assert sum(int(row["studs"]) for row in c.h._read(tmp_path / "Stud_faces.csv")) == 8
    assert (tmp_path / "Studs.ifc").read_text().count("IFCMAPPEDITEM(") == 4
