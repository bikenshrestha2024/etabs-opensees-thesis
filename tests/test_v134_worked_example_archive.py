"""V134 archive regressions. [REF docs/source/tests/test_v134_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.shared.file_hashing import sha256_file
from tools import audit_v134_worked_example_archive as audit
from tools.audit_output_layout import audit_run_layout


@pytest.fixture(scope='module')
def report():
    return audit.audit_archive()


def test_saved_evidence_keeps_its_original_scope(report):
    assert report['artifact_count'] == 35
    assert len(report['workbooks']) == 2
    assert report['gravity']['reaction_rows'] == 77
    assert report['gravity']['reaction_moments_available'] is False
    assert report['gravity']['stored_vertical_reaction_sum_kN'] == pytest.approx(286447.7889333666)
    assert report['irregularity']['check_status_counts'] == {'PASS': 456, 'IRREGULAR': 50, 'NOT EVALUATED': 3}
    assert report['irregularity']['response_rows'] == 100
    assert report['mrsm']['base_shear_comparison_count'] == 12
    assert report['mrsm']['maximum_absolute_saved_shear_difference_kN'] == 0
    assert all(state['cases'] == 6 for state in report['mrsm']['states'].values())
    linear = report['linear']
    assert linear['scope'] == 'PRELIMINARY_SINGLE_PAIR'
    assert linear['component_sample_count_difference'] == 1
    assert linear['archived_acceleration_factor_m_s2_per_g'] == 9.80665
    assert linear['missing_history_orientations'] == ['XY', 'YX']
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'


def test_full_copy_uses_standard_paths_and_original_bytes(tmp_path, capsys):
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    copy_index = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert copy_index['publication'] == 'FULL_COPY'
    assert len(list((run / '03_EXCEL').rglob('*.xlsx'))) == 2
    assert len(list((run / '04_FIGURES').rglob('*.png'))) == 7
    assert (run / '05_COMPARISONS' / 'MRSM_Roundoff_Comparison_V134.json').is_file()
    assert (run / '06_REVIEW' / 'V134_Workbook_Check.json').is_file()
    assert (run / '02_RESULTS' / 'Preliminary_Linear_Summary' / audit.LINEAR_SUMMARY).is_file()
    assert not list((run / '02_RESULTS').rglob('*_history.csv'))
    for artifact in copy_index['artifacts']:
        assert sha256_file(run / artifact['published_path']) == artifact['sha256']


def test_inconsistent_csv_is_rejected():
    with pytest.raises(ValueError, match='CSV and JSON disagree'):
        audit.verify_csv_rows(b'storey,status\r\n1,PASS\r\n', [{'storey': 1, 'status': 'IRREGULAR'}])
