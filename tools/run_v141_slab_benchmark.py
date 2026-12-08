"""Replay the archived V141 slab benchmark in an isolated diagnostics run.

[REF docs/source/tools/run_v141_slab_benchmark.py.md]
"""

import argparse
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.output_contract import create_case_run, record_case_status, stage_new_report_bundle
from components.inputs.output_layout import existing_export_root


ARCHIVE_SCRIPT = ROOT / "Reproducibility_Checks_V141" / "benchmark_v141.py"
REPORT_NAME = "V141_Slab_Benchmark.json"


def _validate_report(raw):
    """Check the five archived mesh sizes and the 144 kN load balance."""
    report = json.loads(raw)
    rows = report.get("results") if isinstance(report, dict) else None
    if not isinstance(rows, list) or len(rows) != 5:
        raise ValueError("The slab benchmark did not report all five mesh sizes")
    for divisions, row in zip((1, 2, 4, 8, 16), rows):
        fields = ("total_load_kN", "support_reaction_kN", "max_beam_end_bending_kNm", "max_downward_Uz_m")
        if not isinstance(row, dict) or type(row.get("subdivisions")) is not int or row["subdivisions"] != divisions:
            raise ValueError(f"The slab benchmark is missing its {divisions}×{divisions} mesh")
        values = [row.get(field) for field in fields]
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
            raise ValueError(f"The {divisions}×{divisions} slab mesh reported invalid numerical values")
        load, reaction, moment, displacement = values
        if load != 144 or not math.isclose(reaction, load, rel_tol=0.0, abs_tol=1e-5):
            raise ValueError(f"The {divisions}×{divisions} slab mesh failed the 144 kN reaction balance")
        if moment < 0.0 or displacement > 0.0:
            raise ValueError(f"The {divisions}×{divisions} slab mesh reported inconsistent response signs")
    if rows[0]["max_beam_end_bending_kNm"] != 0.0 or rows[1]["max_beam_end_bending_kNm"] <= 0.0:
        raise ValueError("The slab benchmark did not reproduce the first mesh refinement's bending check")


def run_benchmark(project):
    """Run the V141 fixture and return the new source-only case directory.

    [REF docs/source/tools/run_v141_slab_benchmark.py.md]
    """
    project = existing_export_root(project)
    source = ARCHIVE_SCRIPT.read_bytes()
    run = create_case_run(project, "SOFTWARE_DIAGNOSTICS", "V141_SLAB_BENCHMARK",
                          state="SOURCE_ONLY", source_script_sha256=hashlib.sha256(source).hexdigest())
    log_path = run / "01_LOGS" / "Native_Run.log"
    record_case_status(run, "RUNNING", message="Running the isolated V141 slab mesh benchmark.")
    try:
        with TemporaryDirectory(prefix="v141-slab-") as scratch, log_path.open("x", encoding="utf-8") as log:
            workspace = Path(scratch)
            script = workspace / ARCHIVE_SCRIPT.name
            script.write_bytes(source)
            work = workspace / "work"
            work.mkdir()
            try:
                package_version = version("openseespy")
            except PackageNotFoundError:
                package_version = "unavailable"
            log.write(f"Python {sys.version.split()[0]}\nOpenSeesPy package {package_version}\n")
            log.flush()
            subprocess.run([sys.executable, "-E", "-B", "-u", str(script)], cwd=workspace,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
            raw = (work / REPORT_NAME).read_bytes()
            _validate_report(raw)
        with stage_new_report_bundle(run / "02_RESULTS", (REPORT_NAME,)) as (_, staged):
            (staged / REPORT_NAME).write_bytes(raw)
    except KeyboardInterrupt:
        record_case_status(run, "INTERRUPTED", message="Slab benchmark interrupted. See 01_LOGS/Native_Run.log.")
        raise
    except Exception as exc:
        record_case_status(run, "FAILED", message=f"{exc}. See 01_LOGS/Native_Run.log.")
        raise RuntimeError(f"V141 slab benchmark failed: {exc}. See {log_path}") from exc
    record_case_status(run, "COMPLETED_SOLVER_ONLY", message="Five slab meshes completed the numerical benchmark.")
    return run


def main(argv=None):
    """Select an output root and print the published report path."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", required=True, type=Path, help="Existing export or benchmark output root")
    args = parser.parse_args(argv)
    try:
        run = run_benchmark(args.project)
    except KeyboardInterrupt:
        parser.exit(130, "V141 slab benchmark interrupted.\n")
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(run / "02_RESULTS" / REPORT_NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
