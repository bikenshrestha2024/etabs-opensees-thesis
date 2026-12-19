"""Completion report and saved-artifact checks for the Steel02 coupon workflow."""

import csv
import hashlib
import io
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.shared.file_hashing import sha256_file

RESULT_SCHEMA = 'steel02_calibration_result_v1'
REPORT_NAME = 'Steel02_Calibrated_Coupon.json'
COMPARISON_NAME = 'Steel02_Comparison.csv'
ARTIFACT_NAMES = (
    COMPARISON_NAME,
    'Steel02_Experimental_Fit.png',
    'protocol.csv',
    'Steel02_Application_Card.json',
    'Native_Curve_Export/cyclic.csv',
    'Native_Curve_Export/cyclic.png',
    'Native_Curve_Export/Material_Curve_V151.xlsx',
    'Native_Curve_Export/card.json',
)


def _artifact_path(folder, name):
    """Require a regular file at an expected path. [REF docs/source/components/validation/steel_calibration_results.py.md]"""
    path = require_unlinked_export_path(folder / name)
    if not path.is_file():
        raise FileNotFoundError(f'Missing calibration artifact: {name}')
    return path


def calibration_artifact_hashes(folder):
    """Hash all required output companions. [REF docs/source/components/validation/steel_calibration_results.py.md]"""
    folder = Path(folder)
    return {name: sha256_file(_artifact_path(folder, name)) for name in ARTIFACT_NAMES}


def read_calibration_results(folder):
    """Check the completion report and exact CSV snapshot before plotting.

    [REF docs/source/components/validation/steel_calibration_results.py.md]
    Historical reports without a schema or hash map retain their existing
    numerical checks. Versioned reports must declare all required hashes.
    """
    folder = Path(folder).expanduser().absolute()
    report = json.loads(_artifact_path(folder, REPORT_NAME).read_bytes())
    if not isinstance(report, dict):
        raise ValueError('The calibration report must be a JSON object')

    raw = _artifact_path(folder, COMPARISON_NAME).read_bytes()
    if 'schema' in report or 'artifact_sha256' in report:
        if report.get('schema', RESULT_SCHEMA) != RESULT_SCHEMA:
            raise ValueError('Unsupported Steel02 calibration result schema')
        expected = report.get('artifact_sha256')
        if not isinstance(expected, dict) or set(expected) != set(ARTIFACT_NAMES):
            raise ValueError('Incomplete calibration artifact hash map')
        for name in ARTIFACT_NAMES:
            actual = (hashlib.sha256(raw).hexdigest() if name == COMPARISON_NAME
                      else sha256_file(_artifact_path(folder, name)))
            if actual != expected[name]:
                raise ValueError(f'Calibration artifact SHA-256 mismatch: {name}')

    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
    strain = [float(row['strain']) for row in rows]
    measured = [float(row['measured_MPa']) for row in rows]
    predicted = [float(row['predicted_MPa']) for row in rows]
    split = report['training_samples']
    if (len(rows) != 342 or split != 256 or report['withheld_samples'] != 86
            or not report['optimizer']['success']
            or not all(math.isfinite(value) for value in strain + measured + predicted)
            or any(int(row['step']) != index
                   or row['subset'] != ('training' if index < split else 'withheld_tail')
                   for index, row in enumerate(rows))):
        raise ValueError('Incomplete, nonfinite or inconsistent calibration results')
    return report, strain, measured, predicted
