"""Audit the saved V134 response, workbook and preliminary linear evidence.

[REF docs/source/tools/audit_v134_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from io import BytesIO, StringIO
import json
import math
from pathlib import Path, PureWindowsPath
import sys

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.worked_example_archive_io import (
    CATALOG, MANIFEST, archive_inventory_with_workbooks, publish_archive, release_entries,
    verified_artifact, verified_bytes,
)

ARCHIVE = 'Worked_Example_V134'
CASE = 'WORKED_EXAMPLE_V134_ARCHIVE'
REPORT = 'V134_Worked_Example_Archive_Audit.json'
BASELINE = 'Worked_Example_V132'
MRSM_SUMMARY = 'MRSM_Results_V132.json'
COMPARISON = 'MRSM_Roundoff_Comparison_V134.json'
LINEAR_DIR = 'Completed_Linear_Run'
LINEAR_LAYOUT_DIR = 'Preliminary_Linear_Summary'
LINEAR_SUMMARY = 'NBC105_Linear_Time_History_Summary_V115.json'
LINEAR_INPUT = 'NBC105_Linear_Time_History_Input_Record_Audit_V115.csv'
STATES = ('ULS', 'SLS')
ECCENTRICITIES = {'E0': 0, 'Eplus': 1, 'Eminus': -1}
DOFS = ('Ux', 'Uy', 'Uz', 'Rx', 'Ry', 'Rz')
CATEGORIES = {'.log': '01_LOGS', '.xlsx': '03_EXCEL', '.png': '04_FIGURES', '.json': '02_RESULTS', '.csv': '02_RESULTS'}


def _layout_path(relative):
    if relative.name == COMPARISON:
        category = '05_COMPARISONS'
    elif relative.name in {'V134_GUI_Check.json', 'V134_Workbook_Check.json'}:
        category = '06_REVIEW'
    else:
        category = CATEGORIES[relative.suffix]
    if relative.parts[0] == LINEAR_DIR:
        return f'{category}/{LINEAR_LAYOUT_DIR}/{relative.name}'
    return f'{category}/{relative.as_posix()}'


def _json(artifacts, relative):
    return json.loads(verified_bytes(artifacts[f'{ARCHIVE}/{relative}']))


def _csv_rows(data):
    reader = csv.DictReader(StringIO(data.decode('utf-8-sig'), newline=''))
    headers = reader.fieldnames or []
    rows = list(reader)
    if (not headers or len(headers) != len(set(headers)) or not rows
            or any(None in row or None in row.values() for row in rows)):
        raise ValueError('Missing or inconsistent CSV fields')
    return rows


def verify_csv_rows(data, expected):
    """Check saved CSV fields against JSON rows. [REF docs/source/tools/audit_v134_worked_example_archive.py.md]"""
    rows = _csv_rows(data)
    expected_rows = [{key: '' if value is None else str(value) for key, value in row.items()} for row in expected]
    if rows != expected_rows:
        raise ValueError('Archived CSV and JSON disagree')
    return len(rows)


def _gravity(artifacts):
    saved = _json(artifacts, 'Gravity_Six_DOF_V134.json')
    report, rows = saved['report'], saved['reactions']
    count = len(rows)
    node_tags = {row['tag'] for row in saved['nodes']}
    reaction_tags = {row['node_tag'] for row in rows}
    total = math.fsum(row['rz_kN'] for row in rows)
    applied = report['applied_vertical_load_kN']
    stated = report['support_vertical_reaction_kN']
    if (saved['ok'] is not True or report['gravity_frozen'] is not True or applied <= 0
            or count != len(reaction_tags) or not reaction_tags <= node_tags
            or not math.isclose(total, stated, abs_tol=1e-6, rel_tol=0)
            or not math.isclose(100 * abs(applied - stated) / applied,
                                report['equilibrium_error_percent'], abs_tol=1e-10, rel_tol=0)):
        raise ValueError('Saved gravity reaction ledger does not reconcile')
    force_fields = {'rx_kN', 'ry_kN', 'rz_kN'}
    if any(row.keys() != (force_fields | {'node_tag'})
           or not all(math.isfinite(row[key]) for key in force_fields) for row in rows):
        raise ValueError('Unexpected saved gravity reaction schema')
    return dict(scope='ARCHIVED_GLOBAL_BALANCE', reaction_rows=count, physical_support_identity='NOT_VERIFIED',
                reaction_moments_available=False, applied_vertical_load_kN=applied,
                stored_vertical_reaction_sum_kN=total, saved_equilibrium_error_percent=report['equilibrium_error_percent'])


def _irregularity(artifacts):
    base = 'NBC105_Irregularity'
    saved = _json(artifacts, f'{base}_Review_V134.json')
    counts = {}
    for suffix, key in (('Review', 'checks'), ('Response', 'responses')):
        source = artifacts[f'{ARCHIVE}/{base}_{suffix}_V134.csv']
        counts[key] = verify_csv_rows(verified_bytes(source), saved[key])
    statuses = Counter(row['status'] for row in saved['checks'])
    excluded = [row['check'] for row in saved['checks'] if row['status'] == 'NOT EVALUATED']
    expected = {(state, axis, storey) for state in STATES for axis in ('X', 'Y') for storey in range(1, 26)}
    responses = {(row['limit_state'], row['axis'], row['storey']) for row in saved['responses']}
    if saved['overall'] != 'IRREGULAR' or not statuses['IRREGULAR'] or responses != expected or counts['responses'] != len(expected):
        raise ValueError('Unexpected archived irregularity coverage or status')
    return dict(archived_overall=saved['overall'], check_status_counts=dict(statuses),
                check_rows=counts['checks'], response_rows=counts['responses'], not_evaluated=excluded)


def _mrsm(artifacts):
    expected = {f'{axis}_{label}': (axis, sign) for axis in ('X', 'Y') for label, sign in ECCENTRICITIES.items()}
    comparison = _json(artifacts, COMPARISON)
    saved_diffs = {(row['state'], row['case']): row['base_shear_difference_kN'] for row in comparison}
    if len(comparison) != len(STATES) * len(expected) or saved_diffs.keys() != {
        (state, case) for state in STATES for case in expected
    }:
        raise ValueError('Incomplete archived MRSM comparison')
    baseline_entries = {entry['path']: entry for entry in release_entries(BASELINE)}
    results, cases_by_state = {}, {}
    for state in STATES:
        folder = f'MRSM_{state}'
        current = _json(artifacts, f'{folder}/{MRSM_SUMMARY}')
        source = f'{BASELINE}/{folder}/{MRSM_SUMMARY}'
        reference = json.loads(verified_bytes(verified_artifact(baseline_entries[source], source, '')))
        if current.keys() != expected.keys() or reference.keys() != expected.keys():
            raise ValueError(f'Incomplete archived {state} MRSM results')
        for case, (axis, sign) in expected.items():
            saved = current[case]
            shear = saved['scaled_modal_base_shear_kN']
            difference = shear - reference[case]['scaled_modal_base_shear_kN']
            if ((saved['limit_state'], saved['axis'], saved['accidental_eccentricity_sign']) != (state, axis, sign)
                    or sorted(row['story_number'] for row in saved['stories']) != list(range(1, 26))
                    or len(saved['modal_rows']) != 40 or not math.isfinite(shear)
                    or difference != saved_diffs[state, case]):
                raise ValueError(f'Inconsistent archived MRSM case: {state}/{case}')
            nodal = _json(artifacts, f'{folder}/Deformation_MRSM_{state}_{case}_V132.json')
            if ((nodal['limit_state'], nodal['response_case'], nodal['eccentricity_sign']) != (state, case, sign)
                    or tuple(nodal['dof_names']) != DOFS or nodal['dof_availability'] != [True] * len(DOFS)
                    or len(nodal['nodes']) != len(nodal['displacements'])):
                raise ValueError(f'Inconsistent archived MRSM deformation identity: {state}/{case}')
        results[state] = dict(cases=len(current), stories_per_case=25, modes_per_case=40)
        cases_by_state[state] = current
    return dict(states=results, scope='SAVED_BASE_SHEAR_COMPARISON_AND_COMPONENT_ENVELOPES',
                baseline=BASELINE, base_shear_comparison_count=len(saved_diffs),
                maximum_absolute_saved_shear_difference_kN=max(map(abs, saved_diffs.values()))), cases_by_state


def _workbooks(artifacts, cases_by_state):
    checked = _json(artifacts, 'V134_Workbook_Check.json')
    result = {}
    for state, cases in cases_by_state.items():
        artifact = artifacts[f'{ARCHIVE}/MRSM_{state}/MRSM_Results_V134.xlsx']
        workbook = load_workbook(BytesIO(verified_bytes(artifact)), read_only=True)
        try:
            sheets = {sheet.title: sheet.max_row for sheet in workbook.worksheets}
            if sheets != checked[state]:
                raise ValueError(f'Archived {state} workbook dimensions disagree with the saved check')
            summary = workbook['Case summary']
            header, *rows = summary.iter_rows(min_row=5, values_only=True)
            indexes = [header.index(field) for field in ('State', 'Axis', 'Case', 'Eccentricity sign', 'Scaled V (kN)')]
            seen = set()
            for row in rows:
                limit_state, axis, case, sign, shear = (row[index] for index in indexes)
                saved = cases[case]
                if (case in seen or (limit_state, axis, sign) != (
                        state, saved['axis'], saved['accidental_eccentricity_sign'])
                        or not math.isclose(shear, saved['scaled_modal_base_shear_kN'], rel_tol=1e-13)):
                    raise ValueError(f'Archived {state} workbook case does not match JSON: {case}')
                seen.add(case)
            if seen != cases.keys():
                raise ValueError(f'Incomplete archived {state} workbook case summary')
        finally:
            workbook.close()
        result[state] = dict(path=artifact['layout_path'], checked_cases=len(seen), sheet_rows=sheets)
    return result


def _linear(artifacts):
    folder = f'{ARCHIVE}/{LINEAR_DIR}/'
    summary = _json(artifacts, f'{LINEAR_DIR}/{LINEAR_SUMMARY}')
    inputs = _csv_rows(verified_bytes(artifacts[folder + LINEAR_INPUT]))
    records = summary['records']
    pair, = summary['selected_pair_ids']
    if (summary['preliminary_selection'] is not True or summary['record_pairs'] != 1
            or not len(records) == summary['motion_case_count'] == 2
            or {r['orientation'] for r in records} != {'XY', 'YX'} or len(inputs) != 2
            or {row['component'] for row in inputs} != {'X', 'Y'}):
        raise ValueError('Unexpected archived linear setup scope')
    metadata = {}
    for row in inputs:
        count, dt, duration = int(row['samples']), float(row['digitization_dt_s']), float(row['duration_s'])
        if (row['record_or_pair_id'] != pair or row['source_units'] != 'g' or row['model_acceleration_units'] != 'm/s2'
                or count <= 1 or dt <= 0 or not math.isclose((count - 1) * dt, duration, abs_tol=1e-9, rel_tol=0)):
            raise ValueError('Inconsistent archived linear input component')
        metadata[row['component']] = dict(samples=count, digitization_dt_s=dt, duration_s=duration)
    factors = {float(row['path_acceleration_factor_to_model_units']) for row in inputs}
    factor, = factors
    scales = {float(row['scale_factor']) for row in inputs}
    if not math.isfinite(factor) or factor <= 0 or scales != {1.0}:
        raise ValueError('Unexpected archived linear acceleration basis')
    missing, motions = [], {}
    for record in sorted(records, key=lambda row: row['orientation']):
        axis = record['orientation']
        name = PureWindowsPath(record['history_csv']).name
        if (record['pair_id'] != pair or record['case'] != f'{pair}_{axis}'
                or not name.endswith(f'_{pair}_{axis}_history.csv') or record['scale_factor'] != 1.0
                or record['acceleration_units'] != 'g'
                or not math.isfinite(record['analysis_dt_s']) or record['analysis_dt_s'] <= 0
                or not math.isclose(record['duration_s'], max(component['duration_s'] for component in metadata.values()),
                                    abs_tol=1e-9, rel_tol=0)):
            raise ValueError('Wrong archived linear motion pairing or history reference')
        if folder + name not in artifacts:
            missing.append(axis)
        motions[axis] = dict(reported_steps=record['steps'], duration_s=record['duration_s'],
                             requested_step_s=record['analysis_dt_s'], history_name=name,
                             archived_drift_screen={direction: record[f'drift_screen_{direction}'] for direction in ('X', 'Y')})
    return dict(scope='PRELIMINARY_SINGLE_PAIR', pair_id=pair, components=metadata, motions=motions,
                component_sample_count_difference=abs(metadata['X']['samples'] - metadata['Y']['samples']),
                archived_acceleration_factor_m_s2_per_g=factor, missing_history_orientations=missing,
                accepted_history_and_shorter_component_handling='NOT_VERIFIED')


def audit_archive():
    """Build the V134 historical evidence index. [REF docs/source/tools/audit_v134_worked_example_archive.py.md]"""
    artifacts, _ = archive_inventory_with_workbooks(ARCHIVE, _layout_path)
    mrsm, cases_by_state = _mrsm(artifacts)
    return dict(
        schema='V134_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_EVIDENCE_ONLY',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY',
        release_manifest=MANIFEST, workbook_catalog=CATALOG, artifact_count=len(artifacts),
        release_matches=dict(Counter(artifact['release_match'] for artifact in artifacts.values())),
        artifacts=list(artifacts.values()), gravity=_gravity(artifacts), irregularity=_irregularity(artifacts),
        mrsm=mrsm, workbooks=_workbooks(artifacts, cases_by_state), linear=_linear(artifacts),
    )


def main(argv=None):
    """Run the V134 audit CLI. [REF docs/source/tools/audit_v134_worked_example_archive.py.md]"""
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
        parser.exit(1, f'V134 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
