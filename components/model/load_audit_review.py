"""Publish read-only copies of the ETABS and assembled load audits.

[REF docs/source/components/model/load_audit_review.py.md]
"""
import argparse
import hashlib
import json
import math
import os
import re
import tempfile
from collections import defaultdict
from pathlib import Path

from components.model.load_case_purpose import (
    GRAVITY_ONLY_FACTORS, NBC105_2025_SOURCE, SEISMIC_FACTORS, classify_load_pattern,
)
from components.nbc105.constants import GRAVITY_M_S2

RAW = 'OpenSees_Load_Conversion_Audit.json'
ASSEMBLED = 'LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json'
CONFIG = 'OpenSees_Complete_Model_Config_V118.json'
MODEL = 'OpenSees_Complete_Model_Data_V118.json'
BUILDER = 'OpenSees_Complete_Nonlinear_Model.py'
SIGNED = 'is16700_initial_pdelta_plus_minus_cases_completed'


def _detached_components(cells, connected_nodes):
    neighbors = defaultdict(set)
    for cell in cells:
        for node in cell:
            neighbors[node].update(cell)
    unvisited = set(neighbors)
    detached = 0
    while unvisited:
        start = unvisited.pop()
        pending = [start]
        connected = start in connected_nodes
        while pending:
            node = pending.pop()
            new_nodes = neighbors[node] & unvisited
            connected |= bool(new_nodes & connected_nodes)
            unvisited.difference_update(new_nodes)
            pending.extend(new_nodes)
        detached += not connected
    return detached


def _slab_load_ledger(data, floor_objects):
    if 'load_provenance' not in data:
        return {}, None, None
    by_floor = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    by_node = defaultdict(float)
    for row in data['load_provenance']:
        force = float(row['downward_kN'])
        if not math.isfinite(force):
            raise ValueError('The saved load provenance contains a nonfinite force.')
        by_node[row['pattern'], int(row['node'])] += force
        source = row.get('source')
        z = floor_objects.get(source)
        if z is not None and row['component'] in ('area_load', 'self_weight_floor'):
            by_floor[z][row['pattern']][row['component']] += force
    max_error = 0.0
    count = 0
    for pattern, nodes in data.get('unfactored_patterns', {}).items():
        for node, vector in nodes.items():
            expected = by_node.pop((pattern, int(node)), 0.0)
            actual = -float(vector[2])
            max_error = max(max_error, abs(actual - expected))
            count += not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-8)
    for expected in by_node.values():
        max_error = max(max_error, abs(expected))
        count += abs(expected) > 1e-8
    return by_floor, max_error, count


def review_slab_transfer(data):
    """Check slab connectivity and signed vertical loads on the saved assembly.

    [REF docs/source/components/model/load_audit_review.py.md]
    The per-pattern, per-node check compares unfactored kN with the original
    assembly provenance. Positive values in the slab load table act downward.
    Shared node IDs establish topology, not actual interface force sharing.
    """
    xyz = {int(tag): point for tag, point in data['nodes'].items()}
    rigid_nodes = {int(node) for group in data['diaphragms'] for node in group['slave_node_tags']}
    diaphragm_names = defaultdict(list)
    storeys = defaultdict(set)
    for group in data['diaphragms']:
        z = round(group['master_xyz'][2], 7)
        diaphragm_names[z].append(group.get('diaphragm_name') or str(group['master_tag']))
        if group.get('storey_number') is not None:
            storeys[z].add(int(group['storey_number']))
    frame_nodes = defaultdict(set)
    for frame in data['frames']:
        frame_nodes[frame['category']].update(frame['nodes'])
    wall_nodes = set()
    floor_cells = defaultdict(list)
    floor_objects = {}
    for shell in data['shells']:
        if shell['category'] == 'SHEAR WALL':
            wall_nodes.update(shell['nodes'])
        if shell['category'] != 'FLOOR':
            continue
        elevations = {round(xyz[node][2], 7) for node in shell['nodes']}
        if len(elevations) != 1:
            raise ValueError(f"Floor shell object {shell['object']} has multiple node elevations.")
        z = elevations.pop()
        source = f"AREA:{shell['object']}"
        if floor_objects.setdefault(source, z) != z:
            raise ValueError(f"Floor shell object {shell['object']} occurs on more than one level.")
        floor_cells[z].append(shell)
    structural_nodes = wall_nodes.union(*frame_nodes.values())
    by_floor, max_error, count = _slab_load_ledger(data, floor_objects)
    floors = []
    for z, shells in sorted(floor_cells.items()):
        cells = [shell['nodes'] for shell in shells]
        nodes = {node for cell in cells for node in cell}
        floors.append(dict(
            elevation_m=z, diaphragms=tuple(diaphragm_names[z]), storeys=tuple(sorted(storeys[z])),
            slab_cells=len(cells), slab_area_m2=math.fsum(shell['area'] for shell in shells),
            slab_nodes=len(nodes), rigid_slab_nodes=len(nodes & rigid_nodes),
            beam_nodes=len(nodes & frame_nodes['BEAM']), column_nodes=len(nodes & frame_nodes['COLUMN']),
            wall_nodes=len(nodes & wall_nodes),
            detached_slab_components=_detached_components(cells, structural_nodes),
            slab_loads={pattern: dict(parts) for pattern, parts in by_floor.get(z, {}).items()},
        ))
    return dict(floors=floors, ledger_max_error_kN=max_error, ledger_mismatch_nodes=count)


