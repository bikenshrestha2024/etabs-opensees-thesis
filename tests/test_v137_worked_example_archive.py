"""V137 literature archive regressions. [REF docs/source/tests/test_v137_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.nonlinear_time_history.literature_demo import read_saved_histories
from components.shared.file_hashing import sha256_file
from tools import audit_v137_worked_example_archive as audit
from tools import worked_example_archive_io
from tools.audit_output_layout import audit_run_layout


@pytest.fixture(scope='module')
def report():
    return audit.audit_archive()


def test_archived_teaching_and_wall_scope(report):
    assert report['artifact_count'] == 12
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['motion']['samples'] == 1559
    assert report['motion']['exact_original_input_identity'] == 'NOT_VERIFIED'
    assert report['portal']['linear']['rows'] == 12465
    assert report['portal']['nonlinear']['rows'] == 12465
    assert report['portal']['nonlinear']['peak_roof_displacement_m'] == pytest.approx(0.062984256)
    assert max(case['max_saved_ground_acceleration_difference_m_s2'] for case in report['portal'].values()) < 1e-12
    assert report['sensitivity']['refined_histories_available'] is False
    assert report['wall']['global_force_components'] == 24
    assert report['wall']['experimental_validation'] == 'NOT_VERIFIED'


def test_publication_can_reopen_both_saved_histories(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    saved = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert saved['publication'] == 'FULL_COPY'
    for artifact in saved['artifacts']:
        assert sha256_file(run / artifact['published_path']) == artifact['sha256']
    assert len(saved['artifacts']) == 12
    linear, nonlinear = read_saved_histories(run / '02_RESULTS' / audit.PORTAL)
    assert len(linear) == len(nonlinear) == 12465
    assert (run / '05_COMPARISONS' / audit.PORTAL / 'Demo_Comparison.json').is_file()
    assert (run / '00_INPUT_SOURCE' / audit.WALL / 'Literature_Wall_Materials.py').is_file()


def test_history_rejects_plausible_but_inconsistent_absolute_acceleration():
    rows = [
        dict(time_s=0.0, ground_accel_m_s2=1.0, roof_relative_ax_m_s2=0.5, roof_absolute_ax_m_s2=1.5,
             roof_ux_m=0.0, drift_ratio=0.0),
        dict(time_s=0.01, ground_accel_m_s2=1.0, roof_relative_ax_m_s2=0.5, roof_absolute_ax_m_s2=1.6,
             roof_ux_m=0.0, drift_ratio=0.0),
    ]
    with pytest.raises(ValueError, match='absolute acceleration'):
        audit.verify_portal_channels(rows, 0.01, 3.0)


def test_ground_motion_allows_known_checkout_newlines_but_rejects_changed_data(tmp_path, monkeypatch):
    manifest = audit.ROOT / audit.MANIFEST
    (tmp_path / audit.MANIFEST).write_bytes(manifest.read_bytes())
    original = (audit.ROOT / audit.RECORD).read_bytes().replace(b'\r\n', b'\n')
    target = tmp_path / audit.RECORD
    target.parent.mkdir()
    monkeypatch.setattr(worked_example_archive_io, 'ROOT', tmp_path)
    target.write_bytes(original)
    assert audit._motion()[0]['release_match'] == 'TERMINAL_CRLF_NORMALIZED'
    target.write_bytes(original.replace(b'0.00630', b'0.00631', 1))
    with pytest.raises(ValueError, match='does not match the V167 record'):
        audit._motion()
