"""Matched load path controls. [REF docs/validation/NET20_406.md]"""
import json

import pytest

from components.nbc105.net20_slab_control import floor_variant, strip
from components.ui.progress_board import _review_hold


def test_two_states_same_slab_only():
    rows = "".join(f"    ops.element('ShellMITC4', {i}, 1, 2, 3, 4, 500001)\n" for i in range(7000))
    wall = "    ops.element('ShellMITC4', 20001, 6, 7, 8, 9, 500060)\n"
    text, floor = floor_variant(2*(rows+wall), "ShellDKGQ")
    assert len(floor) == 7000 and text.count(wall) == 2 and text.count("ShellDKGQ") == 14000
    with pytest.raises(ValueError):
        floor_variant(rows+wall, "ShellDKGQ")
    with pytest.raises(ValueError):
        floor_variant(rows+rows.replace(", 3, 4,", ", 4, 3,"), "ShellDKGQ")


def test_hold_is_specific_to_model_and_layout(tmp_path):
    (tmp_path / "SlabReview.json").write_text(json.dumps(dict(state="HOLD", note="Review", model_sha256={"M1":"abc"})))
    assert _review_hold(tmp_path / "M1", "abc") == "Review"
    assert not _review_hold(tmp_path / "M0", "abc")
    assert not _review_hold(tmp_path / "M1", "changed")


@pytest.mark.parametrize("width", [.48, .55])
def test_refinement_reduces_disagreement_at_regular_section(width):
    def pair(n):
        a,b = [strip(e, n, width) for e in ("ShellMITC4","ShellDKGQ")]
        return abs(a["quarter_moment_kNm"] - b["quarter_moment_kNm"])
    assert pair(16) < pair(4)/10
