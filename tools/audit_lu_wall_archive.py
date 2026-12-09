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


def _verify_file(archive, name, destination, data, entry):
    variants = [('EXACT', data)]
    if not name.endswith('.png'):
        lf = data.replace(b'\r\n', b'\n')
        variants.extend((('LF_NORMALIZED', lf), ('CRLF_NORMALIZED', lf.replace(b'\n', b'\r\n'))))
    for match, candidate in variants:
        if len(candidate) == entry['bytes'] and sha256(candidate).hexdigest() == entry['sha256']:
            return dict(source=f'{archive}/{name}', published_path=destination, bytes=len(data),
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


def audit_wall_artifacts(archive, files, read_bytes):
    """Check release identity and reconcile the matrix. [REF docs/source/tools/audit_lu_wall_archive.py.md]"""
    release = json.loads(read_bytes(MANIFEST))
    paths = {f'{archive}/{name}' for name in files}
    entries = [entry for entry in release['entries'] if entry['path'] in paths]
    if (release['release'] != 'V167' or len(entries) != len(paths)
            or {entry['path'] for entry in entries} != paths):
        raise ValueError(f'Missing or duplicate {archive} entries in the V167 manifest')
    registered = {entry['path']: entry for entry in entries}
    snapshots = {name: read_bytes(f'{archive}/{name}') for name in files}
    artifacts = [_verify_file(archive, name, files[name], data, registered[f'{archive}/{name}'])
                 for name, data in snapshots.items()]

    original = json.loads(snapshots['wall_validation.json'])
    if original['project_design_approval'] is not False:
        raise ValueError('Expected archived diagnostic evidence with no project approval')
    matrix = _csv_rows(snapshots['validation_matrix.csv'], ('check', 'status', 'required_evidence'))
    by_check = {row['check']: {key: row[key] for key in ('status', 'required_evidence')} for row in matrix}
    if len(matrix) != len(by_check) or by_check != original['checks']:
        raise ValueError('The archived validation matrix differs from the JSON checks')
    with Image.open(BytesIO(snapshots['wall_diagnostics.png']), formats=['PNG']) as figure:
        figure.verify()
        figure_size = list(figure.size)
    return snapshots, artifacts, original, figure_size


def read_wall_history(data):
    """Read finite archived displacement and shear pairs. [REF docs/source/tools/audit_lu_wall_archive.py.md]"""
    columns = ('displacement_m', 'base_shear_kN')
    rows = _csv_rows(data, columns)
    history = [tuple(float(row[key]) for key in columns) for row in rows]
    if not all(math.isfinite(value) for row in history for value in row):
        raise ValueError('Nonfinite data in the retained wall history')
    return history


def _audit():
    snapshots, artifacts, original, figure_size = audit_wall_artifacts(ARCHIVE, FILES, _source_bytes)
    route = original['routes']['lu2015']
    if set(original['routes']) != {'lu2015'} or route['status'] != 'FAILED':
        raise ValueError('Expected the archived failed Lu route')
    history = read_wall_history(snapshots['lu_numerical_history.csv'])
    stopped_at = re.fullmatch(r'Lu cyclic increment failed at (\S+) m; partial converged rows retained', route['error'])
    if not stopped_at or float(stopped_at[1]) != history[-1][0]:
        raise ValueError('The archived stop displacement differs from the last saved sample')

    displacement, shear = zip(*history)
    return dict(schema='LU_WALL_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_ARTIFACT_CHECK_ONLY',
                release_manifest=MANIFEST, artifacts=artifacts, route_status=route['status'],
                evidence_status='FAILED_PARTIAL_HISTORY', error=route['error'], matrix_rows=len(original['checks']),
                history=dict(rows=len(history), final_displacement_m=displacement[-1], final_base_shear_kN=shear[-1],
                             min_displacement_m=min(displacement), max_displacement_m=max(displacement),
                             min_base_shear_kN=min(shear), max_base_shear_kN=max(shear)),
                saved_axial_equilibrium_status=original['checks']['axial_equilibrium']['status'],
                numeric_gravity_check_available='gravity_relative_error' in route,
                original_figure_size_px=figure_size, engineering_acceptance='NOT_VERIFIED'), snapshots


def publish_wall_archive(output_root, archive, case, report_name, report, snapshots, files):
    """Publish verified historical bytes. [REF docs/source/tools/audit_lu_wall_archive.py.md]"""
    owner = require_unlinked_export_path(output_root).resolve()
    if owner.is_relative_to(ROOT / archive):
        raise ValueError(f'Choose an output owner outside {archive}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', case, state='SOURCE_ONLY')
    try:
        for name, destination in files.items():
            with (run / destination).open('xb') as stream:
                stream.write(snapshots[name])
        atomic_json(run / '02_RESULTS' / report_name, report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the wall archive audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message=f'Historical evidence. See 02_RESULTS/{report_name}.')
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
        print(publish_wall_archive(args.output_root, ARCHIVE, 'LU_WALL_ARCHIVE', REPORT, report, snapshots, FILES))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        raise SystemExit(f'Lu wall archive audit failed: {exc}') from exc
