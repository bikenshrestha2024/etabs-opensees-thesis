"""Source-bound ETABS comparison tests using saved fixtures without COM."""

import csv
import json

import pytest

from components.inputs.output_contract import create_case_run, record_case_status
from components.validation import etabs_comparison as comparison
from components.validation.etabs_direct_api import fingerprint


def _project(tmp_path):
    tmp_path = tmp_path.resolve()
    edb = tmp_path / 'Ultimate source.edb'
    edb.write_bytes(b'original native model')
    export = tmp_path / 'export'
    export.mkdir()
    (export / 'OpenSees_Element_Connectivity.json').write_text(json.dumps({'source_edb': str(edb)}))
    model = export / 'OpenSees_Complete_Model_Data_V118.json'
    model.write_text('{}')
    return edb, export, model


def _esm_response(folder, model, value):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'NBC105_ESM_OpenSees_Response_ULS_X+_E0.json'
    path.write_text(json.dumps({
        'model_sha256': fingerprint(model), 'limit_state': 'ULS', 'axis': 'X',
        'response_case': 'ULS_X+_E0',
        'rows': [{'story_number': 1, 'U_design_m': value, 'design_drift_ratio': 0.001}],
    }))
    return path


def _modal_result(export, model, *, layout='STATE_RUN', status='COMPLETED_SOLVER_ONLY',
                  manifest_sha=None):
    run = create_case_run(export, 'MODAL', 'M0', state='ULS', run_layout=layout,
                          model_sha256=manifest_sha or fingerprint(model))
    result = run / '02_RESULTS' / 'NBC105_Modal_V111.json'
    result.write_text(json.dumps({
        'model_sha256': fingerprint(model), 'limit_state': 'ULS',
        'rows': [{'mode': 1, 'period_s': 1.5, 'UX_participation_percent': 60.0}],
        'selected_support_case_verification': {
            'selected_profile': 'PHYSICAL_32',
            'status': 'MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT',
        },
        'seismic_mass_policy': 'SOURCE_DISTRIBUTED',
    }))
    record_case_status(run, status)
    return run


def _mrsm_result(export, model, value, *, layout='STATE_RUN',
                 status='COMPLETED_SOLVER_ONLY', manifest_sha=None):
    run = create_case_run(export, 'MRSM', 'M0', state='ULS', run_layout=layout,
                          model_sha256=manifest_sha or fingerprint(model))
    result = run / '02_RESULTS' / 'MRSM_Results_V132.json'
    result.write_text(json.dumps({'X_E0': {
        'model_sha256': fingerprint(model), 'limit_state': 'ULS', 'axis': 'X',
        'scaled_modal_base_shear_kN': value, 'stories': [],
        'support_case': 'PHYSICAL_32', 'seismic_mass_policy': 'SOURCE_DISTRIBUTED',
        'support_case_evidence': {'status': 'MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT'},
    }}))
    record_case_status(run, status)
    return run, result


@pytest.mark.parametrize('layout', ['CASE_RUN', 'STATE_RUN'])
def test_selected_mrsm_comparison_exports_only_the_selected_run(tmp_path, layout):
    _, export, model = _project(tmp_path)
    run, source = _mrsm_result(export, model, 120, layout=layout)
    _mrsm_result(export, model, 180, layout=layout)
    _modal_result(export, model)

    rows, report = comparison.save(export, results_root=run)
    from_results, same_report = comparison.save(export, results_root=source.parent)

    assert report == same_report
    assert rows == from_results
    assert [(row['method'], row['value'], row['source_file']) for row in rows] == [
        ('MRSM', 120, str(source)),
    ]
    with (report / 'Comparison.csv').open(encoding='utf-8-sig', newline='') as stream:
        assert [row['source_file'] for row in csv.DictReader(stream)] == [str(source)]


@pytest.mark.parametrize('status, manifest_sha, reason', [
    ('RUNNING', None, 'COMPLETED_SOLVER_ONLY'),
    ('COMPLETED_SOLVER_ONLY', 'f' * 64, 'assembled model SHA'),
])
def test_selected_mrsm_comparison_requires_matching_completed_case(tmp_path, status, manifest_sha, reason):
    _, export, model = _project(tmp_path)
    _mrsm_result(export, model, 180)
    run, _ = _mrsm_result(export, model, 120, status=status, manifest_sha=manifest_sha)
    _modal_result(export, model)
    issues = []

    assert comparison.collect(export, issues, results_root=run) == []
    assert any(reason in issue for issue in issues)


