"""V138 startup archive regressions. [REF docs/source/tests/test_v138_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.shared.file_hashing import sha256_file
from components.ui.history_inspection import find_geometry
from tools import audit_v138_worked_example_archive as audit
from tools.audit_output_layout import audit_run_layout


@pytest.fixture(scope='module')
def report():
    return audit.audit_archive()


def test_archive_keeps_short_trials_and_wall_failures_distinct(report):
    assert report['artifact_count'] == 48
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['same_archived_model_payload'] is True
    assert len(report['processing_records']) == 4
    assert not report['processing_size_warnings']
    for trial in report['startup_trials'].values():
        assert trial['archived_status'] == 'COMPLETED_TRUNCATED_TRIAL'
        assert trial['samples'] == 11
        assert trial['recorded_time_s'] == pytest.approx(0.05)
        assert trial['full_record_duration_s'] == 40.94
        assert trial['full_record_completed'] is False
        assert trial['archived_fully_restrained_nodes'] == 77
        assert trial['stored_gravity_live_factor'] == 0.3
        assert trial['center_drift_rows'] == 50 and trial['floor_edge_drift_rows'] == 100
    assert report['building_wall_trial']['gravity_return_code'] == -3
    assert report['building_wall_trial']['failure_stage'] == 'GRAVITY_PRELOAD'
    probes = report['isolated_wall_probes']
    assert probes['Wall_Dynamic_Diagnostic.log']['E_SFI_MVLEM_3D']['outcome'] == 'GRAVITY_FAILED'
    assert probes['Wall_Dynamic_Diagnostic_5Fibers.log']['E_SFI_MVLEM_3D']['outcome'] == 'SMOKE_CHECK_COMPLETED'
    assert probes['Wall_Dynamic_Diagnostic_5Fibers.log']['SFI_MVLEM_3D']['outcome'] == 'GRAVITY_FAILED'


def test_publication_preserves_relative_model_readback(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    report = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert report['publication'] == 'FULL_COPY' and len(report['artifacts']) == 48
    for artifact in report['artifacts']:
        assert sha256_file(run / artifact['published_path']) == artifact['sha256']
    for orientation, record in report['startup_trials'].items():
        history = run / record['history_path']
        _, stories, geometry = find_geometry(history)
        assert len(stories) == 25
        assert geometry.resolve() == (run / record['model_payload_path']).resolve()
        assert (run / '02_RESULTS' / f'{orientation}_StartUp' / 'RunConfig.json').is_file()


@pytest.mark.parametrize('newline', ['\n', '\r\n'])
def test_wall_dynamics_after_failed_gravity_remain_failed(newline):
    log = """E_SFI_MVLEM_3D gravity -3
E_SFI_MVLEM_3D dynamic 0 0.05 [0, 0, 0, 0, 0, 0]
SFI_MVLEM_3D gravity 0
SFI_MVLEM_3D dynamic -3 0.045 [0, 0, 0, 0, 0, 0]
"""
    cases = audit.verify_wall_probe(log.replace('\n', newline))
    assert cases['E_SFI_MVLEM_3D']['outcome'] == 'GRAVITY_FAILED'
    assert cases['SFI_MVLEM_3D']['outcome'] == 'DYNAMIC_FAILED'
