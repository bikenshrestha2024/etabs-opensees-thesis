"""Verify coupon publication and spreadsheet compatibility with stubbed native rows."""

import hashlib
import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from components.validation import grade_cards, visual_materials

CURVE_NAMES = {'cyclic.csv', 'cyclic.png', 'Material_Curve_V151.xlsx', 'card.json'}


@pytest.fixture
def coupon(monkeypatch):
    data = grade_cards.card('Concrete01', 'M30')
    data['parameters'].update(fpc_MPa=-30, epsc0=-.002, fpcu_MPa=-6, epsU=-.006)
    rows = [
        {'step': 0, 'x': 0, 'y': 0, 'tangent': 30000},
        {'step': 1, 'x': -.002, 'y': -30, 'tangent': 0},
    ]
    native = Mock(return_value=rows)
    monkeypatch.setattr(visual_materials, 'uniaxial', native)
    return data, native


@pytest.mark.parametrize('corrupt', [False, True])
def test_workbook_failure_publishes_no_curve(tmp_path, monkeypatch, coupon, corrupt):
    from openpyxl import Workbook

    data, native = coupon

    def fail_save(workbook, path):
        if not corrupt:
            raise OSError('simulated workbook write failure')
        path.write_bytes(b'incomplete XLSX bytes')

    monkeypatch.setattr(Workbook, 'save', fail_save)
    with pytest.raises((OSError, ValueError), match='simulated workbook|invalid XLSX'):
        grade_cards.simulate(data, tmp_path)
    native.assert_called_once()
    assert list(tmp_path.iterdir()) == []


def test_existing_workbook_refused_before_native_coupon(tmp_path, coupon):
    data, native = coupon
    path = tmp_path / 'Material_Curve_V151.xlsx'
    path.write_bytes(b'previous workbook')
    with pytest.raises(FileExistsError, match='already exists'):
        grade_cards.simulate(data, tmp_path)
    assert path.read_bytes() == b'previous workbook'
    assert set(tmp_path.iterdir()) == {path}
    native.assert_not_called()


def test_publication_failure_keeps_completion_card_unpublished(tmp_path, monkeypatch, coupon):
    data, _ = coupon

    original = Path.rename if os.name == 'nt' else os.link

    def fail_workbook_publication(source, target):
        if target.name == 'Material_Curve_V151.xlsx':
            assert not (tmp_path / 'card.json').exists()
            raise OSError('simulated publication failure')
        return original(source, target)

    if os.name == 'nt':
        monkeypatch.setattr(Path, 'rename', fail_workbook_publication)
    else:
        monkeypatch.setattr(os, 'link', fail_workbook_publication)
    with pytest.raises(OSError, match='simulated publication failure'):
        grade_cards.simulate(data, tmp_path)
    assert {path.name for path in tmp_path.iterdir()} == {'cyclic.csv', 'cyclic.png'}


@pytest.mark.skipif(os.name != 'posix', reason='POSIX filesystem path limit')
def test_stage_fits_where_final_workbook_fits(tmp_path, coupon):
    data, _ = coupon
    workbook_name = 'Material_Curve_V151.xlsx'
    limit = os.pathconf(tmp_path, 'PC_PATH_MAX')
    if limit < 1024:
        pytest.skip('No usable path length limit')
    # Leave slack for tool-created root aliases while exercising long paths.
    remaining = limit - 12 - len(workbook_name) - 1 - len(os.fsencode(tmp_path))
    out = tmp_path
    while remaining > 201:
        out /= 'd' * 200
        remaining -= 201
    if remaining > 1:
        out /= 'd' * (remaining - 1)
    out.mkdir(parents=True)
    target = out / workbook_name
    target.touch()
    target.unlink()
    grade_cards.simulate(data, out)
    assert {path.name for path in out.iterdir()} == CURVE_NAMES


def test_completed_curve_keeps_excel_and_playback_contract(tmp_path, coupon):
    from openpyxl import load_workbook

    data, native = coupon
    (tmp_path / 'input.json').write_text(json.dumps(data), encoding='utf-8')
    (tmp_path / 'run.log').write_text('launcher log', encoding='utf-8')
    assert grade_cards.simulate(data, tmp_path) == native.return_value
    assert {path.name for path in tmp_path.iterdir()} == CURVE_NAMES | {'input.json', 'run.log'}
    assert (tmp_path / 'run.log').read_text() == 'launcher log'
    csv_lines = (tmp_path / 'cyclic.csv').read_text(encoding='utf-8-sig').splitlines()
    assert csv_lines == ['step,x,y,tangent', '0,0,0,30000', '1,-0.002,-30,0']
    with (tmp_path / 'Material_Curve_V151.xlsx').open('rb') as stream:
        workbook = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
        try:
            assert workbook.sheetnames == ['Cyclic curve', 'Parameters and sources']
            assert workbook['Cyclic curve']['E3'].value == '=C3*1000'
            assert workbook['Cyclic curve']['C3'].value == -30
        finally:
            workbook.close()
    card = json.loads((tmp_path / 'card.json').read_bytes())
    assert card['status'] == 'NATIVE CURVE GENERATED - CALIBRATION NOT ESTABLISHED'
    assert card['artifact_sha256'] == {
        name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
        for name in CURVE_NAMES - {'card.json'}
    }
