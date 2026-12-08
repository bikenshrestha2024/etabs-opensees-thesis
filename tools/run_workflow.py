"""Dispatch a registered stable ID or historical launcher filename safely.

This compatibility command does not select a model, relax a gate, or approve
an analysis. The canonical launcher owns its arguments and output behavior.
"""
from pathlib import Path
import argparse
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.shared.workflow_registry import OPERATIONS, resolve_launcher


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List stable IDs and current paths")
    parser.add_argument("module", nargs="?", help="Stable ID or exact historical filename")
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.list and args.module is None:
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
    # argparse can consume an initial "--" in the remainder. Only an
    # option separator before the module belongs to this dispatcher.
    module_position = 1 if argv[0] == "--" else 0
    child_arguments = argv[module_position + 1:]
    return subprocess.run([sys.executable, str(path), *child_arguments], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
