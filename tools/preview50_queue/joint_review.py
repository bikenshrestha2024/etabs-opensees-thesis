"""Read only the Trial F frame and joint evidence already frozen in Review 33.

The CSV digests bind the target and its Preview50 parent to each compressed
frame. Signed clear gaps in mm are projections. No joint is approved here.
[REF tools/preview50_queue/README.md]
"""

import csv
import gzip
import hashlib
import io
import json
import math
import zlib

from components.inputs.export_mirror import require_unlinked_export_path
from tools.preview50_sizing.cages import _digest, _frames

_HASHES = {
    "Cages.csv": "76447c830fc3b4ad2ec3382ec4a2aa4e073884d895d6ad39c6bb5c00a250b3dd",
    "TrialBuilds.csv": "e94f8e76af5ee47a04211b8927198e5fa1e41258676bc56a265bddcbd66da489",
    "ZoneChanges.csv": "8943f47c6937f2f2c0ee889957eaabeef6d4050907b92f140df7ea1c531c0392",
    "JointProjections.csv": "44b2357240a7cadbb202149dcc32f6a20b1a0f822e3f88aae42c06236ddf0354",
}
_COPIES = {
    "Summary.csv": "Cages.csv",
    "Changes.csv": "ZoneChanges.csv",
    "Conflicts.csv": "JointProjections.csv",
}


def _read_pinned(review, cages):
    raw = {}
    for name, digest in _HASHES.items():
        data = (review / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Changed Review 33 table")
        raw[name] = data
    if cages is not None:
        for name, source in _COPIES.items():
            if require_unlinked_export_path(cages / name).read_bytes() != raw[source]:
                raise ValueError("Changed Trial F cage evidence")

    def rows(name):
        return list(csv.DictReader(io.StringIO(raw[name].decode("utf-8-sig"))))

    def layouts(name):
        records = rows(name)
        by_name = {r["layout"]: r for r in records}
        if len(records) != 7 or set(by_name) != {f"M{i}" for i in range(7)}:
            raise ValueError("Invalid layout inventory")
        return by_name

    return (
        layouts("Cages.csv"),
        layouts("TrialBuilds.csv"),
        rows("ZoneChanges.csv"),
        rows("JointProjections.csv"),
    )


def _frame(job, row, target, raw):
    if not (
        job["layout"] == row["layout"] == target["layout"]
        and job["model_sha256"] == target["model_sha256"]
        and job["config_sha256"] == target["config"]
        and job["preview_sha256"] == target["parent"] == row["preview50_model_sha256"]
        and job["preview_config_sha256"] == row["preview50_config_sha256"]
        and job["trial_sha256"] == row["trial_sha256"] == target["trial_sha256"]
        and hashlib.sha256(raw).hexdigest()
        == row["frame_sha256"]
        == target["frame_sha256"]
    ):
        raise ValueError("Frame or build identity mismatch")
    data = json.loads(gzip.decompress(raw))
    if not (
        data["approved"] is False
        and data["trial"] == "F"
        and data["steel_fy_MPa"] == 550
        and all(
            data[k] == row[k]
            for k in (
                "layout",
                "preview50_model_sha256",
                "preview50_config_sha256",
                "trial_sha256",
            )
        )
        and _digest(_frames(data))
        == data["schedule_sha256"]
        == row["schedule_sha256"]
        == target["frame_schedule"]
    ):
        raise ValueError("Unverified Trial F schedule")


def _nodes(changes, conflicts):
    ends = {(r["beam"], r["zone"]) for r in changes if r["zone"] != "MIDDLE"}
    seen, supports, overlaps, anchors = set(), {}, set(), set()
    for row in conflicts:
        node, kind = row["node"], row["other"]
        key = row["beam"], row["zone"]
        pair = node, key, kind, row["object"]
        if key not in ends or pair in seen or not node:
            raise ValueError("Duplicate or unknown projection")
        seen.add(pair)
        if kind in ("No column below", "Column below"):
            if key in supports:
                raise ValueError("Duplicate end support")
            supports[key] = node
        gaps = row["centre_gap_mm"], row["top_flush_gap_mm"]
        if kind == "No column below":
            if any(gaps) or row["object"] or row["review"] != "Anchorage unresolved":
                raise ValueError("Invalid anchorage review")
            anchors.add(node)
        elif (
            kind in ("Column below", "Crossing beam")
            and row["object"]
            and row["review"] == "Projected overlap"
            and all(math.isfinite(float(v)) and float(v) < 0 for v in gaps)
        ):
            overlaps.add(node)
        else:
            raise ValueError("Inconsistent projected gaps")
    if (
        len(seen) != 202
        or len(ends) != 118
        or supports.keys() != ends
        or any(supports[key] != node for node, key, _, _ in seen)
        or (len(overlaps), len(anchors), len(overlaps | anchors)) != (48, 18, 54)
    ):
        raise ValueError("Incomplete Review 33 joint inventory")
    return overlaps, anchors


def joint_hold(cages, review, job):
    """Return a hold even when all frame hashes match. [REF tools/preview50_queue/README.md]"""
    try:
        rows, targets, changes, projections = _read_pinned(review, cages)
        name = job["layout"]
        row, target = rows[name], targets[name]
        path = require_unlinked_export_path(cages / name / "FrameSections.json.gz")
        _frame(job, row, target, path.read_bytes())
        overlaps, anchors = _nodes(changes, projections)
        return (
            f"{len(overlaps | anchors)} joints held "
            f"({len(overlaps)} with projected overlaps, "
            f"{row['no_column_ends']} ends without a column below at {len(anchors)} nodes)"
        )
    except (OSError, KeyError, ValueError, TypeError, EOFError, zlib.error, csv.Error):
        return "missing or invalid Trial F frame and joint evidence"
