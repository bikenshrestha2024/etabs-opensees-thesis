"""Validate locally produced Studio benchmark evidence without editing a thesis model.

PUBLICATION WARNING: input JSON can contain absolute paths or model-specific data.
Write sanitized summary only; keep all source files private and case-owned.
Reference: tools/verification_studio/THESIS_VALIDATION_MATRIX.md
"""
from __future__ import annotations
import argparse
import json
import math
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
from components.inputs.output_contract import atomic_json, refuse_source_overwrite
from components.inputs.output_layout import existing_export_root

EXPECTED = {f"B{i:02d}": (4, 11, 2, 3, 3, 15, 3, 3, 3, 2, 2, 7)[i - 1]
            for i in range(1, 13)}
NATIVE_STATUS = "NATIVE_OPENSEES_BENCHMARK_PASS"
ANALYTICAL_STATUS = "ANALYTICAL_ONLY_PASS"
UNVERIFIED = "NOT_VERIFIED"
SUMMARY_SCHEMA = "thesis-studio-independent-benchmarks-v1"
SUMMARY_NAME = "B01_B12_COMPONENT_EVIDENCE_SUMMARY.json"
CASE_FILENAMES = tuple(f"{case}.json" for case in EXPECTED)
STUDIO_REPORT_FILENAMES = ("manifest.json", "results.json", "metrics.csv", "report.html")
VERSION_TOKEN = re.compile(r"[0-9][A-Za-z0-9._+-]{0,63}")


def _case_directory(selected):
    folder = require_unlinked_export_path(selected).resolve()
    if not folder.is_dir():
        raise NotADirectoryError("Select an existing Studio run or cases directory")
    cases = folder / "cases"
    if is_linked_path(cases):
        raise ValueError("Refusing linked Studio cases directory")
    if cases.is_dir():
        if not any(is_linked_path(folder / name) or (folder / name).exists()
                   for name in CASE_FILENAMES):
            return cases
        if any(is_linked_path(cases / name) or (cases / name).exists()
               for name in CASE_FILENAMES):
            raise ValueError("Select one cases directory. Studio case files exist at both levels.")
    return folder


def _version_token(value, label):
    if not isinstance(value, str) or VERSION_TOKEN.fullmatch(value) is None:
        raise ValueError(f"invalid {label} version")
    return value


def _finite_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}: numeric value required")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{label}: finite value required")
    return result


def validate_directory(folder):
    """Fail closed on absent cases, mixed code fingerprints and false PASS claims.

    [REF docs/source/tools/verification_studio/import_verified_runs.py.md]
    This gate validates the provided report data and its internal consistency;
    it does NOT rerun OpenSees or establish a CSI/ETABS model match.
    """
    return _validate_cases(_case_directory(folder))


