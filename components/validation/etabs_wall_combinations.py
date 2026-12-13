"""Check the project's ETABS pier and spandrel combinations against their component cases.

[REF docs/source/components/validation/etabs_wall_combinations.py.md]
All factors describe the export labels. No code approval or automatic load change.
"""
from collections import defaultdict
from itertools import combinations
import math
import re

from components.validation.eq_pdelta_case_contract import CASE_LABELS

# Exported force columns have four decimal places. Allow round-off in the
# component inputs, their weighted sum and the separately rounded ETABS result.
EXPORT_TOLERANCE = .0003
ACTIONS = ("P", "V2", "V3", "T", "M2", "M3")
STATIC = ("EQX", "EQX", "EQY", "EQY") + tuple(
    CASE_LABELS[axis][role] for axis in ("X", "Y")
    for role in ("dependent_positive", "dependent_negative")
)
SIGNED_PD = (9, 10, 11, 12, 17, 18, 19, 20)
GRAVITY = {1: (1., 1.), 2: (1.5, 0.), 3: (1.5, 1.5), 4: (1.2, 1.5)}


def _label(value):
    return "".join(str(value).upper().split())


def _terms(i):
    if i in GRAVITY:
        return (*GRAVITY[i], None, 0)
    d, l = (.9, 0.) if 13 <= i <= 20 or i >= 23 else (1., .3)
    if i >= 21:
        return d, l, "RSX P Delta" if i % 2 else "RSY P Delta", 1
    return d, l, STATIC[(i-5) % 8], 1 if i in SIGNED_PD or i % 2 else -1


def _check_label(i, label):
    if i in GRAVITY:
        expected = {1:"DL+LL", 2:"1.5DL", 3:"1.5(DL+LL)", 4:"1.2DL+1.5LL"}[i]
    else:
        d, _, case, _ = _terms(i)
        gravity = "0.9DL" if d == .9 else "DL+0.3LL"
        if i in SIGNED_PD:
            # A label may describe direction even though the combination adds the signed case.
            direction = "POS" if case[3] == "+" else "NEG"
            if _label(label) == f"{gravity}+{case[:3]}_PD_{direction}":
                return
        suffix = ("+" if i % 2 else "-") + case[:3]
        if i >= 21:
            suffix = "+" + case
        elif i >= 17:
            suffix += " P Delta"
        elif 9 <= i <= 12:
            suffix = "+" + case.replace("P-Delta", "P Delta")
        expected = gravity + suffix
    if _label(label) != _label(expected):
        raise ValueError(f"Unexpected project combination {i}. Verify its ETABS definition.")


def _lookup(db, key):
    if key not in db:
        raise ValueError(f"Missing ETABS force row for {key}")
    return db[key]


def _predicted(db, i, bound, *, subtract_signed=False):
    d, l, case, sign = _terms(i)
    if subtract_signed:
        sign = -1
    gravity = [d*x + l*y for x,y in zip(_lookup(db, ("DEAD", None)), _lookup(db, ("LIVE", None)))]
    if i in GRAVITY:
        return gravity
    if i >= 21:
        spectrum = _lookup(db, (_label(case), "Max"))
        return [g + (abs(q) if bound == "Max" else -abs(q)) for g,q in zip(gravity, spectrum)]
    steps = [_lookup(db, (_label(case), j)) for j in (1,2,3)]
    extreme = max if bound == "Max" else min
    return [g + extreme(sign*step[c] for step in steps) for c,g in enumerate(gravity)]


