"""Joined plots and private study evidence. [REF nodal_review.py.md]"""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import nodal_review as review


def point(v, drift):
    return {"h462_kN": v, "h710_kN": -2 * v, "drift_pct": drift}


def test_compare_signed_forces_at_common_high_times_only():
    a = {0: point(0, 0), 200000000: point(4, 0.3), 3600000000: point(1, 0.2999)}
    b = {
        0: point(0, 0),
        100000000: point(-1000, 1),
        200000000: point(-4, 0.301),
        3600000000: point(22, 0.6),
    }
    assert review.paired(a, b) == (3, 1, 21, 8, 0.2, 42, 16, 0.2)
    with pytest.raises(ValueError, match="high-drift"):
        review.paired(a, dict(b) | {200000000: point(31, 0.299)})
    del b[0]
    with pytest.raises(ValueError, match="high-drift"):
        review.paired(a, b)


def test_link_labels_and_paths():
    assert review.link('x"y', "<b>") == '<a href="x&quot;y">&lt;b&gt;</a>'


@pytest.mark.skipif(not os.getenv("M6_NODAL_ROOT"), reason="Private M6 tower pilots")
def test_actual_receipts_and_node_coverage():
    root = Path(os.environ["M6_NODAL_ROOT"]) / "NodePhases"
    phases, spread, proof = review.phase_data(root)
    assert len(phases) == 6 and len(spread) == 3
    assert len(review.pilots(root, proof)) == 6
    assert len(review.conditions(root)) == 8
    check = proof["refresh"]
    assert review.unchanged(check)
    check["channels"]["wall_kPa"]["changed"] = 1
    assert not review.unchanged(check)
