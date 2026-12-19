"""Reject stale attachment records and incorrect CQC envelopes."""

import pytest

from tools.kobe_recovery.m6_shared_modal import review_demands


def test_shared_demand_fails_closed():
    objects = {str(i): {"story": f"Story{i // 4 + 1}", "bay": f"W{i % 4}"} for i in range(100)}
    rows = [
        dict(**v, object=k, v_X_kN=10.0, v_Y_kN=1.0, vu_kN=10.0, governing_axis="X")
        for k, v in objects.items()
    ]
    result = {
        "header_attachment": "SHARED_NODES",
        "lintels": rows,
        "modal_mass_gate": "PASS_90_PERCENT",
        "effective_modal_mass_ratio": {"X": 0.95, "Y": 0.92},
        "periods_s": [1.0] * 96,
    }
    assert review_demands(result, objects)["count"] == 100
    with pytest.raises(ValueError):
        review_demands({**result, "top_edge_transfer": {}}, objects)
    with pytest.raises(ValueError):
        review_demands({**result, "lintels": rows[1:] + [rows[-1]]}, objects)
    for invalid in (
        {"header_attachment": "DISTRIBUTED"},
        {"modal_mass_gate": "BELOW_90_PERCENT"},
        {"effective_modal_mass_ratio": {"X": 0.95, "Y": 0.89}},
        {"periods_s": [1.0] * 95},
        {"periods_s": [1.0] * 95 + [float("nan")]},
    ):
        with pytest.raises(ValueError):
            review_demands({**result, **invalid}, objects)
    for invalid in (
        {"governing_axis": "Y"},
        {"story": "Story99"},
        {"bay": "W42"},
        {"v_X_kN": float("nan")},
    ):
        with pytest.raises(ValueError):
            review_demands({**result, "lintels": [{**rows[0], **invalid}, *rows[1:]]}, objects)
    rows[3]["vu_kN"] = 11.0
    with pytest.raises(ValueError):
        review_demands(result, objects)
