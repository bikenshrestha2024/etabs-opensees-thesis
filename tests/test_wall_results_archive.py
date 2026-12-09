"""Check the bundled short wall results and reopening of managed copies."""
import json
from pathlib import Path

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_wall_results_archive as audit
from tools.audit_output_layout import audit_run_layout


def test_short_archive_retains_both_smoke_outcomes(capsys):
    assert audit.main([]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result['artifacts']) == 5
    assert result['matrix_rows'] == 14
    assert result['routes']['kolozvari2023']['history']['rows'] == 10
    assert result['routes']['lu2015']['history']['rows'] == 41
    assert {route['status'] for route in result['routes'].values()} == {'NUMERICAL_SMOKE_COMPLETED'}
    assert result['engineering_acceptance'] == 'NOT_VERIFIED'


def test_managed_short_archive_opens_from_root_and_results(tmp_path, capsys):
    from OpenSees_Wall_Validation_V147 import _saved_report

    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    assert inspect_case_manifest(run)['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    assert _saved_report(run) == _saved_report(run / '02_RESULTS')
    assert _saved_report(audit.ROOT / audit.ARCHIVE).is_file()
    with pytest.raises(FileNotFoundError):
        _saved_report(tmp_path)
    result = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    for item in result['artifacts']:
        assert (run / item['published_path']).read_bytes() == (audit.ROOT / item['source']).read_bytes()


def test_changed_history_stops_publication(tmp_path, monkeypatch):
    original = audit._source_bytes

    def changed(path):
        data = original(path)
        return data + b'0,0\n' if path.endswith('esfi_numerical_history.csv') else data

    monkeypatch.setattr(audit, '_source_bytes', changed)
    with pytest.raises(ValueError, match=r'esfi_numerical_history\.csv.*MANIFEST_V167'):
        audit.main(['--output-root', str(tmp_path)])
    assert list(tmp_path.iterdir()) == []
