"""Audit the V137 literature portal and wall capability examples.

[REF docs/source/tools/audit_v137_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path, PureWindowsPath
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history.full_record_gate import verify_accepted_history
from components.nonlinear_time_history.literature_demo import _parse_motion
from tools.worked_example_archive_io import (
    MANIFEST, archive_inventory, publish_archive, read_csv_rows, release_entries, source_file, verified_bytes,
)

ARCHIVE = 'Worked_Example_V137'
CASE = 'WORKED_EXAMPLE_V137_ARCHIVE'
REPORT = 'V137_Worked_Example_Archive_Audit.json'
PORTAL = 'RC_Portal_Direct_Integration'
WALL = 'Wall_Command_and_Material_Check'
RECORD = 'benchmarks/elCentro.at2'
COMPARISONS = {'Demo_Comparison.json', 'Time_Step_Sensitivity.json'}
INPUTS = {'Literature_RC_Profile.json', 'Literature_Wall_Materials.py', 'PEER_Wall_Material_Card.json'}
SCOPE = 'LITERATURE_TEACHING_EXAMPLE_NOT_PROJECT_CALIBRATION'


def _layout_path(relative):
    if relative.name in INPUTS:
        category = '00_INPUT_SOURCE'
    elif relative.name in COMPARISONS:
        category = '05_COMPARISONS'
    else:
        category = {'.log': '01_LOGS', '.png': '04_FIGURES', '.json': '02_RESULTS', '.csv': '02_RESULTS'}[relative.suffix]
    return f'{category}/{relative.as_posix()}'


def _read(artifacts, relative):
    return verified_bytes(artifacts[f'{ARCHIVE}/{relative}'])


def verify_portal_channels(rows, duration, height):
    """Check the saved initial state, clock and channels. [REF docs/source/tools/audit_v137_worked_example_archive.py.md]"""
    history = verify_accepted_history(rows, duration, duration)
    if not math.isfinite(height) or height <= 0:
        raise ValueError('Archived portal height must be finite and positive')
    for row in rows:
        if not math.isclose(row['roof_relative_ax_m_s2'] + row['ground_accel_m_s2'],
                            row['roof_absolute_ax_m_s2'], rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError('Saved absolute acceleration disagrees with relative plus ground acceleration')
        if not math.isclose(row['roof_ux_m'] / height, row['drift_ratio'], rel_tol=1e-12, abs_tol=1e-15):
            raise ValueError('Saved portal drift disagrees with roof displacement and height')
    return history


def _motion():
    entry, = [entry for entry in release_entries('benchmarks') if entry['path'] == RECORD]
    data = source_file(RECORD).read_bytes()
    digest = sha256(data).hexdigest()
    match = 'EXACT'
    if (len(data), digest) != (entry['bytes'], entry['sha256']):
        # This V167 entry used LF except for its final CRLF. Git normalizes
        # that terminal newline in some checkouts. Verify the known variant
        # without relaxing the checksum check for any other archive file.
        lf = data.replace(b'\r\n', b'\n')
        release_bytes = lf.removesuffix(b'\n') + b'\r\n'
        if not lf.endswith(b'\n') or (len(release_bytes), sha256(release_bytes).hexdigest()) != (
            entry['bytes'], entry['sha256'],
        ):
            raise ValueError(f'{RECORD} does not match the V167 record with its original terminal newline')
        match = 'TERMINAL_CRLF_NORMALIZED'
    dt, acceleration = _parse_motion(data.decode('utf-8-sig'))
    times = np.arange(len(acceleration)) * dt
    report = dict(path=RECORD, release_sha256=entry['sha256'], checkout_sha256=digest, release_match=match,
                  samples=len(acceleration), interval_s=dt, duration_s=float(times[-1]),
                  exact_original_input_identity='NOT_VERIFIED')
    return report, times, acceleration


def _case(artifacts, label, summary, profile, times, acceleration):
    individual = json.loads(_read(artifacts, f'{PORTAL}/{label}_summary.json'))
    if (individual != summary or summary['label'] != label
            or summary['status'] != 'COMPLETED_DEMONSTRATION_NOT_DESIGN_ACCEPTANCE'
            or not math.isclose(summary['duration_s'], float(times[-1]), abs_tol=1e-10, rel_tol=0)
            or PureWindowsPath(summary['source_record']).name.casefold() != 'elcentro.at2'):
        raise ValueError(f'Archived portal summary or motion label disagrees: {label}')
    rows = [{key: float(value) for key, value in row.items()}
            for row in read_csv_rows(_read(artifacts, f'{PORTAL}/{label}_history.csv'))]
    duration, dt = summary['duration_s'], summary['dt_s']
    history = verify_portal_channels(rows, duration, profile['height_m'])
    observed_times = np.asarray([row['time_s'] for row in rows])
    if (not math.isfinite(dt) or dt <= 0 or len(rows) != summary['rows']
            or not np.allclose(observed_times, np.arange(len(rows)) * dt, rtol=0, atol=1e-9)):
        raise ValueError(f'Archived portal sample grid disagrees: {label}')
    factor = summary['total_Path_factor']
    if (not math.isfinite(factor) or factor <= 0 or not math.isclose(
            factor, summary['record_scale_factor'] * summary['unit_conversion_g_to_m_s2'], rel_tol=1e-12)):
        raise ValueError(f'Archived factor fields disagree: {label}')
    expected = np.interp(observed_times, times, acceleration) * factor
    ground = np.asarray([row['ground_accel_m_s2'] for row in rows])
    error = float(np.max(np.abs(ground - expected)))
    if error > 1e-12:
        raise ValueError(f'Archived motion channel disagrees with the bundled reference: {label}')
    peaks = dict(peak_roof_displacement_m=max(abs(row['roof_ux_m']) for row in rows),
                 peak_drift_ratio=max(abs(row['drift_ratio']) for row in rows))
    if label == 'nonlinear_fiber':
        peaks.update(peak_steel_strain=max(abs(row['steel_strain']) for row in rows),
                     peak_core_compressive_strain=min(row['core_strain'] for row in rows))
    if any(not math.isclose(value, summary[key], rel_tol=1e-12) for key, value in peaks.items()):
        raise ValueError(f'Archived portal peak values disagree: {label}')
    return dict(rows=history['accepted_states'], duration_s=duration, dt_s=dt,
                status=summary['status'], archived_scale_factor=summary['record_scale_factor'],
                archived_unit_conversion_m_s2_per_g=summary['unit_conversion_g_to_m_s2'],
                max_saved_ground_acceleration_difference_m_s2=error, **peaks)


def _portal(artifacts, times, acceleration):
    summary = json.loads(_read(artifacts, f'{PORTAL}/Demo_Comparison.json'))
    profile = json.loads(_read(artifacts, f'{PORTAL}/Literature_RC_Profile.json'))
    if summary['scope'] != SCOPE or profile['status'] != SCOPE:
        raise ValueError('Unexpected archived portal scope')
    log = _read(artifacts, f'{PORTAL}/Demo_Run.log').decode('utf-8').splitlines()
    portal = {}
    for case, label in (('linear', 'elastic_initial_tangent'), ('nonlinear', 'nonlinear_fiber')):
        saved = summary[case]
        endpoint = f'{saved["duration_s"]:.2f}'
        if f'[{label}] {endpoint}/{endpoint} s' not in log:
            raise ValueError(f'Missing saved portal completion log entry: {label}')
        portal[case] = _case(artifacts, label, saved, profile, times, acceleration)
    return portal


def _sensitivity(artifacts, portal):
    saved = json.loads(_read(artifacts, 'Time_Step_Sensitivity.json'))
    changes = saved['relative_changes']
    dt = saved['dt_s']
    if (saved['both_complete'] is not True or changes.keys() != portal.keys()
            or any(case['dt_s'] != dt for case in portal.values())
            or saved['refined_dt_s'] != dt / 2
            or not all(math.isfinite(value) and value >= 0 for value in changes.values())):
        raise ValueError('Unexpected archived time-step sensitivity summary')
    return dict(scope='ARCHIVED_SUMMARY_ONLY', dt_s=dt, refined_dt_s=saved['refined_dt_s'],
                reported_relative_changes=changes, archived_both_complete=True, refined_histories_available=False)


def _wall(artifacts):
    capability = json.loads(_read(artifacts, f'{WALL}/Wall_Element_Capability.json'))
    card = json.loads(_read(artifacts, f'{WALL}/PEER_Wall_Material_Card.json'))
    forces, displacements = capability['global_force'], capability['displacement_node3']
    tags = card['tags']
    expected_fibers = [tags['fsam_boundary']] + [tags['fsam_web']] * 3 + [tags['fsam_boundary']]
    if (capability['element'] != 'E_SFI_MVLEM_3D' or capability['status'] != 'COMPLETED'
            or capability['scope'] != 'ELEMENT_COMMAND_AND_SMALL_LOAD_SMOKE_CHECK_ONLY_NOT_EXPERIMENTAL_VALIDATION'
            or capability['units'] != 'kN-m-s' or len(forces) != 24 or len(displacements) != 6
            or not all(math.isfinite(value) for value in (*forces, *displacements))
            or card['status'] != 'LITERATURE_BENCHMARK_ONLY_NOT_PROJECT_CALIBRATED'
            or tags != capability['material_tags']
            or capability['macro_fiber_FSAM_tags'] != expected_fibers):
        raise ValueError('Archived wall capability or material tag evidence disagrees')
    raw = dict(unconfined_fc=card['concrete_unconfined']['fc_ksi'], confined_fc=card['concrete_confined']['fc_ksi'],
               web_fy=card['steel']['fy_web_y_ksi'], boundary_fy=card['steel']['fy_boundary_y_ksi'],
               steel_E=card['steel']['E0_ksi'])
    derived, factor = card['derived_MPa'], card['ksi_to_mpa']
    if (not math.isfinite(factor) or factor <= 0 or raw.keys() != derived.keys()
            or any(not math.isclose(value * factor, derived[key], rel_tol=1e-12) for key, value in raw.items())):
        raise ValueError('Archived wall card stress conversion disagrees')
    return dict(scope='SINGLE_CELL_SMALL_LOAD_SMOKE_CHECK', element=capability['element'],
                archived_status=capability['status'], global_force_components=len(forces),
                displacement_components=len(displacements), fiber_material_tags_verified=True,
                experimental_validation='NOT_VERIFIED')


def audit_archive():
    """Build an archive index with evidence scopes. [REF docs/source/tools/audit_v137_worked_example_archive.py.md]"""
    artifacts = archive_inventory(ARCHIVE, release_entries(ARCHIVE), _layout_path)
    motion, times, acceleration = _motion()
    portal = _portal(artifacts, times, acceleration)
    return dict(
        schema='V137_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_LITERATURE_DEMONSTRATION_ONLY',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY', release_manifest=MANIFEST,
        artifact_count=len(artifacts), release_matches=dict(Counter(item['release_match'] for item in artifacts.values())),
        artifacts=list(artifacts.values()), motion=motion, portal=portal,
        sensitivity=_sensitivity(artifacts, portal), wall=_wall(artifacts),
    )


def main(argv=None):
    """Run the V137 archive audit. [REF docs/source/tools/audit_v137_worked_example_archive.py.md]"""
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
                                  archive_roots=(ARCHIVE,), copy_artifacts=args.copy_artifacts))
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.exit(1, f'V137 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
