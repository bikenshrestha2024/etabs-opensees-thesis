"""Tests of end-transfer and collective screens for the P28 wall."""

import numpy as np
import pytest

from components.nbc105 import p28_transfer as t


def sample():
    x = np.linspace(100, 1900, 6)
    z = np.linspace(100, 3700, 10)
    mask = np.ones((2, len(z), len(x)), dtype=bool)
    mask[0, 1:3, 2:4] = False
    return x, z, mask


def test_edge_and_stud_stiffness_are_distinct():
    x, z, mask = sample()
    test = t.Panel(2000, x, z)
    a = test.solve(mask, 100, 0)
    b = test.solve(mask, 100, 5000)
    c = test.solve(mask, 100, 50000)
    assert 0 < a["eta"] < b["eta"] < c["eta"] < 1
    assert a["upper_edge_kN"] == 0
    assert c["upper_edge_kN"] > b["upper_edge_kN"] > 0
    assert c["upper_peak_stud_kN"] < b["upper_peak_stud_kN"] < a["upper_peak_stud_kN"]
    assert b["mean_collective_use"] == a["mean_collective_use"]
    assert c["max_equilibrium_error"] < 1e-6
    assert c["release"] == "OPEN"


def test_face_swap_and_infinite_coupling_limit():
    x, z, mask = sample()
    test = t.Panel(2000, x, z)
    a = test.solve(mask, 100, 1000)
    b = test.solve(mask[::-1], 100, 1000)
    for k in ("eta", "upper_edge_kN", "upper_peak_stud_kN"):
        assert a[k] == pytest.approx(b[k])
    assert test.solve(mask, 1.0e5, 1.0e5)["eta"] > a["eta"]
    with pytest.raises(ValueError):
        test.solve(mask, 100, -1)


def test_patterns_only_remove_existing_stations():
    x, z, mask = sample()
    alt = t.reduced(mask)
    assert np.all(alt <= mask)
    assert 0.48 < alt.sum() / mask.sum() < 0.54
    assert np.all(t.decode(t.c._pattern(alt), len(x), len(z)) == alt)
    with pytest.raises(ValueError):
        t.decode("ff|ff", 3, 1)


def test_projected_cut_governs_at_its_own_force(tmp_path):
    t.save(
        tmp_path / "Panel_map.csv",
        [{"member": str(i), "pattern": "B00"} for i in range(225)],
    )
    t.save(
        tmp_path / "Transfer.csv",
        [
            {
                "pattern": f"B{i:02d}",
                "scenario": case,
                "upper_kN": 4000.0,
                "upper_stud_use": 1.5,
                "upper_peak_slip_mm": 0.4,
                "peak_edge_resultant_kN_mm": 3.0,
            }
            for i in range(60)
            for case in t.EDGES
        ],
    )
    source = tmp_path / "walls.csv"
    rows = [
        {
            "member": str(i),
            "V_kN": 2000.0 * i / 224,
            "trial": "B90P90",
            "layout": "M1",
            "state": "ULS",
            "method": "ESM",
            "case": "sample",
            "cut": "TOP",
        }
        for i in range(225)
    ]
    t.save(source, rows)
    results = t.project_demands(tmp_path, source)
    assert {r["scenario"] for r in results} == {"Edge40", "Sparse40"}
    assert all(
        r["member"] == "224" and r["stud_use"] == 0.75 and r["slip_mm"] == 0.2
        for r in results
    )
    for bad in (rows[:-1], rows + [rows[0]], [dict(rows[0], V_kN="nan")] + rows[1:]):
        t.save(source, bad)
        with pytest.raises(ValueError):
            t.project_demands(tmp_path, source)
