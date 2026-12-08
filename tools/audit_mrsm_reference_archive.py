"""Inspect the historical V143 MRSM figure and optionally publish a managed copy.

[REF docs/source/tools/audit_mrsm_reference_archive.py.md]
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

ARCHIVE = 'Verification_V143'
FIGURE = 'MRSM_comparison.png'
SCRIPT = 'test_v143.py'
RELEASE_MANIFESTS = tuple(
    Path('archive', 'previous_versions', 'MANIFEST', f'MANIFEST_V{version}.json')
    for version in (143, 144)
)


def _artifact_record(name, data, manifests):
    key = f'{ARCHIVE}\\{name}'
    digest = sha256(data).hexdigest()
    expected = {path: manifest.get(key) for path, manifest in manifests.items()}
    return {
        'path': f'{ARCHIVE}/{name}',
        'sha256': digest,
        'bytes': len(data),
        'release_sha256': expected,
        'matches_release_manifests': all(value == digest for value in expected.values()),
    }


def _audit():
    manifests = {
        path.as_posix(): json.loads(require_unlinked_export_path(ROOT / path).read_bytes())
        for path in RELEASE_MANIFESTS
    }
    if any(not isinstance(manifest, dict) for manifest in manifests.values()):
        raise ValueError('Expected an artifact map in each V143/V144 release manifest')
    png = require_unlinked_export_path(ROOT / ARCHIVE / FIGURE).read_bytes()
    script = require_unlinked_export_path(ROOT / ARCHIVE / SCRIPT).read_bytes()
    figure = _artifact_record(FIGURE, png, manifests)
    figure['png_readable'] = False
    try:
        with Image.open(BytesIO(png), formats=['PNG']) as image:
            image.load()
            figure.update(png_readable=True, width_px=image.width, height_px=image.height)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        pass
    return {
        'schema': 'MRSM_REFERENCE_ARCHIVE_AUDIT_V1',
        'assessment': 'HISTORICAL_ARTIFACT_INTEGRITY_ONLY',
        'figure': figure,
        'script': _artifact_record(SCRIPT, script, manifests),
        'archived_script_executed': False,
        'native_analysis_reproduced': False,
        'engineering_acceptance': 'NOT_VERIFIED',
    }, png


def _publish(root, report, png, figure_verified):
    owner = require_unlinked_export_path(root).resolve()
    if owner.is_relative_to(ROOT / ARCHIVE):
        raise ValueError(f'Choose an output owner outside {ARCHIVE}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'MRSM_REFERENCE_ARCHIVE',
                          state='SOURCE_ONLY')
    try:
        if figure_verified:
            with (run / '04_FIGURES' / FIGURE).open('xb') as stream:
                stream.write(png)
        atomic_json(run / '02_RESULTS' / 'MRSM_Reference_Audit.json', report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the reference audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN' if figure_verified else 'FAILED',
                       message='Historical artifact integrity only. See MRSM_Reference_Audit.json.')
    return run


def main(argv=None):
    """Audit archived bytes without running the script. [REF docs/source/tools/audit_mrsm_reference_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    args = parser.parse_args(argv)
    report, png = _audit()
    figure = report['figure']
    verified = figure['png_readable'] and figure['matches_release_manifests']
    if args.output_root is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_publish(args.output_root, report, png, verified))
    return 0 if verified else 1


if __name__ == '__main__':
    raise SystemExit(main())
