import json

import pytest
from openpyxl import load_workbook


def test_both_audits_report_three_purposes_and_roof_scenario(tmp_path):
    from components.model.load_audit_review import export_load_review

    source = tmp_path / 'case'
    source.mkdir()
    config = {
        'gravity_factors': {'Live': .3, 'Storage Live': .6, 'Roof Live': 0.0},
        'mass_factors': {'Live': .3, 'Storage Live': .6, 'Roof Live': 0.0},
    }
    rows = [{'object': id_, 'pattern': pat, 'node_names': [node], 'total_force_raw_units': -144.0,
             'area_m2': 36.0, 'value': 4.0}
            for id_, pat, node in [('221', 'Live', 'a'), ('220', 'Live', 'b'),
                                   ('222', 'Storage Live', 'b'), ('223', 'Roof Live', 'a'),
                                   ('224', 'Unclassified', 'b')]]
    raw = {'applied_area_loads': rows, 'coordinates': {'a': [0, 0, 95], 'b': [0, 0, 91.2]},
           'raw_area_api': [{'kind': 'uniform_load_sets', 'assignments': [
               {'uniquename': row['object'], 'story': 'Story25' if row['node_names'] == ['a'] else 'Story24'}
               for row in rows]}]}
    assembled = {'area_load_records': [
        {'object': row['object'], 'pattern': row['pattern'], 'unfactored_vertical_force_kN': -144.0,
         'area_m2': 36.0, 'q_global_z_kN_m2': -4.0,
         'gravity_factor': config['gravity_factors'].get(row['pattern']),
         'seismic_mass_weight_factor': config['mass_factors'].get(row['pattern'])}
        for row in rows]}
    docs = {'OpenSees_Complete_Model_Config_V118.json': config,
            'OpenSees_Load_Conversion_Audit.json': raw,
            'LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json': assembled}
    for name, data in docs.items():
        (source / name).write_text(json.dumps(data), encoding='utf-8')

    destination = tmp_path / 'output'
    book_path = export_load_review(source, destination, shared_roof_story='Storey 25')
    for name, key in [('OpenSees_Load_Conversion_Audit.json', 'applied_area_loads'),
                      ('LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json', 'area_load_records')]:
        out = json.loads((destination / name).read_text(encoding='utf-8'))
        top, ordinary, storage, roof, unknown = [r['load_purpose_review'] for r in out[key]]
        assert top['full_gravity_factor'] == 1
        assert top['seismic_preload_factor'] == .3
        assert top['seismic_mass_weight_factor'] == .3
        assert top['full_gravity_global_z_kN'] == -144
        assert top['seismic_preload_global_z_kN'] == pytest.approx(-43.2)
        assert top['seismic_mass_weight_kN'] == pytest.approx(43.2)
        assert top['is_shared_live_on_roof'] and top['elevation_m'] == 95
        assert top['if_roof_live_seismic_factor'] == 0
        assert not ordinary['is_shared_live_on_roof']
        assert storage['seismic_mass_weight_factor'] == .6
        assert roof['seismic_mass_weight_factor'] == 0
        assert unknown['full_gravity_factor'] is None
        assert unknown['seismic_preload_factor'] is None
        assert json.loads((source / name).read_text(encoding='utf-8')) == docs[name]

    workbook = load_workbook(book_path, read_only=True)
    assert {'Basis', 'ETABS area loads', 'Assembled area loads', 'Signed P-Delta'} <= set(workbook.sheetnames)
    for sheet, pressure_column, pressure in (
        ('ETABS area loads', 'ETABS assignment value', 4.0),
        ('Assembled area loads', 'Global Z pressure (kN/m²)', -4.0),
    ):
        cells = workbook[sheet].values
        object_221 = dict(zip(next(cells), next(cells)))
        assert object_221['ETABS object'] == '221'
        assert object_221['Area (m²)'] == 36.0
        assert object_221[pressure_column] == pressure
    workbook.close()


def test_root_signed_pdelta_is_discovered_without_automatic_approval(tmp_path):
    from components.model.analysis_basis import initial_pdelta_combinations
    from components.model.readiness_gui import evidence_inventory

    model = tmp_path / 'OpenSees_Complete_Nonlinear_Model.py'
    model.write_text('# existing model\n', encoding='utf-8')
    signed = tmp_path / 'OpenSees_IS16700_Initial_PDelta_Results.json'
    signed.write_text(json.dumps({
        case: {'converged': True, 'result_note': 'Saved elastic check', 'input_sha256': '0' * 64}
        for case in initial_pdelta_combinations()
    }), encoding='utf-8')
    result = evidence_inventory(model)
    evidence = result['checks']['is16700_initial_pdelta_plus_minus_cases_completed']
    assert evidence['status'] == 'AVAILABLE_NOT_REVIEWED'
    assert evidence['files'][0]['path'] == str(signed)
    assert evidence['files'][0]['model_identity'] == 'UNVERIFIED_NO_MODEL_HASH'
    assert evidence['files'][0]['signed_pdelta_state_transfer'] == 'UNVERIFIED'
    assert result['approved_for_nltha'] is False
