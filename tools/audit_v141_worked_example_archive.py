"""Audit the saved V141 slab formulas, mesh demonstration and gravity summary.

[REF docs/source/tools/audit_v141_worked_example_archive.py.md]
"""
from __future__ import annotations

import argparse
from collections import Counter
from io import BytesIO
from itertools import islice
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.nbc105.constants import SUPERSEDED_GRAVITY_M_S2
from tools.run_v141_slab_benchmark import REPORT_NAME as BENCHMARK
from tools.run_v141_slab_benchmark import _validate_report
from tools.worked_example_archive_io import (
    CATALOG, MANIFEST, archive_inventory_with_workbooks, publish_archive, verified_bytes,
)

ARCHIVE = 'Worked_Example_V141'
CASE = 'WORKED_EXAMPLE_V141_ARCHIVE'
REPORT = 'V141_Worked_Example_Archive_Audit.json'
WORKBOOK = 'Slab_Load_Path_Formulas_V141.xlsx'
VALIDATION = 'V141_Formula_Validation.json'
GRAVITY = 'OpenSees_Complete_Gravity_Check_V118.json'
SURFACE_SHEET = 'Surface load formulas'
NODE_SHEET = 'Loaded node path'


def _layout_path(relative):
    if relative.name == VALIDATION:
        category = '06_REVIEW'
    else:
        category = {'.json': '02_RESULTS', '.xlsx': '03_EXCEL', '.png': '04_FIGURES'}[relative.suffix]
    return f'{category}/{relative.as_posix()}'


def _formula_count(row):
    return sum(isinstance(value, str) and value.startswith('=') for value in row)


def verify_node_paths(paths, surface_row, area_id, pattern, tags):
    """Check the four nodal references for each surface row. [REF docs/source/tools/audit_v141_worked_example_archive.py.md]"""
    expected = f"='{SURFACE_SHEET}'!L{surface_row}"
    if (len(paths) != 4 or len(tags) != 4 or len(set(tags)) != 4
            or any(row[:4] != (area_id, pattern, surface_row, tag) or row[7] != expected
                   for row, tag in zip(paths, tags))):
        raise ValueError(f'Loaded-node path disagrees with surface row {surface_row}')


def _surface_formula_checks(workbook):
    surface = workbook[SURFACE_SHEET].values
    nodes = workbook[NODE_SHEET].values
    if (next(surface, ())[:13] != (
            'Source area', 'Component', 'Pattern', 'Mesh cell', 'Area m2', 'Downward q kN per m2',
            'Gravity factor', 'Mass factor', 'Q unfactored kN', 'Applied kN', 'Mass tonnes',
            'Node share kN', 'Nodes',
    ) or next(nodes, ())[:8] != (
            'Source area', 'Pattern', 'Cell row', 'Node', 'X m', 'Y m', 'Z m', 'Applied nodal Fz kN downward',
    )):
        raise ValueError('Unexpected archived surface or loaded-node headers')
    surface_rows = Counter()
    formula_counts = Counter({SURFACE_SHEET: 0, NODE_SHEET: 0})
    live_gravity, live_mass = set(), set()
    pressure_loads = []
    for row_number, row in enumerate(surface, start=2):
        area_id, component, pattern, _, area, pressure, gravity_factor, mass_factor = row[:8]
        # Compare the archived formula text using the historical constant.
        expected_mass = f'=I{row_number}*H{row_number}/{SUPERSEDED_GRAVITY_M_S2}'
        expected = (f'=E{row_number}*F{row_number}', f'=I{row_number}*G{row_number}',
                    expected_mass, f'=J{row_number}/4')
        if row[8:12] != expected:
            raise ValueError(f'Unexpected archived surface formula at row {row_number}')
        if component == 'self_weight_floor':
            if pressure != f'=O{row_number}*P{row_number}*Q{row_number}':
                raise ValueError(f'Unexpected archived slab self-weight formula at row {row_number}')
            pressure = math.prod(row[14:17])
        elif component == 'area_load':
            pressure_loads.append(area * pressure * gravity_factor)
        else:
            raise ValueError(f'Unexpected archived slab load component at row {row_number}')
        if not all(math.isfinite(value) and value >= 0 for value in (area, pressure, gravity_factor, mass_factor)):
            raise ValueError(f'Invalid archived slab load input at row {row_number}')

        paths = tuple(islice(nodes, 4))
        tags = tuple(map(int, row[12].split(',')))
        verify_node_paths(paths, row_number, area_id, pattern, tags)
        formula_counts[SURFACE_SHEET] += _formula_count(row)
        formula_counts[NODE_SHEET] += sum(map(_formula_count, paths))
        surface_rows[pattern] += 1
        if pattern == 'Live':
            live_gravity.add(gravity_factor)
            live_mass.add(mass_factor)

    if next(nodes, None) is not None or not pressure_loads or not live_gravity:
        raise ValueError('Incomplete archived surface and node coverage')
    return dict(
        surface_rows_by_pattern=dict(surface_rows), surface_rows=surface_rows.total(),
        loaded_node_rows=4 * surface_rows.total(), checked_floor_pressure_sum_kN=math.fsum(pressure_loads),
        archived_live_gravity_factors=sorted(live_gravity), archived_live_mass_factors=sorted(live_mass),
    ), formula_counts


