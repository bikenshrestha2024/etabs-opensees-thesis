"""Software-only output ownership regression; no native wall solve implied."""
import hashlib
import json
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest
from components.inputs.output_contract import inspect_case_manifest, record_case_status
from components.validation import wall_validation as wall


def write_source_manifest(source):
    rows = [
        {'file': path.name,
         'checkout_lf_sha256': hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()}
        for path in sorted(source.glob('RCshearwall*'))
    ]
    manifest = source / 'SOURCE_MANIFEST.json'
    manifest.write_text(json.dumps(rows), encoding='utf-8')
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


@pytest.fixture
def fake_route(tmp_path, monkeypatch):
    source = tmp_path / 'wall_validation_sources'
    source.mkdir()
    (source / 'RCshearwall_TestOutput.txt').write_text('0 0\n1 1\n')
    write_source_manifest(source)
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


def test_managed_run_uses_standard_artifact_directories(tmp_path, fake_route):
    historical = tmp_path / 'Wall_Validation_Results'
    historical.mkdir()
    archive = historical / 'wall_validation.json'
    archive.write_text('original', encoding='utf-8')
    run = wall.create_wall_run(tmp_path)
    report = wall.run_managed(run, 'kolozvari2023')
    assert run.parent == tmp_path.resolve() / '09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WALL_VALIDATION'
    assert fake_route == [run / '02_RESULTS']
    assert report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY'
    assert (run / '02_RESULTS' / 'validation_matrix.csv').is_file()
    assert (run / '04_FIGURES' / 'wall_diagnostics.png').is_file()
    assert not (run / '02_RESULTS' / 'wall_diagnostics.png').exists()
    case = inspect_case_manifest(run)
    assert case['valid'] and case['solver_status'] == 'COMPLETED_SOLVER_ONLY'
    assert case['engineering_acceptance'] == 'NOT_VERIFIED'
    assert archive.read_text(encoding='utf-8') == 'original'
    with pytest.raises(ValueError, match='fresh wall-validation run'):
        wall.run_managed(run, 'kolozvari2023')


def test_managed_worker_keeps_log_and_closes_incomplete_case(tmp_path, monkeypatch):
    run = wall.create_wall_run(tmp_path)
    process = Mock()

    def spawn(command, *, stdout, **kwargs):
        assert command[command.index('--run-dir') + 1] == str(run)
        stdout.write('native output')
        return process

    monkeypatch.setattr('subprocess.Popen', spawn)
    assert wall.start_wall_worker(run, 'both', False) is process
    assert (run / '01_LOGS' / 'run.log').read_text(encoding='utf-8') == 'native output'
    record_case_status(run, 'RUNNING')
    wall.finish_wall_worker(run, 7)
    assert inspect_case_manifest(run)['solver_status'] == 'FAILED'