def test_empty_selected_esm_run_does_not_import_export_level_results(tmp_path):
    _, export, model = _project(tmp_path)
    run = create_case_run(export, 'ESM', 'M0', state='ULS', run_layout='STATE_RUN',
                          model_sha256=fingerprint(model))
    record_case_status(run, 'COMPLETED_SOLVER_ONLY')
    _esm_response(export / '03_ESM' / 'RUNS' / 'ULS' / 'legacy', model, 0.004)

    assert comparison.collect(export, results_root=run) == []
    assert any(row['method'] == 'ESM' for row in comparison.collect(export))
    source = _esm_response(run / '02_RESULTS', model, 0.009)
    rows = comparison.collect(export, results_root=run)
    assert [(row['metric'], row['value'], row['source_file']) for row in rows] == [
        ('displacement', 0.009, str(source)), ('drift_ratio', 0.001, str(source)),
    ]


def test_unsupported_selected_history_run_cannot_import_modal_evidence(tmp_path):
    _, export, model = _project(tmp_path)
    run = create_case_run(export, 'LTHA', 'M0', state='ULS', run_layout='STATE_RUN',
                          model_sha256=fingerprint(model))
    record_case_status(run, 'COMPLETED_SOLVER_ONLY')
    _modal_result(export, model)
    issues = []

    assert comparison.collect(export, issues, results_root=run / '02_RESULTS') == []
    assert any('no normalized comparison reader' in issue for issue in issues)


