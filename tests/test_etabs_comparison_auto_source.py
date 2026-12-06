"""Source-bound ETABS comparison tests using saved fixtures without COM."""

import csv
import json

from components.validation import etabs_comparison as comparison
from components.validation.etabs_direct_api import fingerprint


def _project(tmp_path):
    edb = tmp_path / 'Ultimate source.edb'
    edb.write_bytes(b'original native model')
    export = tmp_path / 'export'
    export.mkdir()
    (export / 'OpenSees_Element_Connectivity.json').write_text(json.dumps({'source_edb': str(edb)}))
    model = export / 'OpenSees_Complete_Model_Data_V118.json'
    model.write_text('{}')
    return edb, export, model


def _esm_response(folder, model, value):
    folder.mkdir(parents=True)
    path = folder / 'NBC105_ESM_OpenSees_Response_ULS_X+_E0.json'
    path.write_text(json.dumps({
        'model_sha256': fingerprint(model), 'limit_state': 'ULS', 'axis': 'X',
        'response_case': 'ULS_X+_E0',
        'rows': [{'story_number': 1, 'U_design_m': value, 'design_drift_ratio': 0.001}],
    }))
    return path


def test_collects_solver_output_only_and_does_not_count_exact_legacy_copies(tmp_path):
    _, export, model = _project(tmp_path)
    stage = export / '03_ESM'
    native = _esm_response(stage / 'RUNS' / 'ULS' / 'case', model, 0.004)
    _esm_response(stage / 'REVIEW_SNAPSHOTS' / 'package', model, 0.12)
    _esm_response(stage / '07_EXPORT_ZIP' / 'unpacked_package', model, 0.15)
    _esm_response(export / 'OpenSees_Analysis_Results' / 'old_copy', model, 0.004)

    rows = comparison.collect(export, results_root=native.parent)

    assert [(row['metric'], row['value']) for row in rows] == [
        ('displacement', 0.004), ('drift_ratio', 0.001),
    ]
    assert all(row['source_file'] == str(native) for row in rows)


def test_comparison_timing_reports_collection_and_actual_export(tmp_path, capsys):
    _, export, model = _project(tmp_path)
    selected = _esm_response(export / '03_ESM' / 'RUNS' / 'ULS' / 'case', model, 0.004)
    rows, output = comparison.save(export, results_root=selected.parent)

    assert len(rows) == 2
    assert (output / 'Comparison.csv').is_file()
    log = capsys.readouterr().out
    assert '[TIMING] ETABS comparison evidence collection | completed |' in log
    assert '[TIMING] ETABS comparison export | completed |' in log


def test_approved_mrsm_mapping_can_be_read_again_without_cached_rows(tmp_path):
    edb, export, model = _project(tmp_path)
    reference = export / '08_ETABS_COMPARISONS' / 'ETABS_Comparison_V148'
    reference.mkdir(parents=True)
    mapping = reference / 'ETABS_API_Mapping_SELECTED.json'
    mapping.write_text(json.dumps({'source_edb': str(edb), 'assumptions_verified': True, 'cases': [{
        'method': 'MRSM', 'limit_state': 'ULS', 'case': 'X_E0', 'axis': 'X',
        'etabs_case': 'RSX', 'story_map': {'Story1': 1},
    }]}))
    (reference / 'ETABS_API_Provenance.json').write_text(json.dumps({
        'edb_path': str(edb), 'edb_sha256': fingerprint(edb),
        'source_model_sha256': fingerprint(model), 'mapping_sha256': fingerprint(mapping),
        'assumptions_verified': True,
    }))
    assert comparison.find_approved_etabs_mapping(export, edb) == mapping
    edb.write_bytes(b'an edited source model')
    assert comparison.find_approved_etabs_mapping(export, edb) is None


def test_conflicting_saved_observations_are_audited_instead_of_paired(tmp_path):
    _, export, model = _project(tmp_path)
    stage = export / '03_ESM' / 'RUNS' / 'ULS'
    one = _esm_response(stage / 'one', model, 0.004)
    two = _esm_response(stage / 'two', model, 0.005)
    issues = []

    assert comparison.collect(export, issues) == []
    assert any('AMBIGUOUS_OPENSEES_KEY' in issue and str(one) in issue and str(two) in issue
               for issue in issues)


