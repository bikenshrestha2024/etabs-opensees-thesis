"""Software-only literature demo evidence and exact interpolation regression."""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest

from components.nonlinear_time_history import literature_demo as demo
from tools.audit_output_layout import audit_run_layout


@pytest.mark.parametrize('header,body',[
    ('NPTS=1, DT=.02 SEC','0'),('NPTS=2, DT=0 SEC','0 1'),
    ('NPTS=2, DT=-.02 SEC','0 1'),('NPTS=2, DT=1e309 SEC','0 1'),
    ('NPTS=2, DT=.02 SEC','0 1e309'),('NPTS=2, DT=.02 SEC','0 junk 1')])
def test_invalid_record(tmp_path,header,body):
    p=tmp_path/'record.at2';p.write_text(header+'\n'+body)
    with pytest.raises(ValueError):demo.motion(p)


def test_record_preserves_values(tmp_path):
    p=tmp_path/'record.at2';p.write_text('NPTS=3, DT=.02 SEC\n0 -1.25D-1 2.5E-1\n')
    dt,acc=demo.motion(p);assert dt==.02
    np.testing.assert_array_equal(acc,[0,-.125,.25])


@pytest.mark.parametrize('dt',[float('nan'),float('inf'),0,-.001])
def test_invalid_dt_before_native(tmp_path,monkeypatch,dt):
    p=tmp_path/'record.at2';p.write_text('NPTS=2, DT=.02 SEC\n0 1')
    build=Mock(side_effect=AssertionError('native build called'));monkeypatch.setattr(demo,'build',build)
    with pytest.raises(ValueError):demo.single(p,tmp_path/'run',True,dt=dt)
    build.assert_not_called()


def test_failed_gravity_build_clears_native_domain(monkeypatch):
    import sys
    from types import ModuleType

    package = ModuleType('openseespy')
    package.__path__ = []
    ops = Mock()
    ops.analyze.return_value = -3
    monkeypatch.setitem(sys.modules, 'openseespy', package)
    monkeypatch.setitem(sys.modules, 'openseespy.opensees', ops)
    with pytest.raises(RuntimeError, match='Benchmark gravity did not converge'):
        demo.build(elastic=True)
    assert ops.wipe.call_count == 2


def test_grid_built_once_exact_samples(tmp_path,monkeypatch):
    p=tmp_path/'record.at2';p.write_text('NPTS=3, DT=.02 SEC\n0 -.125 .25')
    ops=Mock();clock=[0.];ops.getTime.side_effect=lambda:clock[0]
    def analyze(n,h):
        clock[0]+=h
        return 0
    ops.analyze.side_effect=analyze;ops.eleForce.return_value=[0.]
    ops.nodeDisp.return_value=0.;ops.nodeAccel.return_value=0.
    monkeypatch.setattr(demo,'build',lambda elastic:(ops,[1.],0.))
    arange=np.arange;count=[]
    def track(*args,**kw):
        count.append(args)
        return arange(*args,**kw)
    monkeypatch.setattr(demo.np,'arange',track)
    rows,summary=demo.single(p,tmp_path/'run',True,dt=.0025,log=lambda s:None)
    expected=[float(np.interp(r['time_s'],arange(3)*.02,[0,-.125,.25]))*demo.G for r in rows]
    assert [r['ground_accel_m_s2'] for r in rows]==expected
    assert len(count)==1
    assert rows[-1]['time_s']==pytest.approx(.04)


def test_previous_suite_evidence_not_replaced(tmp_path,monkeypatch):
    out=tmp_path/'run';out.mkdir();old=out/'Demo_Comparison.json';old.write_text('historical')
    solve=Mock(side_effect=AssertionError('native called'));monkeypatch.setattr(demo,'single',solve)
    with pytest.raises(FileExistsError):demo.run_suite('unused',out)
    assert old.read_text()=='historical'
    assert not (out/'Literature_RC_Profile.json').exists()
    solve.assert_not_called()


def _write_case_fixture(folder, elastic):
    label = 'elastic_initial_tangent' if elastic else 'nonlinear_fiber'
    (folder / f'{label}_history.csv').write_text('time_s,roof_ux_m\n0,0\n', encoding='utf-8')
    (folder / f'{label}_summary.json').write_text('{}', encoding='utf-8')


def _stub_figure(monkeypatch):
    fig = Mock()
    fig.savefig.side_effect = lambda path, **kwargs: Path(path).write_bytes(b'test fixture')
    monkeypatch.setattr(demo, 'figure', lambda *args: fig)


