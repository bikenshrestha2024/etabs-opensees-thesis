"""Offline 5W1H knowledge-card integrity checker for the thesis repository.

[REF KNOWLEDGE_BASE/README.md; engineering/rules/CORE_RULES.md]
Checks local canonical source/guide paths, card IDs and required fields.
This is a documentation link audit, NOT structural or solver validation.
Standard-library only, compatible with Python 3.12 / Spyder. No network.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
if str(DEFAULT_ROOT) not in sys.path:
    sys.path.insert(0, str(DEFAULT_ROOT))

from components.inputs.output_contract import atomic_json, refuse_source_overwrite  # noqa: E402

CARD_FILE = Path("KNOWLEDGE_BASE/01_WORKFLOWS/WORKFLOW_CARDS.csv")
MANDATORY = (
    "ID", "Title", "When", "Why", "How", "Where_Canonical_Source",
    "Which_Inputs", "Who_Accountable_Roles", "Acceptance_Gate", "Guide", "Priority",
)


def audit_knowledge_cards(root):
    """Return link/ownership coverage without executing any engineering model.

    [REF KNOWLEDGE_BASE/01_WORKFLOWS/WORKFLOW_CARDS.csv]
    """
    report, _ = _audit(Path(root).resolve())
    return report


def _read_register(root):
    """Read a local register or explain why it could not be read. [REF KNOWLEDGE_BASE/README.md]"""
    manifest = root / CARD_FILE
    fields = []
    rows = []
    try:
        if not manifest.resolve().is_relative_to(root):
            return [], [], [f"Unsafe knowledge-card register: {CARD_FILE}"]
        if not manifest.is_file():
            return [], [], [f"Missing knowledge-card register file: {CARD_FILE}"]
        with manifest.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            fields = reader.fieldnames or []
            # Retain the paths already discovered if a later card is malformed.
            rows.extend(reader)
    except (csv.Error, UnicodeError) as exc:
        return fields, rows, [f"Malformed knowledge-card CSV: {exc}"]
    except (OSError, RuntimeError):
        return fields, rows, [f"Cannot read knowledge-card register: {CARD_FILE}"]

    errors = [f"Missing mandatory CSV field: {name}" for name in MANDATORY if name not in fields]
    if len(fields) != len(set(fields)):
        errors.append("Duplicate CSV column name in knowledge-card register")
    if not rows:
        errors.append("Knowledge-card register contains no workflow cards")
    return fields, rows, errors


def _audit(root):
    """Return the navigation report and its source paths. [REF KNOWLEDGE_BASE/README.md]"""
    fields, rows, errors = _read_register(root)
    seen = set()
    missing_paths = []
    sources = {root / CARD_FILE, DEFAULT_ROOT / CARD_FILE}
    for line, row in enumerate(rows, 2):
        if None in row or any(row.get(name) is None for name in fields):
            errors.append(f"Malformed knowledge-card row {line}: expected {len(fields)} columns")
        key = (row.get("ID") or "").strip()
        if key in seen:
            errors.append(f"Duplicate workflow ID at line {line}: {key}")
        seen.add(key)
        for name in MANDATORY:
            if not (row.get(name) or "").strip():
                errors.append(f"Empty {name} in row {line} ({key or 'NO_ID'})")
        for field in ("Where_Canonical_Source", "Guide"):
            value = (row.get(field) or "").strip()
            if not value:
                continue
            rel = Path(value)
            # Canonical knowledge links are repo-relative, not source machine
            # absolute private paths or a way to traverse outside repository.
            if rel.is_absolute() or ".." in rel.parts or "\\" in value or ":" in value or "\0" in value:
                errors.append(f"Unsafe {field} path at line {line}: {value}")
                continue
            target = root / rel
            try:
                inside_root = target.resolve().is_relative_to(root)
            except (OSError, RuntimeError):
                inside_root = False
            if not inside_root:
                errors.append(f"Unsafe {field} path at line {line}: {value}")
                continue
            sources.add(target)
            if not target.is_file():
                missing_paths.append(dict(id=key, field=field, path=value))
                errors.append(f"Missing referenced {field} at row {line}: {value}")
    report = dict(
        status="PASS_NAVIGATION_ONLY" if not errors else "INVALID",
        cards=len(rows), distinct_ids=len(seen), missing_paths=missing_paths,
        errors=errors, limitations=(
            "A card with correct links is not code-semantic review, "
            "material calibration, native OpenSees convergence or NBC acceptance."
        ),
    )
    return report, sorted(sources)


def main(argv=None):
    """Command-line audit with optional local JSON report.

    [REF KNOWLEDGE_BASE/README.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Optional local summary path; never required for audit.")
    args = parser.parse_args(argv)
    result, sources = _audit(args.root.resolve())
    if args.json_out is not None:
        destination = args.json_out.expanduser()
        try:
            refuse_source_overwrite(destination, sources)
            atomic_json(destination, result)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(f"Cannot write knowledge-map JSON report: {exc}")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS_NAVIGATION_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