def check_combinations(rows):
    """Check each member end independently. Never use extrema as simultaneous actions.

    [REF docs/source/components/validation/etabs_wall_combinations.py.md]
    """
    head = rows[1]
    member = "Pier" if "Pier" in head else "Spandrel"
    case_col = head.index("Output Case")
    case_type = head.index("Case Type")
    pattern = re.compile(r"^\s*(\d+)\.\s*(.*)$")
    labels = {}
    for row in rows[3:]:
        if row[case_type] != "Combination":
            continue
        found = pattern.match(str(row[case_col]))
        if found and 1 <= int(found[1]) <= 24:
            labels[int(found[1])] = found[2]
    if not labels or not any("EQ" in _label(name) for name in labels.values()):
        return dict(status="OTHER_CASE_FAMILY_UNCHECKED", mismatches=[], identical_pairs=[])
    for i,label in labels.items():
        _check_label(i,label)
    columns = {name:head.index(name) for name in
               ("Story",member,"Location","Step Type","Step Number",*ACTIONS)}
    for action in ACTIONS:
        unit = _label(rows[2][columns[action]]).replace("-", "")
        if unit != ("KNM" if action in ("T","M2","M3") else "KN"):
            raise ValueError(f"Unexpected {action} units in {member} table")
    stations = defaultdict(dict)
    for row in rows[3:]:
        kind = row[case_type]
        if kind not in ("Combination","LinStatic","LinRespSpec"):
            continue
        name = row[case_col]
        step = row[columns["Step Type"]] or None
        if kind == "Combination":
            found = pattern.match(str(name))
            if not found or int(found[1]) not in labels:
                continue
            name = int(found[1])
            _check_label(name,found[2])
        else:
            name = _label(name)
            if kind == "LinStatic":
                step = row[columns["Step Number"]]
        station = tuple(row[columns[h]] for h in ("Story",member,"Location"))
        db = stations[station]
        values = tuple(float(row[columns[a]]) for a in ACTIONS)
        if (name,step) in db or not all(map(math.isfinite,values)):
            raise ValueError(f"Duplicate or nonfinite force row at {station} for {name} {step}")
        db[name,step] = values
    results = {}
    vectors = {}
    sign_review = []
    for i in sorted(labels):
        residuals = []
        subtracted_residuals = []
        vectors[i] = []
        for db in stations.values():
            for bound in ([None] if i in GRAVITY else ["Max","Min"]):
                actual = _lookup(db, (i,bound))
                vectors[i].append(actual)
                expected = _predicted(db,i,bound)
                residuals.append(max(abs(a-b) for a,b in zip(actual,expected)))
                if i in (10, 12, 18, 20):
                    subtracted = _predicted(db, i, bound, subtract_signed=True)
                    subtracted_residuals.append(max(abs(a-b) for a,b in zip(actual,subtracted)))
        # One factor must reproduce every station, bound and component.
        # Never choose signs independently per row to force a match.
        if subtracted_residuals and max(subtracted_residuals) <= EXPORT_TOLERANCE:
            sign_review.append(i)
            residuals = subtracted_residuals
        results[str(i)] = dict(rows=len(residuals), max_abs_delta=max(residuals),
                               differing_rows=sum(v>EXPORT_TOLERANCE for v in residuals))
    duplicates = [[i,j] for i,j in combinations(sorted(labels),2) if vectors[i] == vectors[j]]
    mismatches = [int(i) for i,r in results.items() if r["differing_rows"]]
    return dict(status="REVIEW_REQUIRED" if mismatches or duplicates or sign_review else "CHECKED_EXPORTED_LABELS_ONLY",
                station_count=len(stations), tolerance=EXPORT_TOLERANCE, comparisons=results,
                mismatches=mismatches, identical_pairs=duplicates,
                negative_case_signs_to_review=sign_review)


def require_consistent_combinations(rows):
    """Reject conflicts before publication. [REF docs/source/components/validation/etabs_wall_combinations.py.md]"""
    report = check_combinations(rows)
    signs = report.get("negative_case_signs_to_review", [])
    if report["mismatches"] or report["identical_pairs"] or signs:
        raise ValueError(f"Review ETABS combinations before extraction. Inconsistent labels {report['mismatches']}, "
                         f"identical combinations {report['identical_pairs']}, "
                         f"negative-direction cases subtracted {signs}. Check the source and re-export.")
