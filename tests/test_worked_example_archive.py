"""Regression coverage for the V132 archive. [REF docs/source/tests/test_worked_example_archive.py.md]"""
import json

import pytest

from tools import audit_worked_example_archive as archive
from tools.audit_output_layout import audit_run_layout


@pytest.fixture(scope='module')
def report():
    return archive._audit()


def test_release_and_historical_evidence(report):
    assert report['artifact_count'] == 165
    assert sum(report['release_matches'].values()) == 165
    assert report['release_matches']['EXACT'] >= 22
    assert len(report['workbooks']) == 3
    assert len(report['processing_records']) == 75
    warnings = [row for row in report['processing_records'] if row['size_match'] == 'MISMATCH']
    assert len(warnings) == 1
    assert warnings[0]['reported_bytes'] == 3036
    assert warnings[0]['artifact'] == '01_LOGS/ULS_ESM_Comparison/NBC105_ESM_OpenSees_Run_ULS_X+_E0.log'
    assert report['esm_comparison']['permitted_by_saved_log'] is False
    assert report['synthetic_setup']['pair_id'] == 'SYNTHETIC_PIPELINE_ONLY'
    assert report['synthetic_setup']['history_files_in_archive'] == []
    assert report['gravity']['applied_kN'] == pytest.approx(286447.78893337335)
    for state in ('ULS', 'SLS'):
        assert report['modal'][state]['modes'] == 40
        assert len(report['mrsm'][state]) == 6


def test_managed_publication_delivers_original_bytes(report, tmp_path):
    run = archive._publish(tmp_path, report, copy_artifacts=True)
    assert audit_run_layout(run)["ok"]
    saved = json.loads((run / '02_RESULTS' / archive.REPORT).read_text())
    assert saved['publication'] == 'FULL_COPY'
    assert saved['artifact_count'] == len(saved['artifacts'])
    for artifact in saved['artifacts']:
        published = run / artifact['published_path']
        assert published.stat().st_size == artifact['bytes']
        assert archive.sha256_file(published) == artifact['sha256']
    assert len({artifact['published_path'] for artifact in saved['artifacts']}) == 165
    assert (run / '02_RESULTS' / 'SYNTHETIC_PIPELINE_ONLY' /
            'SYNTHETIC_PIPELINE_ONLY_Summary.json').is_file()
    assert len(list((run / '03_EXCEL').rglob('*.xlsx'))) == 3
    assert (run / '05_COMPARISONS' / 'ULS_ESM_Comparison' /
            'NBC105_ESM_OpenSees_Response_ULS_X+_E0.json').is_file()


def test_case_index_and_changed_copy(report, tmp_path):
    index = archive._publish(tmp_path, report, copy_artifacts=False)
    saved = json.loads((index / '02_RESULTS' / archive.REPORT).read_text())
    assert saved['publication'] == 'INDEX_ONLY'
    assert 'published_path' not in saved['artifacts'][0]
    assert list((index / '03_EXCEL').iterdir()) == []

    changed = dict(report, artifacts=[report['artifacts'][0] | {'sha256': '0' * 64}])
    with pytest.raises(ValueError, match='changed during publication'):
        archive._publish(tmp_path, changed, copy_artifacts=True)
    unsuccessful, = set(index.parent.iterdir()) - {index}
    assert json.loads((unsuccessful / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json').read_text())['solver_status'] == 'FAILED'
    assert not (unsuccessful / '02_RESULTS' / archive.REPORT).exists()


def test_release_hash_rejects_modified_text(tmp_path):
    evidence = tmp_path / 'file.csv'
    evidence.write_bytes(b'different\n')
    with pytest.raises(ValueError, match='does not match'):
        archive._release_hash(evidence, {'path': evidence.name, 'bytes': 10, 'sha256': '0' * 64})


@pytest.mark.parametrize('source_root', [archive.ARCHIVE, archive.WORKBOOK_ROOT])
def test_archive_cannot_own_a_new_run(report, source_root):
    with pytest.raises(ValueError, match='Choose an output owner outside'):
        archive._publish(archive.ROOT / source_root, report, copy_artifacts=False)
