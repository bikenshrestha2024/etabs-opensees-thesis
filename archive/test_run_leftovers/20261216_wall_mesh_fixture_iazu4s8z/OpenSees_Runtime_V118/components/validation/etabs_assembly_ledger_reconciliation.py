"""Reconcile the V125 assembly load ledger with ETABS joint reactions.

[REF docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md]
Reads the OpenSees property/element/load audit workbook and ETABS ``Joint Reactions``
totals, and reports (1) which load profile the assembled ledger represents, (2) the
dead-load gap to ETABS, and (3) how much of that gap equals the weight of beam length
lying inside column joints (beam end offsets). Read-only diagnostics: no solver path,
workbook or EDB is changed, and nothing here is engineering acceptance.
"""
from __future__ import annotations

import json
import math
from collections import Counter

SCHEMA = "ETABS_ASSEMBLY_LEDGER_RECONCILIATION_V1"
STATUS = "REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE"
UNIT_WEIGHT_KN_M3 = 25.0   # fallback when a beam section carries no unit weight
SEISMIC_LIVE_FRACTION = 0.3
TOLERANCE = 1e-6
COORD_DECIMALS = 4
AUDIT_SHEETS = ("Scope", "Nodes", "Solver elements", "Elements and mappings", "Pattern ledger", "Properties")


def _sheet_rows(workbook, name):
    """Yield the non-empty rows of a worksheet as dicts keyed by the header row.

    Args:
        workbook: Open openpyxl workbook (read-only mode is supported).
        name: Worksheet name.
    Returns:
        Generator of dicts; rows whose cells are all None are skipped and an empty sheet yields
        nothing.
    """
    worksheet = workbook[name]
    worksheet.reset_dimensions()
    iterator = worksheet.iter_rows(values_only=True)
    header = next(iterator, None)
    if header is None:
        return
    names = [str(v) if v is not None else "" for v in header]
    for row in iterator:
        if any(v is not None for v in row):
            yield dict(zip(names, row))


def _json(value):
    """Decode a JSON text cell; return other cell values unchanged.

    Args:
        value: Cell value, a JSON string or an already decoded object.
    Returns:
        The decoded object, or ``value`` itself when it is not a string.
    """
    return json.loads(value) if isinstance(value, str) else value


def read_audit_tables(path):
    """[REF docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md]

    Stream the audit workbook read-only. Returns ``nodes`` (OpenSees tag -> (x, y, z) m),
    ``solver_elements`` (key, tag, node_tags, category, properties parsed from JSON cells),
    ``elements_and_mappings`` rows, ``pattern_ledger`` (pattern -> kN), ``scope`` and ``properties``.
    """
    import openpyxl
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        missing = [s for s in AUDIT_SHEETS if s not in workbook.sheetnames]
        if missing:
            raise ValueError(f"audit workbook lacks sheets: {', '.join(missing)}")
        nodes = {int(r["opensees_node_tag"]): tuple(float(c) for c in _json(r["coordinates_m"]))
                 for r in _sheet_rows(workbook, "Nodes")}
        solver = [{"key": str(r["key"]), "solver_tag": r.get("solver_tag"),
                   "node_tags": [int(t) for t in _json(r["node_tags"])], "category": str(r["category"]),
                   "properties": _json(r["properties"]) or {}}
                  for r in _sheet_rows(workbook, "Solver elements")]
        mappings = list(_sheet_rows(workbook, "Elements and mappings"))
        ledger = {str(r["pattern"]): float(r["gravity_kN"]) for r in _sheet_rows(workbook, "Pattern ledger")}
        scope = {str(r["item"]): r["value"] for r in _sheet_rows(workbook, "Scope")}
        properties = list(_sheet_rows(workbook, "Properties"))
    finally:
        workbook.close()
    return {"nodes": nodes, "solver_elements": solver, "elements_and_mappings": mappings,
            "pattern_ledger": ledger, "scope": scope, "properties": properties}


def _key(xyz):
    """Return a coordinate triple rounded to ``COORD_DECIMALS`` as a hashable key.

    Args:
        xyz: Three coordinates (m).
    Returns:
        Tuple of three floats (m), with negative zero normalised to zero.
    """
    return tuple(round(float(c), COORD_DECIMALS) + 0.0 for c in xyz)