def test_failed_log_write_does_not_publish_demo_completion(tmp_path, monkeypatch):
    record = tmp_path / 'record.at2'
    record.write_text('NPTS=2, DT=.02 SEC\n0 1\n')
    out = tmp_path / 'run'
    def solve(record, folder, elastic, *args, **kwargs):
        _write_case_fixture(folder, elastic)
        return [], {}

    monkeypatch.setattr(demo, 'single', solve)
    _stub_figure(monkeypatch)
    original = Path.write_text

    def interrupted(path, *args, **kwargs):
        if path.name == 'Demo_Run.log':
            raise OSError('log write failed')
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'write_text', interrupted)
    with pytest.raises(OSError, match='log write failed'):
        demo.run_suite(record, out)
    assert (out / '.literature_demo_run').is_file()
    assert not (out / 'Demo_Comparison.json').exists()
    assert not (out / 'RC_Linear_Nonlinear_Comparison.png').exists()
    assert (out / 'nonlinear_fiber_history.csv').is_file()
    with pytest.raises(ValueError, match='comparison is incomplete'):
        demo.read_saved_histories(out)


def test_saved_history_only_prepublication_exports_remain_viewable(tmp_path):
    for elastic in (True, False):
        _write_case_fixture(tmp_path, elastic)
    assert demo.read_saved_histories(tmp_path) == ([{'time_s': 0., 'roof_ux_m': 0.}],) * 2


def test_managed_demo_routes_artifacts_and_reopens_either_selection(tmp_path, monkeypatch):
    record = tmp_path / 'record.at2'
    record.write_text('NPTS=2, DT=.02 SEC\n0 1\n')

    def solve(record, folder, elastic, dt, factor, log, *, record_data):
        _write_case_fixture(folder, elastic)
        log('test case completed')
        return [], {'source_record_sha256': record_data[2]}

    monkeypatch.setattr(demo, 'single', solve)
    _stub_figure(monkeypatch)
    run = demo.run_managed_suite(record, tmp_path)
    assert run.parent.name == 'LITERATURE_PORTAL'
    assert audit_run_layout(run)['ok']
    manifest = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
    assert manifest['solver_status'] == 'COMPLETED_SOLVER_ONLY'
    assert manifest['structural_acceptance'] == 'NOT_VERIFIED'
    assert (run / '00_INPUT_SOURCE/Literature_RC_Profile.json').is_file()
    assert (run / '04_FIGURES/RC_Linear_Nonlinear_Comparison.pdf').is_file()
    assert 'test case completed' in (run / '01_LOGS/Demo_Run.log').read_text()
    report = json.loads((run / '05_COMPARISONS/Demo_Comparison.json').read_bytes())
    assert report['linear']['source_record_sha256'] == hashlib.sha256(record.read_bytes()).hexdigest()
    expected = ([{'time_s': 0., 'roof_ux_m': 0.}],) * 2
    assert demo.read_saved_histories(run) == demo.read_saved_histories(run / '02_RESULTS') == expected
    with pytest.raises(FileExistsError, match='flat output inside a managed'):
        demo.run_suite(record, run / '03_EXCEL')
    (run / '00_INPUT_SOURCE/CASE_MANIFEST.json').unlink()
    with pytest.raises(ValueError, match='comparison is incomplete'):
        demo.read_saved_histories(run / '02_RESULTS')


def test_managed_demo_failure_keeps_log_and_refuses_partial_results(tmp_path, monkeypatch):
    record = tmp_path / 'record.at2'
    record.write_text('NPTS=2, DT=.02 SEC\n0 1\n')

    def solve(record, folder, elastic, *args, **kwargs):
        if not elastic:
            raise RuntimeError('failed demo increment')
        _write_case_fixture(folder, elastic)
        return [], {}

    monkeypatch.setattr(demo, 'single', solve)
    with pytest.raises(RuntimeError, match='failed demo increment'):
        demo.run_managed_suite(record, tmp_path)
    manifest_path, = tmp_path.rglob('CASE_MANIFEST.json')
    run = manifest_path.parents[1]
    assert json.loads(manifest_path.read_bytes())['solver_status'] == 'FAILED'
    assert 'RuntimeError: failed demo increment' in (run / '01_LOGS/Demo_Run.log').read_text()
    assert (run / '02_RESULTS/elastic_initial_tangent_history.csv').is_file()
    assert not (run / '05_COMPARISONS/Demo_Comparison.json').exists()
    with pytest.raises(ValueError, match='comparison is incomplete'):
        demo.read_saved_histories(run)


