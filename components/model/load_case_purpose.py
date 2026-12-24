"""Separate gravity-only load cases from NBC 105:2025 seismic weight.

[REF KNOWLEDGE_BASE/04_ENGINEERING_GATES/README.md;
     REVIEW_MAIN/01_GRAVITY/REVIEW.md]
This pure, read-only audit makes no structural modifications. It reports
what purpose a profile serves and which source patterns need human review.
Actual profile application is still performed in model/assembly.py.
"""
from __future__ import annotations

import math
import re

from components.nbc105.constants import (
    NBC105_2025_SOURCE, NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS)
NBC105_2025_CLAUSE = "5.2 / Table 5-1, printed p. 30"
# Seismic-weight purpose only; values from the single source in
# components.nbc105.constants (CODE_VALUE_LOCATORS NBC-5.2-*).
SEISMIC_FACTORS = {key.upper(): value
                   for key, value in NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS.items()}
GRAVITY_ONLY_FACTORS = {
    "DEAD": 1.0,
    "STORAGE_LIVE": 1.0,
    "OTHER_LIVE": 1.0,
    "ROOF_LIVE": 1.0,
}


def classify_load_pattern(pattern, *, explicit_category=None):
    """Classify a source pattern, with explicit independent categories.

    [REF NBC 105:2025 5.2 Table 5-1, printed p. 30;
         KNOWLEDGE_BASE/04_ENGINEERING_GATES/README.md]
    Never treat unknown names as dead load or ordinary live load.
    ETABS load pattern type alone cannot prove storage occupancy.
    """
    if explicit_category is not None:
        category = str(explicit_category).strip().upper().replace("-", "_").replace(" ", "_")
        if category not in SEISMIC_FACTORS:
            raise ValueError(f"Invalid declared load category {explicit_category!r}")
        return category
    name = re.sub(r"[_\-]+", " ", str(pattern)).strip().casefold()
    words = set(name.split())
    dead = bool(words & {"dead", "dl", "sdl", "permanent"})
    live = bool(words & {"live", "ll", "imposed"})
    if dead and live:
        return "UNCLASSIFIED"
    if words & {"wind", "seismic", "earthquake", "temperature", "snow"}:
        return "UNCLASSIFIED"
    if words & {"roof", "storage", "warehouse", "stock"}:
        if dead:
            return "DEAD"
        if "roof" in words:
            return "ROOF_LIVE" if live else "UNCLASSIFIED"
        if live or name in {"storage", "warehouse", "stock"}:
            return "STORAGE_LIVE"
        return "UNCLASSIFIED"
    if name in {"self weight", "dead", "dl", "sdead", "super dead", "superdead",
                "floor finish", "floor finishes", "wall", "partition", "partitions",
                "sdl", "permanent"}:
        return "DEAD"
    if name in {"live", "ll", "other live", "other ll", "imposed", "live load"}:
        return "OTHER_LIVE"
    return "UNCLASSIFIED"


def fill_missing_seismic_pattern_factors(config, patterns):
    """Complete recognized load-pattern factors while preserving explicit inputs.

    [REF NBC 105:2025 §5.2, Table 5-1; §§8.1.1.2 and 9.3.1.2, printed pp. 30, 42, 45]
    """
    categories = config.get("seismic_load_categories", {})
    for pattern in sorted(set(patterns)):
        category = classify_load_pattern(pattern, explicit_category=categories.get(pattern))
        if category in SEISMIC_FACTORS:
            for mapping in ("gravity_factors", "mass_factors"):
                config[mapping].setdefault(pattern, SEISMIC_FACTORS[category])


def seismic_story_load_column(pattern, factor, *, explicit_category=None):
    """Map a source category to its unfactored ESM ledger column.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30; docs/source/components/model/load_case_purpose.py.md]
    Reject ambiguous categories and inconsistent configured participation;
    never infer a category from the numeric coefficient itself.
    """
    category = classify_load_pattern(pattern, explicit_category=explicit_category)
    if (category not in SEISMIC_FACTORS or isinstance(factor, bool)
            or not isinstance(factor, (int, float))
            or not math.isfinite(factor)
            or not math.isclose(factor, SEISMIC_FACTORS[category], rel_tol=0., abs_tol=1e-9)):
        raise ValueError(f"NBC Table 5-1: review source category and mass factor for {pattern!r}: {category}, {factor!r}")
    return {
        "DEAD": "dead_load_kN",
        "STORAGE_LIVE": "storage_live_load_kN",
        "OTHER_LIVE": "other_live_load_kN",
        "ROOF_LIVE": "roof_live_load_kN_ignored",
    }[category]