def beam_end_offset_weight(nodes, solver_elements, *, unit_weight_kN_m3=UNIT_WEIGHT_KN_M3):
    """[REF docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md]

    Weight of beam length that lies inside column joints. A beam object is the set of
    ``BEAM`` solver segments sharing one ``key``; its two end nodes are the nodes used
    once. An end sits at a column joint when its coordinates (rounded to 4 dp) equal a
    ``COLUMN`` element end node. The offset is the column half side, sqrt(A)/2, divided
    by max(|dx|, |dy|) of the unit beam direction, and the weight is A x gamma x offset.
    gamma is the beam section's own ``weight`` property (kN/m3) when it is not None
    (a weight of 0 is honoured), else ``unit_weight_kN_m3``. The gammas used and the
    number of counted ends on the fallback are returned. At a joint with columns of different sizes the larger half
    side is used.
    """
    half_side = {}
    for element in solver_elements:
        if element["category"] == "COLUMN":
            half = math.sqrt(float(element["properties"]["A"])) / 2.0
            for tag in element["node_tags"]:
                k = _key(nodes[tag])
                half_side[k] = max(half_side.get(k, 0.0), half)
    objects = {}
    for element in solver_elements:
        if element["category"] == "BEAM":
            objects.setdefault(element["key"], []).append(element)
    ends = at_column = fallback_ends = 0
    gammas = set()
    total_offset = weight = 0.0
    for segments in objects.values():
        use = Counter(tag for s in segments for tag in s["node_tags"])
        end_tags = [tag for tag, count in use.items() if count == 1]
        if len(end_tags) != 2:
            continue
        area = float(segments[0]["properties"]["A"])
        section_weight = segments[0]["properties"].get("weight")
        uses_fallback = section_weight is None
        gamma = unit_weight_kN_m3 if uses_fallback else float(section_weight)
        a, b = (nodes[t] for t in end_tags)
        length = math.dist(a, b)
        if length <= 0.0:
            continue
        for here, there in ((a, b), (b, a)):
            ends += 1
            half = half_side.get(_key(here))
            if half is None:
                continue
            ux, uy = (there[0] - here[0]) / length, (there[1] - here[1]) / length
            longest = max(abs(ux), abs(uy))
            if longest <= 0.0:   # vertical beam object: no plan direction to offset along
                continue
            offset = half / longest
            at_column += 1
            gammas.add(gamma)
            fallback_ends += uses_fallback
            total_offset += offset
            weight += area * gamma * offset
    return {"beam_objects": len(objects), "beam_ends": ends, "ends_at_column_joint": at_column,
            "total_offset_m": total_offset, "weight_kN": weight, "fallback_unit_weight_kN_m3": unit_weight_kN_m3,
            "gamma_kN_m3_used": sorted(gammas), "ends_using_fallback_unit_weight": fallback_ends}


def ledger_vs_etabs(pattern_ledger, etabs_totals, offset_weight_kN=None):
    """[REF docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md]

    Compare the assembled ledger with ETABS ``Dead`` and ``Live`` reaction sums (kN, upward
    positive). OpenSees dead is every pattern except ``Live``. ``offset_weight_kN`` is the
    beam end-offset weight; the fraction of the dead gap it explains is reported.
    """
    for case in ("Dead", "Live"):
        if case not in etabs_totals:
            raise ValueError(f"ETABS totals lack case {case!r}")
    if "Live" not in pattern_ledger:
        raise ValueError("pattern ledger lacks 'Live'")
    live = float(pattern_ledger["Live"])
    total = float(sum(pattern_ledger.values()))
    dead = total - live
    if etabs_totals["Dead"] is None or etabs_totals["Live"] is None:
        raise ValueError("ETABS Dead/Live totals are missing")
    etabs_dead, etabs_live = float(etabs_totals["Dead"]), float(etabs_totals["Live"])
    if not etabs_live or not math.isfinite(etabs_live):
        raise ValueError("NOT_COMPUTABLE: ETABS Live total is zero or not finite, live ratio undefined")
    gap = dead - etabs_dead
    ratio = live / etabs_live
    findings = []
    if abs(ratio - SEISMIC_LIVE_FRACTION) <= TOLERANCE:
        findings.append({"id": "LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY", "severity": "INFO",
                         "text": "ledger Live is 0.3 x ETABS Live: the as-configured seismic profile, not 1.0D + 1.0L"})
    doc = {"pattern_ledger_kN": dict(pattern_ledger), "ledger_total_downward_kN": total,
           "etabs_totals_kN": {k: float(v) for k, v in etabs_totals.items()},
           "opensees_dead_kN": dead, "opensees_live_kN": live, "live_ratio": ratio,
           "dead_gap_kN": gap, "offset_weight_kN": offset_weight_kN, "gap_explained_fraction": None}
    if offset_weight_kN is not None and gap:
        fraction = float(offset_weight_kN) / gap
        doc["gap_explained_fraction"] = fraction
        if abs(fraction - 1.0) <= TOLERANCE:
            findings.append({"id": "DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS", "severity": "INFO",
                             "text": "dead gap numerically equals the weight of beam length inside column-joint end offsets; the native ETABS Self Weight Option is not verified"})
    doc["findings"] = findings
    return doc


def reconcile(audit_tables, etabs_totals):
    """[REF docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md]

    Build the report dict from ``read_audit_tables`` output and ETABS case totals.
    """
    offsets = beam_end_offset_weight(audit_tables["nodes"], audit_tables["solver_elements"])
    categories = Counter(e["category"] for e in audit_tables["solver_elements"])
    return {"schema": SCHEMA, "status": STATUS, "engineering_acceptance": "NOT_VERIFIED",
            "native_self_weight_option": "NOT_VERIFIED",
            "solver_elements_by_category": dict(sorted(categories.items())),
            "beam_end_offsets": offsets,
            "ledger_vs_etabs": ledger_vs_etabs(audit_tables["pattern_ledger"], etabs_totals,
                                               offset_weight_kN=offsets["weight_kN"])}