def _validate_cases(folder):
    results = []
    issues = []
    code_hashes = set()
    versions = set()
    solver_versions = set()
    metric_total = 0
    for case, count in EXPECTED.items():
        path = folder / (case + ".json")
        if is_linked_path(path):
            issues.append(f"{case}: LINKED_RESULT_REFUSED")
            continue
        if not path.is_file():
            issues.append(f"{case}: MISSING_RESULT")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict) or data.get("case_id") != case:
                raise ValueError("case identity mismatch")
            expected_status = "ANALYTICAL_PASS" if case == "B12" else "PASS"
            if data.get("status") != expected_status:
                raise ValueError(f"status mismatch, expected {expected_status}")
            expected_solver = "NONE_ANALYTICAL_ONLY" if case == "B12" else "OpenSeesPy"
            if data.get("solver") != expected_solver:
                raise ValueError("solver identity incompatible with case type")
            if data.get("etabs_native_equivalence") != UNVERIFIED:
                raise ValueError("unsubstantiated ETABS equivalence assertion")
            metrics = data.get("metrics")
            if not isinstance(metrics, list) or len(metrics) != count:
                raise ValueError(f"expected {count} recorded metrics")
            tolerance = _finite_number(data.get("tolerance_relative"), "relative tolerance")
            if not 0 < tolerance < 1:
                raise ValueError("relative tolerance out of range")
            for index, metric in enumerate(metrics, 1):
                if not isinstance(metric, dict) or metric.get("passed") is not True:
                    raise ValueError(f"metric {index}: not passed")
                actual = _finite_number(metric.get("actual"), "actual")
                expected = _finite_number(metric.get("expected"), "expected")
                allowed = max(1e-7, tolerance * abs(expected))
                if abs(actual - expected) > allowed + 1e-10 * allowed:
                    raise ValueError(f"metric {index}: result exceeds stated tolerance")
            fingerprints = data.get("source_sha256")
            if not isinstance(fingerprints, dict) or len(fingerprints) != 1:
                raise ValueError("exactly one self-contained source fingerprint required")
            digest = fingerprints.get("ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py")
            if not isinstance(digest, str) or len(digest) != 64 or any(
                c not in "0123456789abcdefABCDEF" for c in digest
            ):
                raise ValueError("invalid source SHA256")
            version = _version_token(data.get("software_version"), "Studio")
            if case != "B12":
                solver_versions.add(_version_token(data.get("solver_version"), "OpenSeesPy"))
            versions.add(version)
            code_hashes.add(digest.lower())
            metric_total += len(metrics)
            results.append({"case_id": case, "status": NATIVE_STATUS if case != "B12"
                            else ANALYTICAL_STATUS, "metrics_passed": len(metrics)})
        except OSError:
            issues.append(f"{case}: UNREADABLE_RESULT")
        except (UnicodeError, json.JSONDecodeError):
            issues.append(f"{case}: INVALID_RESULT_JSON")
        except OverflowError:
            issues.append(f"{case}: numeric value exceeds the finite range")
        except (ValueError, KeyError, TypeError) as exc:
            issues.append(f"{case}: {exc}")
    if len(versions) != 1:
        issues.append("MIXED_OR_MISSING_STUDIO_VERSIONS")
    if len(code_hashes) != 1:
        issues.append("MIXED_OR_MISSING_STUDIO_SOURCE_HASHES")
    if len(solver_versions) != 1 or "unavailable" in solver_versions:
        issues.append("MIXED_OR_UNKNOWN_NATIVE_SOLVER_VERSION")
    # A symmetric 6x6 m component patch can conserve load with nonconverged
    # deflection; do not infer the thesis MESH_04/08/16 result has converged.
    return {
        "schema": SUMMARY_SCHEMA,
        "status": "EVIDENCE_CONSISTENT" if not issues else "EVIDENCE_REJECTED",
        "native_component_cases_passed": len([r for r in results if r["status"] == NATIVE_STATUS]),
        "analytical_only_cases_passed": len([r for r in results if r["status"] == ANALYTICAL_STATUS]),
        "metrics_passed": metric_total,
        "studio_version": sorted(versions)[0] if len(versions) == 1 else None,
        "studio_source_sha256": sorted(code_hashes)[0] if len(code_hashes) == 1 else None,
        "openseespy_version": sorted(solver_versions)[0] if len(solver_versions) == 1 else None,
        "cases": results,
        "issues": issues,
        "thesis_model_equivalence": UNVERIFIED,
        "thesis_32_support_reaction_equivalence": UNVERIFIED,
        "thesis_mesh_convergence": UNVERIFIED,
        "thesis_full_record_nltha": UNVERIFIED,
        "note": "Independent component benchmark consistency only. Not native ETABS reproduction or model acceptance."
    }


def _summary_target(destination, case_folder):
    target = require_unlinked_export_path(destination)
    run = case_folder.parent if case_folder.name.casefold() == "cases" else case_folder
    sources = [case_folder / name for name in CASE_FILENAMES]
    sources.extend(run / name for name in STUDIO_REPORT_FILENAMES)
    refuse_source_overwrite(target, sources)
    if target.exists():
        try:
            previous = json.loads(target.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise ValueError("Existing destination is not a Studio evidence summary") from exc
        if not isinstance(previous, dict) or previous.get("schema") != SUMMARY_SCHEMA:
            raise ValueError("Existing destination is not a Studio evidence summary")
    return target


def main(argv=None):
    """Publish one private consistency summary. [REF docs/source/tools/verification_studio/import_verified_runs.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True,
                        help="Private Studio run folder or its cases subfolder")
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--project", help="Existing export root or a folder within an analysis stage")
    destination.add_argument("--out", help="Explicit private JSON summary filename")
    args = parser.parse_args(argv)
    try:
        case_folder = _case_directory(args.results)
        output = args.out
        if args.project is not None:
            if not args.project.strip():
                raise ValueError("Select an existing project export")
            output = (existing_export_root(args.project) / "REVIEW_MAIN" /
                      "VERIFICATION_STUDIO" / SUMMARY_NAME)
        target = _summary_target(output, case_folder)
        report = _validate_cases(case_folder)
        require_unlinked_export_path(target)
        atomic_json(target, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{report['status']}: native={report['native_component_cases_passed']} "
          f"analytical={report['analytical_only_cases_passed']} "
          f"metrics={report['metrics_passed']}")
    return 0 if report["status"] == "EVIDENCE_CONSISTENT" else 2


if __name__ == "__main__":
    raise SystemExit(main())
