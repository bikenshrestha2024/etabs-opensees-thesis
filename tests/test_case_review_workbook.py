import json
import shutil
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from components.model.case_review_workbook import _relative_case, export_case_review
from components.model.model_data_workbook import export_model_data_workbook


def test_case_review_indexes_distinct_versions_and_all_locations(tmp_path):
    root = tmp_path / 'case'
    gravity = root / '02_GRAVITY' / 'RUNS' / 'ULS' / 'run1'
    gravity.mkdir(parents=True)
    initial = root / 'Evidence.json'
    initial.write_text(json.dumps({'formula': '=1+1', 'payload': 'x' * 33000}))
    shutil.copyfile(initial, gravity / initial.name)
    updated = gravity / 'other' / initial.name
    updated.parent.mkdir()
    updated.write_text(json.dumps({'formula': '=1+2', 'weight': 10}))
    (root / 'Broken.json').write_text('{')
    with ZipFile(gravity / 'review.zip', 'w') as archive:
        archive.writestr('copies/Evidence.json', initial.read_bytes())
        archive.writestr('archive-only.json', '{"archive_only": true}')
    output = export_case_review(root, tmp_path / 'review.xlsx', rows_per_sheet=2)
    with open(output, 'rb') as file:
        workbook = load_workbook(file, read_only=True)
        index = list(workbook['JSON index'].values)[1:]
        assert len(index) == 4
        copies = list(workbook['JSON source paths'].values)[1:]
        assert len(copies) == 6
        assert sum(row[3] == 'run1' for row in copies) == 4
        assert any(row[-1] == 'archive-only.json [entry 2]' for row in copies)
        assert {row[2] for row in index} == {'PARSED', 'UNREADABLE JSON'}
        tables = [sheet for sheet in workbook if sheet.title.startswith('Data ')]
        rows = [row for sheet in tables for row in list(sheet.values)[1:]]
        fragments = [row[5] for row in rows if row[1] == '/payload']
        assert json.loads(''.join(fragments)) == 'x' * 33000
        formula_cells = [row[4] for sheet in tables for row in list(sheet.rows)[1:]
                         if row[1].value == '/formula']
        assert all(cell.data_type == 's' for cell in formula_cells)
        assert {cell.value for cell in formula_cells} == {'=1+1', '=1+2'}
        workbook.close()
    workbook = load_workbook(output)
    link = workbook['JSON sheet ranges']['B2'].hyperlink
    assert link.location == "'Data 001'!A2"
    assert workbook['Wall references']['D2'].hyperlink.target == 'https://peer.berkeley.edu/publications/2015-12'
    workbook.close()


def test_wall_material_schedule_distinguishes_source_units_and_runtime(tmp_path):
    from components.nonlinear_time_history.material_source_sets import peer_single_source

    card = peer_single_source()
    draft = dict(basis='PEER_2015_12_SINGLE_SOURCE', concrete=card['wall_concrete'],
                 steel=card['wall_steel'], fsam=card['fsam'],
                 fsam_tags={'wall': 962000}, assumed_rho={'wall': .0074})
    (tmp_path / 'Research_Wall_Parameters.json').write_text(json.dumps(draft))
    run = dict(basis=draft['basis'], wall_steel=draft['steel'], serialized_model_sha256='f' * 64,
               wall_regions=[dict(property='wall', fsam_tag=962000, source_region='PEER_B3_WEB_NOT_BOUNDARY',
                                  reinforcement=dict(fsam_rouX_horizontal=.0074, fsam_rouY_vertical=.0074))])
    (tmp_path / 'Research_Material_Assignment_V161.json').write_text(json.dumps(run))
    output = export_case_review(tmp_path, tmp_path / 'review.xlsx')
    with open(output, 'rb') as file:
        workbook = load_workbook(file, read_only=True)
        values = list(workbook['Material value schedule'].values)[1:]
        for row in [r for r in values if r[3] == 'cR1']:
            assert row[5] == 18.5
            assert row[9] == .925
        assert {r[14] for r in values if r[3] == 'cR1'} == {'Draft driver input', 'Saved run assembly'}
        assert list(workbook['Run wall assignments'].values)[1][2] == 'f' * 64
        workbook.close()


def test_case_review_retains_baseline_mesh_when_runtime_map_is_absent(tmp_path):
    model = {'frames': [{}], 'nodes': {'1': [0, 0, 0], '2': [2, 0, 0],
                                      '3': [2, 0, 3], '4': [0, 0, 3]},
             'shells': [{'object': '7', 'category': 'SHEAR WALL', 'nodes': [1, 2, 3, 4], 'area': 6}]}
    (tmp_path / 'OpenSees_Complete_Model_Data_V118.json').write_text(json.dumps(model))
    assignment = {'etabs_area_object': '7', 'geometry_category': 'SHEAR WALL',
                  'assigned_property': 'Wall', 'thickness_m': .6}
    (tmp_path / 'OpenSees_Area_Section_Assignment_Audit.json').write_text(
        json.dumps({'assignments': [assignment]}))
    result = tmp_path / 'review.xlsx'
    export_case_review(tmp_path, result)
    wb = load_workbook(result, read_only=True)
    try:
        wall = list(wb['Shear walls'].values)[1]
        assert wall[8:11] == (1, 'Saved map unavailable', 6)
        mesh = list(wb['Area mesh'].values)[1]
        assert mesh[:5] == ('7', 'SHEAR WALL', 100002, None, '[1,2,3,4]')
    finally:
        wb.close()


def test_model_review_distinguishes_serialized_gravity_and_unfactored_loads(tmp_path):
    source = tmp_path / 'model.json'
    source.write_text(json.dumps({
        'base_z_m': 0, 'nodes': {'1': [0, 0, 0]}, 'frames': [], 'shells': [],
        'wall_base_restraint_policy': 'SOURCE_ONLY', 'supports': {'1': [1] * 6},
        'total_downward_load_kN': 13, 'gravity_by_pattern_kN': {'Dead': 10, 'Live': 3},
        'unfactored_patterns': {'Dead': {'1': [0, 0, -10]}, 'Live': {'1': [0, 0, -10]},
                               'Roof Live': {'1': [0, 0, -2]}},
        'nodal_mass': {'1': 15 / 9.81},
    }))
    wb = load_workbook(export_model_data_workbook(source, tmp_path / 'model.xlsx'), read_only=True)
    try:
        index = dict(wb['Model index'].iter_rows(min_row=2, max_col=2, values_only=True))
        assert index['Serialized gravity resultant (kN)'] == 13
        assert index['Serialized seismic weight incl. restrained nodes (kN)'] == 15
        assert index['Serialized restraint policy'] == 'SOURCE_ONLY'
        assert list(wb['Load totals'].values)[1:] == [
            ('Dead', 10, 10), ('Live', 3, 10), ('Roof Live', None, 2),
        ]
    finally:
        wb.close()


def test_archive_can_be_indexed_to_exact_exploratory_run():
    parent = '07_NONLINEAR_TIME_HISTORY/RUNS/EXPLORATORY_ULS'
    name = 'EXPLORATORY_FRAME_NL_20261212_213826'
    assert _relative_case(Path(f'{parent}/{name}/XY/Run.json')) == ('07_NONLINEAR_TIME_HISTORY', name)
