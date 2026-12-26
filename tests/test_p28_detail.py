"""P28 detailing, recorder identity and saved-run provenance. [REF docs/validation/P28_DETAIL.md]"""

import json
import math

import numpy as np
import pytest

from components.nbc105 import p28_channels, p28_detailing, p28_run_index


def _beam(**changes):
    row = {
        "beam": "657",
        "zone": "END",
        "z_m": "45.6",
        "top": "[6,20,2]",
        "bottom": "[3,25,1]",
        "legs": "4",
        "db_mm": "10",
        "pitch_mm": "150",
        "paired_use": "0.97",
        "stub_mm": "",
        "hoop_use": "0.8",
        "status": "",
        "governing": "test",
    }
    return p28_detailing.beam({**row, **changes})


def test_face_ratios_use_each_centroid_with_41_mm_edge():
    # Three D25 bars miss the gross-area comparator but clear the b*d minimum.
    row = _beam()
    top = 1000 - 41 - 20 / 2 - (20 + 25) / 2
    bottom = 1000 - 41 - 25 / 2
    assert row["top_d_mm"] == top
    assert row["bottom_d_mm"] == bottom
    assert row["rho_min"] == pytest.approx(3 * math.pi * 25**2 / 4 / (480 * bottom))
    assert row["rho_max"] == pytest.approx(6 * math.pi * 20**2 / 4 / (480 * top))
    assert row["gross_min_comparator"] < row["minimum_required"] < row["rho_min"]
    assert row["face_limits"]
    assert row["level"] == 12 and row["close_option_mm"] == 100


def test_support_half_rule_and_already_close_hoops():
    assert not _beam(top="[8,25,1]")["face_limits"]
    mid = _beam(top="[8,25,1]", zone="MIDDLE", pitch_mm="75", db_mm="12")
    assert mid["face_limits"]
    assert mid["tail_mm"] == 72 and mid["close_option_mm"] == 75


@pytest.mark.parametrize("core", [900000, 600000])
def test_special_link_larger_term_and_one_leg_area(core):
    r = p28_detailing.special(1000000, core, 180, 1100, 32, 12, 75)
    expected = max(0.18 * (1000000 / core - 1), 0.05) * 75 * 180 * 45 / 500
    assert r["Ash_req_mm2"] == pytest.approx(expected)
    assert r["Ash_use"] == pytest.approx(expected / (math.pi * 12**2 / 4))
    assert r["pitch_max_mm"] == 100 and r["hook_tail_mm"] == 72
    assert r["local_limits"] == (expected <= math.pi * 12**2 / 4)


def test_link_pitch_dimension_and_invalid_core_rejected_independently():
    assert p28_detailing.special(1000, 900, 300, 400, 16, 16, 100)["local_limits"]
    assert not p28_detailing.special(1000, 900, 301, 400, 16, 16, 100)["local_limits"]
    assert not p28_detailing.special(1000, 900, 180, 286, 16, 16, 72)["local_limits"]
    with pytest.raises(ValueError, match="confining dimensions"):
        p28_detailing.special(1000, 1000, 180, 400, 16, 16, 100)


def _wall(**changes):
    row = {
        "pier": "P1",
        "z_m": 0,
        "length_mm": 2000,
        "end_zone_mm": 400,
        "end_bars": [12, 32],
        "thickness_mm": 600,
        "plate_mm": 28,
        "end_ratio": 0.04,
        "web_bars": "D16",
        "horizontal_bars": "D16",
        "edge_stress_MPa": 8.2,
    }
    return p28_detailing.wall("M0", {**row, **changes})


def test_plate_leaves_split_bars_and_preserve_distinct_flags():
    row = _wall()
    assert row["per_leaf_per_end"] == 6 and row["per_row"] == "3 + 3"
    assert row["net_RC_ratio"] == pytest.approx(
        12 * math.pi * 32**2 / 4 / (400 * (600 - 28))
    )
    assert row["guidance_over_4pct"] and row["net_ratio_limits"] and row["short"]
    assert row["clear_across_mm"] == 286 - 80 - 32 - 64
    assert row["clear_along_mm"] == 96 and row["subdivisions"] == 2
    assert row["pitch_mm"] <= 286 / 4 and row["local_limits"]
    assert not _wall(length_mm=2400, end_zone_mm=480)["short"]


