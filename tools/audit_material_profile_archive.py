"""Audit V159 material profile evidence and optionally publish a managed copy.

[REF docs/source/tools/audit_material_profile_archive.py.md]
"""
from __future__ import annotations

import argparse
import ast
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile

from openpyxl import load_workbook
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

ARCHIVE = 'Verification_V159'
WORKBOOKS = f'excel/historical/{ARCHIVE}'
WORKBOOK = 'Parameter_Study.xlsx'
REPORT = 'Material_Profile_Archive_Audit.json'
FAILED_CASE = 'PEER_Web_ESFI_Patch'
NONFINITE_CASE = 'PEER_Web_SteelMPF'
COMPLETED = {
    'Fit_Steel02': 'Steel02', 'Official_Concrete01': 'Concrete01',
    'Official_Concrete02': 'Concrete02', 'Official_ConcreteCM': 'ConcreteCM',
    'Official_FVD': 'FVD', 'Official_SteelMPF': 'SteelMPF',
    'PEER_Web_ConcreteCM': 'ConcreteCM', NONFINITE_CASE: 'SteelMPF',
}
BASE_FILES = {
    'Selected_Card.json': '00_INPUT_SOURCE', 'Native_Materials_kN_m.py': '00_INPUT_SOURCE',
    'Parameter_Provenance.csv': '06_REVIEW', 'Basis.md': '06_REVIEW',
}
COMPLETE_FILES = {
    'Native_Command_Trace.txt': '06_REVIEW', 'report.json': '02_RESULTS',
    'response.csv': '02_RESULTS', 'response.png': '04_FIGURES', 'run.log': '01_LOGS',
}
FAILURE_FILES = {
    'failure.json': '02_RESULTS', 'partial_wall_response.csv': '02_RESULTS', 'run.log': '01_LOGS',
}


def _source_bytes(path):
    return require_unlinked_export_path(ROOT / path).read_bytes()


def _read_json(data):
    def reject(value):
        raise ValueError(f'Invalid JSON constant {value}')

    return json.loads(data, parse_constant=reject)


def _read_history(data, *, allow_nonfinite=False):
    reader = csv.reader(StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, [])
    if len(set(header)) != len(header) or not {'step', 'x', 'y'}.issubset(header):
        raise ValueError('Invalid archived response CSV header')
    rows = []
    invalid_steps = []
    for step, record in enumerate(reader):
        if len(record) != len(header):
            raise ValueError(f'Invalid response shape at step {step}')
        values = tuple(map(float, record))
        if values[header.index('step')] != step:
            raise ValueError(f'Unexpected response step {step}')
        invalid = {key for key, value in zip(header, values) if not math.isfinite(value)}
        if invalid:
            if not allow_nonfinite or invalid != {'y', 'tangent'}:
                raise ValueError(f'Unexpected nonfinite response at step {step}')
            invalid_steps.append(step)
        rows.append(values)
    if not rows:
        raise ValueError('Empty archived response')
    return header, rows, invalid_steps


def _compare_workbook(data, header, rows, *, stress):
    from openpyxl.utils import get_column_letter

    workbook = load_workbook(BytesIO(data), read_only=True)
    blank_cells = 0
    try:
        cells = iter(workbook['Response'].values)
        expected_header = header + (['Stress kN/m2'] if stress else [])
        if next(cells, None) != tuple(expected_header):
            raise ValueError('Response worksheet header differs from the archived CSV')
        stress_col = get_column_letter(header.index('y') + 1)
        for row_number, (row, sheet) in enumerate(zip(rows, cells, strict=True), start=2):
            if len(sheet) != len(expected_header):
                raise ValueError(f'Invalid Response worksheet width at row {row_number}')
            for value, cell in zip(row, sheet):
                if not math.isfinite(value) and cell is None:
                    blank_cells += 1
                elif (type(cell) not in (float, int) or not math.isfinite(value)
                      or not math.isclose(value, cell, rel_tol=1e-12, abs_tol=1e-12)):
                    raise ValueError(f'Response worksheet differs from CSV at row {row_number}')
            if stress and sheet[-1] != f'={stress_col}{row_number}*1000':
                raise ValueError(f'Unexpected stress conversion formula at row {row_number}')
    finally:
        workbook.close()
    return blank_cells