def test_missing_compact_manifest_does_not_revert_to_project_discovery(tmp_path):
    _, export, model = _project(tmp_path)
    run, _ = _mrsm_result(export, model, 120)
    _modal_result(export, model)
    (run / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json').unlink()

    with pytest.raises(ValueError, match='MISSING_CASE_MANIFEST'):
        comparison.collect(export, results_root=run / '02_RESULTS')


@pytest.mark.parametrize('layout', ['CASE_RUN', 'STATE_RUN'])
def test_selected_modal_run_and_results_publish_one_comparison(tmp_path, layout):
    from openpyxl import load_workbook

    edb, export, model = _project(tmp_path.resolve())
    run = _modal_result(export, model, layout=layout)
    reference = dict(method='MODAL', limit_state='ULS', case='MODAL', axis='',
                     location='1', metric='period', unit='s', basis='eigen', value=1.5)
    first_rows, first = comparison.save(export, etabs_rows=[reference], results_root=run)
    second_rows, second = comparison.save(export, etabs_rows=[reference],
                                          results_root=run / '02_RESULTS')

    assert first == second == (export / '08_ETABS_COMPARISONS' / 'RUNS' / '04_MODAL' /
                               run.relative_to(export / '04_MODAL' / 'RUNS'))
    assert first_rows == second_rows
    period = next(row for row in second_rows if row['metric'] == 'period')
    assert period['value'] == period['etabs_value'] == 1.5
    assert period['status'] == 'NOT_COMPARABLE'
    with (second / 'Comparison.csv').open(encoding='utf-8-sig', newline='') as stream:
        assert any(row['metric'] == 'period' and row['value'] == '1.5'
                   for row in csv.DictReader(stream))
    workbook = load_workbook(second / 'ETABS_OpenSees_Equivalence.xlsx', read_only=True)
    try:
        columns, *data = workbook['Comparison'].values
        assert any(row[columns.index('metric')] == 'period'
                   and row[columns.index('value')] == 1.5 for row in data)
    finally:
        workbook.close()
    assert edb.read_bytes() == b'original native model'
    assert model.read_text() == '{}'


@pytest.mark.parametrize('failure', ['interrupted', 'invalid_package', 'locked_destination'])
def test_failed_comparison_workbook_keeps_previous_report_and_native_csv(tmp_path, monkeypatch, failure):
    import os
    from pathlib import Path
    from openpyxl import Workbook, load_workbook
    from components.validation.etabs_equivalence_report import COMPARISON_WORKBOOK_NAME

    edb, export, model = _project(tmp_path)
    run = _modal_result(export, model)
    old_reference = dict(method='MODAL', limit_state='ULS', case='MODAL', axis='',
                         location='1', metric='period', unit='s', basis='eigen', value=1.5)
    _, out = comparison.save(export, etabs_rows=[old_reference], results_root=run)
    workbook = out / COMPARISON_WORKBOOK_NAME
    native_csv = comparison._comparison_output(export, None) / 'ETABS_API_Normalized.csv'
    prior = {path: path.read_bytes() for path in out.iterdir() if path.is_file()}
    prior[native_csv] = native_csv.read_bytes()
    new_reference = dict(old_reference, value=1.75)

    def invalid_save(_workbook, destination):
        Path(destination).write_bytes(b'incomplete workbook')
        if failure == 'interrupted':
            raise OSError('simulated interrupted save')

    replace = os.replace

    def locked_destination(source, destination):
        if Path(destination) == workbook:
            raise PermissionError('simulated Excel file lock')
        return replace(source, destination)

    error, message = {
        'interrupted': (OSError, 'simulated interrupted save'),
        'invalid_package': (ValueError, 'invalid XLSX'),
        'locked_destination': (PermissionError, 'simulated Excel file lock'),
    }[failure]
    with monkeypatch.context() as faults:
        if failure == 'locked_destination':
            faults.setattr(os, 'replace', locked_destination)
        else:
            faults.setattr(Workbook, 'save', invalid_save)
        with pytest.raises(error, match=message):
            comparison.save(export, etabs_rows=[new_reference], results_root=run / '02_RESULTS')

    assert {path: path.read_bytes() for path in prior} == prior
    assert {path for path in out.iterdir() if path.is_file()} == set(prior) - {native_csv}
    rows, destination = comparison.save(export, etabs_rows=[new_reference], results_root=run)
    assert destination == out
    assert next(row for row in rows if row['metric'] == 'period')['etabs_value'] == 1.75
    with (out / 'Comparison.csv').open(encoding='utf-8-sig', newline='') as stream:
        assert next(row for row in csv.DictReader(stream) if row['metric'] == 'period')['etabs_value'] == '1.75'
    with native_csv.open(encoding='utf-8-sig', newline='') as stream:
        assert next(csv.DictReader(stream))['value'] == '1.75'
    published = load_workbook(workbook, read_only=True)
    try:
        header, *data = published['Comparison'].values
        period = next(row for row in data if row[header.index('metric')] == 'period')
        assert period[header.index('etabs_value')] == 1.75
    finally:
        published.close()
    assert edb.read_bytes() == b'original native model'


def test_project_comparison_discovers_source_matched_canonical_modal_results(tmp_path):
    _, export, model = _project(tmp_path)
    _modal_result(export, model)

    rows = comparison.collect(export)

    period = next(row for row in rows if row['metric'] == 'period')
    assert period['value'] == 1.5


@pytest.mark.parametrize('status, manifest_sha, reason', [
    ('RUNNING', None, 'COMPLETED_SOLVER_ONLY'),
    ('COMPLETED_SOLVER_ONLY', 'f' * 64, 'assembled model SHA'),
])
def test_selected_unverified_modal_run_does_not_borrow_another_run(tmp_path, status,
                                                                 manifest_sha, reason):
    _, export, model = _project(tmp_path)
    _modal_result(export, model)
    selected = _modal_result(export, model, status=status, manifest_sha=manifest_sha)
    issues = []

    assert comparison.collect(export, issues, results_root=selected) == []
    assert any(reason in issue for issue in issues)


def test_comparison_output_refuses_to_replace_manual_reference(tmp_path):
    _, export, _ = _project(tmp_path)
    out = export / '08_ETABS_COMPARISONS' / 'ETABS_Comparison_V148'
    out.mkdir(parents=True)
    manual_reference = out / 'Comparison.csv'
    original = b'method,limit_state,case,axis,location,metric,unit,basis,value\n'
    manual_reference.write_bytes(original)

    with pytest.raises(ValueError, match='overwrite input'):
        comparison.save(export, etabs_path=manual_reference)

    assert manual_reference.read_bytes() == original
    assert not (out / 'OpenSees_Normalized.csv').exists()


def test_manual_template_input_preserves_its_original_bytes(tmp_path):
    _, export, model = _project(tmp_path)
    run = _modal_result(export, model)
    _, out = comparison.save(export, results_root=run)
    template = out / 'ETABS_Normalized_Input.csv'
    original = b'method,limit_state,case,axis,location,metric,unit,basis,value\n'
    template.write_bytes(original)

    comparison.save(export, etabs_path=template, results_root=run)

    assert template.read_bytes() == original


def test_a_run_and_its_results_find_the_same_native_reference(tmp_path):
    edb, export, model = _project(tmp_path)
    run = _modal_result(export, model)
    owner = run / '05_COMPARISONS' / 'ETABS_NATIVE_REFERENCE'
    owner.mkdir()
    reference = owner / 'ETABS_Native_Reference.csv'
    reference.write_text('native_case,Fz_kN\nCase1,100\n')
    (owner / 'ETABS_Native_Reference_Provenance.json').write_text(json.dumps({
        'source_edb': str(edb), 'source_edb_sha256': fingerprint(edb),
        'csv_sha256': fingerprint(reference), 'run_id': run.name,
    }))

    assert comparison.find_native_reference_csv(export, run) == reference
    assert comparison.find_native_reference_csv(export, run / '02_RESULTS') == reference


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
    run = _modal_result(export, model)
    historical = (export / '08_ETABS_COMPARISONS' / 'RUNS' / '04_MODAL' /
                  run.relative_to(export / '04_MODAL' / 'RUNS') / '02_RESULTS')
    historical.parent.mkdir(parents=True)
    directory.rename(historical)
    saved_csv = historical / csv_path.name
    assert comparison.find_verified_etabs_csv(export, run)[0] == saved_csv
    assert comparison.find_verified_etabs_csv(export, run / '02_RESULTS')[0] == saved_csv
    mapping['cases'][0]['etabs_case'] = 'Different native case'
    (historical / mapping_path.name).write_text(json.dumps(mapping))
    assert comparison.find_verified_etabs_csv(export, run)[0] is None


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
