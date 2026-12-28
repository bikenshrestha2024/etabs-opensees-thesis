"""P25 embedded boundary trial only."""

import math

import pytest

from components.model import p25_boundary as boundary
from components.nbc105 import p25_restraint as r


def test_fixed_points_are_exact_and_bare_square_matches_classical_solution():
    bare = r.mode(1500, 1500, 18)
    k = bare["bare_tau_MPa"] * 1500**2 * 25 / (math.pi**2 * r.h.flexure(25))
    assert 9.29 < k < 9.40
    anchored = r.mode(1250, 1180, 28, r.grid(1250, 1180))
    fine = r.mode(1250, 1180, 36, r.grid(1250, 1180))
    assert fine["bare_tau_MPa"] < fine["fixed_tau_MPa"] < anchored["fixed_tau_MPa"]
    assert fine["point_error"] < 1e-8 and fine["residual"] < 1e-6
    assert (
        fine["bare_over_Vn"]
        < fine["shear_flexible_RC25_over_Vn"]
        < fine["overall_RC25_over_Vn"]
        < fine["overall_RC100_over_Vn"]
    )
    assert fine["reaction_kN_per_mm"] > 0
    with pytest.raises(ValueError):
        r.mode(1250, 1180, 18, ((25, 35), (25, 35)))


def test_panels_and_grid():
    panels = boundary.panels()
    assert len(panels) == 850
    assert sum(2 * len(r.grid(p["width"], p["height"])) for p in panels) == 234824
    assert r.grid(1250, 1180)[0] == (62.5, 59)
    with pytest.raises(ValueError):
        r.grid(2000, 3800)


def test_conditional_connector_and_composite_bounds():
    a = r.transfer(1250, 1180)
    assert a["studs"] == 200
    assert a["expected_plate_kN"] == pytest.approx(7115.625)
    assert a["conditional_tension_kN"] < a["steel_tension_kN"]
    assert a["release"] == "OPEN" and a["isolated"] is False
    assert r.transformed(0) == pytest.approx(1)
    assert 1 < r.transformed(0.25) < r.transformed(1)
    assert r.kink(a, 0) == 0
    assert r.kink(a, 1) < a["conditional_tension_kN"] < r.kink(a, 2)
    assert 1 < a["one_face_use"] == 2 * a["shear_use"]
    for width in r.COLUMNS:
        for height in r.ROWS:
            row = r.transfer(width, height)
            checks = list(r.tension(row, {"reaction_kN_per_mm": 6.1}))
            assert len(checks) == 10 and all(c["release"] == "OPEN" for c in checks)
            assert all(
                c["conditional_steel"] == "FLAG"
                for c in checks
                if c["assumption"] == "prescribed diagonal kink" and c["bow_mm"] >= 2
            )


def test_stud_sensitivity_preserves_grid_and_flags_unproven_sharing():
    before = r.grid(1250, 1180)
    rows = list(r.alternative_grids())
    assert r.grid(1250, 1180) == before and len(before) == 100
    assert len(rows) == 12
    for name, n in (
        ("reference", 234824),
        ("denser_short_tiers", 237108),
        ("rigid_square_trial", 266400),
    ):
        cases = [row for row in rows if row["trial"] == name]
        assert sum(a["panels"] * a["shanks"] for a in cases) == n
        assert all(
            a["release"] == "OPEN"
            and a["min_pitch_mm"] >= 76
            and a["min_edge_mm"] >= 59
            for a in cases
        )
        if name == "reference":
            assert sum(a["panels"] for a in cases if a["one_face_shear_use"] > 1) == 34
        else:
            assert max(a["one_face_shear_use"] for a in cases) < 1
        if name == "rigid_square_trial":
            assert max(a["one_face_2mm"] for a in cases) < 1
            assert max(a["one_face_2mm_at_30pct"] for a in cases) > 1
            assert min(a["one_face_2mm_no_sharing"] for a in cases) > 1
        else:
            assert min(a["both_faces_2mm"] for a in cases) > 1


def test_close_spacing_reinforcement_is_capped_and_conditional():
    rows = list(r.anchor_limits())
    cases = {
        a["pair_d_mm"]: a
        for a in rows
        if a["trial"] == "rigid_square_trial"
        and a["width_mm"] == 1550
        and a["height_mm"] == 1180
    }
    assert len(rows) == 36
    assert cases[12]["one_face_2mm"] > 1 > cases[16]["one_face_2mm"]
    assert cases[16]["shear_kN"] == pytest.approx(r.h.steel_limits(19)[0])
    assert cases[10]["tension_kN"] == pytest.approx(0.75**2 * math.pi * 25)
    assert all(a["release"] == "OPEN" and a["developed"] == "UNVERIFIED" for a in rows)