def _read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def _story_key(story):
    return re.sub(r'[^a-z0-9]', '', story.casefold()).replace('storey', 'story')


def _add_review(row, force_z, config, *, story='', elevation=None, shared_roof=False):
    pattern = row['pattern']
    declared = config.get('seismic_load_categories', {}).get(pattern)
    category = classify_load_pattern(pattern, explicit_category=declared)
    gravity = GRAVITY_ONLY_FACTORS.get(category)
    preload = row.get('gravity_factor', config.get('gravity_factors', {}).get(pattern))
    mass = row.get('seismic_mass_weight_factor', config.get('mass_factors', {}).get(pattern))
    # Each contribution starts with the original force. Seismic weight is positive for a downwards load.
    review = {
        'native_story': story, 'elevation_m': elevation, 'pattern_category': category,
        'category_basis': 'Explicit configuration' if declared else 'Native load-pattern name',
        'is_shared_live_on_roof': shared_roof,
        'assignment_evidence': 'Model author confirmed a shared Live pattern on this roof level' if shared_roof else '',
        'occupancy_status': 'VERIFY_NBC_ROOF_CLASSIFICATION' if shared_roof else 'SOURCE_PATTERN_REVIEW',
        'configured_seismic_factors_match_pattern_basis':
            None if category not in SEISMIC_FACTORS else preload == mass == SEISMIC_FACTORS[category],
        'unfactored_global_z_kN': force_z,
        'full_gravity_factor': gravity,
        'seismic_preload_factor': preload,
        'seismic_mass_weight_factor': mass,
        'full_gravity_global_z_kN': force_z * gravity if gravity is not None else None,
        'seismic_preload_global_z_kN': force_z * preload if preload is not None else None,
        'seismic_mass_weight_kN': -force_z * mass if mass is not None else None,
    }
    if shared_roof:
        roof = SEISMIC_FACTORS['ROOF_LIVE']
        review.update(if_roof_live_seismic_factor=roof, if_roof_live_preload_global_z_kN=force_z * roof,
                      if_roof_live_seismic_mass_weight_kN=-force_z * roof)
    row['load_purpose_review'] = review


