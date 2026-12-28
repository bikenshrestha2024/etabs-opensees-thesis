"""Reactions, modal bounds and limitations. [REF docs/validation/CHS457_PLATE.md]"""

from itertools import product

import numpy as np
import pytest

from components.nbc105 import chs457_plate as plate


@pytest.mark.parametrize(("axis", "width"), [("X", 2000), ("X", 4000), ("Y", 6000)])
@pytest.mark.parametrize("depth,pitch", plate.ANCHORS)
def test_reconstruct_each_unit_cut_at_original_plane(axis, width, depth, pitch):
    x, z, mat = plate._group_matrix(width, depth, pitch, axis, corners=False)
    s, w, out = (mat[:, i, :] for i in range(3))
    # Each station has two studs for the in-plane actions. Normal tension
    # engages one face only. Sum global moments independently about z = 0.
    f = np.zeros((len(x), 3, 6))
    f[:, 2] = 2 * w
    f[:, 0 if axis == "X" else 1] = 2 * s
    f[:, 1 if axis == "X" else 0] = out
    xyz = np.zeros((len(x), 3))
    xyz[:, 0 if axis == "X" else 1] = x
    xyz[:, 2] = z
    mx, my, mz = np.cross(xyz[:, None, :], f.transpose(0, 2, 1)).sum(axis=0).T / 1000
    actual = [
        -2 * w.sum(axis=0),
        2 * s.sum(axis=0),
        out.sum(axis=0),
        mz,
        -my if axis == "X" else mx,
        mx if axis == "X" else my,
    ]
    np.testing.assert_allclose(actual, np.eye(6), atol=1e-11)


@pytest.mark.parametrize("depth,pitch", plate.ANCHORS)
def test_foundation_midpoint_reserved_for_y12(depth, pitch):
    x, z, _ = plate._group_matrix(4000, depth, pitch, "X", corners=False)
    nx, nz = plate.grid(4000, depth, pitch, foundation=True)
    assert nx == (28 if pitch == 125 else 24)
    assert len(x) == nx * nz and len(np.unique(z)) == nz
    assert np.allclose(np.diff(np.unique(x)), pitch)
    assert np.min(abs(x)) == pitch / 2 and x.mean() == 0
    assert np.min(abs(x)) - (plate.stud.HEAD + plate.stud.T) / 2 >= 25
    anchor = plate._anchor(
        {"pier": "X6_Z0-2.3_X10-14"},
        ["case"],
        4000,
        np.ones((1, 6)),
        np.zeros((1, 6)),
        depth,
        pitch,
    )
    assert anchor["nx"] == nx
    assert anchor["nz"] == nz
    assert plate.connector(4000, 2300, 175)["nx"] == 21
    with pytest.raises(ValueError, match="Y12"):
        plate.grid(4000, depth, 100, foundation=True)


def test_modal_box_bounds_every_vertex_and_static_corners_match_whole_grid():
    key = {"pier": "Y6_Z0-3.8_X6-12"}
    c = np.array([[-5000, 230, -50, 60, -1234, 31]])
    r = np.array([[421, 120, 35, 4, 800, 6]])
    _, _, mat = plate._group_matrix(6000, 1500, 150, "Y", corners=False)
    for radius in (r, np.zeros_like(r)):
        value = plate._anchor(key, ["case"], 6000, c, radius, 1500, 150)[
            "steel_interaction"
        ]
        states = c + np.array(list(product((-1, 1), repeat=6))) * radius
        u, v, w = np.moveaxis(abs(states @ mat.transpose(0, 2, 1)), -1, 0)
        ratio = (np.hypot(u, v) / plate.stud.V) ** (5 / 3) + (w / plate.stud.P) ** (
            5 / 3
        )
        assert ratio.max() <= value + 1e-12
        if not radius.any():
            assert ratio.max() == pytest.approx(value)


def test_qi_published_discrepancy():
    n4, n6 = plate.qi_replay()
    assert round(n4["F_eq6_or_7_kN"], 1) == 52.5
    assert round(n4["F_eq1_and_4_or_5_kN"], 1) == 94.1
    assert round(n6["F_eq6_or_7_kN"], 1) == 15.9
    assert round(n4["M_eq11_or_13_kNmm"], 1) == 256.6
    assert round(n6["M_eq11_or_13_kNmm"], 1) == 164.0
    assert n6["table3_Mb_kNmm"] == 164.4


def test_dense_heads_do_not_clear_group_or_development():
    a = plate.connector(2000, 2300, 150)
    assert a["studs"] == 286 and a["steel_ratio"] == pytest.approx(0.716805, abs=1e-6)
    assert not a["spacing_ge_3h"] and a["status"] == "OPEN"
    assert a["delta_Qi"] < 1.11
    assert plate.connector(2000, 2300, 480)["steel_ratio"] > 6
    assert all(x["ACI18_hook_mm"] > x["beyond_head_mm"] for x in plate.development())
    with pytest.raises(ValueError, match="grid"):
        plate.connector(2000, 2300, 75)


def test_refuse_partial_or_unverified_input(tmp_path, monkeypatch):
    plate.save(tmp_path / "Walls/Index.csv", [{"layout": "M0"}])
    with pytest.raises(ValueError, match="M0"):
        plate.build(tmp_path, tmp_path / "Review")
    with pytest.raises(ValueError, match="separate"):
        plate.build(tmp_path, tmp_path / "Modes")
    monkeypatch.setattr(plate.walls, "_identity", lambda *_, net45=False: ({}, "correct"))
    with pytest.raises(ValueError, match="static identity"):
        next(plate._records(tmp_path, {"layout": "M1", "model": "wrong"}))
