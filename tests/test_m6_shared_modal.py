"""Reject stale attachment records and incorrect CQC envelopes."""

import pytest

from tools.kobe_recovery.m6_shared_modal import review_demands


def test_shared_demand_fails_closed():
    objects = {
        str(i): {"story": f"Story{i // 4 + 1}", "bay": f"W{i % 4}"} for i in range(100)
    }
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
            review_demands(
                {**result, "lintels": [{**rows[0], **invalid}, *rows[1:]]}, objects
            )
    rows[3]["vu_kN"] = 11.0
    with pytest.raises(ValueError):
        review_demands(result, objects)


def test_capture_tracks_actual_load_case_and_hinge_only():
    from types import SimpleNamespace

    from tools.kobe_recovery.m6_shared_modal import TracedOps

    backend = SimpleNamespace(
        pattern=lambda *a: None, analyze=lambda n: 0, eleResponse=lambda *a: [0, 0, -7]
    )
    trace = TracedOps(backend)
    trace.pattern("Plain", 8100002, 8100002)
    assert trace.analyze(1) == 0
    assert trace.eleResponse(9000012, "force") == [0, 0, -7]
    assert trace.shears == {(1, "X", 9000012): -7}
    with pytest.raises(ValueError):
        trace.eleResponse(9000012, "force")
    trace.pattern("Plain", 8100003, 8100003)
    trace.analyze(1)
    trace.eleResponse(9000012, "force")
    assert trace.shears[1, "Y", 9000012] == -7


def test_independent_signed_reconstruction(tmp_path):
    import csv

    from tools.kobe_recovery.m6_shared_modal import verify_signed

    tags = {str(i): i + 99 for i in range(100)}
    path = tmp_path / "signed.csv"
    with path.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(("mode", "axis", "object", "spring", "shear_kN"))
        for k in range(1, 97):
            for a in "XY":
                for oid, tag in tags.items():
                    out.writerow(
                        (k, a, oid, tag, (-1 if k == 2 else 1) if k <= 2 else 0)
                    )
    result = {
        "spectrum_config": {"damping": 0.05},
        "periods_s": [1.0] * 96,
        "lintels": [{"object": k, "v_X_kN": 0.0, "v_Y_kN": 0.0} for k in tags],
    }
    assert verify_signed(path, result, tags) == 0
    result["lintels"][1]["v_Y_kN"] = 2.0
    with pytest.raises(ValueError, match="envelope mismatch"):
        verify_signed(path, result, tags)
    with path.open("a") as stream:
        stream.write("1,Y,0,99,1\n")
    with pytest.raises(ValueError, match="signed entry"):
        verify_signed(path, result, tags)