def _audit():
    artifacts = {}
    payloads = {}

    def retain(source, destination):
        data = _source_bytes(source)
        artifacts[source] = dict(source=source, published_path=destination,
                                 sha256=sha256(data).hexdigest(), bytes=len(data))
        payloads[destination] = data
        return data

    summary = _read_json(retain(f'{ARCHIVE}/Native_Profile_Checks.json', '06_REVIEW/Native_Profile_Checks.json'))
    gui = _read_json(retain(f'{ARCHIVE}/GUI_Checks.json', '06_REVIEW/GUI_Checks.json'))
    workbook_catalog = {
        item['path']: item for item in _read_json(_source_bytes('excel/WORKBOOK_CATALOG.json'))['workbooks']
        if item['path'].startswith(WORKBOOKS + '/')
    }
    workers = summary['results']
    if set(workers) != set(COMPLETED) | {FAILED_CASE} or gui['project_validation'] is not False:
        raise ValueError('Unexpected V159 worker inventory or project validation status')

    cases = {}
    for name, model in {**COMPLETED, FAILED_CASE: 'SFI_MVLEM_3D', 'Export_Check': 'ConcreteCM'}.items():
        files = dict(BASE_FILES)
        if name in COMPLETED:
            files.update(COMPLETE_FILES)
        elif name == FAILED_CASE:
            files.update(FAILURE_FILES)
        data = {filename: retain(f'{ARCHIVE}/{name}/{filename}', f'{role}/{name}/{filename}')
                for filename, role in files.items()}
        card = _read_json(data['Selected_Card.json'])
        if card['model'] != model or card['profile_id'] != ('Official_ConcreteCM' if name == 'Export_Check' else name):
            raise ValueError(f'{name}: archived card identity differs')
        ast.parse(data['Native_Materials_kN_m.py'])
        if name == 'Export_Check':
            cases[name] = dict(model=model, evidence_status='SOURCE_EXPORT_ONLY')
            continue
        worker = workers[name]
        if name == FAILED_CASE:
            failure = _read_json(data['failure.json'])
            if (worker != {'exit_code': 1, 'status': 'FAILED'} or failure['status'] != 'FAILED'
                    or failure['project_transfer_approved'] is not False
                    or card['wall_formulation'] != 'E_SFI_MVLEM_3D'
                    or 'cyclic step 31 failed: -3' not in failure['error']
                    or not data['run.log'].decode('utf-8-sig').rstrip().endswith(failure['error'])):
                raise ValueError(f'{name}: archived failure records disagree')
            _, rows, _ = _read_history(data['partial_wall_response.csv'])
            if len(rows) != 31:
                raise ValueError(f'{name}: partial history count differs from the saved failed step')
            cases[name] = dict(model=model, worker_status='FAILED', evidence_status='FAILED_PARTIAL_HISTORY',
                               error=failure['error'], response_rows=len(rows))
            continue
        report = _read_json(data['report.json'])
        reported_input = {key: value for key, value in report['input'].items() if key != '_output'}
        log_report, _ = json.JSONDecoder().raw_decode(data['run.log'].decode('utf-8-sig').lstrip())
        if (worker != {'exit_code': 0, 'status': 'COMPLETED'} or log_report != report
                or report['status'] != 'NUMERICAL_PARAMETER_STUDY'
                or report['project_transfer_approved'] is not False or reported_input != card):
            raise ValueError(f'{name}: archived card, report or worker status differs')
        path = f'{WORKBOOKS}/{name}/{WORKBOOK}'
        workbook = retain(path, f'03_EXCEL/{name}/{WORKBOOK}')
        registered = workbook_catalog[path]
        if (artifacts[path]['sha256'] != registered['sha256'] or len(workbook) != registered['bytes']
                or registered['legacy_path'] != f'{ARCHIVE}/{name}/{WORKBOOK}'):
            raise ValueError(f'{name}: workbook catalog SHA-256, size or original path mismatch')
        header, rows, invalid = _read_history(data['response.csv'], allow_nonfinite=name == NONFINITE_CASE)
        blanks = _compare_workbook(workbook, header, rows, stress=model != 'FVD')
        if name == NONFINITE_CASE and (len(invalid), blanks) != (12, 24):
            raise ValueError(f'{name}: archived nonfinite samples or blank workbook cells differ')
        with Image.open(BytesIO(data['response.png']), formats=['PNG']) as figure:
            figure.verify()
        cases[name] = dict(model=model, worker_status='COMPLETED', response_rows=len(rows),
                           evidence_status='NONFINITE_HISTORY' if invalid else 'FINITE_NUMERICAL_HISTORY',
                           nonfinite_steps=invalid, blank_nonfinite_workbook_cells=blanks,
                           optimizer_recorded=bool(report['optimizer']))

    return dict(schema='MATERIAL_PROFILE_ARCHIVE_AUDIT_V1', engineering_acceptance='NOT_VERIFIED',
                assessment='ARCHIVED_ARTIFACT_CHECK_ONLY', historical_gui_checks=gui, cases=cases,
                artifacts=list(artifacts.values())), payloads


def _publish(output_root, report, payloads):
    owner = require_unlinked_export_path(output_root).resolve()
    if any(owner.is_relative_to(ROOT / archive) for archive in (ARCHIVE, WORKBOOKS)):
        raise ValueError('Choose an output owner outside the V159 archives')
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', 'MATERIAL_PROFILE_ARCHIVE', state='SOURCE_ONLY')
    try:
        for destination, payload in payloads.items():
            path = run / destination
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(payload)
        atomic_json(run / '02_RESULTS' / REPORT, report)
    except (OSError, ValueError):
        record_case_status(run, 'FAILED', message='Could not publish the V159 audit.')
        raise
    record_case_status(run, 'PREFLIGHT_ONLY_NO_SOLVER_RUN', message=f'Historical evidence. See 02_RESULTS/{REPORT}.')
    return run


def main(argv=None):
    """Check V159 saved evidence. [REF docs/source/tools/audit_material_profile_archive.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output-root', type=Path, help='Existing owner for a new diagnostics run')
    args = parser.parse_args(argv)
    report, payloads = _audit()
    if args.output_root is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_publish(args.output_root, report, payloads))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, csv.Error, BadZipFile) as exc:
        raise SystemExit(f'V159 archive audit failed: {exc}') from exc
