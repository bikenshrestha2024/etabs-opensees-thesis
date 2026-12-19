"""Prefill NBC 105:2025 clause-calculator inputs from a saved output folder.

[REF docs/source/components/nbc105/project_prefill.py.md]
The clause calculator needs named project values and refuses to invent them,
so every required parameter starts as ``null``. This module fills only the
values that a saved story ledger already holds (building height, storey
heights, Table 5-1 seismic weights) and explains where each remaining value
must come from. Site values (district, zoning factor Z, soil type, importance
class) are project decisions and are never taken from a file name or guessed.
This is a convenience for data entry, not a model check or code acceptance.
"""
from __future__ import annotations

import csv
import hashlib
import math
import os
from pathlib import Path

STORY_LEDGER_NAME = "NBC105_ESM_Story_Weights_Assembled_V118.csv"
_MAX_DEPTH = 6

# Where each commonly required value comes from. Clause numbers were read in
# the official NBC 105:2025 text (4.1.3, 4.1.4, 4.1.5, Annex C, 5.2).
PARAM_HINTS = {
    "district": "site district; with municipality it selects the Kathmandu Valley Soil D default (NBC 105:2025 4.1.3, Table 4-3). Your project site, not in the output folder.",
    "municipality": "site municipality; see district. Your project site, not in the output folder.",
    "ward": "optional ward within the municipality; only needed for the Table 4-3 site check.",
    "z": "seismic zoning factor Z for the site (NBC 105:2025 4.1.4 and Annex C). A project decision; enter the verified value for your municipality.",
    "soil": "site subsoil type A to E (NBC 105:2025 4.1.3, Table 4-2), from Vs30, N-SPT or Cu, or the Table 4-3 Kathmandu Valley default D.",
    "importance_factor_i": "importance factor I for the building's importance class (NBC 105:2025 4.1.5, Table 4-4).",
    "occupancy": "occupancy or importance class used to pick the factor (NBC 105:2025 4.1.5).",
    "limit_state": "choose 'ultimate' or 'serviceability'; a choice for this check, not stored in any file.",
    "period_s": "fundamental period T in seconds: empirical (5.1.2, amplified by 1.25 in 5.1.3) or from your modal or Rayleigh result.",
    "method": "spectrum method name accepted by this operation; see the operation's docstring.",
    "height_m": "building height H above the seismic base (5.1.2); prefilled from the story ledger when one is found.",
    "storey_height_m": "storey height; prefilled only when every storey in the ledger has the same height.",
    "weights_kN": "seismic weight per storey, dead + 0.6 storage + 0.3 other live, roof live nil (5.2, Table 5-1); prefilled from the story ledger.",
    "weights": "per-storey seismic weights; prefilled from the story ledger when found.",
    "heights_m": "storey elevations above the seismic base; prefilled from the story ledger.",
    "is_3d": "true for a three-dimensional model (required for time history); your modelling choice.",
    "gravity": "true when gravity loads from clause 5.2 are applied in the model; a statement about your model.",
    "p_delta": "true when P-Delta effects are included; a statement about your model.",
    "torsion": "true when inherent torsion is included; a statement about your model.",
    "damping_ratio": "damping ratio used in the analysis; your modelling input.",
    "fck_mpa": "characteristic concrete strength in MPa from the project materials.",
}


def _find_ledger(root):
    """Newest story ledger at or below ``root`` (depth-limited, read-only)."""
    root = Path(root)
    if not root.is_dir():
        return None
    base_depth = len(root.parts)
    best = None
    for current, dirs, files in os.walk(root):
        if len(Path(current).parts) - base_depth >= _MAX_DEPTH:
            dirs[:] = []
        if STORY_LEDGER_NAME in files:
            candidate = Path(current) / STORY_LEDGER_NAME
            stamp = candidate.stat().st_mtime_ns
            if best is None or stamp > best[0]:
                best = (stamp, candidate)
    return best[1] if best else None


