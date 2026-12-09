"""V133 archive regressions. [REF docs/source/tests/test_synthetic_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.shared.file_hashing import sha256_file
from components.ui.history_inspection import history_scope_name
from tools import audit_synthetic_worked_example_archive as audit
from tools.audit_output_layout import audit_run_layout


def test_v133_checks_the_six_saved_synthetic_histories():
    report = audit.audit_archive()
    assert report['artifact_count'] == 40
    assert len(report['processing_records']) == 9
    assert report['processing_size_warnings'] == []
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['linear_comparison']['quantities_checked'] == 8
    assert report['linear_comparison']['max_displacement_difference_m'] < 2e-20
    runs = report['runs']
    assert set(runs) == set(audit.RUNS)
    for name, run in runs.items():
        assert set(run['motions']) == {'XY', 'YX'}
        is_linear = name == 'Synthetic_Full_Model_Linear'
        assert run['stories'] == (25 if is_linear else 1)
        assert run['readiness_manifest_in_archive'] is (None if is_linear else False)
        for motion in run['motions'].values():
            assert motion['duration_s'] == (0.045 if is_linear else 0.5)
            assert motion['samples'] == (9 if is_linear else 114)
            expected_status = 'UNRECORDED' if name == 'Synthetic_Nonlinear_Committed' else 'completed'
            assert motion['history_metadata_status'] == expected_status
            assert set(motion['archived_drift_screen'].values()) == ({'PASS'} if is_linear else {'REVIEW'})


def test_publication_retains_history_sidecars_and_distinct_viewer_scopes(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    results = run / '02_RESULTS'
    report = json.loads((results / audit.REPORT).read_text(encoding='utf-8'))
    assert report['publication'] == 'FULL_COPY'
    for artifact in report['artifacts']:
        checked = run / artifact['published_path']
        assert checked.stat().st_size == artifact['bytes']
        assert sha256_file(checked) == artifact['sha256']
    histories = list(results.rglob('*_history.csv'))
    assert len(histories) == 6
    assert {history_scope_name(results, path) for path in histories} == set(audit.RUNS)
    assert all(path.with_suffix('.csv.metadata.json').is_file() for path in histories)


@pytest.mark.parametrize('time', ['0.005,0.1\n0.005,0.2\n', '0.005,nan\n0.010,0.2\n',
                                  '0.005,0.1\n', '0.010,0.1\n'])
def test_incomplete_nonfinite_and_overstep_history_is_rejected(time):
    with pytest.raises(ValueError, match='(?i)increment|nonfinite|duration'):
        audit.check_history_clock(('time_s,roof\n' + time).encode(), duration=0.010, dt=0.005)