def test_benchmarks_remains_an_input_directory(monkeypatch):
    owner = Path(__file__).resolve().parents[1] / 'benchmarks'
    mkdir = Mock(side_effect=AssertionError('input directory must stay read-only'))
    monkeypatch.setattr(Path, 'mkdir', mkdir)
    with pytest.raises(ValueError, match='benchmark input'):
        demo.run_suite(owner / 'elCentro.at2', owner / 'flat-demo')
    with pytest.raises(ValueError, match='benchmark input'):
        demo.run_managed_suite(owner / 'elCentro.at2', owner)
    mkdir.assert_not_called()


def test_suite_uses_one_record_snapshot(tmp_path,monkeypatch):
    record=tmp_path/'record.at2';raw=b'NPTS=2, DT=.02 SEC\n0 1\n';record.write_bytes(raw)
    seen=[]
    def solve(record,out,elastic,dt,factor,log,**kwargs):
        data=kwargs.get('record_data')
        if data is None:data=(*demo.motion(record),None)
        seen.append((data[0],data[1].copy(),data[2]))
        Path(record).write_text('NPTS=2, DT=.02 SEC\n0 99\n')
        _write_case_fixture(out, elastic)
        return [],{'source_record_sha256':data[2]}
    monkeypatch.setattr(demo,'single',solve)
    _stub_figure(monkeypatch)
    result=demo.run_suite(record,tmp_path/'run')
    assert len(seen)==2
    for dt,values,digest in seen:
        assert dt==.02
        np.testing.assert_array_equal(values,[0.,1.])
        assert digest==hashlib.sha256(raw).hexdigest()
    assert result['linear']['source_record_sha256']==result['nonlinear']['source_record_sha256']
    assert demo.read_saved_histories(tmp_path / 'run') == ([{'time_s': 0., 'roof_ux_m': 0.}],) * 2
    (tmp_path / 'run' / 'Demo_Comparison.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='completion report is invalid'):
        demo.read_saved_histories(tmp_path / 'run')


def test_bundled_at2_record_still_parses():
    record=Path(__file__).resolve().parents[1]/'benchmarks/elCentro.at2'
    dt,acc=demo.motion(record)
    assert dt==.02 and len(acc)==1559
    assert acc[0]==.00630 and np.isfinite(acc).all()


def test_documented_footer(tmp_path):
    p=tmp_path/'record.at2';p.write_text('NPTS=2, DT=.02 SEC\n0 1\n*** End Data ***\n\n')
    dt,acc=demo.motion(p);assert dt==.02
    np.testing.assert_array_equal(acc,[0,1])


@pytest.mark.parametrize('body',[
    '0 *** End Data *** 1','0 1\n*** End Data ***\n99','0 1\n*** End Data ***\njunk'])
def test_footer_cannot_hide_bad_data(tmp_path,body):
    p=tmp_path/'record.at2';p.write_text('NPTS=2, DT=.02 SEC\n'+body)
    with pytest.raises(ValueError):demo.motion(p)


@pytest.mark.parametrize('fault,match', [('clock', 'prescribed time'), ('response', 'Nonfinite')])
def test_invalid_native_state_stops_before_publishing_completion(tmp_path, monkeypatch, fault, match):
    record = tmp_path / 'record.at2'
    record.write_text('NPTS=2, DT=.02 SEC\n0 1')
    ops = Mock()
    time = 0.
    ops.getTime.side_effect = lambda: time
    ops.eleForce.return_value = [0.]
    ops.nodeDisp.return_value = 0.
    ops.nodeAccel.side_effect = lambda *_: float('nan') if time > 0. and fault == 'response' else 0.

    def analyze(_, step):
        nonlocal time
        time += 2 * step if fault == 'clock' else step
        return 0

    ops.analyze.side_effect = analyze
    monkeypatch.setattr(demo, 'build', lambda _: (ops, [1.], 0.))
    out = tmp_path / 'run'
    with pytest.raises(RuntimeError, match=match):
        demo.single(record, out, elastic=True, log=lambda _: None)
    assert not (out / 'elastic_initial_tangent_summary.json').exists()
    assert not (out / 'elastic_initial_tangent_history.csv').exists()
    ops.wipe.assert_called_once_with()