def _read_ledger(path):
    rows = []
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        for record in csv.DictReader(stream):
            try:
                row = (float(record["height_m"]),
                       float(record["dead_load_kN"]),
                       float(record.get("storage_live_load_kN") or 0.0),
                       float(record.get("other_live_load_kN") or 0.0),
                       float(record.get("roof_live_load_kN_ignored") or 0.0))
            except (KeyError, TypeError, ValueError):
                return None
            if not all(math.isfinite(x) for x in row):
                return None
            rows.append(row)
    rows.sort(key=lambda r: r[0])
    return rows or None


def _site_entries(export_root):
    """Site values the user saved in the output folder (invalid file ignored)."""
    from components.nbc105.project_site import read_project_site, site_context
    try:
        site = read_project_site(export_root)
    except ValueError:
        return {}
    return site_context(site, export_root) if site else {}


def build_project_context(export_root):
    """Return ``{name: {"value", "source", "note"}}`` for derivable inputs.

    [REF docs/source/components/nbc105/project_prefill.py.md]
    Story-ledger values plus any site values the user saved with the project
    site form. An empty dict means neither was found. Nothing is guessed: a
    malformed ledger, a non-uniform storey height or an invalid site file
    yields no value.
    """
    context = _site_entries(export_root)
    context.update(_ledger_entries(export_root))
    return context


def _ledger_entries(export_root):
    """Height, storey height and Table 5-1 weights from the story ledger."""
    ledger = _find_ledger(export_root)
    if ledger is None:
        return {}
    try:
        rows = _read_ledger(ledger)
    except OSError:
        return {}
    if not rows:
        return {}
    from components.nbc105.clause_05_dynamic_characteristics import seismic_weight_kN
    digest = hashlib.sha256(ledger.read_bytes()).hexdigest()[:12]
    try:
        shown = ledger.relative_to(export_root).as_posix()
    except ValueError:
        shown = ledger.name
    source = f"{STORY_LEDGER_NAME} ({shown}, sha256 {digest}...)"
    heights = [r[0] for r in rows]
    weights = [seismic_weight_kN(r[1], r[2], r[3], r[4]) for r in rows]
    context = {
        "height_m": {"value": heights[-1], "source": source,
                     "note": "top storey elevation; confirm basements are handled per 5.1.2"},
        "heights_m": {"value": heights, "source": source,
                      "note": "storey elevations above the ledger base"},
        "weights_kN": {"value": weights, "source": source,
                       "note": "dead + 0.6 storage + 0.3 other live; roof live nil (5.2, Table 5-1)"},
        "weights": {"value": list(weights), "source": source,
                    "note": "same per-storey seismic weights"},
    }
    steps = [round(b - a, 6) for a, b in zip([0.0] + heights[:-1], heights)]
    if steps and len(set(steps)) == 1:
        context["storey_height_m"] = {
            "value": steps[0], "source": source,
            "note": "uniform storey height measured from the ledger base"}
    return context


def prefill_template(template, context):
    """Fill ``None`` entries that the context can supply.

    [REF docs/source/components/nbc105/project_prefill.py.md]
    Returns ``(filled, provenance_lines, unresolved_names)``. Entries that are
    not ``None`` are left exactly as given and the input dict is not mutated.
    """
    filled = dict(template)
    provenance, unresolved = [], []
    for name, value in template.items():
        if value is not None:
            continue
        entry = context.get(name)
        if entry is None:
            unresolved.append(name)
            continue
        filled[name] = entry["value"]
        provenance.append(f"{name} <- {entry['source']}; {entry['note']}")
    return filled, provenance, unresolved


def null_required(arguments, spec):
    """Names of required parameters that are null or absent in ``arguments``.

    [REF docs/source/components/nbc105/project_prefill.py.md]
    """
    return [name for name in spec["required"] if arguments.get(name) is None]


def missing_value_help(names):
    """One explanatory line per missing name, ``name: where it comes from``.

    [REF docs/source/components/nbc105/project_prefill.py.md]
    """
    return [f"{name}: " + PARAM_HINTS.get(
        name, "project value required by this operation; see its docstring in the clause module.")
        for name in names]