def audit_load_case_purpose(profile, gravity_factors, mass_factors,
                            *, category_overrides=None, present_patterns=None,
                            tolerance=1e-9):
    """Audit case-purpose compatibility without changing factors or mass.

    [REF NBC 105:2025 5.2 Table 5-1, printed p. 30;
         REVIEW_MAIN/01_GRAVITY/REVIEW.md]
    Unknown and mismatched factors are flagged, not overwritten.
    Distinguishes gravity-only comparisons from seismic mass and preload.
    """
    if not isinstance(gravity_factors, dict) or not isinstance(mass_factors, dict):
        raise TypeError("Explicit gravity_factors and mass_factors dicts are required")
    profile = str(profile)
    if profile == "GRAVITY_1.0D_1.0L":
        purpose = "FULL_GRAVITY_COMPARISON"
        expected_gravity = GRAVITY_ONLY_FACTORS
    elif profile in {"AS_CONFIGURED", "SEISMIC_SOURCE"}:
        purpose = "SEISMIC_PRELOAD_CONFIGURED_REVIEW_REQUIRED"
        expected_gravity = SEISMIC_FACTORS
    else:
        purpose = "OTHER_GRAVITY_COMBINATION_NOT_SEISMIC_WEIGHT"
        expected_gravity = None

    overrides = category_overrides or {}
    # None means the caller intentionally requests a factor-map audit.
    # An explicitly supplied but empty source-pattern collection is NOT
    # equivalent to confirming that the building has no load patterns.
    patterns = sorted(set(present_patterns) if present_patterns is not None
                      else (set(gravity_factors) | set(mass_factors)))
    rows, errors = [], []
    if not patterns:
        errors.append({
            "pattern": "(no source patterns)",
            "issues": ["NO_LOAD_PATTERNS_TO_AUDIT"],
        })
    if present_patterns is not None and not present_patterns:
        # An empty explicitly supplied source is a distinct missing-evidence
        # condition, even when the combined factor audit also has no rows.
        errors.append({
            "pattern": "(empty source-pattern collection)",
            "issues": ["EMPTY_SOURCE_PATTERN_SET"],
        })
    for pattern in patterns:
        category = classify_load_pattern(
            pattern, explicit_category=overrides.get(pattern))
        actual_gravity = gravity_factors.get(pattern)
        actual_mass = mass_factors.get(pattern)
        expected_g = (expected_gravity or {}).get(category)
        expected_m = SEISMIC_FACTORS.get(category)
        violations = []
        for label, value, expected in (
            ("gravity", actual_gravity, expected_g),
            ("seismic_mass", actual_mass, expected_m),
        ):
            if value is None:
                violations.append(f"MISSING_{label.upper()}_FACTOR")
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                violations.append(f"INVALID_{label.upper()}_FACTOR")
            elif expected is not None and not math.isclose(
                float(value), expected, abs_tol=tolerance, rel_tol=0.0
            ):
                violations.append(f"{label.upper()}_FACTOR_MISMATCH")
        if category == "UNCLASSIFIED":
            violations.append("LOAD_CATEGORY_REQUIRES_REVIEW")
        if violations:
            errors.append({"pattern": pattern, "issues": violations})
        rows.append({
            "pattern": pattern, "category": category,
            "gravity_factor": actual_gravity, "seismic_mass_factor": actual_mass,
            "expected_gravity_factor": expected_g,
            "expected_seismic_mass_factor": expected_m,
            "issues": violations,
        })
    status = "MATCHES_DECLARED_PURPOSE_FOR_CLASSIFIED_PATTERNS" if not errors else "REVIEW_REQUIRED"
    return {
        "profile": profile, "purpose": purpose, "status": status,
        "citation": NBC105_2025_CLAUSE, "source_url": NBC105_2025_SOURCE,
        "rows": rows, "issues": errors,
        "scope": (
            "Comparison of factors and load-pattern labels, not numerical load equivalence. "
            "Actual load contributions, mass assignment, P-Delta combinations, "
            "ETABS identity and occupancy categories require independent verification."
        ),
        "comparison_policy": (
            "GRAVITY_1.0D_1.0L and seismic-preload total reactions must not "
            "be compared as identical load states. Compare case-to-case only "
            "with identical source patterns and coefficients."
        ),
    }


