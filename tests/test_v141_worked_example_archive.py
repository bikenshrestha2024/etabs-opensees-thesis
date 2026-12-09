"""V141 slab-workbook archive regressions. [REF docs/source/tests/test_v141_worked_example_archive.py.md]"""
import json
from pathlib import Path

import pytest

from components.shared.file_hashing import sha256_file
from tools import audit_v141_worked_example_archive as audit
from tools.audit_output_layout import audit_run_layout


@pytest.fixture(scope='module')
def report():
    return audit.audit_archive()


def test_archive_exposes_workbook_and_validation_note_difference(report):
    assert report['artifact_count'] == 5
    assert report['engineering_acceptance'] == 'NOT_VERIFIED'
    workbook = report['workbook']
    assert workbook['reported_sheets_missing_from_workbook'] == ['Read me', 'Source detail', 'Storey totals']
    assert workbook['workbook_sheets_missing_from_report'] == ['Material unit formulas']
    assert workbook['shared_formula_count_differences'] == {}
    assert workbook['formula_counts']['Surface load formulas'] == 119000
    assert workbook['formula_counts']['Loaded node path'] == 112000
    assert workbook['formula_counts']['Material unit formulas'] == 53
    assert workbook['archived_live_gravity_factors'] == [0.3]
    assert workbook['checked_floor_pressure_sum_kN'] == pytest.approx(50400)
    assert workbook['excel_recalculation_verified'] is False
    assert report['slab_benchmark']['mesh_subdivisions'] == [1, 2, 4, 8, 16]
    assert report['gravity']['physical_support_identity'] == 'NOT_VERIFIED'


def test_full_copy_reunites_the_catalogued_workbook_with_the_archive(report, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(audit, 'audit_archive', lambda: report)
    assert audit.main(['--output-root', str(tmp_path), '--copy-artifacts']) == 0
    run = Path(capsys.readouterr().out.strip())
    assert audit_run_layout(run)['ok']
    saved = json.loads((run / '02_RESULTS' / audit.REPORT).read_bytes())
    assert saved['publication'] == 'FULL_COPY'
    for artifact in saved['artifacts']:
        assert sha256_file(run / artifact['published_path']) == artifact['sha256']
    assert (run / '03_EXCEL' / audit.WORKBOOK).is_file()
    assert (run / '04_FIGURES' / 'Slab_Beam_Mesh_Study.png').is_file()
    assert (run / '06_REVIEW' / 'V141_Formula_Validation.json').is_file()


def test_node_share_rejects_link_to_another_surface_row():
    paths = [('29', 'Live', 2, tag, 0, 0, 0, "='Surface load formulas'!L3") for tag in (1, 2, 3, 4)]
    with pytest.raises(ValueError, match='Loaded-node path'):
        audit.verify_node_paths(paths, 2, '29', 'Live', (1, 2, 3, 4))
