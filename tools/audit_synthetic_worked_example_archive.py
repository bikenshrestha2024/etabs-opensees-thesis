"""Audit and publish the preserved V133 synthetic time-history examples.

[REF docs/source/tools/audit_synthetic_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from io import StringIO
import json
import math
from pathlib import Path, PureWindowsPath
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.shared.transient_runtime import verify_post_start_history
from tools.worked_example_archive_io import (
    MANIFEST, archive_inventory, processing_records, publish_archive,
    release_entries, verified_artifact, verified_bytes,
)

ARCHIVE = 'Worked_Example_V133'
CASE = 'WORKED_EXAMPLE_V133_ARCHIVE'
REPORT = 'Synthetic_Worked_Example_Archive_Audit.json'
LINEAR = 'Synthetic_Full_Model_Linear'
COMPARISON = 'V133_Full_Model_Comparison.json'
RUNS = {
    LINEAR: dict(log='V133_Full_Model_LTH.log', state='ULS', stories=25,
                 pair='SYNTHETIC_PIPELINE_ONLY', damping='COMMITTED_STIFFNESS_RAYLEIGH'),
    'Synthetic_Nonlinear_Committed': dict(log='V133_Synthetic_Nonlinear_Pipeline.log', state='SLS', stories=1,
                                          pair='SYNTHETIC_ONLY', damping='COMMITTED_STIFFNESS_RAYLEIGH'),
    'Synthetic_Nonlinear_Modal': dict(log='V133_Synthetic_Nonlinear_Modal.log', state='SLS', stories=1,
                                      pair='SYNTHETIC_ONLY', damping='INITIAL_EIGENBASIS_MODAL'),
}
QUANTITIES = ('peak_roof_UX_m', 'peak_roof_UY_m', 'peak_story_drift_X', 'peak_story_drift_Y')


def _layout_path(relative):
    name = relative.name
    if relative.suffix == '.log':
        category = '01_LOGS'
    elif name == COMPARISON:
        category = '05_COMPARISONS'
    elif name.endswith('.processing.json') or name.startswith(('V133_GUI_', 'Transient_Workload_')) or name == 'README.md':
        category = '06_REVIEW'
    else:
        # Playback expects history metadata beside its CSV.
        category = '02_RESULTS'
    return f'{category}/{relative.as_posix()}'


def check_history_clock(data, *, duration, dt):
    """Read BOM-aware numerical CSV and verify its recorded clock. [REF docs/source/tools/audit_synthetic_worked_example_archive.py.md]"""
    reader = csv.DictReader(StringIO(data.decode('utf-8-sig'), newline=''))
    fields = reader.fieldnames or []
    if not fields or any(not name for name in fields) or len(fields) != len(set(fields)):
        raise ValueError('Missing or duplicate history channels')
    rows = list(reader)
    if not rows or any(None in row for row in rows):
        raise ValueError('History has no samples or contains an extra field')
    # The CSV provides the observed endpoint. The summary and workload provide
    # the expected synthetic interval. No independent solver clock is available.
    verify_post_start_history(rows, 0.0, duration, duration, dt, float(rows[-1]['time_s']))
    return rows


def _inspect_motion(artifacts, name, record, expected, log, workload, *, linear):
    prefix = f'{ARCHIVE}/{name}/'
    case, orientation, duration = (record[key] for key in ('case', 'orientation', 'duration_s'))
    dt = record['analysis_dt_s' if linear else 'analysis_dt_max_s']
    steps = record['steps' if linear else 'requested_steps']
    history_name = PureWindowsPath(record['history_csv']).name
    history = artifacts[prefix + history_name]
    if (record['pair_id'] != expected['pair'] or case != f'{expected["pair"]}_{orientation}'
            or not history_name.endswith(f'_{case}_history.csv')
            or (workload['duration_s'], workload['dt_s'], workload['requested_steps']) != (duration, dt, steps)
            or f'[OK] {case}: steps={steps}, dt={dt:g}s,' not in log):
        raise ValueError(f'Case, duration, workload or historical log disagrees: {name}/{case}')

    metadata = json.loads(verified_bytes(artifacts[prefix + history_name + '.metadata.json']))
    status = metadata.get('status', 'UNRECORDED')
    stories = metadata['stories']
    if (metadata['limit_state'] != expected['state'] or status not in {'completed', 'UNRECORDED'}
            or metadata['units'] != {'translation': 'm', 'rotation': 'rad', 'time': 's'}
            or [story['story_number'] for story in stories] != list(range(1, expected['stories'] + 1))):
        raise ValueError(f'Inconsistent saved history metadata: {name}/{case}')
    rows = check_history_clock(verified_bytes(history), duration=duration, dt=dt)
    roof = stories[-1]['story_name']
    for axis in ('X', 'Y'):
        peaks = {
            f'peak_roof_U{axis}_m': max(abs(float(row[f'{roof}_U{axis}_m'])) for row in rows),
            f'master_peak_story_drift_{axis}': max(abs(float(row[f'{story["story_name"]}_drift_{axis}']))
                                                 for row in rows for story in stories),
        }
        for quantity, peak in peaks.items():
            if not math.isclose(peak, record[quantity], rel_tol=1e-12):
                raise ValueError(f'Saved history and summary disagree on {quantity}: {name}/{case}')

    performance = json.loads(verified_bytes(artifacts[prefix + f'{case}_Performance_V133.json']))
    substeps = [1] * len(rows) if linear else [int(row['accepted_internal_substeps']) for row in rows]
    if (len(rows) != steps or any(step < 1 for step in substeps) or performance != record['performance']
            or performance['case'] != case or performance['status'] != 'completed' or performance['error'] is not None
            or sum(substeps) != performance['accepted_internal_steps']):
        raise ValueError(f'Saved history and performance counts disagree: {name}/{case}')
    beta = record['rayleigh_betaKcommitted_s']
    modal = record.get('damping_model') == 'Modal (initial eigenbasis)'
    if (not math.isfinite(beta) or (modal and beta != 0) or (not modal and beta <= 0)
            or modal != (expected['damping'] == 'INITIAL_EIGENBASIS_MODAL')):
        raise ValueError(f'Saved damping evidence disagrees: {name}/{case}')
    return dict(history=history['layout_path'], samples=len(rows), duration_s=duration,
                requested_step_s=dt, archived_solver_status=performance['status'],
                archived_drift_screen={axis: record[f'drift_screen_{axis}'] for axis in ('X', 'Y')},
                history_metadata_status=status, archived_model_data_sha256=metadata['model_data_sha256'])


def _inspect_run(artifacts, name, expected):
    prefix = f'{ARCHIVE}/{name}/'
    linear = name == LINEAR
    summary_file = ('NBC105_Linear_Time_History_Summary_V115.json' if linear
                    else 'NBC105_Nonlinear_Time_History_Summary_V116.json')
    summary = json.loads(verified_bytes(artifacts[prefix + summary_file]))
    records = summary['records']
    if (summary['preliminary_selection'] is not True or summary['record_pairs'] != 1
            or summary['limit_state_context'] != expected['state']
            or not summary['motion_case_count'] == len(records) == 2
            or {record['orientation'] for record in records} != {'XY', 'YX'}):
        raise ValueError(f'Expected two preliminary synthetic motion orientations: {name}')

    saved_workload = json.loads(verified_bytes(artifacts[prefix + 'Transient_Workload_V133.json']))
    planned = {row['case']: row for row in saved_workload['cases']}
    if (len(saved_workload['cases']) != 2 or saved_workload['total_cases'] != 2
            or set(planned) != {record['case'] for record in records}
            or saved_workload['total_requested_steps'] != sum(row['requested_steps'] for row in planned.values())):
        raise ValueError(f'Inconsistent saved transient workload: {name}')
    log = verified_bytes(artifacts[f'{ARCHIVE}/{expected["log"]}']).decode('utf-8')
    motions = {record['orientation']: _inspect_motion(
        artifacts, name, record, expected, log, planned[record['case']], linear=linear) for record in records}
    readiness = summary.get('model_readiness_manifest')
    readiness_present = prefix + PureWindowsPath(readiness['path']).name in artifacts if readiness else None
    result = dict(scope='SYNTHETIC_SOFTWARE_DIAGNOSTIC_ONLY', limit_state=expected['state'],
                  stories=expected['stories'], damping=expected['damping'], motions=motions,
                  readiness_manifest_in_archive=readiness_present)
    return result, {record['case']: record for record in records}


def _compare_linear(artifacts, v133):
    baseline_path = 'Worked_Example_V132/SYNTHETIC_PIPELINE_ONLY_Summary.json'
    entry, = [entry for entry in release_entries('Worked_Example_V132') if entry['path'] == baseline_path]
    baseline = json.loads(verified_bytes(verified_artifact(entry, baseline_path, '')))
    v132 = {record['case']: record for record in baseline['records']}
    comparison = json.loads(verified_bytes(artifacts[f'{ARCHIVE}/{COMPARISON}']))
    expected = {(case, quantity) for case in v133 for quantity in QUANTITIES}
    if (len(comparison) != len(expected) or {(row['case'], row['quantity']) for row in comparison} != expected):
        raise ValueError('Incomplete archived V132/V133 synthetic comparison')
    differences = {}
    for row in comparison:
        case, quantity = row['case'], row['quantity']
        first, second = v132[case][quantity], v133[case][quantity]
        diff = abs(first - second)
        if (row['V132'], row['V133'], row['absolute_difference']) != (first, second, diff):
            raise ValueError(f'Saved comparison arithmetic disagrees: {case}/{quantity}')
        differences[quantity] = max(differences.get(quantity, 0), diff)
    return dict(scope='SYNTHETIC_LINEAR_REGRESSION_ONLY', baseline=baseline_path,
                quantities_checked=len(comparison), max_displacement_difference_m=max(
                    differences['peak_roof_UX_m'], differences['peak_roof_UY_m']),
                max_drift_ratio_difference=max(differences['peak_story_drift_X'], differences['peak_story_drift_Y']))


def audit_archive():
    """Index checked V133 evidence. [REF docs/source/tools/audit_synthetic_worked_example_archive.py.md]"""
    artifacts = archive_inventory(ARCHIVE, release_entries(ARCHIVE), _layout_path)
    records = processing_records(artifacts)
    linear_summary, linear_cases = _inspect_run(artifacts, LINEAR, RUNS[LINEAR])
    runs = {LINEAR: linear_summary}
    for name, expected in RUNS.items():
        if name != LINEAR:
            runs[name], _ = _inspect_run(artifacts, name, expected)
    return dict(
        schema='SYNTHETIC_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_SYNTHETIC_EVIDENCE_ONLY',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY', release_manifest=MANIFEST,
        artifact_count=len(artifacts), release_matches=dict(Counter(
            artifact['release_match'] for artifact in artifacts.values())),
        artifacts=list(artifacts.values()), processing_records=records, processing_size_warnings=[
            row['sidecar'] for row in records if row['size_match'] == 'MISMATCH'],
        runs=runs, linear_comparison=_compare_linear(artifacts, linear_cases),
        record_metadata_note='The generic SeismoMatch description differs from the saved synthetic case IDs.',
    )


def main(argv=None):
    """Run the V133 audit CLI. [REF docs/source/tools/audit_synthetic_worked_example_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics case')
    parser.add_argument('--copy-artifacts', action='store_true', help='Copy the verified archived artifacts')
    args = parser.parse_args(argv)
    if args.copy_artifacts and args.output_root is None:
        parser.error('--copy-artifacts requires --output-root')
    try:
        report = audit_archive()
        if args.output_root is None:
            print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
        else:
            print(publish_archive(args.output_root, report, case=CASE, report_name=REPORT,
                                  archive_roots=(ARCHIVE,), copy_artifacts=args.copy_artifacts))
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.exit(1, f'V133 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
