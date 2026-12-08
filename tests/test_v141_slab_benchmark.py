"""Regression coverage for isolated V141 slab benchmark publication."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "Reproducibility_Checks_V141" / "benchmark_v141.py"
REPORT_NAME = "V141_Slab_Benchmark.json"
REFERENCE = ROOT / "Worked_Example_V141" / REPORT_NAME
CASE_PATH = "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/V141_SLAB_BENCHMARK"


def _published_manifest(run):
    return json.loads((run / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_bytes())


def test_v141_benchmark_isolates_legacy_writer_and_publishes_actual_results(tmp_path):
    from tools.run_v141_slab_benchmark import run_benchmark

    script = ARCHIVE.read_bytes()
    result = REFERENCE.read_bytes()
    workspaces = []

    def execute(args, *, cwd, stdout, stderr, check):
        assert args[:4] == [sys.executable, "-E", "-B", "-u"]
        assert stderr == subprocess.STDOUT and check
        assert Path(args[4]).read_bytes() == script
        assert cwd != tmp_path and cwd in Path(args[4]).parents
        workspaces.append(cwd)
        (cwd / "work" / REPORT_NAME).write_bytes(result)
        stdout.write("native solver output\n")

    with patch("tools.run_v141_slab_benchmark.subprocess.run", side_effect=execute):
        first = run_benchmark(tmp_path)
        second = run_benchmark(tmp_path)

    assert first != second and first.parent == second.parent == tmp_path / CASE_PATH
    assert not any(path.exists() for path in workspaces)
    assert ARCHIVE.read_bytes() == script
    for run in (first, second):
        manifest = _published_manifest(run)
        assert manifest["solver_status"] == "COMPLETED_SOLVER_ONLY"
        assert manifest["structural_acceptance"] == "NOT_VERIFIED"
        assert manifest["source_script_sha256"] == hashlib.sha256(script).hexdigest()
        assert (run / "02_RESULTS" / REPORT_NAME).read_bytes() == result
        assert "native solver output" in (run / "01_LOGS/Native_Run.log").read_text()


@pytest.mark.parametrize("failure", ["solver", "missing report", "invalid equilibrium", "incomplete mesh sweep"])
def test_v141_benchmark_retains_failed_log_and_no_result(tmp_path, failure):
    from tools.run_v141_slab_benchmark import run_benchmark

    def execute(args, *, cwd, stdout, stderr, check):
        stdout.write("child diagnostic\n")
        if failure == "solver":
            raise subprocess.CalledProcessError(1, args)
        if failure == "missing report":
            return
        report = json.loads(REFERENCE.read_bytes())
        if failure == "invalid equilibrium":
            report["results"][-1]["support_reaction_kN"] = 1.0
        else:
            report["results"].pop()
        (cwd / "work" / REPORT_NAME).write_text(json.dumps(report), encoding="utf-8")

    with patch("tools.run_v141_slab_benchmark.subprocess.run", side_effect=execute):
        with pytest.raises(RuntimeError, match="Native_Run.log"):
            run_benchmark(tmp_path)
    run, = (tmp_path / CASE_PATH).iterdir()
    assert _published_manifest(run)["solver_status"] == "FAILED"
    assert list((run / "02_RESULTS").iterdir()) == []
    assert "child diagnostic" in (run / "01_LOGS/Native_Run.log").read_text()


def test_v141_benchmark_marks_interrupted_case(tmp_path):
    from tools.run_v141_slab_benchmark import main

    with patch("tools.run_v141_slab_benchmark.subprocess.run", side_effect=KeyboardInterrupt):
        with pytest.raises(SystemExit) as exc:
            main(["--project", str(tmp_path)])
    assert exc.value.code == 130
    run, = (tmp_path / CASE_PATH).iterdir()
    assert _published_manifest(run)["solver_status"] == "INTERRUPTED"
    assert (run / "01_LOGS/Native_Run.log").is_file()
    assert list((run / "02_RESULTS").iterdir()) == []
