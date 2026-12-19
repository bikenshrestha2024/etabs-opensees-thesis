"""Accepted steps, signed actions and active attempt selection at joint 2434."""

import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_corner_view as view


def test_active_attempt_only(tmp_path):
    root = tmp_path / "SharedPair"
    root.mkdir()
    (root / "Pair.json").write_text(json.dumps({"XY": "XY_02", "YX": "YX"}))
    for name in ("XY_000200", "XY_02_000043", "XY_02_000050", "XY_02_000080"):
        folder = tmp_path / "End_Transfer" / name
        folder.mkdir(parents=True)
        if not name.endswith("080"):
            (folder / "Summary.json").write_text("{}")
    assert view.latest(tmp_path) == {"XY": ("XY_02", 50)}


def test_hash_checked_for_verified_prefix_only(tmp_path):
    path = tmp_path / "Joint_Actions.csv"
    data = b"time_s,node\r\n0.01,2434\r\n"
    manifest = {"sha256": sha256(data).hexdigest(), "bytes": len(data)}
    path.write_bytes(data + b"0.02,2434\r\n0.03,")
    assert list(view.verified_blocks(path, 0.01, manifest)) == [
        (0.01, [{"time_s": "0.01", "node": "2434"}])
    ]
    path.write_bytes(data.replace(b"2434", b"2435"))
    with pytest.raises(ValueError, match="digest"):
        list(view.verified_blocks(path, 0.01, manifest))


def test_no_envelopes_or_duplicate_ends():
    elements = [{"tag": tag, "source": "FRAME:" + str(tag)} for tag in range(11)]

    def row(tag):
        return {"node": "2434", "element": str(tag), **elements[tag], **dict.fromkeys(view.FIELDS, tag - 7)}

    rows = [row(tag) for tag in range(11)]
    total = dict.fromkeys(view.FIELDS, -22)
    values = view.actions(elements, rows[::-1], total)
    assert values[0] == [-7] * 6 and values[-1] == [3] * 6
    with pytest.raises(ValueError, match="11"):
        view.actions(elements, rows + [rows[-1]], total)
    with pytest.raises(ValueError, match="sum"):
        view.actions(elements, rows, dict.fromkeys(view.FIELDS, 22))
    with pytest.raises(ValueError):
        view.actions(elements, rows[:-1] + [dict(rows[-1], Fx_kN="nan")], total)


def test_changed_attempt_keeps_previous_page(tmp_path, monkeypatch):
    target = tmp_path / "Corner_2434.html"
    target.write_text("previous")
    monkeypatch.setattr(view, "read_run", lambda *args: {})
    monkeypatch.setattr(view, "latest", lambda root: {"XY": ("XY_02", 10)})
    with pytest.raises(ValueError, match="evidence changed"):
        view.publish(tmp_path, {"XY": ("XY", 100)})
    assert target.read_text() == "previous"


@pytest.mark.skipif(not os.environ.get("M6_OPENING_ROOT"), reason="Private case unavailable")
def test_private_verified_snapshot():
    root = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path"
    selection = view.latest(root)
    assert selection
    for name, (tag, steps) in selection.items():
        run = view.read_run(root, tag, steps)
        assert run["receipt"].startswith(name)
        assert len(run["samples"]) == steps
        assert {e["tag"] for e in run["elements"] if e["kind"] == "FVD"} == {104963, 104973}
        assert all(len(row["v"]) == 11 and len(row["q"]) == 2 for row in run["samples"])
