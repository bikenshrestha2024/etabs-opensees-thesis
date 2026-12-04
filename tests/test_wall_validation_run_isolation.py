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


def test_invalid_route_refuses_before_allocating_output(tmp_path):
    out=tmp_path/'invalid'
    with pytest.raises(ValueError,match='Unknown wall'):
        wall.run(out,route='invalid')
    assert not out.exists()


def test_failed_routes_do_not_claim_equilibrium(tmp_path, fake_route, monkeypatch):
    def fail(out):
        raise RuntimeError('synthetic failure')
    monkeypatch.setattr(wall,'esfi',fail)
    report=wall.run(tmp_path/'failed',route='kolozvari2023')
    assert report['diagnostic_status']=='FAILED_OR_PARTIAL'
    assert report['checks']['axial_equilibrium']['status']=='NOT_EVALUATED'
    assert report['routes']['kolozvari2023']['status']=='FAILED'


@pytest.mark.parametrize('displacement,shear',[(float('nan'),1),(1,float('inf'))])
def test_nonfinite_sample_keeps_only_prior_finite_rows(tmp_path,displacement,shear):
    rows=[dict(displacement_m=0.,base_shear_kN=0.)]
    with pytest.raises(ValueError,match='Nonfinite'):
        wall._append_response(tmp_path,'history.csv',rows,displacement,shear)
    assert len(rows)==1
    assert (tmp_path/'history.csv').read_text(encoding='utf-8-sig').splitlines()==[
        'displacement_m,base_shear_kN','0.0,0.0']


def test_esfi_only_does_not_read_lu_reference(tmp_path,fake_route):
    (tmp_path/'wall_validation_sources'/'RCshearwall_TestOutput.txt').unlink()
    report=wall.run(tmp_path/'only_esfi',route='kolozvari2023')
    assert report['diagnostic_status']=='COMPLETED_NUMERICAL_ONLY'


def test_linked_run_root_refused(tmp_path):
    outside=tmp_path/'outside'
    outside.mkdir()
    alias=tmp_path/'alias'
    try:
        alias.symlink_to(outside,target_is_directory=True)
    except (OSError,NotImplementedError):
        pytest.skip('Directory links unavailable')
    with pytest.raises(ValueError,match='linked'):
        wall.new_run_directory(alias)
    with pytest.raises(ValueError,match='linked'):
        wall.run(alias/'case',route='kolozvari2023')
    assert list(outside.iterdir())==[]


def test_comparison_never_overwrites_reference(tmp_path):
    reference=tmp_path/'comparison.json'
    reference.write_text('displacement_m,base_shear_kN\n0,0\n1,1\n')
    before=reference.read_bytes()
    with pytest.raises(ValueError,match='overwrite input'):
        wall.compare(reference,reference,tmp_path)
    assert reference.read_bytes()==before
