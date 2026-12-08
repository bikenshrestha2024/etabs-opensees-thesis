"""Check the saved Lu full-protocol attempt and optionally publish its evidence.

[REF docs/source/tools/audit_lu_wall_archive.py.md]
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

ARCHIVE = 'Wall_Validation_Lu_Full'
MANIFEST = 'MANIFEST_V167.json'
REPORT = 'Lu_Wall_Archive_Audit.json'
FILES = {
    'wall_validation.json': '02_RESULTS/wall_validation.json',
    'lu_numerical_history.csv': '02_RESULTS/lu_numerical_history.csv',
    'validation_matrix.csv': '02_RESULTS/validation_matrix.csv',
    'wall_diagnostics.png': '04_FIGURES/wall_diagnostics.png',
}


def _source_bytes(path):
    return require_unlinked_export_path(ROOT / path).read_bytes()


def _verify_file(name, data, entry):
    variants = [('EXACT', data)]
    if not name.endswith('.png'):
        lf = data.replace(b'\r\n', b'\n')
        variants.extend((('LF_NORMALIZED', lf), ('CRLF_NORMALIZED', lf.replace(b'\n', b'\r\n'))))
    for match, candidate in variants:
        if len(candidate) == entry['bytes'] and sha256(candidate).hexdigest() == entry['sha256']:
            return dict(source=f'{ARCHIVE}/{name}', published_path=FILES[name], bytes=len(data),
                        sha256=sha256(data).hexdigest(), release_sha256=entry['sha256'], release_match=match)
    raise ValueError(f'{name} does not match {MANIFEST}, including text line-ending normalization')


def _csv_rows(data, columns):
    reader = csv.DictReader(StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    if reader.fieldnames != list(columns):
        raise ValueError('Unexpected archived CSV columns')
    rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError('Empty or malformed archived CSV')
    return rows


def _audit():
    release = json.loads(_source_bytes(MANIFEST))
    paths = {f'{ARCHIVE}/{name}' for name in FILES}
    entries = [entry for entry in release['entries'] if entry['path'] in paths]
    if (release['release'] != 'V167' or len(entries) != len(paths)
            or {entry['path'] for entry in entries} != paths):
        raise ValueError('Missing or duplicate Lu wall entries in the V167 manifest')
    registered = {entry['path']: entry for entry in entries}
    snapshots = {name: _source_bytes(f'{ARCHIVE}/{name}') for name in FILES}
    artifacts = [_verify_file(name, data, registered[f'{ARCHIVE}/{name}']) for name, data in snapshots.items()]

    original = json.loads(snapshots['wall_validation.json'])
    route = original['routes']['lu2015']
    if (set(original['routes']) != {'lu2015'} or route['status'] != 'FAILED'
            or original['project_design_approval'] is not False):
        raise ValueError('Expected the archived failed Lu route with no project approval')
    matrix = _csv_rows(snapshots['validation_matrix.csv'], ('check', 'status', 'required_evidence'))
    by_check = {row['check']: {key: row[key] for key in ('status', 'required_evidence')} for row in matrix}
    if len(matrix) != len(by_check) or by_check != original['checks']:
        raise ValueError('The archived validation matrix differs from the JSON checks')

    columns = ('displacement_m', 'base_shear_kN')
    rows = _csv_rows(snapshots['lu_numerical_history.csv'], columns)
    history = [tuple(float(row[key]) for key in columns) for row in rows]
    if not all(math.isfinite(value) for row in history for value in row):
        raise ValueError('Nonfinite data in the retained Lu wall history')
    stopped_at = re.fullmatch(r'Lu cyclic increment failed at (\S+) m; partial converged rows retained', route['error'])
    if not stopped_at or float(stopped_at[1]) != history[-1][0]:
        raise ValueError('The archived stop displacement differs from the last saved sample')
    with Image.open(BytesIO(snapshots['wall_diagnostics.png']), formats=['PNG']) as figure:
        figure.verify()
        figure_size = list(figure.size)

    displacement, shear = zip(*history)
    return dict(schema='LU_WALL_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_ARTIFACT_CHECK_ONLY',
                release_manifest=MANIFEST, artifacts=artifacts, route_status=route['status'],
                evidence_status='FAILED_PARTIAL_HISTORY', error=route['error'], matrix_rows=len(matrix),
                history=dict(rows=len(rows), final_displacement_m=displacement[-1], final_base_shear_kN=shear[-1],
                             min_displacement_m=min(displacement), max_displacement_m=max(displacement),
                             min_base_shear_kN=min(shear), max_base_shear_kN=max(shear)),
                saved_axial_equilibrium_status=by_check['axial_equilibrium']['status'],
                numeric_gravity_check_available='gravity_relative_error' in route,
                original_figure_size_px=figure_size, engineering_acceptance='NOT_VERIFIED'), snapshots


def _publish(output_root, report, snapshots):
    owner = require_unlinked_export_path(output_root).resolve()
    if owner.is_relative_to(ROOT / ARCHIVE):
        raise ValueError(f'Choose an output owner outside {ARCHIVE}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'LU_WALL_ARCHIVE', state='SOURCE_ONLY')
    try:
        for name, destination in FILES.items():
            with (run / destination).open('xb') as stream:
                stream.write(snapshots[name])
        atomic_json(run / '02_RESULTS' / REPORT, report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the Lu wall archive audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message=f'Historical failed attempt. See 02_RESULTS/{REPORT}.')
    return run


def main(argv=None):
    """Check the archived Lu wall attempt. [REF docs/source/tools/audit_lu_wall_archive.py.md]"""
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
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        raise SystemExit(f'Lu wall archive audit failed: {exc}') from exc
