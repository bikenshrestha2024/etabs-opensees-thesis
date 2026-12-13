import json
import shutil
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from components.model.case_review_workbook import _relative_case, export_case_review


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


def test_archive_can_be_indexed_to_exact_exploratory_run():
    parent = '07_NONLINEAR_TIME_HISTORY/RUNS/EXPLORATORY_ULS'
    name = 'EXPLORATORY_FRAME_NL_20261212_213826'
    assert _relative_case(Path(f'{parent}/{name}/XY/Run.json')) == ('07_NONLINEAR_TIME_HISTORY', name)


def test_nltha_companion_tracks_typed_leaves_and_source_failures(tmp_path):
    from hashlib import sha256
    from components.model.case_review_workbook import export_nltha_review

    source = tmp_path / 'results'
    for name in ('XY', 'YX', 'isolated_model'):
        (source / name).mkdir(parents=True)
    raw = (r'{"status":"INCOMPLETE","a/b~":[null,false,{},[],"=1+1","#REF!",'
           r'9007199254740993,0.1234567890123456789,0.005],"x\u0001y":"a\u0001b",'
           '"debug":"' + 'x' * 33000 + '"}').encode()
    for name in ('XY', 'YX', 'isolated_model'):
        (source / name / 'case.json').write_bytes(raw)
    for name, invalid in [('broken.JSON', b'{'), ('duplicate.json', b'{"a":1,"a":2}'),
                          ('nonfinite.json', b'[NaN]')]:
        (source / name).write_bytes(invalid)

    output = export_nltha_review(source, tmp_path / 'review.xlsx', rows_per_sheet=3)
    workbook = load_workbook(output)
    index = workbook['Sources']
    paths = {r[1].value: r for r in list(index.rows)[1:]}
    assert set(paths) == {'broken.JSON', 'duplicate.json', 'nonfinite.json', 'XY/case.json', 'YX/case.json'}
    assert all(paths[name][3].value == 'UNREADABLE JSON' for name in paths if '/' not in name)
    row = paths['XY/case.json']
    assert row[2].hyperlink.location == "'Data 001'!A2"
    assert row[4].value == 'INCOMPLETE'
    assert row[5].value == sha256(raw).hexdigest()
    assert (source / 'XY/case.json').read_bytes() == raw
    sheets = [s for s in workbook if s.title.startswith('Data ')]
    assert all(s.max_row <= 4 and s.auto_filter.ref and s.freeze_panes for s in sheets)
    rows = [r for s in sheets for r in list(s.rows)[1:] if r[0].value == row[0].value]
    leaves = {r[1].value: r for r in rows}
    values = [leaves[f'/a~1b~0/{i}'] for i in range(9)]
    assert [r[2].value for r in values] == [
        'null', 'boolean', 'object', 'array', 'string', 'string', 'number', 'number', 'number']
    assert [r[5].value for r in values[:4]] == ['null', 'false', '{}', '[]']
    assert values[1][4].value is False
    assert all(r[4].data_type == 's' for r in values[4:7])
    assert values[6][4].value == '9007199254740993'
    assert values[7][5].value == '0.1234567890123456789'
    assert values[8][4].value == .005
    assert json.loads(leaves[r'"/x\u0001y"'][5].value) == 'a\x01b'
    assert json.loads(''.join(r[5].value for r in rows if r[1].value == '/debug')) == 'x' * 33000
    workbook.close()


def test_nltha_companion_single_file_and_existing_output_protection(tmp_path):
    import pytest
    from components.model.case_review_workbook import export_nltha_review

    source = tmp_path / 'status.json'
    source.write_bytes(b'false')
    output = export_nltha_review(source, tmp_path / 'out.xlsx')
    workbook = load_workbook(output)
    assert workbook['Data 001']['E2'].value is False
    workbook.close()
    previous = output.read_bytes()
    with pytest.raises(FileExistsError):
        export_nltha_review(source, output)
    assert output.read_bytes() == previous
    with pytest.raises(ValueError):
        export_nltha_review(source, source)
    assert source.read_bytes() == b'false'
