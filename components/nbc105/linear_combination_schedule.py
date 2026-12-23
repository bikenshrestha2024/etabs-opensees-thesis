"""Resolve NBC 105:2025 §3.6 against the unfactored export load ledger.

[REF docs/source/components/nbc105/linear_combination_schedule.py.md]
"""
from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path

from components.inputs.output_contract import write_table
from components.model.load_case_purpose import classify_load_pattern
from components.nbc105.clause_03_scope_of_analysis import (
    load_combination_coefficients, vertical_seismic_combination,
)

SOURCE = "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf"
METHODS = {"ESM": "Signed equivalent-static action", "MRSM": "Directional CQC peak"}
SYSTEMS = {"parallel": "§3.6.1", "nonparallel": "§3.6.2"}
ADDITIONAL = {"snow": "SNOW", "static liquid": "LIQUID", "earth pressure": "EARTH"}
FILENAME = "NBC105_2025_Linear_Load_Combinations.csv"
APPLICABILITY = Path("09_SOFTWARE_DIAGNOSTICS") / "Linear_Applicability.json"
FOUNDATION_STATE = "LINEAR_FOUNDATION_ULS"
FOUNDATION_STATES = {"ULS": FOUNDATION_STATE, "SLS": "LINEAR_FOUNDATION_SLS"}
FOUNDATION_RECEIPT = "Linear_Combination_Source.json"
COLUMNS = ("case", "state", "method", "system", "clause", "load_pattern_factors",
           "Ex_factor", "Ey_factor", "E_factor", "X_eccentricity", "Y_eccentricity",
           "X_response_case", "Y_response_case", "additional_action", "additional_factor", "status",
           "system_basis", "response_basis", "note", "model_sha256", "model_config_sha256", "source")


def _patterns(source, config, additional):
    categories = config.get("seismic_load_categories", {})
    return {name: (additional[name] if name in additional else
                   classify_load_pattern(name, explicit_category=categories.get(name)))
            for name, loads in sorted(source.items()) if any(any(vector) for vector in loads.values())}


# Project decision (user, 2026-12-19; closes OPEN_N1): roof live load is not taken
# in any combination that carries the earthquake action. NBC 105:2025 §3.6 prints
# lambda only for storage (0.6) and other usage (0.3), and Table 5-1 (printed p. 30)
# gives roof live "Nil" in the seismic weight. Gravity combinations keep roof live.
ROOF_LIVE_IN_SEISMIC_COMBINATIONS = False


def _terms(patterns, coefficient, storage_coefficient, additional_kind=None, *, seismic=False):
    live = {"STORAGE_LIVE", "OTHER_LIVE", "ROOF_LIVE"}
    terms = {}
    for name, category in patterns.items():
        if category == "DEAD":
            factor = coefficient["DL"]
        elif category == "ROOF_LIVE" and seismic and not ROOF_LIVE_IN_SEISMIC_COMBINATIONS:
            continue
        elif category in live:
            factor = storage_coefficient if category == "STORAGE_LIVE" else coefficient["LL"]
        elif additional_kind and category == additional_kind:
            factor = coefficient["S"]
        else:
            continue
        if factor:
            terms[name] = factor
    return terms


def _response_case(method, state, axis, coefficient, ecc):
    if not coefficient:
        return ""
    if method == "MRSM":
        return f"{axis}_{ecc}"
    sign = "+" if coefficient > 0 else "-"
    offset = "+" if ecc == "Eplus" else "-"
    return f"{state}_{axis}{sign}_E{offset}"


def _orthogonal_system_geometry(payload):
    """Screen complete frame and wall projections for two principal axes."""
    nodes = payload.get("nodes", {})
    frames = payload.get("frames", ())
    walls = [row for row in payload.get("shells", ()) if row.get("category") == "SHEAR WALL"]
    directions = set()
    tolerance_m = 1e-6
    for member in (*frames, *walls):
        try:
            xyz = [nodes[str(tag)] for tag in member["nodes"]]
            dimensions = [max(values) - min(values) for values in zip(*xyz, strict=True)]
            dx, dy, dz = dimensions
        except (KeyError, TypeError, ValueError):
            return False
        if not all(math.isfinite(d) for d in dimensions) or (dx > tolerance_m and dy > tolerance_m):
            return False
        if member.get("category") in ("BRACE", "SHEAR WALL") and dz > tolerance_m:
            if dx > tolerance_m:
                directions.add("X")
            if dy > tolerance_m:
                directions.add("Y")
    return directions == {"X", "Y"}


