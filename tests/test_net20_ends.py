"""Tests for the NET20 connection screen. [REF docs/source/tests/test_net20_ends.py.md]"""

from math import hypot

import numpy as np
import pytest

from components.nbc105 import net20_ends as ends


def test_nominal_group_replays_existing_welded_stud_screen():
    checks = ends.be.embedded_plate(ends.TUBE)
    for (label, pair), prior in zip(ends._targets().items(), checks, strict=True):
        h, v, m = ends._transfer(*pair, lower=False)
        assert ends._stud_peak(ends.BASE, h, v, m) == pytest.approx(prior["demand"])
        assert ends._stud_peak(ends.SHIFT, h, v, m) < prior["demand"]


def test_stud_grid_and_concrete_are_separate():
    base = ends._geometry(ends.BASE)
    shifted = ends._geometry(ends.SHIFT)
    assert base["stud_count"] == 310
    assert base["max_link_gap_mm"] < 0 < shifted["max_link_gap_mm"]
    assert shifted["min_pitch_mm"] >= 4 * 19
    assert base["pryout_upper_kN"] == pytest.approx(6083.61471675)
    assert 0 < base["edge_upper_kN"] < base["pryout_upper_kN"]
    assert base["pryout_upper_kN"] < ends.be.connection_force(ends.TUBE)


def test_apex_and_feet_balance_at_one_origin():
    for a, b in [(500, -300), (-1100, -700), (50, 50)]:
        h, v, m = ends._transfer(a, b, lower=False)
        hh, vv, mm = ends._transfer(a, b, lower=True)
        assert h == pytest.approx(-hh)
        assert v == pytest.approx(-vv)
        assert m + mm - ends.be.RISE * h == pytest.approx(0, abs=1e-9)
        assert np.isfinite(hypot(h, v))


def test_modal_corner_envelope_keeps_paired_signs():
    assert set(ends._pairs([[30, 20]], [[4, 7]], True)) == {
        (26, 13), (26, 27), (34, 13), (34, 27)
    }
    assert list(ends._pairs([[30, -20]], [[0, 0]], False)) == [(30, -20)]


def test_incomplete_source_rejected(tmp_path):
    with pytest.raises((ValueError, FileNotFoundError)):
        ends.build(tmp_path)


def test_two_face_receiver_solution_preserves_area_and_both_moments():
    face = ends.bars.rc.Face
    top, bottom = face(4, 25, 1), face(12, 32, 2)
    trial, gap, reserve, before, after = ends._replacement(top, bottom)
    assert trial == face(8, 40, 2)
    assert trial.area >= bottom.area
    assert (gap, reserve) == (9, 34)
    assert min(a - b for a, b in zip(after, before, strict=True)) >= -1e-7
    assert ends._replacement(top, face(12, 40, 2)) is None


def test_directional_anchor_reinforcement_does_not_cancel_rotation():
    result = ends._ties([dict(H_kN=0, V_kN=0, M_kNm=1000)], ends.SHIFT)
    assert result["station_H_kN"] > 0
    assert result["station_V_kN"] > 0
    assert result["stations_per_face"] == 28
    assert result["aisc_hairpin_kN"] == pytest.approx(80.666, rel=.001)
    assert result["aisc_hairpin_kN"] < result["hairpin_kN"]
    assert result["hairpin_kN"] == pytest.approx(148.92646, rel=.001)
    assert ends._ties([dict(H_kN=5600, V_kN=0, M_kNm=0)], ends.SHIFT)[
        "station_H_kN"
    ] == pytest.approx(100)


def test_concrete_condition_envelopes_have_their_own_load_labels():
    record = ends._check(ends.SHIFT, False, ["a", "b"], [(500, -500), (300, 300)])
    assert record["case"] == record["pryout_case"] == "a"
    assert record["edge_case"] == "b"
    assert record["V_kN"] == 0
    assert record["edge_V_kN"] != 0
    assert list(ends._summary("M2", []))[0]["release"] == "N/A"


def test_receivers_keep_orientation_and_transition_lengths():
    host = dict(beam="379", x1_m=6, x2_m=0, clear_span_mm=5075)
    ends_map = {
        ("379", "START"): dict(support="WALL", width_mm=""),
        ("379", "END"): dict(support="EXTERIOR", width_mm="1250"),
    }
    row = ends._supports(host, 0, ends_map)
    assert row["left_support"] == "EXTERIOR"
    assert row["right_support"] == "WALL"
    assert row["right_trial_plate_end_gap_mm"] == 575
    for k in ("left", "right"):
        reach = row[k + "_trial_transition_intervals"] * row[k + "_trial_transition_mm"]
        assert reach + 2062.5 + 50 + row[k + "_width_mm"] / 2 == 3000
        assert row[k + "_trial_transition_mm"] <= 75
    feet = ends._feet(["A", "B"], [(1000, -200), (500, -1500)])
    assert (feet["left_leg_case"], feet["right_leg_case"]) == ("A", "B")
    assert feet["left_foot_H_kN"] > 0 and feet["right_foot_H_kN"] > 0
    assert feet["left_foot_V_kN"] > 0 > feet["right_foot_V_kN"]


def test_recorder_tag_order_preload_signs_and_receipt(tmp_path):
    files = {}
    for name, forces in (("uls_preload_domain", (200, -45)), ("uls_X_E0_elements", (80, 90))):
        f = tmp_path / (name + ".npz")
        data = np.zeros((2, 12))
        data[:, 6] = forces
        data[:, 0] = data[:, 6] if "elements" in name else -data[:, 6]
        np.savez(f, tags=[11, 22], sizes=[12, 12], global_end_forces=data.ravel())
        files[f.name] = ends.sha256_file(f)
    basis = np.repeat(np.eye(3)[None, :, :], 2, axis=0)
    cases = {"MRSM_ULS_bound": ["uls_X_E0"]}
    [(name, labels, means, bounds)] = ends._recorded(tmp_path, files, [22, 11], basis, cases)
    assert name == "MRSM_ULS_bound" and labels == ["uls_X_E0"]
    assert means.tolist() == [[-45, 200]]
    assert bounds.tolist() == [[90, 80]]
    files["uls_preload_domain.npz"] = "stale"
    with pytest.raises(ValueError, match="changed brace recorder"):
        list(ends._recorded(tmp_path, files, [22, 11], basis, cases))
