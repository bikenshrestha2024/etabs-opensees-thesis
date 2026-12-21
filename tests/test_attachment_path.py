"""A shared reaction must be separated from unbalanced free coordinates."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import attachment_path as ap


def test_foot_can_serve_two_different_bays_but_count_once():
    legs = [
        {"tag": i + 1, "nodes": [n, m]}
        for i, (n, m) in enumerate(((1, 5), (2, 5), (2, 6), (3, 6)))
    ]
    assert ap.joints(legs) == ({5: [1, 2], 6: [3, 4]}, {1: [1], 2: [2, 3], 3: [4]})
    with pytest.raises(ValueError):
        ap.joints(legs[:-1])


def test_trace_follows_beam_segments_only():
    graph = {1: [(2, 10)], 2: [(1, 10), (3, 20)], 3: [(2, 20)]}
    assert ap.route(graph, 1, {1, 3}) == (1, ())
    assert ap.route(graph, 1, {3}) == (3, (10, 20))
    assert ap.route(graph, 1, {4}) == (None, ())


def test_balance_keeps_constraint_force_and_sign():
    node = {
        "tied": [1, 2, 6],
        "load": [0, 0, -12, 0, 0, 0],
        "reaction": [33, 0, 0, 0, 0, 0],
    }
    assert ap.balance(node, [[30, 0, -11, 0, 0, 0], [3, 0, -1, 0, 0, 0]]) == [0] * 6
    for ends in (
        [[33, 0, -11, 0, 0, 0]],
        [[33, 0, -12, float("nan"), 0, 0]],
        [[30, 0, -12, 0, 0, 0]],
    ):
        with pytest.raises(ValueError):
            ap.balance(node, ends)


@pytest.mark.skipif(
    not os.getenv("M6_ATTACHMENT_HOME"), reason="Private M6 common preload"
)
def test_common_preload_and_cut_apply_same_live_factor():
    from tools.kobe_recovery.m6_joint_trial import gravity

    home = Path(os.environ["M6_ATTACHMENT_HOME"])
    root = home / "Joint_Review/Consistency/NodePhases/InvertedCommon"
    records, ends = ap.trace(root, home / "Layouts_Study/Common/Selected/M6.json")
    assert len(records) == 52 and len(ends) == 512
    model = ap.read(root / "Domain/model/OpenSees_Complete_Model_Data_V118.json")
    for rec in records:
        assert gravity({"m": model}, rec["node"])[2] == pytest.approx(
            rec["load_Fz_kN"], abs=1e-9
        )
    apex = next(r for r in records if r["node"] == 4860)
    assert apex["COLUMN_node"] == 1304 and apex["PIER_node"] == 1308
    assert apex["load_Fz_kN"] == pytest.approx(-23.945349372, abs=1e-9)
