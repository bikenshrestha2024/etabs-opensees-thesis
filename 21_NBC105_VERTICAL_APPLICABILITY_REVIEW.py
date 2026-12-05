"""NBC 105:2025 §4.3 applicability report; no native analysis or approval.

Workflow ID: nbc105_vertical_applicability_review
[REF docs/programs/33_NBC105_XY_YX_VERTICAL_AND_SCALE_GUIDE.md] Launcher usage and engineering scope.
"""
import argparse
import hashlib
import json
from pathlib import Path

from components.inputs.output_contract import atomic_json, refuse_source_overwrite
from components.nonlinear_time_history.nbc105_horizontal_input import vertical_acceleration_review


def _unique_keys(pairs):
    """Reject ambiguous feature declarations instead of taking the last key."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate vertical feature JSON key: " + repr(key))
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Nonfinite vertical feature JSON constant: " + value)


def main(argv=None):
    """Read one exact questionnaire snapshot and publish a derived report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("features_json", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--Z", type=float, default=None,
                        help="Optional declared zoning factor for Eq. 4.3(1); not site approval")
    args = parser.parse_args(argv)
    source = args.features_json.expanduser()
    destination = args.output.expanduser()
    refuse_source_overwrite(destination, (source,))
    raw = source.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_keys,
                      parse_constant=_reject_constant)
    report = vertical_acceleration_review(data, zoning_z=args.Z)
    report["feature_input_sha256"] = hashlib.sha256(raw).hexdigest()
    # Protect aliases before publishing; the shared writer also rejects linked
    # output targets. This is not a concurrent filesystem transaction.
    refuse_source_overwrite(destination, (source,))
    atomic_json(destination, report)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["status"] == "NO_CLAUSE_4_3_TRIGGER_DECLARED_REVIEW_REQUIRED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
