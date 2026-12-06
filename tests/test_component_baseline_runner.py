"""Actual runner subprocess regressions with synthetic component modules, no solver."""
import json
from pathlib import Path
import subprocess
import sys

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
    result = _run(script, tmp_path)
    assert result.returncode == 0, result.stderr
    run, = (bundle / 'results').glob('Components_*')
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