def build_schedule(payload, config, *, method=None, state=None, zoning=None,
                   model_sha256=None, model_config_sha256=None, review_root=None):
    """Return pattern-level factors and case readiness for the elastic stages.

    [REF docs/source/components/nbc105/linear_combination_schedule.py.md]
    """
    if method is not None and method not in METHODS:
        raise ValueError("Select ESM or MRSM.")
    if state is not None and state not in ("ULS", "SLS"):
        raise ValueError("Select ULS or SLS.")
    settings = config.get("nbc105_linear_combinations", {})
    if not isinstance(settings, dict):
        raise ValueError("NBC linear combination settings must be a mapping.")
    system = settings.get("system")
    if system is not None and system not in SYSTEMS:
        raise ValueError("NBC lateral-system orientation must be parallel or nonparallel.")
    system_basis = "Declared project orientation" if system else "Lateral-system orientation requires review"
    if system is None and _orthogonal_system_geometry(payload):
        system = "parallel"
        system_basis = "X/Y orthogonality screened from the assembled frame and vertical wall geometry"
    vertical = settings.get("vertical_applicable")
    if vertical is not None and type(vertical) is not bool:
        raise ValueError("Declare vertical applicability as true or false after §4.3 review.")
    additional = settings.get("additional_load_patterns", {})
    source_patterns = payload.get("unfactored_patterns", {})
    if not isinstance(additional, dict) or any(
            name not in source_patterns or kind not in ADDITIONAL for name, kind in additional.items()):
        raise ValueError("Bind snow, static liquid, or earth pressure to a named source pattern.")
    patterns = _patterns(source_patterns, config, additional)
    excluded = settings.get("excluded_additional_actions", {})
    if not isinstance(excluded, dict) or any(
            kind not in ADDITIONAL or kind in additional.values() or not isinstance(note, str) or not note.strip()
            for kind, note in excluded.items()):
        raise ValueError("Each exclusion needs a distinct unassigned action and a documented project basis.")
    unknown = [name for name, category in patterns.items() if category == "UNCLASSIFIED"]
    has_dead = "DEAD" in patterns.values()
    rows = []
    if zoning is None:
        zoning = settings.get("zoning_factor")

    def add(name, limit, analysis, orientation, clause, terms, status, note="",
            ex=0., ey=0., combined_e=0., action="", action_factor=0., eccentricities=("", "")):
        if not has_dead:
            status, note = "MISSING_DEAD_LOAD", "Bind the unfactored dead load before evaluating."
        elif unknown:
            status, note = "REVIEW_SOURCE_PATTERNS", "Unclassified source patterns: " + ", ".join(unknown)
        rows.append(dict(case=name, state=limit, method=analysis, system=orientation,
                         clause=clause, load_pattern_factors=terms, Ex_factor=ex, Ey_factor=ey,
                         E_factor=combined_e, X_eccentricity=eccentricities[0],
                         Y_eccentricity=eccentricities[1],
                         X_response_case=_response_case(analysis, limit, "X", ex, eccentricities[0]),
                         Y_response_case=_response_case(analysis, limit, "Y", ey, eccentricities[1]),
                         additional_action=action, additional_factor=action_factor, status=status,
                         system_basis=system_basis if orientation else "",
                         response_basis=METHODS.get(analysis, "Linear static load"),
                         note=note, model_sha256=model_sha256,
                         model_config_sha256=model_config_sha256, source=SOURCE))

    # The gravity strength cases are common to both stages. Carry them once.
    if state != "SLS":
        for kind in (None, *ADDITIONAL):
            coefficient = next(
                c for c in load_combination_coefficients(
                    system="parallel", method="LSM", occupancy="other", additional_kind=kind)
                if c["name"] == ("ULS_GRAVITY_ADDITIONAL" if kind else "ULS_GRAVITY"))
            terms = _terms(patterns, coefficient, coefficient["LL"], kind)
            missing = kind is not None and kind not in patterns.values()
            name = "ULS_GRAVITY_" + ADDITIONAL[kind] if kind else "ULS_GRAVITY"
            add(name, "ULS", "Static", "", "§3.6.1–3.6.2", terms,
                "NOT_APPLICABLE" if kind in excluded else "CONDITIONAL_SOURCE_LOAD" if missing else "STATIC_LOADS_BOUND",
                excluded.get(kind, "Confirm applicability and bind the unfactored source action." if missing else ""),
                action=kind or "", action_factor=coefficient["S"])

    for analysis in METHODS if method is None else (method,):
        for limit in ("ULS", "SLS") if state is None else (state,):
            for orientation in SYSTEMS if system is None else (system,):
                def coefficients(occupancy):
                    return load_combination_coefficients(system=orientation, method="LSM",
                                                        occupancy=occupancy)

                for coef, storage in zip(coefficients("other"), coefficients("storage"), strict=True):
                    if not (coef["Ex"] or coef["Ey"]):
                        continue
                    # SLS uses the SLS earthquake action. The strength-only
                    # overturning rows stay in the ULS design schedule.
                    if limit == "SLS" and "STABILITY" in coef["name"]:
                        continue
                    terms = _terms(patterns, coef, storage["LL"], seismic=True)
                    status = "REVIEW_LATERAL_SYSTEM" if system is None else "REQUIRES_RESPONSE_BASIS"
                    note = ("Confirm principal lateral-system orientation. " if system is None else "")
                    note += ("Use the signed case with the magnitude of the axis factor."
                             if analysis == "ESM" else
                             "Bind each directional CQC peak and eccentricity. Peaks are separate response quantities.")
                    x, y = coef["Ex"], coef["Ey"]
                    for xe, ye in product(("Eplus", "Eminus") if x else ("",),
                                          ("Eplus", "Eminus") if y else ("",)):
                        ecc = "_".join(v for v in ("X" + xe if xe else "", "Y" + ye if ye else "") if v)
                        add(f"{analysis}_{limit}_{coef['name'][4:]}_{orientation.upper()}_{ecc}",
                            limit, analysis, orientation, SYSTEMS[orientation], terms, status, note,
                            ex=x, ey=y, eccentricities=(xe, ye))
            if limit == "ULS":
                for sign, label in ((1, "POS"), (-1, "NEG")):
                    factors = {}
                    if zoning is not None:
                        coefficient = vertical_seismic_combination(
                            z=zoning, occupancy="other", earthquake_sign=sign)
                        storage = vertical_seismic_combination(z=zoning, occupancy="storage", earthquake_sign=sign)
                        factors = _terms(patterns, coefficient, storage["LL"], seismic=True)
                    status = ("NOT_APPLICABLE" if vertical is False else
                              "REVIEW_VERTICAL_APPLICABILITY" if vertical is None else
                              "REQUIRES_ZONING" if zoning is None else "REQUIRES_VERTICAL_RESPONSE")
                    add(f"{analysis}_ULS_VERTICAL_{label}", limit, analysis, "", "§3.6.3 / §4.3",
                        factors, status,
                        "Use (1.1 + 2Z/3) DL and the combined horizontal and vertical earthquake effect.",
                        combined_e=sign)
    if review_root is not None:
        path = Path(review_root) / APPLICABILITY
        if path.is_file():
            _apply_exclusions(rows, json.loads(path.read_bytes()), model_sha256, model_config_sha256,
                              additional, vertical)
    return rows


