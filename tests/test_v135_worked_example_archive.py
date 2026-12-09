"""V135 archive regressions. [REF docs/source/tests/test_v135_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.shared.file_hashing import sha256_file
from tools import audit_v135_worked_example_archive as audit
from tools.audit_output_layout import audit_run_layout
from tools.worked_example_archive_io import read_csv_rows


@pytest.fixture(scope='module')
def report():
    return audit.audit_archive()


def test_drift_passes_do_not_supply_design_capacity(report):
    assert report['artifact_count'] == 12
    assert report['archived_overall'] == 'INCOMPLETE'
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    assert report['tables']['Seismic drift'] == {'rows': 300, 'statuses': {'PASS': 300}}
    assert report['tables']['Section inventory'] == {'rows': 2037, 'statuses': {'NOT EVALUATED': 2037}}
    assert report['tables']['Combination coverage'] == {'rows': 56, 'statuses': {'NOT EVALUATED': 56}}
    assert report['tables']['Section checks']['rows'] == 0
    assert report['tables']['Open items']['rows'] == 6
    assert len(report['empty_criteria_templates']) == 4
    assert report['drift']['matching_reference_rows'] == 300
    assert report['drift']['model_identity'] == 'NOT_VERIFIED'
    assert report['workbook']['empty_result_sheets'] == 5


def test_publication_keeps_criteria_and_checked_outputs_separate(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    saved = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert saved['publication'] == 'FULL_COPY'
    assert len(list((run / '00_INPUT_SOURCE' / 'Criteria_Templates').glob('*.csv'))) == 4
    assert len(list((run / '02_RESULTS').glob('*.csv'))) == 4
    assert (run / '03_EXCEL' / 'Design_Check_Report_V135.xlsx').is_file()
    assert (run / '06_REVIEW' / 'Verification_Evidence.txt').is_file()
    assert len(saved['artifacts']) == 12
    for artifact in saved['artifacts']:
        assert sha256_file(run / artifact['published_path']) == artifact['sha256']


def test_header_only_csv_must_have_valid_fields():
    assert read_csv_rows(b'case,member\r\n', allow_empty=True) == []
    with pytest.raises(ValueError, match='CSV fields'):
        read_csv_rows(b'case,case\r\n', allow_empty=True)
    with pytest.raises(ValueError, match='CSV fields'):
        read_csv_rows(b'case,member\r\n')


def test_drift_screen_rejects_a_pass_that_disagrees_with_saved_response():
    source = audit.ROOT / audit.ARCHIVE / f'{audit.DESIGN_REPORT}.json'
    drift = json.loads(source.read_bytes())['tables']['Seismic drift']
    first = drift[0]
    first.update(demand=first['demand'] / 2, utilization=first['utilization'] / 2)
    with pytest.raises(ValueError, match='drift disagrees'):
        audit._check_drift(drift)
