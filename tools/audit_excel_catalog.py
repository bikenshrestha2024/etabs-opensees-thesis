"""Verify the published Excel catalog and optionally publish a local audit run.

[REF docs/source/tools/audit_excel_catalog.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.lfs_workbook_recovery import LFS_MAGIC
from components.inputs.output_contract import (
    atomic_json, create_case_run, record_case_status, stage_new_report_bundle, style_workbook,
)
from tools.audit_output_storage import inspect_excel_container, scan_output

WORKBOOK_EXTENSIONS = {".xlsx", ".xlsm", ".xls", ".xlsb"}
SHA256 = re.compile(r"[a-f0-9]{64}")


def _read_catalog(folder):
    path = require_unlinked_export_path(folder / "WORKBOOK_CATALOG.json")
    document = json.loads(path.read_bytes())
    if not isinstance(document, dict) or document.get("schema") != "workbook-catalog-v1":
        raise ValueError("Expected workbook-catalog-v1")
    entries = document.get("workbooks")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Workbook catalog requires at least one entry")

    indexed, seen = {}, set()
    for entry in entries:
        name = entry["path"]
        parts = name.split("/")
        if (len(parts) < 3 or parts[0] != "excel" or parts[1] not in {"source", "historical", "verification"}
                or any(part in {"", ".", ".."} for part in parts) or "\\" in name or ":" in name
                or PurePosixPath(name).suffix.lower() not in WORKBOOK_EXTENSIONS):
            raise ValueError(f"Invalid workbook catalog path: {name}")
        if name.casefold() in seen:
            raise ValueError(f"Duplicate workbook catalog path: {name}")
        if not SHA256.fullmatch(entry["sha256"]) or type(entry["bytes"]) is not int or entry["bytes"] <= 0:
            raise ValueError(f"Invalid workbook catalog identity: {name}")
        seen.add(name.casefold())
        indexed[name] = entry
    return indexed


def _check_payload(path, row, *, validate_files):
    """Check the actual bytes and optional workbook structure through one open file."""
    path = require_unlinked_export_path(path)
    if not path.is_file():
        return "WORKBOOK_MISSING"
    with path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        prefix = stream.read(1024)
        if prefix.startswith(LFS_MAGIC):
            expected = [LFS_MAGIC, f"oid sha256:{row['sha256']}".encode(), f"size {row['bytes']}".encode()]
            if size > len(prefix) or prefix.splitlines() != expected:
                return "LFS_POINTER_MISMATCH"
            row["status"] = "LFS_POINTER_ONLY"
            return None
        if size != row["bytes"]:
            return "PAYLOAD_SIZE_MISMATCH"
        stream.seek(0)
        if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
            return "PAYLOAD_SHA256_MISMATCH"
        row["status"] = "SHA256_VERIFIED"
        if validate_files and path.suffix.lower() in {".xlsx", ".xlsm"}:
            stream.seek(0)
            row["excel_formula_inventory"] = inspect_excel_container(stream)
    return None


def audit_catalog(repo, *, validate_files=False):
    """Compare the published catalog and source registry with the local workbook evidence.

    [REF docs/source/tools/audit_excel_catalog.py.md]
    """
    root = require_unlinked_export_path(repo).resolve(strict=True)
    folder = root / "excel"
    indexed = _read_catalog(folder)
    issues = []
    registry_path = require_unlinked_export_path(folder / "SOURCE_REGISTRY.json")
    registry = json.loads(registry_path.read_bytes())
    if (not isinstance(registry, dict) or registry.get("schema") != "project-sources-v1"
            or not SHA256.fullmatch(str(registry.get("source_edb_sha256", "")))
            or not isinstance(registry.get("sources"), dict) or not registry["sources"]):
        raise ValueError("Expected a source registry with an EDB hash and registered roles")
    for role, source in sorted(registry["sources"].items()):
        name = f"excel/{source['path']}"
        if not name.startswith("excel/source/") or indexed.get(name, {}).get("sha256") != source["sha256"]:
            issues.append(dict(path=name, code="REGISTRY_CATALOG_MISMATCH", detail=role))

    disk = scan_output(folder, hash_duplicates=False, include_entries=True)
    present = {f"excel/{row['relative_path']}" for row in disk["files"]
               if row["extension"] in WORKBOOK_EXTENSIONS}
    issues.extend(dict(path=name, code="UNCATALOGUED_WORKBOOK") for name in sorted(present - indexed.keys()))
    issues.extend(dict(path=item["path"], code="INVENTORY_READ_ERROR", detail=item["error"])
                  for item in disk["scan_errors"])

    workbooks = []
    identities = defaultdict(list)
    for name, entry in sorted(indexed.items()):
        row = {key: entry[key] for key in ("path", "kind", "bytes", "sha256")}
        row["status"] = "CHECK_FAILED"
        identities[entry["sha256"]].append(name)
        try:
            code = _check_payload(root / name, row, validate_files=validate_files)
        except (OSError, ValueError, BadZipFile, RuntimeError, NotImplementedError, ParseError) as exc:
            code = "FORMAT_CHECK_FAILED" if row["status"] == "SHA256_VERIFIED" else "WORKBOOK_READ_ERROR"
            issues.append(dict(path=name, code=code, detail=str(exc)))
        else:
            if code:
                issues.append(dict(path=name, code=code))
        workbooks.append(row)

    counts = Counter(row["status"] for row in workbooks)
    summary = dict(catalogued=len(workbooks), verified_payloads=counts["SHA256_VERIFIED"],
                   lfs_pointer_only=counts["LFS_POINTER_ONLY"], issues=len(issues),
                   format_checked=sum("excel_formula_inventory" in row for row in workbooks))
    return dict(schema="THESIS_EXCEL_CATALOG_AUDIT_V1", engineering_acceptance="NOT_VERIFIED",
                format_checks_requested=validate_files, summary=summary, issues=issues, workbooks=workbooks,
                duplicate_catalog_identities=[dict(sha256=digest, paths=names)
                                              for digest, names in sorted(identities.items()) if len(names) > 1])


def _write_workbook(report, destination):
    from openpyxl import Workbook

    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    summary.append(["Check", "Count or status"])
    for key, value in report["summary"].items():
        summary.append([key.replace("_", " ").capitalize(), value])
    summary.append(["Engineering acceptance", report["engineering_acceptance"]])

    sheet = book.create_sheet("Workbooks")
    sheet.append(["Catalog path", "Kind", "Payload status", "Expected bytes", "Expected SHA-256",
                  "Formula cells", "Missing cached values", "Cached formula errors"])
    for row in report["workbooks"]:
        formula = row.get("excel_formula_inventory", {})
        sheet.append([row["path"], row["kind"], row["status"], row["bytes"], row["sha256"],
                      formula.get("formula_cells"), formula.get("missing_cached_formula_values"),
                      formula.get("cached_formula_errors")])

    issues = book.create_sheet("Issues")
    issues.append(["Path", "Issue", "Detail"])
    for issue in report["issues"]:
        issues.append([issue["path"], issue["code"], issue.get("detail")])
    style_workbook(book)
    book.save(destination)


def _publish(report, owner):
    run = create_case_run(owner, "SOFTWARE_DIAGNOSTICS", "EXCEL_CATALOG_AUDIT", state="SOURCE_ONLY")
    report["managed_run"] = str(run)
    name = "Workbook_Catalog_Audit"
    try:
        with stage_new_report_bundle(run / "02_RESULTS", (name + ".json",)) as (_, staged):
            atomic_json(staged / (name + ".json"), report)
            with stage_new_report_bundle(run / "03_EXCEL", (name + ".xlsx",)) as (_, workbook):
                _write_workbook(report, workbook / (name + ".xlsx"))
    except (OSError, ImportError, ValueError) as exc:
        record_case_status(run, "FAILED", message=str(exc))
        raise
    record_case_status(run, "PREFLIGHT_ONLY_NO_SOLVER_RUN", message="Workbook catalog audit published")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=ROOT, help="Checkout or download with an excel directory")
    parser.add_argument("--validate-files", action="store_true", help="Check XLSX/XLSM ZIP and saved formula caches")
    parser.add_argument("--output-root", type=Path, help="Publish JSON and Excel in an existing local export")
    args = parser.parse_args(argv)
    try:
        repo = require_unlinked_export_path(args.repo).resolve(strict=True)
        owner = None
        if args.output_root is not None:
            owner = require_unlinked_export_path(args.output_root).resolve()
            if not owner.is_dir():
                raise NotADirectoryError(f"Select an existing export root: {owner}")
            if owner.is_relative_to(repo / "excel"):
                raise ValueError("Select an export outside the audited excel directory")
        report = audit_catalog(repo, validate_files=args.validate_files)
        if owner is not None:
            _publish(report, owner)
    except (OSError, KeyError, TypeError, ValueError, ImportError) as exc:
        parser.exit(1, f"Excel catalog audit: {exc}\n")
    print(json.dumps(report, indent=2, allow_nan=False))
    if report["issues"]:
        return 1
    return 2 if report["summary"]["lfs_pointer_only"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