@pytest.mark.parametrize(
    "change", [{"plate_mm": 25}, {"end_bars": [11, 32]}, {"end_zone_mm": 410}]
)
def test_wall_rejects_mixed_sources(change):
    with pytest.raises(ValueError, match="wall geometry"):
        _wall(**change)


def test_reorder_complete_ragged_vectors_without_reordering_components():
    tags = np.array([11, 29, 41])
    widths = np.array([12, 24, 30])
    chunks = [
        np.arange(width, dtype=float) + 1000 * tag
        for tag, width in zip(tags, widths, strict=True)
    ]
    expected = np.concatenate(chunks)
    for order in ([2, 0, 1], [1, 2, 0], [2, 1, 0], [0, 1, 2]):
        data = np.concatenate([chunks[i] for i in order])
        found = p28_channels.align(tags, widths, tags[order], widths[order], data)
        np.testing.assert_array_equal(found, expected)


@pytest.mark.parametrize(
    "observed,sizes,values",
    [
        ([17, 17], [24, 12], np.zeros(36)),
        ([17, 99], [24, 12], np.zeros(36)),
        ([17, 12], [12, 24], np.zeros(36)),
        ([17, 12], [24, 12], np.zeros(35)),
        ([17, 12], [24, 12], np.zeros((6, 6))),
        ([17, 12], [24, 12], np.full(36, np.nan)),
        ([17, 12], [24, 12], np.full(36, np.inf)),
    ],
)
def test_recorder_identity_and_vector_errors(observed, sizes, values):
    with pytest.raises(ValueError):
        p28_channels.align(
            np.array([12, 17]),
            np.array([12, 24]),
            np.array(observed),
            np.array(sizes),
            values,
        )


def test_unsorted_reference_is_invalid_even_for_identical_capture():
    tags = np.array([17, 12])
    widths = np.array([12, 24])
    with pytest.raises(ValueError):
        p28_channels.align(tags, widths, tags, widths, np.zeros(36))


def _legacy(folder, full=True, status="COMPLETED_EXPLORATORY_RECORD"):
    plan = {
        "level": "NONLINEAR_RC",
        "orientation": "XY",
        "event": "test",
        "limit_state": "ULS",
    }
    gate = {"full_record_completed": full}
    summary = {
        "orientation": "XY",
        "pair_id": "test",
        "limit_state": "ULS",
        "status": status,
        "model_sha256": "abc",
        "completion_gate": gate,
    }
    receipt = {
        "status": "NONLINEAR_RC_PROCESS_FINISHED",
        "model_sha256": "abc",
        "summary": {"cases": [summary]},
    }
    case = folder / "NONLINEAR_RC" / "XY"
    case.mkdir(parents=True)
    (folder / "Completed.json").write_text(json.dumps(receipt), encoding="utf8")
    (case / "Accepted_History_Completion_Gate.json").write_text(
        json.dumps(gate), encoding="utf8"
    )
    (case / "Case_Summary.json").write_text(json.dumps(summary), encoding="utf8")
    return {"plan": plan, "model_sha256": "abc"}


def test_missing_receipt_does_not_promote_a_saved_case(tmp_path):
    card = _legacy(tmp_path)
    (tmp_path / "Completed.json").unlink()
    assert p28_run_index.classify(tmp_path, card) == ("NO_COMPLETION", {})


@pytest.mark.parametrize(
    "full,status,expected",
    [
        (True, "COMPLETED_EXPLORATORY_RECORD", "LEGACY_FULL_GATE"),
        (False, "COMPLETED_EXPLORATORY_RECORD", "LEGACY_START_UNKNOWN"),
        (True, "STOPPED", "LEGACY_START_UNKNOWN"),
    ],
)
def test_legacy_start_unknown_never_inferred_from_solver_exit(
    tmp_path, full, status, expected
):
    label, case = p28_run_index.classify(tmp_path, _legacy(tmp_path, full, status))
    assert label == expected
    assert "record_start_s" not in case


def test_reject_mixed_legacy_gate_and_event(tmp_path):
    card = _legacy(tmp_path)
    card["plan"]["event"] = "other"
    with pytest.raises(ValueError, match="mixed records"):
        p28_run_index.classify(tmp_path, card)
    card["plan"]["event"] = "test"
    path = tmp_path / "NONLINEAR_RC" / "XY" / "Accepted_History_Completion_Gate.json"
    path.write_text('{"full_record_completed":false}', encoding="utf8")
    with pytest.raises(ValueError, match="different completion gate"):
        p28_run_index.classify(tmp_path, card)
