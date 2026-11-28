"""[REF docs/source/tools/audit_etabs_assembly_ledger.py.md]
Reconcile the V125 assembly ledger with ETABS ``Joint Reactions`` sums.

Both workbooks are opened read-only and streamed; the report keeps file names,
SHA-256 and aggregates, never rows or local paths. Not engineering acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REACTION_SHEET = "Joint Reactions"
CASES = ("Dead", "Live", "1. DL + LL")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def stream_joint_reaction_totals(path, cases=CASES, with_counts=False):
    """Sum FZ (kN, upward positive) per case over rows with a blank Step Type.

    With ``with_counts`` returns ``(totals, matched_row_counts)``.
    """
    import openpyxl
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    totals = {c: 0.0 for c in cases}
    counts = {c: 0 for c in cases}
    try:
        worksheet = workbook[REACTION_SHEET]
        worksheet.reset_dimensions()
        index = {}
        for n, row in enumerate(worksheet.iter_rows(values_only=True)):
            if n == 1:
                index = {str(v): i for i, v in enumerate(row) if v is not None}
            elif n >= 3 and index:
                case = row[index["Output Case"]]
                if case not in totals:
                    continue
                step = row[index["Step Type"]]
                if step not in (None, ""):
                    continue
                fz = row[index["FZ"]]
                if fz is not None:
                    totals[case] += float(fz)
                    counts[case] += 1
    finally:
        workbook.close()
    return (totals, counts) if with_counts else totals


def build_document(audit_path, etabs_path):
    from components.validation.etabs_assembly_ledger_reconciliation import read_audit_tables, reconcile
    totals, counts = stream_joint_reaction_totals(etabs_path, with_counts=True)
    for case in ("Dead", "Live"):
        if counts[case] == 0:
            raise ValueError(f"Joint Reactions matched 0 rows for case {case!r}; wrong lot or case name")
    if totals["Live"] == 0:
        raise ValueError("Joint Reactions Live total is 0; live ratio is not computable")
    doc = reconcile(read_audit_tables(audit_path), totals)
    doc["ingested_files"] = {
        "audit_workbook": {"file_name": Path(audit_path).name, "sha256": _sha256(audit_path)},
        "etabs_workbook": {"file_name": Path(etabs_path).name, "sha256": _sha256(etabs_path),
                           "sheet": REACTION_SHEET}}
    return doc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-workbook", type=Path, required=True)
    parser.add_argument("--etabs-workbook", type=Path, required=True, help="Lot holding sheet 'Joint Reactions'")
    parser.add_argument("--output", type=Path, required=True, help="New JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("--output exists; refusing to overwrite")
    try:
        doc = build_document(args.audit_workbook, args.etabs_workbook)
    except ValueError as exc:
        parser.error(str(exc))
    args.output.write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Wrote {args.output.name}: {len(doc['ledger_vs_etabs']['findings'])} findings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
