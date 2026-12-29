"""Check the held Trial F joint review without access to any solver or case folder.

[REF tools/preview50_queue/README.md]
"""

import gzip
import hashlib
import json

import pytest

from tools.preview50_queue import bind_trial, joint_review as j

REVIEW = bind_trial.REVIEW.parent / "REVIEW_33"


def _tables():
    return j._read_pinned(REVIEW, None)


def test_projected_node_sets_overlap():
    _, _, changes, conflicts = _tables()
    overlaps, anchors = j._nodes(changes, conflicts)
    assert (len(overlaps), len(anchors), len(overlaps & anchors)) == (48, 18, 12)
    assert len(overlaps | anchors) == 54
    assert "1308" in overlaps & anchors
    assert "2020" in anchors - overlaps


@pytest.mark.parametrize("fault", ["duplicate", "missing", "nan", "clear", "fake_gap"])
def test_projection_corruption(fault):
    _, _, changes, conflicts = _tables()
    if fault == "duplicate":
        conflicts[1] = conflicts[0]
    elif fault == "missing":
        conflicts[:] = [r for r in conflicts if r["node"] != "1308"]
    elif fault == "nan":
        conflicts[0]["centre_gap_mm"] = "NaN"
    elif fault == "clear":
        conflicts[0]["top_flush_gap_mm"] = "1"
    else:
        row = next(r for r in conflicts if r["other"] == "No column below")
        row["centre_gap_mm"] = "0"
    with pytest.raises(ValueError):
        j._nodes(changes, conflicts)


def test_missing_cage_is_held(tmp_path):
    assert "invalid" in j.joint_hold(tmp_path, REVIEW, {"layout": "M5"})


def test_private_receipt_tampering(tmp_path):
    for target, source in j._COPIES.items():
        (tmp_path / target).write_bytes((REVIEW / source).read_bytes())
    j._read_pinned(REVIEW, tmp_path)
    with (tmp_path / "Conflicts.csv").open("ab") as f:
        f.write(b" ")
    with pytest.raises(ValueError):
        j._read_pinned(REVIEW, tmp_path)


def test_frame_identity_and_gzip_digest():
    cages, builds, _, _ = _tables()
    row, target = cages["M5"], builds["M5"]
    job = dict(
        layout="M5",
        preview_sha256=row["preview50_model_sha256"],
        preview_config_sha256=row["preview50_config_sha256"],
        model_sha256=target["model_sha256"],
        config_sha256=target["config"],
        trial_sha256=row["trial_sha256"],
    )
    frame = dict(
        layout="M5",
        trial="F",
        approved=False,
        beams=[],
        columns=[],
        steel_fy_MPa=550,
        cover_mm={"BEAM": 25, "COLUMN": 40},
    )
    for key in ("trial_sha256", "preview50_model_sha256", "preview50_config_sha256"):
        frame[key] = row[key]
    frame["schedule_sha256"] = j._digest(j._frames(frame))
    raw = gzip.compress(json.dumps(frame).encode())
    row["frame_sha256"] = target["frame_sha256"] = hashlib.sha256(raw).hexdigest()
    row["schedule_sha256"] = target["frame_schedule"] = frame["schedule_sha256"]
    j._frame(job, row, target, raw)
    with pytest.raises(ValueError):
        j._frame(job, row, target, raw + b" ")
    for key in job:
        with pytest.raises(ValueError):
            j._frame(dict(job, **{key: "changed"}), row, target, raw)
    frame["approved"] = True
    raw = gzip.compress(json.dumps(frame).encode())
    row["frame_sha256"] = target["frame_sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError):
        j._frame(job, row, target, raw)
