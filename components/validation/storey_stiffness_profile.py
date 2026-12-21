"""Storey stiffness against height with the NBC 105:2025 §5.4.1.2 soft-storey screen.

No new method. Storey stiffness comes from either:
- the existing model review (components/validation/irregularity_review.run_model_review:
  centred reference load of 1% W about the seismic gravity state, secant V / interstorey
  displacement at the diaphragm masters, SLS and ULS, X and Y), or
- a storey table, e.g. Storey_Response.csv of launcher 40 (one profile per variant) or an
  M6 cut.
Each profile is screened by components.validation.response_checks.irregularity, the same
function the irregularity review uses: soft storey if k < 0.7 k(above) or
k < 0.8 mean(k of three above) (NBC 105:2025 §5.4.1.2, printed p. 33; definition §1.3,
printed p. 5).

Diagnostic screen, not acceptance. A stiffness screen is not the §5.4.1.1 weak-storey
(strength) check.

[REF docs/source/components/validation/storey_stiffness_profile.py.md]
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

CASE_KEYS = ("variant", "case", "limit_state")
AXIS_KEYS = ("direction", "axis")
STIFFNESS_KEYS = ("stiffness", "story_stiffness_kN_per_m", "storey_stiffness_kN_per_m")


def _number(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def _first(row, keys, default=None):
    for k in keys:
        if k in row and row[k] not in (None, ""):
            return row[k]
    return default


def profiles_from_rows(rows):
    """Group storey rows into {(case, axis): [(storey, stiffness or None)]} sorted bottom to top. [REF docs/source/components/validation/storey_stiffness_profile.py.md]"""
    groups = defaultdict(dict)
    for r in rows:
        case = str(_first(r, CASE_KEYS, "MODEL"))
        axis = str(_first(r, AXIS_KEYS, "?")).upper()
        storey = int(float(_first(r, ("storey", "story_number", "storey_number"))))
        if storey in groups[case, axis]:
            raise ValueError(f"Duplicate storey {storey} for {case} {axis}")
        groups[case, axis][storey] = _number(_first(r, STIFFNESS_KEYS))
    profiles = {k: sorted(v.items()) for k, v in groups.items()}
    for (case, axis), storeys in profiles.items():
        numbers = [s for s, _ in storeys]
        if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            # irregularity() compares each row with the next rows, so a gap would compare
            # a storey with one that is not directly above it.
            raise ValueError(f"Storeys of {case} {axis} are not consecutive: {numbers}")
    return profiles


def profiles_from_review(result):
    """Profiles from run_model_review's responses (limit_state, axis, storey, story_stiffness_kN_per_m). [REF docs/source/components/validation/storey_stiffness_profile.py.md]"""
    return profiles_from_rows(result.get("responses", []))


def read_table(path):
    """Read a storey table (CSV). Launcher 40's Storey_Response.csv works as is. [REF docs/source/components/validation/storey_stiffness_profile.py.md]"""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return profiles_from_rows(list(csv.DictReader(stream)))


def screen(profiles):
    """Soft-storey screen of every profile with response_checks.irregularity. [REF docs/source/components/validation/storey_stiffness_profile.py.md]"""
    from components.validation.response_checks import irregularity
    rows = []
    for (case, axis), storeys in sorted(profiles.items()):
        story_rows = [dict(story_number=s, story_stiffness_kN_per_m=k) for s, k in storeys]
        checks = [c for c in irregularity(dict(diaphragms=[], nodes={}, base_z_m=0.0), story_rows)["checks"]
                  if c["clause"] == "5.4.1.2"]
        by_storey = defaultdict(dict)
        for c in checks:
            key = "adjacent" if "adjacent" in c["check"] else "three" if "three" in c["check"] else None
            if key:
                by_storey[c["storey"]][key] = c
        top = storeys[-1][0] if storeys else None
        for s, k in storeys:
            found = by_storey.get(s, {})
            adj, three = found.get("adjacent"), found.get("three")
            statuses = [c["status"] for c in (adj, three) if c]
            status = ("IRREGULAR" if "IRREGULAR" in statuses else "PASS" if statuses else
                      "TOP STOREY" if s == top else "NOT EVALUATED")
            rows.append(dict(case=case, axis=axis, storey=s, stiffness=k,
                             ratio_to_above=adj["value"] if adj else None,
                             ratio_to_three_above_mean=three["value"] if three else None,
                             status=status))
    soft = [r for r in rows if r["status"] == "IRREGULAR"]
    return dict(rows=rows, soft_storeys=soft,
                overall="SOFT STOREY FOUND" if soft else "NO SOFT STOREY IN EVALUATED STOREYS",
                thresholds=dict(adjacent=0.7, three_above_mean=0.8),
                note="NBC 105:2025 §5.4.1.2 stiffness screen via response_checks.irregularity; "
                     "the top storey has no storey above and is not screened. Not a strength check.")
