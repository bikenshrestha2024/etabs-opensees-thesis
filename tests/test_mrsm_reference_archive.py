"""Verify the V143 audit preserves archives and reports provenance gaps."""
import json
from hashlib import sha256
from pathlib import Path

import pytest

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_mrsm_reference_archive as audit


def test_checked_in_archive_and_managed_publication(tmp_path, capsys):
    archive = audit.ROOT / 'Verification_V143'
    original = {path.name: path.read_bytes() for path in archive.iterdir()}
    assert audit.main([]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['figure']['matches_release_manifests'] is True
    assert result['figure']['width_px'] == 1440
    assert result['figure']['height_px'] == 1200
    assert result['script']['matches_release_manifests'] is False

    assert audit.main(['--output-root', str(tmp_path)]) == 0
    run = Path(capsys.readouterr().out.strip())
    manifest = inspect_case_manifest(run)
    assert manifest['valid']
    assert manifest['solver_status'] == 'PREFLIGHT_ONLY_NO_SOLVER_RUN'
    assert manifest['engineering_acceptance'] == 'NOT_VERIFIED'
    assert (run / '04_FIGURES' / 'MRSM_comparison.png').read_bytes() == original['MRSM_comparison.png']
    assert json.loads((run / '02_RESULTS' / 'MRSM_Reference_Audit.json').read_text()) == result
    assert {path.name: path.read_bytes() for path in archive.iterdir()} == original


@pytest.mark.parametrize('condition', ['checksum_mismatch', 'not_a_png'])
def test_unverified_png_is_not_published(tmp_path, monkeypatch, capsys, condition):
    fixture = tmp_path / 'release'
    archive = fixture / 'Verification_V143'
    archive.mkdir(parents=True)
    script = b'raise AssertionError("archived code must never run")\n'
    (archive / 'test_v143.py').write_bytes(script)
    if condition == 'checksum_mismatch':
        png = (audit.ROOT / 'Verification_V143' / 'MRSM_comparison.png').read_bytes()
        expected_digest = '0' * 64
    else:
        png = b'Not a PNG'
        expected_digest = sha256(png).hexdigest()
    (archive / 'MRSM_comparison.png').write_bytes(png)
    manifests = fixture / 'archive' / 'previous_versions' / 'MANIFEST'
    manifests.mkdir(parents=True)
    for version in ('143', '144'):
        (manifests / f'MANIFEST_V{version}.json').write_text(json.dumps({
            r'Verification_V143\test_v143.py': sha256(script).hexdigest(),
            r'Verification_V143\MRSM_comparison.png': expected_digest,
        }), encoding='utf-8')
    monkeypatch.setattr(audit, 'ROOT', fixture)
    with pytest.raises(ValueError, match='outside Verification_V143'):
        audit.main(['--output-root', str(archive)])
    assert audit.main(['--output-root', str(tmp_path)]) == 1
    run = Path(capsys.readouterr().out.strip())
    assert inspect_case_manifest(run)['solver_status'] == 'FAILED'
    assert not list((run / '04_FIGURES').iterdir())
    result = json.loads((run / '02_RESULTS' / 'MRSM_Reference_Audit.json').read_text())
    assert result['figure']['matches_release_manifests'] == (condition == 'not_a_png')
    assert result['figure']['png_readable'] == (condition == 'checksum_mismatch')