def test_gui_runs_managed_worker_and_reads_managed_report(tmp_path, monkeypatch):
    import OpenSees_Wall_Validation_V147 as gui

    historical = tmp_path / 'Wall_Validation_Results'
    historical.mkdir()
    (historical / 'wall_validation.json').write_text('old report', encoding='utf-8')
    child = Mock(returncode=0)
    child.poll.return_value = 0

    def start(run, route, full):
        (run / '02_RESULTS' / 'wall_validation.json').write_text('new report', encoding='utf-8')
        (run / '01_LOGS' / 'run.log').write_text('native log', encoding='utf-8')
        record_case_status(run, 'COMPLETED_SOLVER_ONLY')
        return child

    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    monkeypatch.setattr(gui, 'ROOT', tmp_path)
    monkeypatch.setattr(wall, 'start_wall_worker', Mock(side_effect=start))
    for name in ('Toplevel', 'StringVar', 'BooleanVar', 'Text'):
        monkeypatch.setattr(gui.tk, name, Mock())
    for name in ('Frame', 'Label', 'Combobox', 'Checkbutton', 'Scrollbar', 'Button'):
        monkeypatch.setattr(gui.ttk, name, Mock())
    gui.launch(object())
    execute = next(call.kwargs['command'] for call in gui.ttk.Button.call_args_list
                   if call.kwargs.get('text') == 'Run diagnostics')
    execute()
    messages = [call.args[1] for call in gui.tk.Text.return_value.insert.call_args_list]
    assert any('Historical report' in text and 'old report' in text for text in messages)
    assert any('Current run' in text and 'new report' in text for text in messages)
    assert 'native log' in messages

    saved = tmp_path / 'saved'
    (saved / '02_RESULTS').mkdir(parents=True)
    (saved / '02_RESULTS' / 'wall_validation.json').write_text('saved report', encoding='utf-8')
    monkeypatch.setattr(gui.filedialog, 'askdirectory', Mock(return_value=str(saved)))
    browse = next(call.kwargs['command'] for call in gui.ttk.Button.call_args_list
                  if call.kwargs.get('text') == 'Open saved report')
    browse()
    assert gui.tk.Text.return_value.insert.call_args.args[1].endswith('\n\nsaved report')
    assert gui.tk.Text.return_value.insert.call_args.args[1].startswith('Saved report: ')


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


def test_wall_figure_labels_failed_history_and_unselected_route(tmp_path, fake_route, monkeypatch):
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    from components.validation import wall_validation

    def fail_with_partial(out, full):
        assert full is True
        wall_validation.write_csv(out / 'lu_numerical_history.csv', [
            {'displacement_m': 0., 'base_shear_kN': 0.},
            {'displacement_m': -.00005, 'base_shear_kN': -69.},
        ])
        raise RuntimeError('synthetic Lu cyclic failure')

    monkeypatch.setattr(wall, 'lu', fail_with_partial)
    closed = []
    original_close = plt.close

    def capture(figure=None):
        if isinstance(figure, Figure):
            closed.append(figure)
        return original_close(figure)

    monkeypatch.setattr(plt, 'close', capture)
    report = wall.run(tmp_path / 'partial', route='lu2015', full=True)
    assert report['routes']['lu2015']['status'] == 'FAILED'
    esfi, lu = closed[-1].axes
    assert 'Not run' in esfi.get_title()
    assert not esfi.axison
    assert 'Failed' in lu.get_title()
    assert [line.get_label() for line in lu.lines] == ['Partial numerical response (2 samples)', 'Published test, mm/kN']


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


@pytest.mark.parametrize('contents', [None, '1\n', '0 0\n1 nan\n'])
def test_unavailable_lu_reference_keeps_numerical_report_and_plot(tmp_path, fake_route, monkeypatch, contents):
    import json

    path = tmp_path / 'wall_validation_sources' / 'RCshearwall_TestOutput.txt'
    if contents is None:
        path.unlink()
    else:
        path.write_text(contents)
        write_source_manifest(path.parent)
    monkeypatch.setattr(wall, 'lu', lambda out, full: {'status': 'NUMERICAL_SMOKE_COMPLETED'})
    out = tmp_path / 'lu'
    report = wall.run(out, route='lu2015')
    assert report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY'
    assert report['lu_plot_reference']['status'] == 'UNAVAILABLE'
    assert json.loads((out / 'wall_validation.json').read_text())['lu_plot_reference'] == report['lu_plot_reference']
    assert (out / 'wall_diagnostics.png').is_file()


def test_bundled_lu_sources_match_manifest():
    names = ('RCshearwall.py', 'RCshearwall_Load_input.txt', 'RCshearwall_TestOutput.txt')
    payloads, manifest_sha = wall._read_lu_sources(*names)
    values, reference_sha, reference_manifest_sha = wall._lu_plot_reference()
    assert len(values) >= 2
    assert reference_sha == hashlib.sha256(payloads[names[2]]).hexdigest()
    assert reference_manifest_sha == manifest_sha


