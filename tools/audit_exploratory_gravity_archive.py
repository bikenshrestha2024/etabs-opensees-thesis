"""Audit the saved V144 exploratory gravity checkpoints without running V144.

[REF docs/source/tools/audit_exploratory_gravity_archive.py.md]
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

ARCHIVE = 'Verification_V144'
RELEASE_MANIFEST = Path('archive/previous_versions/MANIFEST/MANIFEST_V144.json')
GRAVITY = 'Exploratory_Gravity_Check.json'
INVENTORY = 'Available_Inputs_Inventory.json'
STATUS = 'CHECK_STATUS.md'
REQUIRED = (GRAVITY, INVENTORY, STATUS)
SCRIPTS = ('gui_v144.py', 'plot_test_v144.py', 'test_v144.py')


def _artifact(name, data, manifest):
    actual = sha256(data).hexdigest()
    expected = manifest.get(f'{ARCHIVE}\\{name}')
    lf = data.replace(b'\r\n', b'\n')
    if expected == actual:
        match = 'EXACT'
    elif expected == sha256(lf).hexdigest():
        match = 'LF_NORMALIZED'
    elif expected == sha256(lf.replace(b'\n', b'\r\n')).hexdigest():
        match = 'CRLF_NORMALIZED'
    else:
        match = 'MISMATCH' if expected is not None else 'UNLISTED'
    return dict(path=f'{ARCHIVE}/{name}', sha256=actual, release_sha256=expected, release_match=match)


def _finite(record, key):
    value = record[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'Expected a finite numeric value for {key}')
    return value


def _checkpoint(record, state, source):
    if record['limit_state'] != state or record['gravity_frozen'] is not True:
        raise ValueError(f'Expected a frozen {state} checkpoint in {source}')
    applied = _finite(record, 'applied_vertical_load_kN')
    reaction = _finite(record, 'support_vertical_reaction_kN')
    reported = _finite(record, 'equilibrium_error_percent')
    tolerance = _finite(record, 'equilibrium_tolerance_percent')
    if applied <= 0 or tolerance <= 0:
        raise ValueError(f'Expected positive load and tolerance in {source}')
    calculated = 100.0 * abs(reaction - applied) / applied
    if not math.isclose(reported, calculated, rel_tol=1e-9, abs_tol=1e-12) or calculated > tolerance:
        raise ValueError(f'Total vertical equilibrium does not reproduce the stored check in {source}')
    context = record['gravity_context']
    if context['profile'] != 'AS_CONFIGURED':
        raise ValueError(f'Expected the archived AS_CONFIGURED preload in {source}')
    return dict(source=source, limit_state=state, gravity_profile=context['profile'],
                live_factor=_finite(context['factors'], 'Live'), roof_live_factor=_finite(context['factors'], 'Roof Live'),
                applied_vertical_load_kN=applied, support_vertical_reaction_kN=reaction,
                recorded_equilibrium_error_percent=reported, recalculated_equilibrium_error_percent=calculated,
                equilibrium_tolerance_percent=tolerance,
                max_downward_vertical_displacement_m=_finite(record, 'max_downward_vertical_displacement_m'),
                elapsed_seconds=_finite(record, 'elapsed_seconds'))


def _audit():
    manifest = json.loads(require_unlinked_export_path(ROOT / RELEASE_MANIFEST).read_bytes())
    if not isinstance(manifest, dict):
        raise ValueError('Expected an artifact map in the V144 release manifest')
    artifacts, findings = [], []
    contents = {}
    for name in (*REQUIRED, *SCRIPTS):
        data = require_unlinked_export_path(ROOT / ARCHIVE / name).read_bytes()
        artifact = _artifact(name, data, manifest)
        artifacts.append(artifact)
        if name in REQUIRED:
            if artifact['release_match'] in ('EXACT', 'LF_NORMALIZED', 'CRLF_NORMALIZED'):
                contents[name] = data
            else:
                findings.append(f'{name} does not match the V144 release manifest')
    checkpoints = {}
    if not findings:
        try:
            checkpoints = {
                'exploratory_gravity': _checkpoint(json.loads(contents[GRAVITY]), 'ULS', GRAVITY),
                'inventory_gravity': _checkpoint(json.loads(contents[INVENTORY])['gravity'], 'SLS', INVENTORY),
            }
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            findings.append(f'Could not validate saved checkpoints: {exc}')
    for artifact in artifacts:
        if artifact['path'].endswith('.py') and artifact['release_match'] in ('MISMATCH', 'UNLISTED'):
            findings.append(f"Archived script differs from the release record: {artifact['path']}")
    return dict(schema='EXPLORATORY_GRAVITY_ARCHIVE_AUDIT_V1',
                assessment='HISTORICAL_ARTIFACT_AND_TOTAL_VERTICAL_BALANCE_ONLY', artifacts=artifacts,
                checkpoints=checkpoints, findings=findings, archived_scripts_executed=False,
                transient_status='NO_COMPLETED_TRANSIENT_IN_ARCHIVE', engineering_acceptance='NOT_VERIFIED')


def _publish(root, report, valid):
    owner = require_unlinked_export_path(root).resolve()
    if owner.is_relative_to(ROOT / ARCHIVE):
        raise ValueError(f'Choose an output owner outside {ARCHIVE}')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'EXPLORATORY_GRAVITY_ARCHIVE', state='SOURCE_ONLY')
    try:
        atomic_json(run / '02_RESULTS' / 'Exploratory_Gravity_Archive_Audit.json', report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the historical gravity audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN' if valid else 'FAILED',
                       message='Historical evidence only. See Exploratory_Gravity_Archive_Audit.json.')
    return run


def main(argv=None):
    """Inspect the archived V144 records. [REF docs/source/tools/audit_exploratory_gravity_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    args = parser.parse_args(argv)
    report = _audit()
    valid = bool(report['checkpoints'])
    if args.output_root is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_publish(args.output_root, report, valid))
    return 0 if valid else 1


if __name__ == '__main__':
    raise SystemExit(main())
