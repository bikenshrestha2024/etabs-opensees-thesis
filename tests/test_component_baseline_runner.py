"""Actual runner subprocess regressions with synthetic component modules, no solver."""
import json
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'Research_Components/01_RUN_COMPONENT_BASELINES.py'


def _package(root, code):
    p = root / 'components' / 'validation'
    p.mkdir(parents=True)
    for d in (p.parent, p):
        (d / '__init__.py').touch()
    (p / 'parameter_studies.py').write_text(code, encoding='utf-8')


def _runner(bundle):
    bundle.mkdir(parents=True, exist_ok=True)
    script = bundle / RUNNER.name
    script.write_bytes(RUNNER.read_bytes())
    return script


def _run(script, cwd, *args):
    return subprocess.run([sys.executable, str(script), '--no-gui', *map(str, args)],
                          cwd=cwd, capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize('integrated', [True, False])
def test_component_runner_import_owner(tmp_path, integrated):
    repo = tmp_path / 'repo'
    bundle = repo / 'Research_Components'
    script = _runner(bundle)
    _package(bundle, 'print("PORTABLE")\n')
    if integrated:
        (repo / '14_COMPONENT_RESULTS.py').touch()
        _package(repo, 'print("CANONICAL")\n')
    out = tmp_path / 'explicit' if integrated else None
    result = _run(script, tmp_path, '--output', out) if integrated else _run(script, tmp_path)
    assert result.returncode == 0, result.stderr
    if out is None:
        out, = (bundle / 'results').glob('Components_*')
    run = out
    summary = json.loads((run / 'Run_Summary.json').read_text())
    assert len(summary) == 8
    for model in summary:
        assert (run / (model + '.log')).read_text().strip() == (
            'CANONICAL' if integrated else 'PORTABLE')


def test_failed_component_exit_preserves_summary(tmp_path):
    script = _runner(tmp_path)
    _package(tmp_path, 'import sys\nfrom pathlib import Path\nraise SystemExit(7 if Path(sys.argv[1]).stem == "FVD" else 0)\n')
    result = _run(script, tmp_path)
    run, = (tmp_path / 'results').glob('Components_*')
    summary = json.loads((run / 'Run_Summary.json').read_text())
    assert len(summary) == 8
    assert summary['FVD']['exit_code'] == 7
    assert all(v['exit_code'] == 0 for k, v in summary.items() if k != 'FVD')
    assert result.returncode != 0


def test_explicit_output_is_fresh_and_preserved(tmp_path):
    script = _runner(tmp_path)
    _package(tmp_path, 'print("SYNTHETIC")\n')
    out = tmp_path / 'chosen' / 'run'
    result = _run(script, tmp_path, '--output', out)
    assert result.returncode == 0, result.stderr
    summary = out / 'Run_Summary.json'
    saved = summary.read_bytes()
    retry = _run(script, tmp_path, '--output', out)
    assert retry.returncode != 0
    assert summary.read_bytes() == saved


def test_integrated_launchers_prefer_canonical_namespace_package(tmp_path):
    repo = tmp_path / 'repo'
    bundle = repo / 'Research_Components'
    script = _runner(bundle)
    (repo / '14_COMPONENT_RESULTS.py').touch()
    _package(repo, 'print("CANONICAL WORKER")\n')
    _package(bundle, 'print("PORTABLE WORKER")\n')
    (repo / 'components/__init__.py').unlink()
    canonical = repo / 'components/validation'
    (canonical / 'component_baselines.py').write_text(
        'def create_component_run(project): return project\n'
        'def run_component_baselines(run):\n'
        '    print("CANONICAL BATCH")\n'
        '    return {"test": {"exit_code": 0}}\n', encoding='utf-8')
    result = _run(script, tmp_path, '--project', tmp_path)
    assert result.returncode == 0 and 'CANONICAL BATCH' in result.stdout, result.stderr
    gui = bundle / '00_OPEN_RESULTS_GUI.py'
    gui.write_bytes(RUNNER.with_name(gui.name).read_bytes())
    (canonical / 'research_results_gui.py').write_text('def main(): print("CANONICAL GUI")\n')
    (bundle / 'components/validation/research_results_gui.py').write_text('def main(): print("PORTABLE GUI")\n')
    result = subprocess.run([sys.executable, str(gui)], cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0 and result.stdout.strip() == 'CANONICAL GUI', result.stderr


def test_managed_batch_binds_cards_and_preserves_partial_failure(tmp_path):
    from components.validation import component_baselines as batch

    def worker(args, *, cwd, stdout, stderr, check):
        assert cwd == ROOT and stderr == subprocess.STDOUT and not check
        card = Path(args[-2])
        output = Path(args[-1])
        stdout.write('native log\n')
        if card.stem == 'FVD':
            return subprocess.CompletedProcess(args, 7)
        if card.stem == 'BRB':
            return subprocess.CompletedProcess(args, 0)
        output.mkdir()
        (output / 'report.json').write_text(json.dumps({
            'status': 'NUMERICAL_PARAMETER_STUDY', 'input': {'model': card.stem},
        }), encoding='utf-8')
        (output / 'response.csv').write_text('step,x,y\n0,0,1\n', encoding='utf-8')
        return subprocess.CompletedProcess(args, 0)

    run = batch.create_component_run(tmp_path)
    assert run.parent == tmp_path / '09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/RESEARCH_COMPONENT_BASELINES'
    with patch.object(batch.subprocess, 'run', side_effect=worker):
        report = batch.run_component_baselines(run)
        with pytest.raises(ValueError, match='fresh'):
            batch.run_component_baselines(run)
    assert set(report) == set(batch.MODELS)
    assert report['FVD']['exit_code'] == 7 and report['FVD']['status'] == 'FAILED'
    assert report['BRB']['exit_code'] == 0 and report['BRB']['status'] == 'FAILED'
    assert report['Steel02']['status'] == 'COMPLETED'
    assert report['Steel02']['output'] == 'Steel02'
    card = run / '00_INPUT_SOURCE/cards/Steel02.json'
    assert card.read_bytes() == (ROOT / 'Research_Components/cards/Steel02.json').read_bytes()
    assert report['Steel02']['card_sha256'] == hashlib.sha256(card.read_bytes()).hexdigest()
    assert (run / '01_LOGS/FVD.log').read_text() == 'native log\n'
    assert json.loads((run / '02_RESULTS/Run_Summary.json').read_bytes()) == report
    manifest = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
    assert manifest['solver_status'] == 'FAILED'
    assert manifest['structural_acceptance'] == 'NOT_VERIFIED'


def test_legacy_ranker_can_publish_empty_valid_matrix_without_replacing_files(tmp_path):
    spec = importlib.util.spec_from_file_location('legacy_ranker', RUNNER.with_name('03_RANK_COMPLETED_CASES.py'))
    ranker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ranker)
    source = tmp_path / 'source.csv'
    source.write_text('configuration,outrigger_storey,device,limit_state,record_pair,orientation,status,peak_edge_drift_ratio\n')
    output = tmp_path / 'ranking.csv'
    assert ranker.rank(source, output) == []
    assert 'INCOMPLETE' not in output.read_text(encoding='utf-8-sig')
    assert 'status' in output.read_text(encoding='utf-8-sig')
    with pytest.raises(FileExistsError):
        ranker.rank(source, source)