def test_changed_lu_overlay_is_not_published_as_reference(tmp_path, fake_route, monkeypatch):
    source = tmp_path / 'wall_validation_sources' / 'RCshearwall_TestOutput.txt'
    source.write_bytes(b'0 0\n1 2\n')
    monkeypatch.setattr(wall, 'lu', lambda out, full: {'status': 'NUMERICAL_SMOKE_COMPLETED'})
    out = tmp_path / 'lu'
    report = wall.run(out, route='lu2015')
    assert report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY'
    assert report['lu_plot_reference']['status'] == 'UNAVAILABLE'
    assert 'SHA-256 mismatch' in report['lu_plot_reference']['reason']
    assert (out / 'wall_diagnostics.png').is_file()


@pytest.mark.parametrize('filename', [
    'RCshearwall.py', 'RCshearwall_Load_input.txt', 'SOURCE_MANIFEST.json',
])
def test_invalid_lu_source_fails_before_model_commands(tmp_path, monkeypatch, filename):
    source = tmp_path / 'wall_validation_sources'
    source.mkdir()
    (source / 'RCshearwall.py').write_bytes(b'model("basic", "-ndm", 3, "-ndf", 6)\n')
    (source / 'RCshearwall_Load_input.txt').write_bytes(b'0.0\n')
    write_source_manifest(source)
    if filename == 'SOURCE_MANIFEST.json':
        manifest = source / filename
        rows = json.loads(manifest.read_bytes())
        manifest.write_text(json.dumps([*rows, rows[1]]), encoding='utf-8')
    else:
        (source / filename).write_bytes(b'# changed\n' if filename.endswith('.py') else b'-0.0\n')
    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    ops = Mock()
    ops.nodeReaction.return_value = 49200.
    ops.nodeDisp.return_value = 0.
    ops.analyze.return_value = 0
    parent = ModuleType('openseespy')
    parent.opensees = ops
    monkeypatch.setitem(sys.modules, 'openseespy', parent)
    monkeypatch.setitem(sys.modules, 'openseespy.opensees', ops)
    with pytest.raises(ValueError, match='SHA-256 mismatch|exactly one record'):
        wall.lu(tmp_path, full=True)
    assert ops.mock_calls == []
    assert not (tmp_path / 'lu_numerical_history.csv').exists()


def test_lu_overlay_rejects_a_different_manifest_snapshot(tmp_path, fake_route, monkeypatch):
    manifest = tmp_path / 'wall_validation_sources' / 'SOURCE_MANIFEST.json'
    original_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()

    def lu(out, full):
        rows = json.loads(manifest.read_bytes())
        rows[0]['new_revision_note'] = 'updated during the solve'
        manifest.write_text(json.dumps(rows), encoding='utf-8')
        return {'status': 'NUMERICAL_SMOKE_COMPLETED', 'source_manifest_sha256': original_sha}

    monkeypatch.setattr(wall, 'lu', lu)
    report = wall.run(tmp_path / 'lu', route='lu2015')
    assert report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY'
    assert report['lu_plot_reference']['status'] == 'UNAVAILABLE'
    assert 'manifest changed' in report['lu_plot_reference']['reason']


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


@pytest.mark.parametrize('mutate_source', [False, True])
def test_lu_source_identity(tmp_path, monkeypatch, mutate_source):
    source_dir = tmp_path / 'wall_validation_sources'
    source_dir.mkdir()
    source = source_dir / 'RCshearwall.py'
    original = b'\xef\xbb\xbfmodel("basic", "-ndm", 3, "-ndf", 6)\r\n'
    source.write_bytes(original)
    protocol = source_dir / 'RCshearwall_Load_input.txt'
    protocol_bytes = b'\xef\xbb\xbf0.0\r\n'
    protocol.write_bytes(protocol_bytes)
    manifest_sha = write_source_manifest(source_dir)
    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    ops = Mock()
    ops.nodeReaction.return_value = 49200.
    ops.nodeDisp.return_value = 0.

    def analyze(*args):
        if mutate_source:
            source.write_bytes(b'# changed after model construction\n')
        return 0

    ops.analyze.side_effect = analyze
    parent = ModuleType('openseespy')
    parent.opensees = ops
    monkeypatch.setitem(sys.modules, 'openseespy', parent)
    monkeypatch.setitem(sys.modules, 'openseespy.opensees', ops)
    result = wall.lu(tmp_path, full=True)
    ops.model.assert_called_once_with('basic', '-ndm', 3, '-ndf', 6)
    assert result['source_sha256'] == hashlib.sha256(original).hexdigest()
    assert result['source_manifest_sha256'] == manifest_sha
    assert result['status'] == 'CYCLIC_RUN_COMPLETED'
    assert result['gravity_relative_error'] == 0.
    assert result['history_rows'] == 1


