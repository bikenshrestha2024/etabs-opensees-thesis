"""Inspect the saved V160 sparse modal evidence and publish an optional copy.

[REF docs/source/tools/audit_sparse_modal_archive.py.md]
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

ARCHIVE = 'Verification_V160'
MANIFEST = 'MANIFEST_V167.json'
NOTE = 'archive/previous_versions/START_HERE/START_HERE_V160.md'
REPORT = 'Sparse_Modal_Archive_Audit.json'
RUNS = {
    'native': ('test160_native.log', None),
    'uls_preloaded': ('test160_preloaded_final.log', 'ULS'),
    'sls_preloaded': ('test160_sls.log', 'SLS'),
}
FILES = {
    f'{ARCHIVE}/test160_checks.json': '02_RESULTS/test160_checks.json',
    f'{ARCHIVE}/test160_regression.log': '01_LOGS/test160_regression.log',
    **{f'{ARCHIVE}/{filename}': f'01_LOGS/{filename}' for filename, _ in RUNS.values()},
    NOTE: '06_REVIEW/START_HERE_V160.md',
}
NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
GRAVITY = (rf'^\[GRAVITY\] PASS \| steps=(\d+) \| applied=({NUMBER}) kN'
           rf' \| support reactions=({NUMBER}) kN \| equilibrium error=({NUMBER})%'
           rf' \| max downward Uz=({NUMBER}) m \| frozen=True \| elapsed=({NUMBER}) s$')


def _source_bytes(path):
    return require_unlinked_export_path(ROOT / path).read_bytes()


def _release_record(path, data, entries):
    key = Path(path).name if path == NOTE else path
    entry = entries[key]
    lf = data.replace(b'\r\n', b'\n')
    digest = sha256(data).hexdigest()
    for match, candidate in (('EXACT', data), ('LF_NORMALIZED', lf),
                             ('CRLF_NORMALIZED', lf.replace(b'\n', b'\r\n'))):
        if len(candidate) == entry['bytes'] and sha256(candidate).hexdigest() == entry['sha256']:
            return dict(source=path, published_path=FILES[path], sha256=digest, bytes=len(data),
                        release_path=key, release_bytes=entry['bytes'], release_sha256=entry['sha256'],
                        release_match=match)
    raise ValueError(f'{path} does not match {MANIFEST}, including line-ending normalization')


def _capture(log, pattern, label):
    matches = re.findall(pattern, log, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f'Expected one {label} record in the V160 log')
    return matches[0]


def _finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Nonfinite archived numerical value')
    return number


def _read_modal(log, state):
    config = json.loads(_capture(log, r'^\[GRAVITY PROFILE\] (\{.*\})$', 'gravity profile'))
    if config['profile'] != 'AS_CONFIGURED' or any(
            type(value) not in (float, int) or not math.isfinite(value) for value in config['factors'].values()):
        raise ValueError('Expected an AS_CONFIGURED V160 gravity profile')
    solver, modes, nodes, elements = _capture(
        log, r'^\[EIGEN START\] solver=(\w+) modes=(\d+) nodes=(\d+) elements=(\d+)$', 'eigen start')
    equations, nonzeros, sparse_modes = map(int, _capture(
        log, r'^\[EIGEN SPARSE\] equations=(\d+) nonzeros=(\d+) modes=(\d+);.*$', 'sparse equations'))
    eigen_elapsed, residual = map(_finite, _capture(
        log, rf'^\[EIGEN COMPLETE\] sparse solve=({NUMBER})s max relative residual=({NUMBER})$',
        'sparse completion'))
    eigen_return_elapsed, returned = _capture(
        log, rf'^\[EIGEN RETURN\] elapsed=({NUMBER})s modes=(\d+)$', 'eigen return')
    modal_status, ux, uy, high_modes, reported_modal_elapsed = _capture(
        log, rf'^\[NBC105 MODAL\] (\w+) \| UX=({NUMBER})% \| UY=({NUMBER})%'
        rf' \| >=33Hz modes=(\d+) \| elapsed=({NUMBER})s$', 'modal participation')
    modal_elapsed = _finite(_capture(log, rf'^\[TIMING\] Modal analysis \| completed \| elapsed=({NUMBER}) s \|.*$',
                                    'completed modal timing'))
    if (solver != 'PythonSparse' or not int(modes) == sparse_modes == int(returned) > 0
            or modal_status != 'PASS' or not all(0 <= _finite(value) <= 100 for value in (ux, uy))):
        raise ValueError('Inconsistent archived sparse modal completion')

    gravity = None
    if state is not None:
        steps, applied, reactions, error, displacement, elapsed = _capture(log, GRAVITY, 'frozen gravity')
        gravity = dict(scope='REPORTED_GLOBAL_BALANCE_ONLY', steps=int(steps), applied_kN=_finite(applied),
                       support_reactions_kN=_finite(reactions), reported_error_percent=_finite(error),
                       max_downward_Uz_m=_finite(displacement), elapsed_s=_finite(elapsed), frozen=True)
    elif '[GRAVITY] ' in log:
        raise ValueError('Unexpected gravity checkpoint in V160 native log')

    return dict(limit_state=state, limit_state_source=NOTE if state else None, solver=solver,
                nodes=int(nodes), elements=int(elements), equations=equations, nonzeros=nonzeros,
                modes=int(modes), eigen_solve_elapsed_s=eigen_elapsed, max_relative_residual=residual,
                eigen_return_elapsed_s=_finite(eigen_return_elapsed), reported_modal_status=modal_status,
                cumulative_UX_percent=_finite(ux), cumulative_UY_percent=_finite(uy),
                modes_at_or_above_33_Hz=int(high_modes), reported_modal_elapsed_s=_finite(reported_modal_elapsed),
                modal_phase_elapsed_s=modal_elapsed, gravity_configuration=config, gravity_checkpoint=gravity)


def _audit():
    release = json.loads(_source_bytes(MANIFEST))
    if release['release'] != 'V167':
        raise ValueError('Expected the V167 archive manifest')
    manifest_paths = {str(Path(path).name) if path == NOTE else path for path in FILES}
    registered = [entry for entry in release['entries'] if entry['path'] in manifest_paths]
    if len(registered) != len(manifest_paths) or {entry['path'] for entry in registered} != manifest_paths:
        raise ValueError('Missing or duplicate V160 records in the release manifest')
    entries = {entry['path']: entry for entry in registered}
    snapshots = {path: _source_bytes(path) for path in FILES}
    artifacts = [_release_record(path, data, entries) for path, data in snapshots.items()]
    checks = json.loads(snapshots[f'{ARCHIVE}/test160_checks.json'])
    for key in ('sparse_vs_native_relative_error', 'esm_hand_case_ULS_kN', 'esm_hand_case_SLS_kN'):
        if type(checks[key]) not in (float, int) or _finite(checks[key]) < 0:
            raise ValueError(f'Invalid saved check: {key}')
    if type(checks['spectrum_boundary_checks']) is not int or checks['spectrum_boundary_checks'] < 1:
        raise ValueError('Invalid saved spectrum boundary check count')
    logs = {path: data.decode('utf-8-sig').replace('\r\n', '\n')
            for path, data in snapshots.items() if path.endswith('.log')}
    log = logs[f'{ARCHIVE}/test160_regression.log']
    count = int(_capture(log, rf'^Ran (\d+) tests in {NUMBER}s\n\nOK\s*\Z', 'successful regression summary'))
    runs = {label: _read_modal(logs[f'{ARCHIVE}/{filename}'], state)
            for label, (filename, state) in RUNS.items()}
    return dict(schema='SPARSE_MODAL_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_LOG_EVIDENCE_ONLY',
                release_manifest=MANIFEST, artifacts=artifacts, targeted_checks=checks, modal_runs=runs,
                historical_regression_tests_passed=count, engineering_acceptance='NOT_VERIFIED'), snapshots


def _publish(output_root, report, snapshots):
    owner = require_unlinked_export_path(output_root).resolve()
    if any(owner.is_relative_to(ROOT / archive) for archive in (ARCHIVE, Path(NOTE).parent)):
        raise ValueError('Choose an output owner outside Verification_V160 and the archived release notes')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'SPARSE_MODAL_ARCHIVE', state='SOURCE_ONLY')
    try:
        for source, destination in FILES.items():
            with (run / destination).open('xb') as stream:
                stream.write(snapshots[source])
        atomic_json(run / '02_RESULTS' / REPORT, report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the V160 audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message=f'Historical logs. See 02_RESULTS/{REPORT}.')
    return run


def main(argv=None):
    """Check V160 logs and optionally copy them. [REF docs/source/tools/audit_sparse_modal_archive.py.md]"""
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
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f'V160 archive audit failed: {exc}') from exc
