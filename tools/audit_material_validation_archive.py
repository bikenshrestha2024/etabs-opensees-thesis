"""Check archived V150 diagnostics and optionally publish a managed evidence copy.

[REF docs/source/tools/audit_material_validation_archive.py.md]
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import re
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

ARCHIVE = 'Verification_V150'
NATIVE = f'{ARCHIVE}/Native'
REPORT = 'Validation_Report_V149.json'
WORKER = 'Walls/SFI_original/worker_result.json'
WALL_HISTORY = {'kolozvari2023': 'esfi_numerical_history.csv', 'lu2015': 'lu_numerical_history.csv'}
MATERIAL_HISTORY = {
    'Concrete01': ('Concrete01_monotonic.csv', 'Concrete01_cyclic.csv'),
    'Steel02': ('Steel02_cyclic.csv',),
    'FVD': ('FVD_linear_reference.csv', 'FVD_nonlinear.csv'),
    'BRB': ('BRB_cyclic.csv',),
}
NUMERICAL_CSV = tuple(
    name for files in MATERIAL_HISTORY.values() for name in files
) + ('FVD_linear_refined.csv',) + tuple(f'Walls/{name}' for name in WALL_HISTORY.values())
MATRIX = 'Walls/validation_matrix.csv'
ARTIFACTS = {
    f'{NATIVE}/{REPORT}': f'02_RESULTS/{REPORT}',
    f'{NATIVE}/Walls/wall_validation.json': '02_RESULTS/Walls/wall_validation.json',
    f'{NATIVE}/{WORKER}': f'02_RESULTS/{WORKER}',
    **{f'{NATIVE}/{name}': f'02_RESULTS/{name}' for name in (*NUMERICAL_CSV, MATRIX)},
    **{f'{NATIVE}/{name}.png': f'04_FIGURES/{name}.png' for name in MATERIAL_HISTORY},
    f'{NATIVE}/Walls/wall_diagnostics.png': '04_FIGURES/Walls/wall_diagnostics.png',
    f'{NATIVE}/Validation_V149.log': '01_LOGS/Validation_V149.log',
    f'{NATIVE}/Walls/SFI_original/native_process.log': '01_LOGS/SFI_original/native_process.log',
    f'{ARCHIVE}/Regression.log': '01_LOGS/Regression.log',
    f'{ARCHIVE}/README.md': '06_REVIEW/README.md',
    'CODE_REVIEW_V150.json': '06_REVIEW/CODE_REVIEW_V150.json',
}


def _csv_rows(data, name, *, numeric=True):
    reader = csv.reader(StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    headers = next(reader, [])
    if not headers or not all(headers) or len(set(headers)) != len(headers):
        raise ValueError(f'{name}: missing or duplicate headers')
    count = 0
    for count, row in enumerate(reader, start=1):
        if len(row) != len(headers):
            raise ValueError(f'{name}: invalid record length at row {count}')
        if numeric and not all(math.isfinite(float(value)) for value in row):
            raise ValueError(f'{name}: non-finite response at row {count}')
    if not count:
        raise ValueError(f'{name}: empty history')
    return count


def _audit():
    snapshots = {path: require_unlinked_export_path(ROOT / path).read_bytes() for path in ARTIFACTS}
    report_bytes = snapshots[f'{NATIVE}/{REPORT}']
    report = json.loads(report_bytes)
    walls = json.loads(snapshots[f'{NATIVE}/Walls/wall_validation.json'])
    worker = json.loads(snapshots[f'{NATIVE}/{WORKER}'])
    original_sfi = report['original_SFI_2021']
    if {key: value for key, value in original_sfi.items() if key != 'native_exit_code'} != worker:
        raise ValueError('Original SFI records disagree between the worker and the aggregate report')
    if report['walls'] != walls or snapshots[f'{NATIVE}/Validation_V149.log'] != report_bytes:
        raise ValueError('Duplicate archived validation reports disagree')
    if report['project_approved'] is not False or walls['project_design_approval'] is not False:
        raise ValueError('Expected archival diagnostic evidence with engineering approval unset')

    cases = report['cases']
    if set(cases) != set(MATERIAL_HISTORY) or any(
            cases[case]['files'] != list(files) for case, files in MATERIAL_HISTORY.items()):
        raise ValueError('Material report history references do not match the V150 archive')
    counts = {name: _csv_rows(snapshots[f'{NATIVE}/{name}'], name) for name in NUMERICAL_CSV}
    counts[MATRIX] = _csv_rows(snapshots[f'{NATIVE}/{MATRIX}'], MATRIX, numeric=False)
    for route, name in WALL_HISTORY.items():
        if counts[f'Walls/{name}'] != walls['routes'][route]['history_rows']:
            raise ValueError(f'{route}: saved history row count differs from the wall report')

    images = {}
    for source, payload in snapshots.items():
        if source.endswith('.png'):
            with Image.open(BytesIO(payload), formats=['PNG']) as image:
                image.verify()
                images[source.removeprefix(f'{NATIVE}/')] = list(image.size)
    summary = re.search(r'^Ran (\d+) tests in [^\r\n]+\r?\n\r?\nOK\s*$',
                        snapshots[f'{ARCHIVE}/Regression.log'].decode('utf-8-sig'), re.MULTILINE)
    if summary is None:
        raise ValueError('Expected a successful saved V150 regression summary')
    json.loads(snapshots['CODE_REVIEW_V150.json'])
    return {
        'schema': 'MATERIAL_VALIDATION_ARCHIVE_AUDIT_V1',
        'assessment': 'HISTORICAL_ARTIFACT_INTEGRITY_ONLY',
        'historical_regression_tests_passed': int(summary[1]),
        'native_diagnostic_status': 'FAILED_OR_PARTIAL' if original_sfi['status'] == 'FAILED' else 'NOT_ASSESSED',
        'material_cases': {name: case['status'] for name, case in cases.items()},
        'wall_routes': walls['routes'],
        'original_sfi': original_sfi,
        'validation_log_duplicates_report': True,
        'row_counts': counts,
        'figure_size_px': images,
        'engineering_acceptance': 'NOT_VERIFIED',
        'artifacts': [{
            'source': source, 'published_path': destination,
            'sha256': sha256(snapshots[source]).hexdigest(), 'bytes': len(snapshots[source]),
        } for source, destination in ARTIFACTS.items()],
    }, snapshots


def _publish(output_root, report, snapshots):
    owner = require_unlinked_export_path(output_root).resolve()
    if owner.is_relative_to(ROOT / ARCHIVE):
        raise ValueError(f'Choose an output owner outside {ARCHIVE}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'MATERIAL_VALIDATION_ARCHIVE', state='SOURCE_ONLY')
    try:
        for source, destination in ARTIFACTS.items():
            output = run / destination
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open('xb') as stream:
                stream.write(snapshots[source])
        atomic_json(run / '02_RESULTS' / 'Material_Validation_Archive_Audit.json', report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the historical validation audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message='Historical evidence copy. See the audit report.')
    return run


def main(argv=None):
    """Inspect V150 evidence. [REF docs/source/tools/audit_material_validation_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    args = parser.parse_args(argv)
    report, snapshots = _audit()
    if args.output_root is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_publish(args.output_root, report, snapshots))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        raise SystemExit(f'V150 archive audit failed: {exc}') from exc
