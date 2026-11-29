"""Software-only output ownership regression; no native wall solve implied."""
import pytest
from components.validation import wall_validation as wall


@pytest.fixture
def fake_route(tmp_path, monkeypatch):
    source = tmp_path / 'wall_validation_sources'
    source.mkdir()
    (source / 'RCshearwall_TestOutput.txt').write_text('0 0\n1 1\n')
    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    calls = []

    def esfi(out):
        calls.append(out)
        return {'status': 'NUMERICAL_SMOKE_COMPLETED'}

    monkeypatch.setattr(wall, 'esfi', esfi)
    return calls


@pytest.mark.parametrize('artifact', ['wall_validation.json', 'lu_numerical_history.csv', '.wall_validation_run'])
def test_reused_output_is_rejected_before_route_execution(tmp_path, fake_route, artifact):
    out = tmp_path / 'results'
    out.mkdir()
    original = out / artifact
    original.write_text('displacement_m,base_shear_kN\n0,0\n')
    before = original.read_bytes()
    with pytest.raises(FileExistsError):
        wall.run(out, route='kolozvari2023')
    assert original.read_bytes() == before
    assert fake_route == []


def test_fresh_output_allows_preopened_gui_log(tmp_path, fake_route):
    out = tmp_path / 'results'
    out.mkdir()
    (out / 'run.log').write_text('starting')
    report = wall.run(out, route='kolozvari2023')
    assert set(report['routes']) == {'kolozvari2023'}
    assert report['project_design_approval'] is False
    assert fake_route == [out]
    assert (out / 'wall_validation.json').is_file()
    assert (out / 'run.log').read_text() == 'starting'


def test_default_run_allocator_preserves_historical_directory(tmp_path):
    old = tmp_path / 'wall_validation.json'
    old.write_text('historical')
    first = wall.new_run_directory(tmp_path)
    second = wall.new_run_directory(tmp_path)
    assert first != second
    assert first.parent == second.parent == tmp_path / 'RUNS'
    assert first.is_dir() and second.is_dir()
    assert old.read_text() == 'historical'
