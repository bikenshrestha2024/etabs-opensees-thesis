"""Publish the eight packaged research component studies as a diagnostics run.

[REF docs/source/components/validation/component_baselines.py.md]
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, inspect_case_manifest, record_case_status
from components.inputs.output_layout import canonical_stage_folder, existing_export_root
from components.shared.file_hashing import sha256_file


ROOT = Path(__file__).resolve().parents[2]
MODELS = ('Concrete01', 'Concrete02', 'ConcreteCM', 'Steel02', 'SteelMPF', 'FVD', 'BRB', 'SFI_MVLEM_3D')
CASE_ID = 'RESEARCH_COMPONENT_BASELINES'
STAGE = 'SOFTWARE_DIAGNOSTICS'
STATE = 'SOURCE_ONLY'
SUMMARY = 'Run_Summary.json'


def create_component_run(project=None):
    """Allocate a fresh run. [REF docs/source/components/validation/component_baselines.py.md]"""
    root = existing_export_root(project if project is not None else ROOT)
    return create_case_run(root, STAGE, CASE_ID, state=STATE,
                           source_script_sha256=sha256_file(Path(__file__).with_name('parameter_studies.py')))


def inspect_component_run(run):
    """Identify the batch in its manifest. [REF docs/source/components/validation/component_baselines.py.md]"""
    case = inspect_case_manifest(run, expected_stage=STAGE)
    if case['valid'] and case['case_id'] == CASE_ID and case['state'] == STATE:
        return case
    return None


def managed_results(project=None):
    """Yield published result directories. [REF docs/source/components/validation/component_baselines.py.md]"""
    root = existing_export_root(project if project is not None else ROOT)
    parent = root / canonical_stage_folder(STAGE) / 'RUNS' / STATE / CASE_ID
    for run in sorted(parent.glob('*'), reverse=True):
        if inspect_component_run(run) and (run / '02_RESULTS' / SUMMARY).is_file():
            yield run / '02_RESULTS'


def _run_component(model, cards, results, logs):
    """Snapshot one input, run the canonical worker, and verify its handoff."""
    snapshot = cards / (model + '.json')
    output = results / model
    entry = dict(output=model, exit_code=None, status='FAILED')
    with (logs / (model + '.log')).open('x', encoding='utf-8') as stream:
        try:
            original = require_unlinked_export_path(ROOT / 'Research_Components' / 'cards' / snapshot.name)
            data = original.read_bytes()
            card = json.loads(data.decode('utf-8-sig'))
            if not isinstance(card, dict) or card.get('model') != model:
                raise ValueError('Packaged card does not identify ' + model)
            if card.get('protocol_csv') or card.get('measured_csv'):
                raise ValueError('Packaged baseline requires a self-contained card')
            snapshot.write_bytes(data)
            entry['card_sha256'] = hashlib.sha256(data).hexdigest()
            process = subprocess.run(
                [sys.executable, '-u', '-m', 'components.validation.parameter_studies', str(snapshot), str(output)],
                cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False,
            )
            entry['exit_code'] = process.returncode
            if process.returncode:
                return entry
            report = json.loads((output / 'report.json').read_text(encoding='utf-8-sig'))
            if (not isinstance(report, dict) or report.get('status') != 'NUMERICAL_PARAMETER_STUDY'
                    or not isinstance(report.get('input'), dict) or report['input'].get('model') != model
                    or (output / 'failure.json').exists() or not (output / 'response.csv').is_file()):
                raise ValueError('Worker did not publish a matching numerical report and response')
        except (OSError, ValueError) as exc:
            entry['error'] = str(exc)
            stream.write('\n[BATCH FAILURE] ' + str(exc) + '\n')
        else:
            entry['status'] = 'COMPLETED'
    return entry


def run_component_baselines(run):
    """Run a fresh managed batch. [REF docs/source/components/validation/component_baselines.py.md]"""
    run = require_unlinked_export_path(run)
    case = inspect_component_run(run)
    results = require_unlinked_export_path(run / '02_RESULTS')
    logs = require_unlinked_export_path(run / '01_LOGS')
    if not case or case['solver_status'] != 'CREATED' or any(results.iterdir()):
        raise ValueError('Select a fresh research component batch')
    cards = require_unlinked_export_path(run / '00_INPUT_SOURCE' / 'cards')
    cards.mkdir(exist_ok=False)
    record_case_status(run, 'RUNNING')
    try:
        summary = {}
        for model in MODELS:
            print('[START]', model, flush=True)
            entry = summary[model] = _run_component(model, cards, results, logs)
            print('[' + entry['status'] + ']', model, flush=True)
        atomic_json(results / SUMMARY, summary)
    except KeyboardInterrupt:
        record_case_status(run, 'INTERRUPTED', message='Component batch interrupted. Inspect 01_LOGS.')
        raise
    except Exception:
        record_case_status(run, 'FAILED', message='Component batch could not be published. Inspect 01_LOGS.')
        raise
    completed = all(row['status'] == 'COMPLETED' for row in summary.values())
    record_case_status(run, 'COMPLETED_SOLVER_ONLY' if completed else 'FAILED',
                       message='See the per-component results and exit codes in 02_RESULTS/Run_Summary.json.')
    return summary


def main(argv=None):
    """Run the batch and report its exit status. [REF docs/source/components/validation/component_baselines.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    dest = parser.add_mutually_exclusive_group()
    dest.add_argument('--project', type=Path)
    dest.add_argument('--run-dir', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    run = args.run_dir if args.run_dir is not None else create_component_run(args.project)
    print('Results:', run / '02_RESULTS', flush=True)
    summary = run_component_baselines(run)
    return 2 if any(row['status'] != 'COMPLETED' for row in summary.values()) else 0


if __name__ == '__main__':
    raise SystemExit(main())