def _build_reports(source, shared_roof_story):
    raw, raw_sha = _read(source / RAW)
    assembled, assembled_sha = _read(source / ASSEMBLED)
    config, config_sha = _read(source / CONFIG)
    provenance = {
        'etabs_load_conversion_sha256': raw_sha, 'assembled_load_path_sha256': assembled_sha,
        'selected_config_sha256': config_sha, 'source_edb': raw.get('source_edb'),
        'full_gravity_basis': 'GRAVITY_1.0D_1.0L',
        'seismic_preload_basis': 'SEISMIC_SOURCE, NBC 105:2025 §9.3.1.2 and §5.2',
        'seismic_mass_basis': 'NBC 105:2025 p. 30, §5.2, Table 5-1',
        'code_url': NBC105_2025_SOURCE, 'author_declared_shared_live_roof_story': shared_roof_story,
    }
    story_by_id = {}
    for record in raw.get('raw_area_api', ()):
        if record.get('kind') == 'uniform_load_sets':
            for item in record.get('assignments', ()):
                story_by_id[str(item['uniquename'])] = item['story']
    places = {}
    for row in raw.get('applied_area_loads', ()):
        obj = str(row['object'])
        story = story_by_id.get(obj, '')
        xyz = raw.get('coordinates', {})
        zs = {round(xyz[n][2], 9) for n in row.get('node_names', ()) if n in xyz}
        elevation = next(iter(zs)) if len(zs) == 1 else None
        places[obj] = story, elevation
        roof = bool(shared_roof_story and _story_key(story) == _story_key(shared_roof_story)
                    and row['pattern'].casefold() == 'live')
        _add_review(row, row['total_force_raw_units'], config, story=story, elevation=elevation, shared_roof=roof)
    for row in raw.get('applied_frame_loads_as_equivalent_nodal_forces', ()):
        _add_review(row, row['node_1_Fz_kN'] + row['node_2_Fz_kN'], config)
    for row in assembled.get('area_load_records', ()):
        story, elevation = places.get(str(row['object']), ('', None))
        roof = bool(shared_roof_story and _story_key(story) == _story_key(shared_roof_story)
                    and row['pattern'].casefold() == 'live')
        _add_review(row, row['unfactored_vertical_force_kN'], config,
                    story=story, elevation=elevation, shared_roof=roof)
    if shared_roof_story and not any(row['load_purpose_review']['is_shared_live_on_roof']
                                     for row in raw.get('applied_area_loads', ())):
        raise ValueError(f'No extracted generic Live assignments found for {shared_roof_story}.')
    ledger = []
    if (source / MODEL).is_file():
        model, model_sha = _read(source / MODEL)
        provenance['selected_model_sha256'] = model_sha
        provenance['selected_model_config_sha256'] = model.get('config_sha256')
        provenance['selected_model_config_matches'] = model.get('config_sha256') == config_sha
        if provenance['selected_model_config_matches']:
            for pattern, vectors in model.get('unfactored_patterns', {}).items():
                row = {'pattern': pattern}
                _add_review(row, math.fsum(vector[2] for vector in vectors.values()), config)
                ledger.append(row)
            provenance['saved_model_downward_preload_kN'] = model.get('total_downward_load_kN')
            if 'nodal_mass' in model:
                provenance['saved_total_nodal_seismic_weight_kN'] = (
                    math.fsum(model['nodal_mass'].values()) * GRAVITY_M_S2)
    raw['load_review_provenance'] = {**provenance, 'seismic_factor_evidence': 'Selected model configuration'}
    assembled['load_review_provenance'] = {
        **provenance, 'seismic_factor_evidence': 'Saved row factors, selected model configuration for legacy gaps',
    }
    return raw, assembled, provenance, ledger


def _reconcile_areas(raw_rows, assembled_rows):
    def by_area(rows):
        groups = defaultdict(list)
        for row in rows:
            groups[(str(row['object']), row['pattern'])].append(row['load_purpose_review']['unfactored_global_z_kN'])
        return groups

    raw, assembled = by_area(raw_rows), by_area(assembled_rows)
    records = []
    for key in sorted(raw.keys() | assembled.keys()):
        source, target = raw.get(key, []), assembled.get(key, [])
        source_z, target_z = math.fsum(source), math.fsum(target)
        if not source or not target:
            status = 'Missing source or assembled row'
        elif len(source) != len(target) or not math.isclose(source_z, target_z, rel_tol=1e-9, abs_tol=1e-7):
            status = 'Review row count or force'
        elif len(source) > 1:
            status = 'Matched total; review multiple assignments'
        else:
            status = 'Matched'
        records.append((*key, len(source), len(target), source_z, target_z, target_z - source_z, status))
    return records


_HEADERS = (
    ('native_story', 'ETABS storey'), ('elevation_m', 'Elevation (m)'), ('pattern_category', 'Pattern category'),
    ('category_basis', 'Classification basis'),
    ('unfactored_global_z_kN', 'Original Fz (kN)'), ('full_gravity_factor', 'Full gravity factor'),
    ('full_gravity_global_z_kN', 'Full gravity Fz (kN)'), ('seismic_preload_factor', 'Seismic preload factor'),
    ('seismic_preload_global_z_kN', 'Seismic preload Fz (kN)'), ('seismic_mass_weight_factor', 'Seismic mass factor'),
    ('seismic_mass_weight_kN', 'Seismic weight (kN)'), ('assignment_evidence', 'Project assignment evidence'),
    ('occupancy_status', 'Occupancy review'), ('if_roof_live_seismic_factor', 'If NBC roof live'),
    ('if_roof_live_preload_global_z_kN', 'If roof live preload Fz (kN)'),
    ('if_roof_live_seismic_mass_weight_kN', 'If roof live weight (kN)'),
)


