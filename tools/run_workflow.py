"""Dispatch a registered stable ID or historical launcher filename safely.

This compatibility command does not select a model, relax a gate, or approve
an analysis. The canonical launcher owns its arguments and output behavior.
[REF docs/source/tools/run_workflow.py.md]
"""
from pathlib import Path
import argparse
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.shared.workflow_registry import OPERATIONS, resolve_launcher


def _shell_exit_status(returncode):
    """Convert Python's negative POSIX signal status for shell callers."""
    return 128 - returncode if returncode < 0 else returncode


def _run_recorded(command, requested_workflow, output_root):
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

    owner = require_unlinked_export_path(output_root)
    if not owner.is_dir():
        raise NotADirectoryError(f"Select an existing export root: {owner}")
    run = create_case_run(owner, "SOFTWARE_DIAGNOSTICS", "LAUNCHER_DISPATCH", state="SOURCE_ONLY")
    log = run / "01_LOGS/Launcher.log"
    receipt_path = run / "02_RESULTS/Launcher_Receipt.json"

    process_status = "EXITED"
    child_exit_code = None
    log_created = False
    error = None
    recorded_command = [command[0], "-u", *command[1:]]
    operation = "write the running case manifest"
    try:
        record_case_status(run, "RUNNING", message="Recording the launcher process. Solver status belongs to the module run.")
        operation = "open the launcher log"
        with log.open("xb") as stream:
            log_created = True
            print(f"Launcher console log: {log}", file=sys.stderr, flush=True)
            operation = "start the launcher process"
            child_exit_code = subprocess.run(
                recorded_command, check=False, stdout=stream, stderr=subprocess.STDOUT,
            ).returncode
            operation = "close the launcher log"
    except KeyboardInterrupt:
        process_status = "INTERRUPTED"
    except (OSError, ValueError) as exc:
        if child_exit_code is None:
            process_status = "START_FAILED"
        error = f"Cannot {operation}: {type(exc).__name__}: {exc}"
        print(f"Launcher diagnostics in {run}: {error}", file=sys.stderr)

    if process_status == "EXITED" and child_exit_code < 0:
        process_status = "SIGNALED"

    receipt = dict(schema="THESIS_LAUNCHER_RECEIPT_V1", requested_workflow=requested_workflow,
                   launcher=Path(command[1]).name, process_status=process_status, child_exit_code=child_exit_code,
                   console_log="01_LOGS/Launcher.log" if log_created else None, error=error,
                   solver_assessment="NOT_ASSESSED_BY_DISPATCHER", engineering_acceptance="NOT_VERIFIED")
    if process_status == "INTERRUPTED":
        exit_code, status, message = 130, "INTERRUPTED", "Launcher dispatch interrupted"
    elif process_status == "SIGNALED":
        exit_code, status = _shell_exit_status(child_exit_code), "FAILED"
        message = f"Launcher process terminated by signal {-child_exit_code}"
    elif child_exit_code == 0:
        exit_code, status = 0, "INCOMPLETE"
        message = "Launcher process exited with code 0. Solver status is unassessed"
    else:
        exit_code = child_exit_code if child_exit_code is not None else 1
        status = "FAILED"
        message = error or f"Launcher process exited with code {child_exit_code}"

    if error is not None and child_exit_code is not None:
        status = "FAILED"
        message += f". {error}"
        exit_code = exit_code or 1

    try:
        atomic_json(receipt_path, receipt)
    except (OSError, ValueError) as exc:
        print(f"Cannot write launcher receipt {receipt_path}: {exc}", file=sys.stderr)
        if status != "INTERRUPTED":
            status = "FAILED"
        message += f". Launcher receipt publication failed: {exc}"
        exit_code = exit_code or 1

    try:
        record_case_status(run, status, message=message)
    except (OSError, ValueError) as exc:
        print(f"Cannot finalize launcher case manifest in {run}: {exc}", file=sys.stderr)
        exit_code = exit_code or 1
    return exit_code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List stable IDs and current paths")
    parser.add_argument("--output-root", metavar="EXPORT", help="Record a launcher session under an existing export root")
    parser.add_argument("module", nargs="?", help="Stable ID or exact historical filename")
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.output_root == "":
        parser.error("--output-root requires a nonempty export path")
    if args.list and args.module is None and args.output_root is None:
        for op in OPERATIONS:
            print(f"{op.display_number:02d} {op.module_id}: {op.launcher}")
        return 0
    if args.list or args.module is None:
        parser.error("Specify one module, or use --list alone")
    try:
        path = ROOT / resolve_launcher(args.module)
    except KeyError:
        parser.error(f"Unknown workflow ID or historical filename: {args.module}")
    if path.is_symlink() or not path.is_file():
        parser.error(f"Registered launcher is not a regular file: {path}")
    # argparse may consume a separator immediately after the module. Recover
    # it from argv while keeping any dispatcher separator before the module.
    offset = len(argv) - len(args.arguments)
    if argv[offset - 2:offset] == [args.module, "--"]:
        offset -= 1
    command = [sys.executable, str(path), *argv[offset:]]
    if args.output_root is None:
        return _shell_exit_status(subprocess.run(command, check=False).returncode)
    try:
        return _run_recorded(command, args.module, args.output_root)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Launcher diagnostics: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
