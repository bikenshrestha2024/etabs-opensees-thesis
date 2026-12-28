"""P28 plate transfer and anchorage invariants. No building or motion input."""

import numpy as np
import pytest

from components.nbc105 import p28_plate_path as p


def sample():
    x = np.linspace(70, 1930, 11)
    z = np.linspace(70, 3730, 23)
    m = np.ones((2, len(z), len(x)), dtype=bool)
    m[1, 5:7, 2:4] = False
    return x, z, m


def test_matching_cjp_does_not_erase_rupture():
    assert p.weld(450)["nominal_use"] == pytest.approx(345 / (0.75 * 450))
    assert p.weld(460)["nominal_use"] == 1.0
    assert p.weld(480)["nominal_use"] == 1.0
    assert p.weld(480)["release"] == "OPEN"


def test_four_edges_preserve_equilibrium_symmetry_and_simple_shear_limit():
    x, z, m = sample()
    a = p.perimeter(2000, x, z, m)
    b = p.perimeter(2000, x, z, m[::-1], edge=70000.0)
    rev = p.perimeter(2000, x, z, m, edge=70000.0)
    rigid = p.perimeter(2000, x, z, m, edge=1.0e10)
    assert rev["upper_stud_use"] == pytest.approx(b["upper_stud_use"])
    assert a["upper_stud_use"] > b["upper_stud_use"] > rigid["upper_stud_use"]
    assert 0 < a["shear_efficiency"] < b["shear_efficiency"] < 1
    assert rev["balance_error"] < 1.0e-8
    assert rigid["upper_edge_kN_mm"] == pytest.approx(p.c.expected(1), rel=1.0e-5)
    assert rigid["shear_efficiency"] == pytest.approx(1.0, rel=1.0e-5)
    with pytest.raises(ValueError):
        p.perimeter(2000, x, z, m, stud=-1.0)


def test_bow_sharing_and_separate_anchorage():
    x, z, m = sample()
    a = p.anchors(x, z, m, 113)
    assert a["below_3h_count"] == m.sum()
    assert a["insufficient_strip_count"] == m.sum()
    assert a["wide_strip_count"] == 0
    assert a["pair_U_net_kN"] > 0
    assert a["release"] == "OPEN"
    r = p.interaction(0.4, [56.6, 113.2])
    assert r["interaction_2mm"] > 1 > r["interaction_2mm_pair"]
    assert r["interaction_1mm"] == pytest.approx(r["interaction_2mm_pair"])


def test_ifc_paths_merged_on_shared_edges(tmp_path):
    panels = [
        {
            "panel": f"P{i}",
            "axis": "X",
            "u_start_mm": 6000,
            "width_mm": 2000,
            "wall_axis_mm": 12000,
            "z_start_mm": i * 3800,
        }
        for i in (0, 1)
    ]
    result = p.edge_ifc(panels, tmp_path)
    assert len(result) == 7
    (shared,) = [r for r in result if r["panels"] == "P0|P1"]
    assert shared["z1_mm"] == shared["z2_mm"] == 3800
    assert max(r["z2_mm"] for r in result) == 7600
    assert (tmp_path / "Edge_paths.ifc").read_text().count(
        "IFCBUILDINGELEMENTPROXY("
    ) == 7


def test_missing_actions_cannot_yield_zero_demand():
    with pytest.raises(ValueError):
        p.projections([], {}, {}, False)


def test_nominal_and_expected_edge_loads_stay_separate():
    edge = p.receiver(6.19, 460.0, 30.0)
    assert edge["nominal_edge_kN_mm"] < p.NOMINAL
    assert edge["expected_receiver_use"] < 1
    assert p.receiver(6.19, 450.0, 30.0)["expected_receiver_use"] > 1
    assert edge["termination_at_web"] == "YIELD / REVIEW"
    assert edge["release"] == "OPEN"
    a = p.bow_limit(p.interaction(0.404, [56.6, 113.2])["max_pull_kN"])
    assert 1.08 < a < 1.10
    assert p.bow_limit(0.0) == 0.0
