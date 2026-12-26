"""Verify archived V160 interpretation and managed publication."""
import json
from hashlib import sha256
from pathlib import Path

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_sparse_modal_archive as audit
from tools.audit_output_layout import audit_run_layout


def test_v160_archive_keeps_three_distinct_modal_runs(capsys):
    assert audit.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['historical_regression_tests_passed'] == 9
    assert report['targeted_checks']['spectrum_boundary_checks'] == 12
    assert report['targeted_checks']['sparse_vs_native_relative_error'] == pytest.approx(3.45163e-16, rel=1e-5, abs=0)
    assert len(report['artifacts']) == 6
    for item in report['artifacts']:
        raw = (audit.ROOT / item['source']).read_bytes()
        assert sha256(raw).hexdigest() == item['sha256']
        crlf = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert item['release_match'] == ('EXACT' if raw == crlf else 'CRLF_NORMALIZED')
        assert sha256(crlf).hexdigest() == item['release_sha256']
    runs = report['modal_runs']
    assert runs['native']['gravity_checkpoint'] is None
    assert runs['native']['limit_state'] is None
    assert runs['uls_preloaded']['limit_state'] == 'ULS'
    assert runs['sls_preloaded']['limit_state'] == 'SLS'
    for key in ('uls_preloaded', 'sls_preloaded'):
        assert runs[key]['gravity_configuration']['factors']['Live'] == 0.3
        gravity = runs[key]['gravity_checkpoint']
        assert gravity['scope'] == 'REPORTED_GLOBAL_BALANCE_ONLY'
        assert gravity['applied_kN'] == gravity['support_reactions_kN'] == 286447.788933
        assert gravity['reported_error_percent'] > 0
        assert gravity['frozen'] is True
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'


def test_v160_managed_bundle_and_archive_protection(tmp_path, capsys):
    with pytest.raises(ValueError, match='outside Verification_V160'):
        audit.main(['--output-root', str(audit.ROOT / audit.ARCHIVE)])
    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    assert inspect_case_manifest(run)['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    report = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    for item in report['artifacts']:
        assert (run / item['published_path']).read_bytes() == (audit.ROOT / item['source']).read_bytes()


def test_changed_archive_content_cannot_publish(tmp_path, monkeypatch):
    original = audit._source_bytes

    def changed(path):
        data = original(path)
        return data.replace(b'91.7156085057179', b'99.7156085057179') if path.endswith('test160_sls.log') else data

    monkeypatch.setattr(audit, '_source_bytes', changed)
    with pytest.raises(ValueError, match=r'test160_sls\.log.*MANIFEST_V167'):
        audit.main(['--output-root', str(tmp_path)])
    assert list(tmp_path.iterdir()) == []


def test_archive_checker_accepts_original_release_line_endings(monkeypatch):
    original = audit._source_bytes

    def crlf(path):
        data = original(path)
        return data if path == audit.MANIFEST else data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')

    monkeypatch.setattr(audit, '_source_bytes', crlf)
    report, _ = audit._audit()
    assert {item['release_match'] for item in report['artifacts']} == {'EXACT'}
    assert report['modal_runs']['uls_preloaded']['modes'] == 40