def test_source76_esm_values_cannot_fill_the_32_support_comparison(tmp_path):
    _, export, model = _project(tmp_path)
    selected = _esm_response(export / '03_ESM' / 'RUNS' / 'ULS' / 'case', model, 0.004)
    case = 'ULS_X+_E0'
    settings = {'support_case': 'SOURCE_76', 'seismic_mass_policy': 'SOURCE_DISTRIBUTED'}
    response = json.loads(selected.read_text())
    response['gravity_baseline_subtracted'] = True
    selected.write_text(json.dumps(response))
    (selected.parent / f'NBC105_ESM_Calculation_{case}_V111.json').write_text(json.dumps({
        **settings, 'direction_case': case, 'limit_state': 'ULS',
    }))
    support = selected.parent / f'NBC105_ESM_Support_Reactions_{case}.csv'
    support.write_text('node_tag\n' + '\n'.join(map(str, range(1, 77))))
    timing = selected.parent / f'NBC105_ESM_Case_Timings_{case}.json'
    timing.write_text(json.dumps({
        **settings, 'schema': 'esm-case-timing-v1', 'response_case': case,
        'model_sha256': fingerprint(model), 'axis': 'X', 'limit_state': 'ULS',
    }))

    rows = comparison.collect(export, results_root=selected.parent)
    references = [{**{field: row[field] for field in comparison.FIELDS}, 'value': row['value']}
                  for row in rows]
    compared = comparison.compare(rows, references, {'assumptions_verified': True})

    assert {row['source_execution_status'] for row in rows} == {'DIAGNOSTIC_SUPPORT_CASE_NOT_PRIMARY_32'}
    assert all(row['status'] == 'NOT_COMPARABLE' and row['etabs_value'] is None for row in compared)
    matched = comparison.collect(export, results_root=selected.parent, expected_support_case='SOURCE_76')
    assert {row['source_execution_status'] for row in matched} == {'SOURCE_IDENTIFIED_NOT_NATIVE_ETABS_APPROVED'}
    timing.unlink()
    legacy = comparison.collect(export, results_root=selected.parent, expected_support_case='SOURCE_76')
    assert {row['source_execution_status'] for row in legacy} == {'MISSING_EXECUTED_SUPPORT_OR_MASS_POLICY'}


def test_verified_mapping_and_csv_reused_from_single_canonical_location(tmp_path):
    edb, export, model = _project(tmp_path)
    selected = export / '03_ESM' / 'RUNS' / 'ULS' / 'case'
    selected.mkdir(parents=True)
    directory = export / '08_ETABS_COMPARISONS' / 'ETABS_Comparison_V148'
    directory.mkdir(parents=True)
    csv_path = directory / 'ETABS_API_Normalized.csv'
    with csv_path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(comparison.FIELDS + ['value'])
        writer.writerow(['MRSM', 'ULS', 'X_E0', 'X', 'BASE', 'base_shear', 'kN', 'CQC_force_scaled', 100])
    mapping = {'source_edb': str(edb), 'assumptions_verified': True, 'cases': [{
        'method': 'MRSM', 'limit_state': 'ULS', 'case': 'X_E0', 'axis': 'X',
        'etabs_case': 'RSX', 'story_map': {'Story1': 1},
    }]}
    mapping_path = directory / 'ETABS_API_Mapping_SELECTED.json'
    mapping_path.write_text(json.dumps(mapping))
    (directory / 'ETABS_API_Provenance.json').write_text(json.dumps({
        'edb_path': str(edb), 'edb_sha256': fingerprint(edb),
        'source_model_sha256': fingerprint(model), 'native_csv_sha256': fingerprint(csv_path),
        'mapping_sha256': fingerprint(mapping_path),
    }))

    assert comparison.find_verified_etabs_csv(export, selected)[0] == csv_path
    mapping['cases'][0]['etabs_case'] = 'Different native case'
    mapping_path.write_text(json.dumps(mapping))
    assert comparison.find_verified_etabs_csv(export, selected)[0] is None


def test_refreshing_manual_csv_keeps_native_evidence_untouched(tmp_path, monkeypatch):
    _, export, model = _project(tmp_path)
    selected = _esm_response(export / '03_ESM' / 'RUNS' / 'ULS' / 'case', model, 0.004).parent
    native_dir = export / '08_ETABS_COMPARISONS' / 'ETABS_Comparison_V148'
    native_dir.mkdir(parents=True)
    native = native_dir / 'ETABS_API_Normalized.csv'
    native.write_bytes(b'original native evidence')
    manual = tmp_path / 'manual.csv'
    with manual.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(comparison.FIELDS + ['value'])
        writer.writerow(['ESM', 'ULS', 'ULS_X+_E0', 'X', 1, 'displacement', 'm', 'static_design', 0.004])
    monkeypatch.setattr('components.validation.etabs_equivalence_report.export_excel', lambda *args: None)

    rows, directory = comparison.save(export, manual, results_root=selected)

    assert directory == export / '08_ETABS_COMPARISONS' / 'RUNS' / '03_ESM' / 'ULS' / 'case'
    assert native.read_bytes() == b'original native evidence'
    assert rows[0]['status'] == 'NOT_COMPARABLE'