def test_full_protocol_fingerprint(tmp_path, monkeypatch):
    source_dir = tmp_path / 'wall_validation_sources'
    source_dir.mkdir()
    (source_dir / 'RCshearwall.py').write_text(
        'model("basic", "-ndm", 3, "-ndf", 6)\n')
    raw = b'\xef\xbb\xbf0.0\r\n'
    (source_dir / 'RCshearwall_Load_input.txt').write_bytes(raw)
    write_source_manifest(source_dir)
    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    ops = Mock()
    ops.nodeReaction.return_value = 49200.
    ops.nodeDisp.return_value = 0.
    ops.analyze.return_value = 0
    parent = ModuleType('openseespy')
    parent.opensees = ops
    monkeypatch.setitem(sys.modules, 'openseespy', parent)
    monkeypatch.setitem(sys.modules, 'openseespy.opensees', ops)
    result = wall.lu(tmp_path, full=True)
    assert result['protocol_sha256'] == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize('target,expected_steps,completes', [
    (.1, 10000, True), (-.1, 10000, True),
    (.10002, 10000, False), (.0001, 10, True),
])
def test_lu_final_permitted_increment(tmp_path, monkeypatch, target, expected_steps, completes):
    import csv

    source_dir = tmp_path / 'wall_validation_sources'
    source_dir.mkdir()
    (source_dir / 'RCshearwall.py').write_text(
        'model("basic", "-ndm", 3, "-ndf", 6)\n', encoding='utf-8')
    (source_dir / 'RCshearwall_Load_input.txt').write_text(str(target), encoding='utf-8')
    write_source_manifest(source_dir)
    monkeypatch.setattr(wall, 'ROOT', tmp_path)
    ops = Mock()
    state = dict(u=0., du=0., steps=0, displacement_control=False)

    def integrator(kind, *args):
        state['displacement_control'] = kind == 'DisplacementControl'
        if state['displacement_control']:
            state['du'] = args[-1]

    def analyze(n):
        if state['displacement_control']:
            state['u'] += n*state['du']
            state['steps'] += n
        return 0

    ops.integrator.side_effect = integrator
    ops.analyze.side_effect = analyze
    ops.nodeDisp.side_effect = lambda *_: state['u']
    ops.nodeReaction.side_effect = lambda _, dof: 49200. if dof == 2 else 0.
    parent = ModuleType('openseespy')
    parent.opensees = ops
    monkeypatch.setitem(sys.modules, 'openseespy', parent)
    monkeypatch.setitem(sys.modules, 'openseespy.opensees', ops)
    if completes:
        result = wall.lu(tmp_path, full=True)
        assert result['status'] == 'CYCLIC_RUN_COMPLETED'
        assert result['experimental_validation'].startswith('NOT_ACCEPTED')
        assert result['history_rows'] == expected_steps + 1
    else:
        with pytest.raises(RuntimeError, match='Target step bound exceeded'):
            wall.lu(tmp_path, full=True)
    assert state['steps'] == expected_steps
    with (tmp_path / 'lu_numerical_history.csv').open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == expected_steps + 1
    final = float(rows[-1]['displacement_m'])
    assert (abs(target-final) < 1e-10) == completes
