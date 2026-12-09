"""Audit the V135 design-check archive and publish a source-only diagnostics case.

[REF docs/source/tools/audit_v135_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from io import BytesIO
import json
import math
from pathlib import Path, PureWindowsPath
import re
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.worked_example_archive_io import (
    CATALOG, MANIFEST, archive_inventory_with_workbooks, publish_archive, read_csv_rows,
    release_entries, verified_artifact, verified_bytes, verify_csv_rows,
)

ARCHIVE = 'Worked_Example_V135'
CASE = 'WORKED_EXAMPLE_V135_ARCHIVE'
REPORT = 'V135_Worked_Example_Archive_Audit.json'
DESIGN_REPORT = 'Design_Check_Report_V135'
REFERENCE = 'Worked_Example_V134'
MRSM_FILE = 'MRSM_Results_V132.json'
TEMPLATES = (
    'Action_Basis_V135.csv', 'Deflection_Criteria_V135.csv',
    'Nonlinear_Performance_V135.csv', 'Section_Criteria_V135.csv',
)
CSV_TABLES = ('Combination coverage', 'Seismic drift', 'Section inventory', 'Open items')
EMPTY_TABLES = ('Project deflection', 'Section checks', 'Nonlinear performance', 'Combined actions',
                'Missing action basis')
EMPTY_WORKBOOK_CELL = 'NOT EVALUATED - no supplied/current results'
CATEGORIES = {'.log': '01_LOGS', '.json': '02_RESULTS', '.csv': '02_RESULTS', '.xlsx': '03_EXCEL', '.txt': '06_REVIEW'}


def _layout_path(relative):
    if relative.name in TEMPLATES:
        return f'00_INPUT_SOURCE/Criteria_Templates/{relative.name}'
    return f'{CATEGORIES[relative.suffix]}/{relative.as_posix()}'


def _artifact(artifacts, filename):
    return artifacts[f'{ARCHIVE}/{filename}']


def _check_archived_status(saved, artifacts):
    digest = saved['model_sha256']
    if not re.fullmatch(r'[a-f0-9]{64}', digest) or saved['overall'] != 'INCOMPLETE':
        raise ValueError('Unexpected V135 report identity or archived completion status')
    log = verified_bytes(_artifact(artifacts, 'Design_Check_V135.log')).decode('utf-8').splitlines()
    expected = [
        saved['started'], f'Model SHA256: {digest}', saved['overall'],
        f'Elapsed including workbook: {saved["elapsed_s"]:.3f} s', f'Finished: {saved["finished"]}',
    ]
    if log != expected:
        raise ValueError('Archived V135 log disagrees with the JSON report')
    evidence = verified_bytes(_artifact(artifacts, 'Verification_Evidence.txt')).decode('utf-8')
    if evidence.strip() != 'Synthetic arithmetic verification only. Not a project capacity.':
        raise ValueError('Unexpected V135 arithmetic-verification note')


def _check_tables(tables, artifacts):
    if tables.keys() != set(CSV_TABLES) | set(EMPTY_TABLES):
        raise ValueError('Wrong archived V135 table set')
    for title in CSV_TABLES:
        filename = title.replace(' ', '_') + '.csv'
        verify_csv_rows(verified_bytes(_artifact(artifacts, filename)), tables[title])
    if (any(tables[title] for title in EMPTY_TABLES)
            or any(row['action_rows'] != 0 for row in tables['Combination coverage'])
            or any(row['checks_supplied'] != 0 for row in tables['Section inventory'])
            or any(row['status'] != 'NOT EVALUATED' for title in CSV_TABLES if title != 'Seismic drift'
                   for row in tables[title])):
        raise ValueError('Unexpected evaluated capacity or combination rows in V135')
    empty = []
    for name in TEMPLATES:
        artifact = _artifact(artifacts, name)
        if read_csv_rows(verified_bytes(artifact), allow_empty=True):
            raise ValueError(f'Archived V135 template unexpectedly contains criteria: {name}')
        empty.append(artifact['layout_path'])
    return empty


def _check_drift(rows):
    entries = {entry['path']: entry for entry in release_entries(REFERENCE)}
    expected = {}
    for state in ('ULS', 'SLS'):
        path = f'{REFERENCE}/MRSM_{state}/{MRSM_FILE}'
        cases = json.loads(verified_bytes(verified_artifact(entries[path], path, '')))
        for case, saved in cases.items():
            for story in saved['stories']:
                expected[state, case, story['story_number']] = (saved['axis'], story['design_drift_ratio'])

    peaks = {}
    seen = set()
    for row in rows:
        state = row['limit_state']
        case = row['case']
        identity = (state, case, row['storey'])
        demand, limit, utilization = (row[key] for key in ('demand', 'limit', 'utilization'))
        origin = PureWindowsPath(row['file']).parts[-2:]
        if (identity in seen or expected.get(identity) != (row['axis'], demand)
                or origin != (f'MRSM_{state}', MRSM_FILE) or row['edge'] != 'CQC design drift'
                or not all(math.isfinite(value) for value in (demand, limit, utilization))
                or not 0 <= demand <= limit or limit <= 0
                or not math.isclose(demand / limit, utilization, rel_tol=1e-12)
                or row['status'] != 'PASS'):
            raise ValueError(f'Archived drift disagrees with its stored numerical reference: {state}/{case}')
        seen.add(identity)
        peaks[state] = max(peaks.get(state, 0), utilization)
    if seen != expected.keys():
        raise ValueError('Incomplete archived V135 drift reference coverage')
    return dict(scope='SAVED_CQC_DRIFT_SCREEN_ONLY', comparison_archive=REFERENCE,
                matching_reference_rows=len(seen), max_utilization_by_state=peaks, model_identity='NOT_VERIFIED')


def _workbook_value_matches(saved, cell):
    if type(saved) is float and type(cell) in (int, float):
        return math.isclose(saved, cell, rel_tol=1e-13)
    return saved == cell or (saved == '' and cell is None)


def _check_workbook(saved, artifact):
    tables = saved['tables']
    workbook = load_workbook(BytesIO(verified_bytes(artifact)), read_only=True)
    try:
        if set(workbook.sheetnames) != (set(tables) | {'Basis and timing'}):
            raise ValueError('Archived V135 workbook sheet set disagrees with JSON')
        for title, rows in tables.items():
            values = iter(workbook[title].values)
            if not rows:
                if list(values) != [(EMPTY_WORKBOOK_CELL,)]:
                    raise ValueError(f'Archived empty workbook sheet contains unexpected values: {title}')
                continue
            fields = next(values)
            if tuple(rows[0]) != fields:
                raise ValueError(f'Archived workbook headings disagree with report: {title}')
            for saved_row, cells in zip(rows, values, strict=True):
                if not all(_workbook_value_matches(saved_row[key], cell) for key, cell in zip(fields, cells, strict=True)):
                    raise ValueError(f'Archived workbook rows disagree with report: {title}')
        basis = dict(workbook['Basis and timing'].values)
        if (basis['Source'] not in saved['sources'] or basis['Model SHA256'] != saved['model_sha256']
                or basis['Started'] != saved['started'] or basis['Scope'] != saved['scope']
                or not 0 <= basis['Elapsed before workbook (s)'] <= saved['elapsed_s']):
            raise ValueError('Archived workbook basis and timing disagree with the report')
        return dict(path=artifact['layout_path'], checked_sheets=len(workbook.sheetnames),
                    empty_result_sheets=len(EMPTY_TABLES))
    finally:
        workbook.close()


def audit_archive():
    """Build the V135 historical evidence index. [REF docs/source/tools/audit_v135_worked_example_archive.py.md]"""
    artifacts, _ = archive_inventory_with_workbooks(ARCHIVE, _layout_path)
    saved = json.loads(verified_bytes(_artifact(artifacts, DESIGN_REPORT + '.json')))
    _check_archived_status(saved, artifacts)
    tables = saved['tables']
    empty_templates = _check_tables(tables, artifacts)
    return dict(
        schema='V135_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_DESIGN_CHECK_SCREEN_ONLY',
        engineering_acceptance='NOT_VERIFIED', archived_overall=saved['overall'],
        archived_model_label_sha256=saved['model_sha256'], publication='INDEX_ONLY',
        release_manifest=MANIFEST, workbook_catalog=CATALOG,
        artifact_count=len(artifacts),
        release_matches=dict(Counter(item['release_match'] for item in artifacts.values())),
        artifacts=list(artifacts.values()), empty_criteria_templates=empty_templates,
        verification_note_scope='SYNTHETIC_ARITHMETIC_ONLY',
        tables={title: dict(rows=len(rows), statuses=dict(Counter(row['status'] for row in rows)))
                for title, rows in tables.items()},
        open_items=[row['check'] for row in tables['Open items']],
        drift=_check_drift(tables['Seismic drift']),
        workbook=_check_workbook(saved, _artifact(artifacts, DESIGN_REPORT + '.xlsx')),
    )


def main(argv=None):
    """Run the V135 archive audit. [REF docs/source/tools/audit_v135_worked_example_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics case')
    parser.add_argument('--copy-artifacts', action='store_true', help='Copy verified archived artifacts')
    args = parser.parse_args(argv)
    if args.copy_artifacts and args.output_root is None:
        parser.error('--copy-artifacts requires --output-root')
    try:
        report = audit_archive()
        if args.output_root is None:
            print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
        else:
            print(publish_archive(args.output_root, report, case=CASE, report_name=REPORT,
                                  archive_roots=(ARCHIVE, f'excel/historical/{ARCHIVE}'),
                                  copy_artifacts=args.copy_artifacts))
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.exit(1, f'V135 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
