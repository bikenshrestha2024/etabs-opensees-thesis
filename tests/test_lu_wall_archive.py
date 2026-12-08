"""Check the historical Lu failure and publication by artifact role."""
import json
from pathlib import Path

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_lu_wall_archive as audit
from tools.audit_output_layout import audit_run_layout


def test_lu_archive_retains_partial_evidence(capsys):
    assert audit.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['route_status'] == 'FAILED'
    assert report['evidence_status'] == 'FAILED_PARTIAL_HISTORY'
    assert report['history']['rows'] == 796
    assert report['history']['final_displacement_m'] == pytest.approx(-5e-5)
    assert report['matrix_rows'] == 14
    assert report['saved_axial_equilibrium_status'] == 'MEASURED_NOT_ACCEPTED'
    assert report['numeric_gravity_check_available'] is False
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert {item['release_match'] for item in report['artifacts']} == {'EXACT', 'CRLF_NORMALIZED'}


def test_lu_archive_publication_keeps_source_bytes(tmp_path, capsys):
    with pytest.raises(ValueError, match='outside Wall_Validation_Lu_Full'):
        audit.main(['--output-root', str(audit.ROOT / audit.ARCHIVE)])
    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    assert inspect_case_manifest(run)['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    report = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert (run / '04_FIGURES/wall_diagnostics.png').is_file()
    for row in report['artifacts']:
        assert (run / row['published_path']).read_bytes() == (audit.ROOT / row['source']).read_bytes()


def test_lu_archive_rejects_changed_evidence_before_publication(tmp_path, monkeypatch):
    original = audit._source_bytes

    def changed(path):
        payload = original(path)
        return payload + b'0,0\n' if path.endswith('/lu_numerical_history.csv') else payload

    monkeypatch.setattr(audit, '_source_bytes', changed)
    with pytest.raises(ValueError, match=r'lu_numerical_history\.csv.*MANIFEST_V167'):
        audit.main(['--output-root', str(tmp_path)])
    assert list(tmp_path.iterdir()) == []
