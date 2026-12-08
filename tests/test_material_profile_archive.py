"""V159 archive evidence checks without rerunning its models."""
import json

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_material_profile_archive as audit
from tools.audit_output_layout import audit_run_layout


def test_v159_archive_distinguishes_saved_worker_outcomes(capsys):
    assert audit.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert len(report['artifacts']) == 93
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['cases']['Official_FVD']['response_rows'] == 2401
    assert report['cases']['Fit_Steel02']['optimizer_recorded'] is False
    peer = report['cases']['PEER_Web_SteelMPF']
    assert peer['worker_status'] == 'COMPLETED'
    assert peer['evidence_status'] == 'NONFINITE_HISTORY'
    assert len(peer['nonfinite_steps']) == 12
    assert peer['blank_nonfinite_workbook_cells'] == 24
    wall = report['cases']['PEER_Web_ESFI_Patch']
    assert wall['worker_status'] == 'FAILED' and wall['response_rows'] == 31
    assert 'cyclic step 31 failed: -3' in wall['error']
    assert report['cases']['Export_Check']['evidence_status'] == 'SOURCE_EXPORT_ONLY'


def test_v159_managed_bundle_preserves_archived_bytes(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path)]) == 0
    from pathlib import Path

    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    assert inspect_case_manifest(run)['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    report = json.loads((run / '02_RESULTS/Material_Profile_Archive_Audit.json').read_bytes())
    for item in report['artifacts']:
        assert (run / item['published_path']).read_bytes() == (audit.ROOT / item['source']).read_bytes()
    assert not (run / '02_RESULTS/PEER_Web_ESFI_Patch/response.csv').exists()
    assert (run / '03_EXCEL/Official_FVD/Parameter_Study.xlsx').is_file()


def test_workbook_digest_mismatch_stops_publication(tmp_path, monkeypatch):
    original = audit._source_bytes

    def corrupt(path):
        data = original(path)
        return data + b'changed' if path.endswith('Official_FVD/Parameter_Study.xlsx') else data

    monkeypatch.setattr(audit, '_source_bytes', corrupt)
    with pytest.raises(ValueError, match='workbook catalog SHA-256'):
        audit.main(['--output-root', str(tmp_path)])
    assert list(tmp_path.iterdir()) == []
