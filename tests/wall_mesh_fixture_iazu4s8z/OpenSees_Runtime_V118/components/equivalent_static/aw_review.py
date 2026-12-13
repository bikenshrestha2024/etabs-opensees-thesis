"""Named-reviewer sign-off for the NBC 105 wall index Aw used by the ESM empirical period.

[REF NBC 105:2025 empirical period of wall buildings uses the wall index Aw]
[REF docs/source/components/equivalent_static/aw_review.py.md]

The ESM tool writes ``wall_aw_code_accepted = False`` unless a review file for exactly the Aw values in use is found. The file records a
named person's decision; this module checks the record, it does not review the walls. Nothing here changes Aw or any period.
"""
from __future__ import annotations

import datetime
import json
import math
import os
from pathlib import Path

REVIEW_FILE = "ESM_Aw_Review.json"
ENV_VAR = "OPENSEES_AW_REVIEW"
DECISION = "ACCEPTED_FOR_NBC105"
_PLACEHOLDERS = {"", "unknown", "n/a", "na", "none", "claude", "ai", "assistant", "tbd", "reviewer", "user"}
REL_TOL = 1.0e-6


def _num(value, label):
    try:
        x = float(value)
    except (TypeError, ValueError):
        raise ValueError(label + " must be a number")
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(label + " must be finite and > 0")
    return x


def validate_review(review, aw_x_m2, aw_y_m2, height_m):
    """Return the review dict when it is a complete named sign-off for exactly these Aw values and height; raise ValueError otherwise.

    [REF docs/source/components/equivalent_static/aw_review.py.md]
    """
    if not isinstance(review, dict):
        raise ValueError("review must be a JSON object")
    if review.get("decision") != DECISION:
        raise ValueError("decision must be " + DECISION)
    name = str(review.get("reviewer", "")).strip()
    if name.lower() in _PLACEHOLDERS or len(name) < 3:
        raise ValueError("reviewer must be a real person's name")
    try:
        datetime.date.fromisoformat(str(review.get("date", "")))
    except ValueError:
        raise ValueError("date must be ISO YYYY-MM-DD")
    if len(str(review.get("source_note", "")).strip()) < 10:
        raise ValueError("source_note must say what was reviewed (clause, drawing or calculation)")
    for key, actual in (("aw_x_m2", aw_x_m2), ("aw_y_m2", aw_y_m2), ("height_m", height_m)):
        reviewed = _num(review.get(key), key)
        if not math.isclose(reviewed, _num(actual, key + " in use"), rel_tol=REL_TOL):
            raise ValueError(f"{key}: reviewed {reviewed:.9g} differs from value in use {float(actual):.9g}")
    return review


def find_review(folder=None, env=None):
    """Path of the review file: environment override first, then ``folder/ESM_Aw_Review.json``; None if absent.

    [REF docs/source/components/equivalent_static/aw_review.py.md]
    """
    override = (env if env is not None else os.environ).get(ENV_VAR)
    if override:
        return Path(override)
    if folder is not None and (Path(folder) / REVIEW_FILE).is_file():
        return Path(folder) / REVIEW_FILE
    return None


def evaluate(aw_x_m2, aw_y_m2, height_m, folder=None, env=None):
    """Return (accepted, record). ``accepted`` is True only for a valid review of exactly these values; ``record`` explains either way.

    [REF docs/source/components/equivalent_static/aw_review.py.md]
    """
    path = find_review(folder, env)
    if path is None:
        return False, {"status": "NO_REVIEW_FILE"}
    try:
        review = json.loads(Path(path).read_text(encoding="utf-8"))
        validate_review(review, aw_x_m2, aw_y_m2, height_m)
    except (OSError, ValueError) as exc:
        return False, {"status": "REVIEW_REJECTED", "path": str(path), "reason": str(exc)}
    return True, {"status": "REVIEWED_BY_NAMED_PERSON", "path": str(path), "reviewer": review["reviewer"].strip(),
                  "date": review["date"], "source_note": review["source_note"]}


def write_review(path, reviewer, source_note, aw_x_m2, aw_y_m2, height_m, date=None):
    """Write a NEW review file (never overwrites). Only the named person should run this, after their own review.

    [REF docs/source/components/equivalent_static/aw_review.py.md]
    """
    review = {"decision": DECISION, "reviewer": reviewer, "date": date or datetime.date.today().isoformat(),
              "source_note": source_note, "aw_x_m2": aw_x_m2, "aw_y_m2": aw_y_m2, "height_m": height_m}
    validate_review(review, aw_x_m2, aw_y_m2, height_m)
    with open(path, "x", encoding="utf-8") as handle:
        json.dump(review, handle, indent=2)
    return review


def main(argv=None):
    """Command line: write a new review file. [REF docs/source/components/equivalent_static/aw_review.py.md]"""
    import argparse
    p = argparse.ArgumentParser(description="Record a named reviewer's NBC 105 Aw decision (new file only).")
    p.add_argument("--out", required=True)
    p.add_argument("--reviewer", required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--aw-x", type=float, required=True)
    p.add_argument("--aw-y", type=float, required=True)
    p.add_argument("--height-m", type=float, required=True)
    a = p.parse_args(argv)
    write_review(a.out, a.reviewer, a.note, a.aw_x, a.aw_y, a.height_m)
    print("written", a.out)


if __name__ == "__main__":
    main()