def _apply_exclusions(rows, record, model, config, additional, vertical):
    """Only relabel unassigned conditional cases. Never change loads or existing solver cases."""
    if (not model or not config or not isinstance(record, dict) or record.get("model_sha256") != model
            or record.get("model_config_sha256") != config):
        raise ValueError("Linear applicability belongs to a different export. Check the model and configuration.")
    notes = record.get("not_applicable")
    if not isinstance(notes, dict) or not notes or any(
            name not in (*ADDITIONAL, "vertical") or not isinstance(reason, str) or not reason.strip()
            or name in additional.values() or (name == "vertical" and vertical is True)
            for name, reason in notes.items()):
        raise ValueError("Invalid or conflicting linear applicability statement.")
    for row in rows:
        if row["status"] == "CONDITIONAL_SOURCE_LOAD":
            key = row["additional_action"]
        elif row["status"] == "REVIEW_VERTICAL_APPLICABILITY":
            key = "vertical"
        else:
            continue
        if key in notes:
            row.update(status="NOT_APPLICABLE", note=notes[key])


def write_schedule(directory, rows):
    """Save the case schedule with explicit coverage.

    [REF docs/source/components/nbc105/linear_combination_schedule.py.md]
    """
    flattened = [dict(row, load_pattern_factors=json.dumps(row["load_pattern_factors"], ensure_ascii=False))
                 for row in rows]
    path = Path(directory) / FILENAME
    write_table(path, flattened, columns=COLUMNS)
    return path
