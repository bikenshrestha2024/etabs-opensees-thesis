"""Check the archived short wall diagnostics and optionally publish verified copies.

[REF docs/source/tools/audit_wall_results_archive.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from tools.audit_lu_wall_archive import MANIFEST, audit_wall_artifacts, publish_wall_archive, read_wall_history

ARCHIVE = 'Wall_Validation_Results'
REPORT = 'Wall_Results_Archive_Audit.json'
HISTORIES = {'kolozvari2023': 'esfi_numerical_history.csv', 'lu2015': 'lu_numerical_history.csv'}
FILES = {
    'wall_validation.json': '02_RESULTS/wall_validation.json',
    'validation_matrix.csv': '02_RESULTS/validation_matrix.csv',
    'wall_diagnostics.png': '04_FIGURES/wall_diagnostics.png',
    **{name: f'02_RESULTS/{name}' for name in HISTORIES.values()},
}


def _source_bytes(path):
    return require_unlinked_export_path(ROOT / path).read_bytes()


def _audit():
    snapshots, artifacts, original, figure_size = audit_wall_artifacts(ARCHIVE, FILES, _source_bytes)
    routes = original['routes']
    if routes.keys() != HISTORIES.keys():
        raise ValueError('Expected the archived E-SFI and Lu wall routes')
    observed = {}
    for name, filename in HISTORIES.items():
        route = routes[name]
        history = read_wall_history(snapshots[filename])
        gravity = route['gravity_relative_error']
        if (route['status'] != 'NUMERICAL_SMOKE_COMPLETED' or route['history_rows'] != len(history)
                or type(gravity) not in (int, float) or not math.isfinite(gravity) or gravity < 0):
            raise ValueError(f'{name}: archived completion, sample count or gravity error disagrees')
        displacement, shear = zip(*history)
        observed[name] = dict(status=route['status'], reported_gravity_relative_error=gravity,
                              history=dict(rows=len(history), min_displacement_m=min(displacement),
                                           max_displacement_m=max(displacement), min_base_shear_kN=min(shear),
                                           max_base_shear_kN=max(shear)))
    observed['lu2015']['saved_source_sha256'] = routes['lu2015']['source_sha256']
    report = dict(schema='WALL_RESULTS_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_SMOKE_EVIDENCE_ONLY',
                  release_manifest=MANIFEST, started_at=original['started_at'], artifacts=artifacts,
                  routes=observed, matrix_rows=len(original['checks']), original_figure_size_px=figure_size,
                  engineering_acceptance='NOT_VERIFIED')
    return report, snapshots


def main(argv=None):
    """Audit the archived short wall runs. [REF docs/source/tools/audit_wall_results_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    args = parser.parse_args(argv)
    report, snapshots = _audit()
    if args.output_root is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(publish_wall_archive(args.output_root, ARCHIVE, 'WALL_RESULTS_ARCHIVE', REPORT, report, snapshots, FILES))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        raise SystemExit(f'Wall results archive audit failed: {exc}') from exc
