"""Audit the V138 truncated startup trials and separate wall diagnostics.

[REF docs/source/tools/audit_v138_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history.full_record_gate import verify_accepted_history
from tools.worked_example_archive_io import (
    MANIFEST, archive_inventory, processing_records, publish_archive, read_csv_rows, release_entries, verified_bytes,
)

ARCHIVE = 'Worked_Example_V138'
CASE = 'WORKED_EXAMPLE_V138_ARCHIVE'
REPORT = 'V138_Worked_Example_Archive_Audit.json'
SCOPE = 'EXPLORATORY_ASSUMED_MATERIALS_NOT_DESIGN_ACCEPTANCE'
MODEL = 'OpenSees_Complete_Model_Data_V118.json'
MASTERS = 'OpenSees_Complete_Story_Masters_V118.csv'
HISTORY = 'Building_Nonlinear_history.csv'
WALL_PROBES = ('Wall_Dynamic_Diagnostic.log', 'Wall_Dynamic_Diagnostic_5Fibers.log')
STARTUP_LOGS = {'XY': 'V138_FrameNL.log', 'YX': 'V138_FrameNL_YX.log'}
WALL_ELEMENTS = ('E_SFI_MVLEM_3D', 'SFI_MVLEM_3D')


def _layout_path(relative):
    if relative.name.endswith('.processing.json') or relative.name == 'OUTPUT_TIMING_INDEX_V130.json':
        category = '06_REVIEW'
    else:
        category = {'.log': '01_LOGS', '.jsonl': '01_LOGS', '.png': '04_FIGURES',
                    '.json': '02_RESULTS', '.csv': '02_RESULTS'}[relative.suffix]
    # Model snapshots, masters, config and history share a saved-run tree.
    # The archived relative config and existing recovery reader depend on it.
    return f'{category}/{relative.as_posix()}'


def _read(artifacts, relative):
    return verified_bytes(artifacts[f'{ARCHIVE}/{relative}'])


def _json(artifacts, relative):
    return json.loads(_read(artifacts, relative))


def _model_snapshot(artifacts, prefix):
    directory = f'{prefix}/isolated_model'
    artifact = artifacts[f'{ARCHIVE}/{directory}/{MODEL}']
    model = json.loads(verified_bytes(artifact))
    masters = read_csv_rows(_read(artifacts, f'{directory}/{MASTERS}'))
    stated = [(int(row['story_number']), int(row['master_node_tag'])) for row in masters]
    actual = [(row['storey_number'], row['master_tag']) for row in model['diaphragms']]
    if stated != actual or [story for story, _ in actual] != list(range(1, 26)):
        raise ValueError(f'Inconsistent archived diaphragm master identities: {prefix}')
    gravity = _json(artifacts, f'{directory}/OpenSees_Complete_Gravity_Check_V118.json')
    applied, reactions = (gravity[key] for key in ('applied_vertical_load_kN', 'support_vertical_reaction_kN'))
    if (gravity['gravity_frozen'] is not True or not math.isclose(applied, model['total_downward_load_kN'], rel_tol=1e-12)
            or not math.isfinite(reactions) or abs(applied - reactions) > 1e-5):
        raise ValueError(f'Inconsistent archived global gravity balance: {prefix}')
    config = _json(artifacts, f'{directory}/OpenSees_Complete_Model_Config_V118.json')
    return (
        [row['story_name'] for row in masters],
        dict(model_payload_path=artifact['layout_path'], model_payload_sha256=artifact['sha256'],
             archived_fully_restrained_nodes=sum(flags == [1] * 6 for flags in model['supports'].values()),
             stored_gravity_live_factor=config['gravity_factors']['Live'],
             stored_mass_live_factor=config['mass_factors']['Live'], archived_gravity_load_kN=applied,
             physical_support_identity='NOT_VERIFIED'),
    )


def _drift_tables(artifacts, directory, orientation, rows, stories, state):
    centers = read_csv_rows(_read(artifacts, f'{directory}/Drift_Check_EXPLORATORY_{orientation}_V132.csv'))
    edges = read_csv_rows(_read(artifacts, f'{directory}/Floor_Edge_Drift_EXPLORATORY_{orientation}_V132.csv'))
    expected_centers = {(story, axis) for story in stories for axis in ('X', 'Y')}
    expected_edges = {(str(story), axis, str(edge)) for story in range(1, len(stories) + 1)
                      for axis in ('X', 'Y') for edge in (1, 2)}
    if (len(centers) != len(expected_centers) or {(row['story'], row['axis']) for row in centers} != expected_centers
            or len(edges) != len(expected_edges)
            or {(row['story_number'], row['axis'], row['edge']) for row in edges} != expected_edges):
        raise ValueError(f'Incomplete archived center or floor-edge drift coverage: {orientation}')
    sample_times = {float(row['time_s']) for row in rows}
    for table in (centers, edges):
        for row in table:
            demand, limit, clock = map(float, (row['design_drift_ratio'], row['limit_ratio'], row['critical_time_s']))
            if (not math.isfinite(limit) or limit <= 0 or not 0 <= demand <= limit or clock not in sample_times
                    or row['limit_state'] != state or row['status'] != 'PASS'):
                raise ValueError(f'Inconsistent archived short-window drift screen: {orientation}')
    for row in centers:
        channel = f'{row["story"]}_drift_{row["axis"]}'
        peak = max(abs(float(sample[channel])) for sample in rows)
        if not math.isclose(peak, float(row['design_drift_ratio']), rel_tol=1e-12):
            raise ValueError(f'Archived center drift does not match saved history: {orientation}/{channel}')
    return len(centers), len(edges)


def _startup(artifacts, orientation):
    prefix = f'{orientation}_StartUp'
    directory = f'{prefix}/{orientation}'
    case = _json(artifacts, f'{directory}/Case_Summary.json')
    combined = _json(artifacts, f'{prefix}/Exploratory_Summary.json')
    saved_case, = combined['cases']
    config = _json(artifacts, f'{prefix}/RunConfig.json')
    assumptions = _json(artifacts, f'{prefix}/ASSUMPTIONS_NOT_DESIGN.json')
    viewer = _json(artifacts, f'{directory}/NBC105_Exploratory_Time_History_RunConfig_V138.json')
    log = _read(artifacts, STARTUP_LOGS[orientation]).decode('utf-8')
    finished = [json.loads(line.removeprefix('[EXPLORATORY COMPLETE] ')) for line in log.splitlines()
                if line.startswith('[EXPLORATORY COMPLETE] ')]
    if (case['orientation'] != orientation or config['orientations'] != [orientation]
            or case['status'] != 'COMPLETED_TRUNCATED_TRIAL' or case['wall_model'] != 'ELASTIC'
            or case['frame_model'] != 'NONLINEAR_ILLUSTRATIVE_RC_FIBERS'
            or any(item['scope'] != SCOPE for item in (case, combined, assumptions, viewer))
            or viewer['model_script'] != f'../isolated_model/{MODEL}'
            or finished != [saved_case] or any(case[key] != value for key, value in saved_case.items())
            or not 0 < case['physical_time_s'] == config['duration_s'] < case['full_record_duration_s']):
        raise ValueError(f'Inconsistent archived startup run identity: {orientation}')

    stories, model = _model_snapshot(artifacts, prefix)
    rows = read_csv_rows(_read(artifacts, f'{directory}/{HISTORY}'))
    gate = verify_accepted_history(rows, case['full_record_duration_s'], case['physical_time_s'])
    dt = config['dt_s']
    if (not math.isfinite(dt) or dt <= 0 or gate['full_record_completed']
            or any(not math.isclose(float(row['time_s']), i * dt, abs_tol=1e-10, rel_tol=0)
                   for i, row in enumerate(rows))):
        raise ValueError(f'Inconsistent archived startup clock: {orientation}')
    for axis in ('X', 'Y'):
        peak = max(abs(float(row[f'{stories[-1]}_U{axis}_m'])) for row in rows)
        if not math.isclose(peak, case[f'peak_roof_U{axis}_m'], rel_tol=1e-12):
            raise ValueError(f'Archived roof peak does not match history: {orientation}/{axis}')
    centers, edges = _drift_tables(artifacts, directory, orientation, rows, stories, config['limit_state'])
    return dict(archived_status=case['status'], scope=SCOPE, wall_model=case['wall_model'], frame_model=case['frame_model'],
                samples=gate['accepted_states'], recorded_time_s=gate['achieved_time_s'], dt_s=dt,
                full_record_duration_s=gate['full_record_duration_s'], full_record_completed=False,
                peak_roof_UX_m=case['peak_roof_UX_m'], peak_roof_UY_m=case['peak_roof_UY_m'],
                center_drift_rows=centers, floor_edge_drift_rows=edges,
                history_path=artifacts[f'{ARCHIVE}/{directory}/{HISTORY}']['layout_path'], **model)


def verify_wall_probe(log):
    """Read saved return codes with gravity failure taking precedence. [REF docs/source/tools/audit_v138_worked_example_archive.py.md]"""
    log = '\n'.join(log.splitlines())
    outcomes = {}
    for element in WALL_ELEMENTS:
        gravity, = re.findall(rf'^{element} gravity (-?\d+)$', log, re.MULTILINE)
        dynamic, = re.findall(rf'^{element} dynamic (-?\d+) (\S+) (\[[^\n]+\])$', log, re.MULTILINE)
        code, clock, displacement = int(dynamic[0]), float(dynamic[1]), json.loads(dynamic[2])
        if (len(displacement) != 6 or not all(math.isfinite(value) for value in displacement)
                or not math.isfinite(clock) or clock < 0):
            raise ValueError(f'Invalid archived single-cell wall output: {element}')
        gravity = int(gravity)
        if gravity:
            outcome = 'GRAVITY_FAILED'
        elif code:
            outcome = 'DYNAMIC_FAILED'
        else:
            outcome = 'SMOKE_CHECK_COMPLETED'
        outcomes[element] = dict(gravity_return_code=gravity, dynamic_return_code=code,
                                 logged_dynamic_clock_s=clock, outcome=outcome)
    return outcomes


def _building_wall_trial(artifacts):
    log = '\n'.join(_read(artifacts, 'V138_FiveFibers.log').decode('utf-8').splitlines())
    failure, = re.findall(r'^StaticAnalysis::analyze\(\) - .+ failed at step: (\d+) with domain at load factor ([\d.]+)$',
                          log, re.MULTILINE)
    (code, requested_steps), = re.findall(
        r'^RuntimeError: Static analysis failed: OpenSees returned (-?\d+) after requesting (\d+) steps',
        log, re.MULTILINE,
    )
    if (code == '0' or '[EXPLORATORY START] XY ' not in log
            or 'Model construction and optional gravity preload | failed' not in log or '[EXPLORATORY COMPLETE]' in log):
        raise ValueError('Inconsistent saved building wall gravity failure')
    return dict(orientation='XY', failure_stage='GRAVITY_PRELOAD', gravity_return_code=int(code),
                logged_step_index=int(failure[0]), logged_load_factor=float(failure[1]),
                requested_gravity_steps=int(requested_steps), recorded_transient_completion=False)


def audit_archive():
    """Build the V138 folder's source-only index. [REF docs/source/tools/audit_v138_worked_example_archive.py.md]"""
    artifacts = archive_inventory(ARCHIVE, release_entries(ARCHIVE), _layout_path)
    trials = {orientation: _startup(artifacts, orientation) for orientation in STARTUP_LOGS}
    sidecars = processing_records(artifacts)
    return dict(
        schema='V138_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_TRUNCATED_TRIALS_AND_FAILED_PROBES',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY', release_manifest=MANIFEST,
        artifact_count=len(artifacts), release_matches=dict(Counter(item['release_match'] for item in artifacts.values())),
        artifacts=list(artifacts.values()), processing_records=sidecars,
        processing_size_warnings=[row['sidecar'] for row in sidecars if row['size_match'] == 'MISMATCH'],
        startup_trials=trials, same_archived_model_payload=trials['XY']['model_payload_sha256'] == trials['YX']['model_payload_sha256'],
        building_wall_trial=_building_wall_trial(artifacts),
        isolated_wall_probes={name: verify_wall_probe(_read(artifacts, name).decode('utf-8'))
                              for name in WALL_PROBES},
    )


def main(argv=None):
    """Run the V138 archive audit. [REF docs/source/tools/audit_v138_worked_example_archive.py.md]"""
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
        parser.exit(1, f'V138 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
