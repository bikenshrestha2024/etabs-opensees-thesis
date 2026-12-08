"""Verify read-only V150 audit and saved-workbench compatibility."""
import json
from pathlib import Path

import pytest

from components.inputs.output_contract import inspect_case_manifest
from components.validation import visual_workbench
from tools import audit_material_validation_archive as audit


def test_v150_audit_preserves_archive_and_reopens_managed_output(tmp_path, capsys):
    original = {path: (audit.ROOT / path).read_bytes() for path in audit.ARTIFACTS}
    assert audit.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['historical_regression_tests_passed'] == 59
    assert report['native_diagnostic_status'] == 'FAILED_OR_PARTIAL'
    assert report['original_sfi']['status'] == 'FAILED'
    assert report['original_sfi']['native_exit_code'] == 0
    assert report['wall_routes']['kolozvari2023']['history_rows'] == 10
    assert report['wall_routes']['lu2015']['history_rows'] == 41
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'

    with pytest.raises(ValueError, match='outside Verification_V150'):
        audit.main(['--output-root', str(audit.ROOT / 'Verification_V150' / 'Native')])
    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    case = inspect_case_manifest(run)
    assert case['valid'] and case['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    for source, destination in audit.ARTIFACTS.items():
        assert (run / destination).read_bytes() == original[source]
        assert (audit.ROOT / source).read_bytes() == original[source]
    results = run / '02_RESULTS'
    assert visual_workbench._read_saved_report(results)['original_SFI_2021']['status'] == 'FAILED'
    assert visual_workbench._wall_plot_path(results) == run / '04_FIGURES/Walls/wall_diagnostics.png'
    assert visual_workbench._wall_plot_path(audit.ROOT / 'Verification_V150/Native') == (
        audit.ROOT / 'Verification_V150/Native/Walls/wall_diagnostics.png'
    )


def test_bad_history_or_conflicting_worker_record_prevents_publication(tmp_path, monkeypatch):
    fixture = tmp_path / 'fixture'
    archive = audit.ROOT
    for source in audit.ARTIFACTS:
        target = fixture / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((archive / source).read_bytes())
    monkeypatch.setattr(audit, 'ROOT', fixture)
    history = fixture / 'Verification_V150/Native/Walls/esfi_numerical_history.csv'
    original = history.read_bytes()
    history.write_bytes(original + b'NaN,0\n')
    with pytest.raises(ValueError, match='non-finite response'):
        audit.main(['--output-root', str(tmp_path)])
    history.write_bytes(original)
    worker = fixture / 'Verification_V150/Native/Walls/SFI_original/worker_result.json'
    worker.write_text('{"status":"NUMERICAL_SMOKE_COMPLETED"}', encoding='utf-8')
    with pytest.raises(ValueError, match='SFI records disagree'):
        audit.main(['--output-root', str(tmp_path)])
    assert not (tmp_path / '09_SOFTWARE_DIAGNOSTICS').exists()
