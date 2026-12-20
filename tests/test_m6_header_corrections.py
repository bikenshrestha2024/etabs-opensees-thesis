"""Keep truncated scans, missing components and rejected signs explicit."""

import gzip
import json
import os
import zlib
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_header_corrections as h


def test_tail_ignored_without_hiding_bad_complete_line(tmp_path):
    path = tmp_path / "scans.gz"
    first = gzip.compress(b'{"attempt": 13}\n')
    path.write_bytes(first + gzip.compress(b'{"attempt": 15}\n')[:11])
    assert list(h.scan_lines(path)) == [b'{"attempt": 13}\n']
    path.write_bytes(first + gzip.compress(b'{"attempt": 15}\n')[:-2])
    assert list(h.scan_lines(path)) == [b'{"attempt": 13}\n']
    path.write_bytes(first[:-8] + bytes(8))
    with pytest.raises(zlib.error):
        list(h.scan_lines(path))
    path.write_bytes(first + gzip.compress(b'{"attempt": 15'))
    assert list(h.scan_lines(path)) == [b'{"attempt": 13}\n']
    path.write_bytes(first + gzip.compress(b"xxxx\n"))
    with pytest.raises(json.JSONDecodeError):
        [json.loads(line) for line in h.scan_lines(path)]


def test_matching_uses_signed_j_minus_i_and_coplanar_neighbours():
    hinge = {"i": 10, "j": 11, "top": 12, "bottom": 13, "sy_m": 2e-6, "adjacent": {20: [101], 21: [102]}}
    values = {
        (10, 3): (1, 6e-6),
        (11, 3): (2, -4e-6),
        (20, 5): (5, 2e-6),
        (21, 5): (3, -3e-6),
        (12, 3): (4, 2.5e-6),
        (99, 5): (6, 0.01),
    }
    match = h.localize(hinge, values)
    assert match["correction_over_sy"] == pytest.approx(-5)
    assert match["adjacent_node"] == 21 and match["adjacent_RY_rad"] == -3e-6
    assert match["top_UZ_m"] == 2.5e-6
    del values[11, 3]
    partial = h.localize(hinge, values)
    assert partial["j_UZ_m"] is None and partial["correction_over_sy"] is None
    assert h.localize(hinge, {(99, 5): (1, 0.01)}) is None


def test_ambiguous_owner_cannot_supply_spring_correction():
    trace = {
        "status": "RETAINED_SOLVER_CORRECTION",
        "nonfinite_equations": 0,
        "largest": [{"correction": 0.1, "node_dofs": [{"node": 11, "dof": 3}, {"node": 21, "dof": 3}]}],
    }
    assert not h.retained(trace)


@pytest.mark.skipif(not os.environ.get("M6_OPENING_ROOT"), reason="Private case unavailable")
def test_staged_xy_plan_and_first_rejections():
    folder = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/SharedPair/XY"
    data = h.report(folder)
    assert len(data["headers"]) == 100
    assert data["headers"]["474"]["j"] == 25135
    row = next(r for r in data["rows"] if r["attempt"] == 221 and r["object"] == "452")
    assert (row["i"], row["j"], row["adjacent_node"]) == (16783, 25046, 24706)
    assert row["correction_over_sy"] > 0
    row = next(r for r in data["rows"] if r["attempt"] == 266 and r["object"] == "829")
    assert row["adjacent_node"] == 24291
    assert row["correction_over_sy"] == pytest.approx(-44.74, abs=0.02)
