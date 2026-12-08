"""The historical V144 preload audit preserves source and limit-state identity."""
import json
from pathlib import Path
import shutil

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_exploratory_gravity_archive as audit


def test_v144_audit_preserves_both_checkpoints(tmp_path, capsys):
    archive = audit.ROOT / 'Verification_V144'
    before = {path.name: path.read_bytes() for path in archive.iterdir()}
    assert audit.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    uls = report['checkpoints']['exploratory_gravity']
    sls = report['checkpoints']['inventory_gravity']
    assert (uls['limit_state'], sls['limit_state']) == ('ULS', 'SLS')
    assert uls['applied_vertical_load_kN'] == sls['applied_vertical_load_kN']
    assert uls['max_downward_vertical_displacement_m'] != sls['max_downward_vertical_displacement_m']
    assert uls['live_factor'] == 0.3 and uls['roof_live_factor'] == 0.0
    assert report['transient_status'] == 'NO_COMPLETED_TRANSIENT_IN_ARCHIVE'
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    checks = {item['path'].split('/')[-1]: item['release_match'] for item in report['artifacts']}
    assert checks['Exploratory_Gravity_Check.json'] in {'EXACT', 'LF_NORMALIZED'}
    assert checks['Available_Inputs_Inventory.json'] in {'EXACT', 'CRLF_NORMALIZED'}
    assert checks['CHECK_STATUS.md'] in {'EXACT', 'CRLF_NORMALIZED'}
    assert sum(status == 'MISMATCH' for status in checks.values()) == 3
    assert len(report['findings']) == 3

    with pytest.raises(ValueError, match='outside Verification_V144'):
        audit.main(['--output-root', str(archive)])
    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    manifest = inspect_case_manifest(run)
    assert manifest['valid'] and manifest['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    assert json.loads((run / '02_RESULTS' / 'Exploratory_Gravity_Archive_Audit.json').read_text()) == report
    assert {path.name: path.read_bytes() for path in archive.iterdir()} == before


def test_modified_archive_record_cannot_publish_checkpoints(tmp_path, monkeypatch, capsys):
    fixture = tmp_path / 'fixture'
    archive = fixture / 'Verification_V144'
    shutil.copytree(audit.ROOT / archive.name, archive)
    manifest = fixture / audit.RELEASE_MANIFEST
    manifest.parent.mkdir(parents=True)
    shutil.copyfile(audit.ROOT / audit.RELEASE_MANIFEST, manifest)
    (archive / 'Exploratory_Gravity_Check.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(audit, 'ROOT', fixture)

    assert audit.main(['--output-root', str(tmp_path)]) == 1
    run = Path(capsys.readouterr().out.strip())
    assert inspect_case_manifest(run)['solver_status'] == 'FAILED'
    report = json.loads((run / '02_RESULTS' / 'Exploratory_Gravity_Archive_Audit.json').read_text())
    assert report['checkpoints'] == {}
    assert 'Exploratory_Gravity_Check.json' in report['findings'][0]