def require_seismic_profile(profile=None):
    """Canonical production seismic profile; never inherit a gravity benchmark.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30; docs/source/components/model/load_case_purpose.py.md]
    """
    if profile is not None and profile not in ("AS_CONFIGURED", "SEISMIC_SOURCE"):
        raise ValueError("Seismic analysis requires NBC 105:2025 Table 5-1, not "+str(profile))
    return "SEISMIC_SOURCE"


def require_nbc_seismic_basis(data, cfg):
    """Reconcile serialized gravity and mass with raw source patterns, read-only.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30; docs/source/components/model/load_case_purpose.py.md]
    """
    from components.nbc105.constants import GRAVITY_M_S2
    patterns = data.get("unfactored_patterns", {})
    audit = audit_load_case_purpose(
        "SEISMIC_SOURCE", cfg.get("gravity_factors", {}), cfg.get("mass_factors", {}),
        category_overrides=cfg.get("seismic_load_categories", {}),
        present_patterns=patterns)
    if audit["issues"]:
        raise ValueError("NBC 105:2025 Table 5-1 factor/category review required: "
                         + repr(audit["issues"]) + "; review source configuration and rebuild")

    def number(value):
        if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value):
            raise ValueError("Invalid assembled load/mass numeric value; rebuild source export")
        return float(value)

    def same(actual, expected, label):
        if not math.isclose(number(actual), expected, rel_tol=1e-10, abs_tol=1e-8):
            raise ValueError("Inconsistent assembled "+label+"; rebuild source export")

    nodes = data.get("nodes", {})
    saved_gravity = data.get("gravity", {})
    saved_mass = data.get("nodal_mass", {})
    saved_weights = data.get("gravity_by_pattern_kN", {})
    if not nodes or set(saved_mass) != set(nodes):
        raise ValueError("Missing or inconsistent assembled nodal mass ledger; rebuild source export")
    if set(saved_gravity) != set(patterns) or set(saved_weights) != set(patterns):
        raise ValueError("Inconsistent assembled gravity pattern ledger; rebuild source export")
    expected_mass = {n:0.0 for n in nodes}
    total = 0.0
    for row in audit["rows"]:
        pat, factor = row["pattern"], row["expected_seismic_mass_factor"]
        values = patterns[pat]
        if set(values) != set(saved_gravity[pat]):
            raise ValueError("Inconsistent assembled gravity nodes for "+pat)
        weight = 0.0
        for node, vec in values.items():
            actual = saved_gravity[pat][node]
            if node not in expected_mass or len(vec)!=6 or len(actual)!=6:
                raise ValueError("Invalid assembled load vector/node for "+pat)
            for i, raw in enumerate(vec):
                same(actual[i], number(raw)*factor, "gravity vector "+pat)
            w = -number(vec[2])*factor
            weight += w
            expected_mass[node] += w/GRAVITY_M_S2
        same(saved_weights[pat], weight, "gravity pattern "+pat)
        total += weight
    if total<=0:
        raise ValueError("Nonpositive assembled seismic weight")
    same(data.get("total_downward_load_kN"), total, "gravity total")
    for node, expected in expected_mass.items():
        if expected < -1e-8:
            raise ValueError("Negative assembled nodal mass at "+str(node))
        same(saved_mass[node], expected, "nodal mass "+str(node))
    return {**audit, "status":"NBC_SEISMIC_FACTORS_AND_ASSEMBLED_LEDGER_VERIFIED",
            "seismic_weight_including_fixed_nodes_kN":total,
            "native_mass_equivalence":"NOT_VERIFIED"}


def require_seismic_build_report(report):
    """Reject stale generated runtimes that cannot attest the actual load basis.

    [REF docs/source/components/model/load_case_purpose.py.md]
    """
    audit = report.get("load_case_purpose_audit", {}) if isinstance(report,dict) else {}
    if (audit.get("profile") != "SEISMIC_SOURCE"
            or audit.get("status") != "NBC_SEISMIC_FACTORS_AND_ASSEMBLED_LEDGER_VERIFIED"
            or audit.get("issues") != []):
        raise ValueError("Rebuild the selected export with the current runtime: NBC Table 5-1 assembled load/mass evidence missing")
    return audit
