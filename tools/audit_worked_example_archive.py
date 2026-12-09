"""Verify the saved V132 worked example and index or copy its historical evidence.

[REF docs/source/tools/audit_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.worked_example_archive_io import (
    MANIFEST, archive_inventory, processing_records as _processing_records,
    publish_archive, read_json as _read_json, release_entries, release_hash as _release_hash,
    sha256_file, verified_bytes as _verified_bytes,
)

ARCHIVE = 'Worked_Example_V132'
CATALOG = 'excel/WORKBOOK_CATALOG.json'
WORKBOOK_ROOT = f'excel/historical/{ARCHIVE}'
REPORT = 'Worked_Example_Archive_Audit.json'
CASE = 'WORKED_EXAMPLE_V132_ARCHIVE'
SYNTHETIC = 'SYNTHETIC_PIPELINE_ONLY'
SYNTHETIC_REPORT = f'{SYNTHETIC}_Summary.json'
ESM = 'ULS_ESM_Comparison'
CATEGORIES = {
    '.py': '00_INPUT_SOURCE', '.log': '01_LOGS', '.jsonl': '01_LOGS',
    '.json': '02_RESULTS', '.csv': '02_RESULTS', '.xlsx': '03_EXCEL', '.png': '04_FIGURES',
}
ECCENTRICITY = {'E0': 0, 'Eplus': 1, 'Eminus': -1}


def _layout_path(relative):
    filename = relative.name
    if filename == SYNTHETIC_REPORT:
        return f'02_RESULTS/{SYNTHETIC}/{filename}'
    if filename.endswith('.processing.json') or filename in {'ORIGIN_V132.json', 'V132_GUI_Autofill_Check.json'}:
        category = '06_REVIEW'
    elif relative.parts[0] == ESM and relative.suffix in {'.csv', '.json'}:
        category = '05_COMPARISONS'
    else:
        category = CATEGORIES[relative.suffix]
    return f'{category}/{relative.as_posix()}'


def _inventory():
    entries = release_entries(ARCHIVE)
    catalog = [entry for entry in _read_json(CATALOG)['workbooks']
               if (entry['legacy_path'] or '').startswith(f'{ARCHIVE}/')]
    workbooks = {entry['legacy_path']: entry for entry in catalog}
    paths = {entry['path'] for entry in entries}
    if len(catalog) != len(workbooks) or set(workbooks) != {path for path in paths if path.endswith('.xlsx')}:
        raise ValueError('V132 workbook catalog and release paths disagree')

    workbook_sources = {}
    for path, entry in workbooks.items():
        relative = PurePosixPath(path).relative_to(ARCHIVE)
        source = f'{WORKBOOK_ROOT}/{relative.as_posix()}'
        if entry['path'] != source:
            raise ValueError(f'Unexpected workbook catalog location: {path}')
        workbook_sources[path] = source
    artifacts = archive_inventory(ARCHIVE, entries, _layout_path, workbook_sources)
    for path, entry in workbooks.items():
        artifact = artifacts[path]
        if (artifact['bytes'], artifact['sha256']) != (entry['bytes'], entry['sha256']):
            raise ValueError(f'Workbook does not match {CATALOG}: {artifact["source"]}')
    return artifacts, workbooks


def _workbook_sheets(workbooks, artifacts):
    inventory = []
    for path in workbooks:
        artifact = artifacts[path]
        workbook = load_workbook(BytesIO(_verified_bytes(artifact)), read_only=True)
        try:
            sheets = [dict(name=sheet.title, rows=sheet.max_row, columns=sheet.max_column)
                      for sheet in workbook.worksheets]
        finally:
            workbook.close()
        inventory.append(dict(path=artifact['layout_path'], sheets=sheets))
    return inventory


def _saved_analyses(artifacts):
    modal, mrsm = {}, {}
    expected_cases = {f'{axis}_{label}': (axis, sign) for axis in ('X', 'Y')
                      for label, sign in ECCENTRICITY.items()}
    for state in ('ULS', 'SLS'):
        saved = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/Modal_{state}/NBC105_Modal_V111.json']))
        origin = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/Modal_{state}/ORIGIN_V132.json']))
        modes = saved['returned_modes']
        ux, uy = (saved[f'cumulative_{axis}_percent'] for axis in ('UX', 'UY'))
        if (saved['limit_state'] != state or origin['limit_state'] != state
                or not len(saved['rows']) == modes == saved['requested_modes'] > 0
                or not all(math.isfinite(value) and 0 <= value <= 100 for value in (ux, uy))):
            raise ValueError(f'Inconsistent archived {state} modal evidence')
        modal[state] = dict(modes=modes, cumulative_UX_percent=ux, cumulative_UY_percent=uy,
                            modes_at_or_above_33_Hz=saved['modes_at_or_above_33_Hz'],
                            archived_modal_numeric_sha256=saved['modal_numeric_sha256'])

        cases = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/MRSM_{state}/MRSM_Results_V132.json']))
        if cases.keys() != expected_cases.keys():
            raise ValueError(f'Incomplete archived {state} MRSM case set')
        mrsm[state] = {}
        for case, (axis, sign) in expected_cases.items():
            saved = cases[case]
            stories = [row['story_number'] for row in saved['stories']]
            shears = [saved[key] for key in ('unscaled_modal_base_shear_kN', 'reference_ESM_base_shear_kN',
                                             'scaled_modal_base_shear_kN', 'force_scale')]
            if ((saved['limit_state'], saved['axis'], saved['accidental_eccentricity_sign']) != (state, axis, sign)
                    or not len(saved['modal_rows']) == len(saved['modal_base_shears_kN']) == modes
                    or sorted(stories) != list(range(1, 26))
                    or not all(math.isfinite(value) and value > 0 for value in shears)
                    or not math.isclose(shears[0] * shears[3], shears[2], rel_tol=1e-10)):
                raise ValueError(f'Inconsistent archived {state} MRSM case: {case}')
            mrsm[state][case] = dict(stories=len(stories), unscaled_modal_base_shear_kN=shears[0],
                                     reference_ESM_base_shear_kN=shears[1], scaled_modal_base_shear_kN=shears[2],
                                     force_scale=shears[3])
    return modal, mrsm


def _ancillary_evidence(artifacts):
    gravity = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/Gravity_Storey_Load_Breakdown_V131.json']))
    total, assembled, error = (gravity[key] for key in ('total_applied_kN', 'assembled_total_kN',
                                                       'reconciliation_error_kN'))
    rows = gravity['rows']
    if (not math.isclose(math.fsum(row['applied_total_kN'] for row in rows), total, abs_tol=1e-6, rel_tol=0)
            or not math.isclose(total - assembled, error, abs_tol=1e-6, rel_tol=0)):
        raise ValueError('Archived applied gravity load ledger does not reconcile')
    log = _verified_bytes(artifacts[f'{ARCHIVE}/{ESM}/NBC105_ESM_OpenSees_Run_ULS_X+_E0.log']).decode('utf-8')
    esm = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/{ESM}/NBC105_ESM_OpenSees_Response_ULS_X+_E0.json']))
    if (sorted(row['story_number'] for row in esm) != list(range(1, 26))
            or {row['response_case'] for row in esm} != {'ULS_X+_E0'}
            or 'ESM REMARK: ULS ESM is not permitted by the supplied data under §3.2.1' not in log):
        raise ValueError('Inconsistent archived ESM comparison or missing applicability warning')

    synthetic = json.loads(_verified_bytes(artifacts[f'{ARCHIVE}/{SYNTHETIC_REPORT}']))
    motions = synthetic['records']
    if (synthetic['preliminary_selection'] is not True or synthetic['record_pairs'] != 1
            or not synthetic['motion_case_count'] == len(motions) == 2
            or {record['pair_id'] for record in motions} != {SYNTHETIC}
            or {record['orientation'] for record in motions} != {'XY', 'YX'}):
        raise ValueError('Synthetic time-history output does not identify the expected setup check')
    histories = {PureWindowsPath(record['history_csv']).name for record in motions}
    return (
        dict(scope='APPLIED_LOAD_BY_LEVEL', rows=len(rows), applied_kN=total,
             assembled_kN=assembled, saved_reconciliation_error_kN=error),
        dict(scope='HISTORICAL_REFERENCE_COMPARISON_ONLY', response_case='ULS_X+_E0',
             stories=len(esm), permitted_by_saved_log=False),
        dict(scope='PRELIMINARY_SYNTHETIC_SETUP_ONLY', pair_id=SYNTHETIC, motion_cases=len(motions),
             orientations=['XY', 'YX'], history_files_in_archive=sorted(
                 histories & {PurePosixPath(path).name for path in artifacts}),
             record_metadata_note='Use the individual motion records for this archive. '
                                  'The generic SeismoMatch description does not identify the synthetic motions.'),
    )


def _audit():
    artifacts, workbooks = _inventory()
    records = _processing_records(artifacts)
    modal, mrsm = _saved_analyses(artifacts)
    gravity, esm, synthetic = _ancillary_evidence(artifacts)
    warnings = [record['sidecar'] for record in records if record['size_match'] == 'MISMATCH']
    return dict(
        schema='WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_EVIDENCE_ONLY',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY', release_manifest=MANIFEST,
        artifact_count=len(artifacts), release_matches=dict(Counter(
            artifact['release_match'] for artifact in artifacts.values())),
        artifacts=list(artifacts.values()), processing_records=records, processing_size_warnings=warnings,
        workbooks=_workbook_sheets(workbooks, artifacts), modal=modal, mrsm=mrsm,
        gravity=gravity, esm_comparison=esm, synthetic_setup=synthetic,
    )


def _publish(output_root, report, *, copy_artifacts):
    return publish_archive(output_root, report, case=CASE, report_name=REPORT,
                           archive_roots=(ARCHIVE, WORKBOOK_ROOT), copy_artifacts=copy_artifacts)


def main(argv=None):
    """Audit the historical V132 archive. [REF docs/source/tools/audit_worked_example_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    parser.add_argument('--copy-artifacts', action='store_true', help='Include byte copies of all archived artifacts')
    args = parser.parse_args(argv)
    if args.copy_artifacts and args.output_root is None:
        parser.error('--copy-artifacts requires --output-root')
    try:
        report = _audit()
        if args.output_root is None:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            print(_publish(args.output_root, report, copy_artifacts=args.copy_artifacts))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f'V132 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