def export_load_review(source, destination, *, shared_roof_story=None):
    """Write three-purpose JSON and Excel reviews from a selected saved export.

    [REF docs/source/components/model/load_audit_review.py.md]
    """
    from openpyxl import Workbook
    from components.model.case_review_workbook import _sheet
    from components.model.readiness_gui import evidence_inventory

    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination:
        raise ValueError('Use a separate review folder to preserve the original audit files.')
    raw, assembled, basis, ledger = _build_reports(source, shared_roof_story)
    reconciliation = _reconcile_areas(raw.get('applied_area_loads', ()), assembled['area_load_records'])
    if ledger and all(row['load_purpose_review']['full_gravity_global_z_kN'] is not None for row in ledger):
        basis['full_gravity_from_unfactored_model_ledger_kN'] = -math.fsum(
            row['load_purpose_review']['full_gravity_global_z_kN'] for row in ledger)
    book = Workbook(write_only=True)
    roof_rows = [row['load_purpose_review'] for row in assembled['area_load_records']
                 if row['load_purpose_review']['is_shared_live_on_roof']]
    if roof_rows:
        basis['shared_roof_story_live_rows'] = len(roof_rows)
        basis['shared_roof_story_live_objects'] = len({
            str(row['object']) for row in assembled['area_load_records']
            if row['load_purpose_review']['is_shared_live_on_roof']})
        basis['if_nbc_roof_live_reduction_in_preload_kN'] = -math.fsum(
            row['seismic_preload_global_z_kN'] - row['if_roof_live_preload_global_z_kN']
            for row in roof_rows if row['seismic_preload_global_z_kN'] is not None)
        basis['if_nbc_roof_live_reduction_in_seismic_weight_kN'] = math.fsum(
            row['seismic_mass_weight_kN'] - row['if_roof_live_seismic_mass_weight_kN']
            for row in roof_rows if row['seismic_mass_weight_kN'] is not None)
    basis['area_object_pattern_keys'] = len(reconciliation)
    basis['matched_single_area_rows'] = sum(row[-1] == 'Matched' for row in reconciliation)
    for report in (raw, assembled):
        report['load_review_provenance'].update(basis)
    _sheet(book, 'Basis', ('Item', 'Value'), (*basis.items(), (
        'Sign convention', 'Downward Fz is negative. Seismic weight is positive.'),
        ('Scope', 'Load inventories and model ledger. Compare native solved reactions by run identity.')),
           column_widths=(53, 100))
    _sheet(book, 'Area reconciliation', ('ETABS object', 'Load pattern', 'Source rows', 'Assembled rows',
                                        'Source Fz (kN)', 'Assembled Fz (kN)', 'Difference (kN)', 'Status'),
           reconciliation)
    for title, rows, source_columns in (
        ('ETABS area loads', raw.get('applied_area_loads', ()), (
            ('area_m2', 'Area (m²)'), ('value', 'ETABS assignment value'),
            ('direction_code', 'ETABS direction code'), ('api', 'ETABS API'),
            ('load_set', 'ETABS load set'), ('load_set_scale', 'ETABS load-set scale'),
        )),
        ('ETABS frame loads', raw.get('applied_frame_loads_as_equivalent_nodal_forces', ()), ()),
        ('Assembled area loads', assembled['area_load_records'], (
            ('area_m2', 'Area (m²)'), ('q_global_z_kN_m2', 'Global Z pressure (kN/m²)'),
        )),
        ('Model ledger by pattern', ledger, ()),
    ):
        _sheet(book, title, ('ETABS object', 'Load pattern', *(label for _, label in source_columns + _HEADERS)),
               ((row.get('object'), row['pattern'], *(row.get(key) for key, _ in source_columns),
                 *(row['load_purpose_review'].get(key) for key, _ in _HEADERS))
                for row in rows))
    signed = evidence_inventory(source / BUILDER)['checks'][SIGNED] if (source / BUILDER).is_file() else {}
    _sheet(book, 'Signed P-Delta', ('Source path', 'SHA-256', 'Model identity', 'Evidence status',
                                   'Reported converged cases', 'Saved input fingerprints',
                                   'Expected fingerprint', 'State transfer'),
           ((item['path'], item['sha256'], item['model_identity'], item.get('signed_case_artifacts'),
             ', '.join(item.get('reported_converged_cases', ())),
             ', '.join(item.get('saved_input_fingerprints', ())), item.get('expected_input_sha256'),
             item.get('signed_pdelta_state_transfer')) for item in signed.get('files', ())),
           column_widths=(66, 66, 28, 60, 59, 66, 66, 28))
    destination.mkdir(parents=True, exist_ok=True)
    filename = 'Case_Load_Purpose_Review.xlsx'
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        stage = Path(tmp)
        book.save(stage / filename)
        for name, payload in ((RAW, raw), (ASSEMBLED, assembled)):
            (stage / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        for name in (RAW, ASSEMBLED, filename):
            os.replace(stage / name, destination / name)
    return destination / filename


def main():
    """Export saved load audits. [REF docs/source/components/model/load_audit_review.py.md]"""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('case_folder', type=Path)
    cli.add_argument('review_folder', type=Path)
    cli.add_argument('--shared-roof-story', help='Storey whose generic Live roof assignment the model author confirmed')
    args = cli.parse_args()
    print(export_load_review(args.case_folder, args.review_folder, shared_roof_story=args.shared_roof_story))


if __name__ == '__main__':
    main()