def _workbook_checks(raw, note):
    workbook = load_workbook(BytesIO(raw), read_only=True)
    try:
        details, counts = _surface_formula_checks(workbook)
        for sheet in workbook:
            if sheet.title not in counts:
                counts[sheet.title] = sum(map(_formula_count, sheet.values))
        recalculation_requested = workbook.calculation is not None and workbook.calculation.fullCalcOnLoad is True
    finally:
        workbook.close()

    for key in ('floor_load_formula_kN', 'floor_load_provenance_kN'):
        if not math.isclose(details['checked_floor_pressure_sum_kN'], note[key], rel_tol=0, abs_tol=1e-6):
            raise ValueError(f'Archived floor pressure differs from validation note field {key}')
    reported = note['formula_counts']
    count_differences = {name: dict(workbook=counts[name], note=reported[name])
                         for name in sorted(counts.keys() & reported.keys()) if counts[name] != reported[name]}
    return dict(
        **details, formula_counts=dict(counts), reported_formula_counts=reported,
        reported_sheets_missing_from_workbook=sorted(reported.keys() - counts.keys()),
        workbook_sheets_missing_from_report=sorted(counts.keys() - reported.keys()),
        shared_formula_count_differences=count_differences,
        recalculation_requested_on_open=recalculation_requested, excel_recalculation_verified=False,
    )


def _gravity_checks(gravity):
    applied, reactions, error = (gravity[key] for key in (
        'applied_vertical_load_kN', 'support_vertical_reaction_kN', 'equilibrium_error_percent',
    ))
    if (not all(math.isfinite(value) for value in (applied, reactions, error))
            or applied <= 0 or gravity['gravity_frozen'] is not True
            or abs(applied - reactions) > 1e-5
            or not math.isclose(error, 100 * abs(applied - reactions) / applied, rel_tol=0, abs_tol=1e-10)):
        raise ValueError('Inconsistent archived global gravity balance')
    return dict(scope='ARCHIVED_GLOBAL_BALANCE_ONLY', physical_support_identity='NOT_VERIFIED',
                applied_vertical_load_kN=applied, support_vertical_reaction_kN=reactions,
                equilibrium_error_percent=error, gravity_frozen=True)


def audit_archive():
    """Verify V141 source-only evidence. [REF docs/source/tools/audit_v141_worked_example_archive.py.md]"""
    artifacts, _ = archive_inventory_with_workbooks(ARCHIVE, _layout_path)
    note = json.loads(verified_bytes(artifacts[f'{ARCHIVE}/{VALIDATION}']))
    workbook = _workbook_checks(verified_bytes(artifacts[f'{ARCHIVE}/{WORKBOOK}']), note)
    raw_benchmark = verified_bytes(artifacts[f'{ARCHIVE}/{BENCHMARK}'])
    _validate_report(raw_benchmark)
    meshes = json.loads(raw_benchmark)['results']
    gravity = _gravity_checks(json.loads(verified_bytes(artifacts[f'{ARCHIVE}/{GRAVITY}'])))
    return dict(
        schema='V141_WORKED_EXAMPLE_ARCHIVE_AUDIT_V1', assessment='HISTORICAL_SLAB_LOAD_PATH_EVIDENCE',
        engineering_acceptance='NOT_VERIFIED', publication='INDEX_ONLY', release_manifest=MANIFEST,
        workbook_catalog=CATALOG, artifact_count=len(artifacts),
        release_matches=dict(Counter(item['release_match'] for item in artifacts.values())),
        artifacts=list(artifacts.values()), workbook=workbook, gravity=gravity,
        slab_benchmark=dict(scope='ISOLATED_SLAB_MESH_DEMONSTRATION',
                            mesh_subdivisions=[row['subdivisions'] for row in meshes],
                            total_load_kN=meshes[0]['total_load_kN'], finest_mesh=meshes[-1]),
    )


def main(argv=None):
    """Run the V141 archive audit. [REF docs/source/tools/audit_v141_worked_example_archive.py.md]"""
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
                                  archive_roots=(ARCHIVE, f'excel/historical/{ARCHIVE}'),
                                  copy_artifacts=args.copy_artifacts))
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, InvalidFileException) as exc:
        parser.exit(1, f'V141 archive audit failed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
