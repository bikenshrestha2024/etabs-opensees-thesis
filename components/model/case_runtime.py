"""Keep the code bundled inside a saved case in step with the active code.

Generated model entries import ``OpenSees_Runtime_V118`` from their own case. A case built
earlier therefore keeps running old code from every GUI until its bundle is updated.
[REF docs/source/components/model/case_runtime.py.md]
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys
import time

from components.inputs.export_mirror import require_unlinked_export_path
from components.shared.file_hashing import sha256_file

RUNTIME = "OpenSees_Runtime_V118"
ARCHIVE = Path("09_SOFTWARE_DIAGNOSTICS") / "Superseded_Runtime"
MODEL_FILES = ("OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json")


def _sources(root):
    base = Path(root) / "components"
    return {p.relative_to(base).as_posix(): p for p in base.rglob("*.py") if "__pycache__" not in p.parts}


def outdated_files(case_root, active_root):
    """List active component files that the case bundle lacks or holds in another version.

    Line endings are ignored. A case without a bundle returns an empty list.
    [REF docs/source/components/model/case_runtime.py.md]
    """
    bundle = Path(case_root) / RUNTIME
    if not bundle.is_dir() or bundle.resolve() == Path(active_root).resolve():
        return []
    held = _sources(bundle)

    def text(path):
        return path.read_bytes().replace(b"\r\n", b"\n")

    return sorted(name for name, path in _sources(active_root).items()
                  if name not in held or text(path) != text(held[name]))


def update_case_runtime(case_root, active_root):
    """Archive the old bundle inside the case and install the active code.

    Model data and configuration must keep their hashes. A failed copy restores the old bundle.
    [REF docs/source/components/model/case_runtime.py.md]
    """
    from components.model.assembly import package_runtime

    root = require_unlinked_export_path(Path(case_root).resolve())
    bundle = root / RUNTIME
    if not bundle.is_dir():
        raise ValueError("This case has no bundled code to update.")
    before = {name: sha256_file(root / name) for name in MODEL_FILES}
    archive = root / ARCHIVE / str(time.time_ns())
    archive.parent.mkdir(parents=True, exist_ok=True)
    bundle.rename(archive)
    try:
        package_runtime(active_root, root)
        if {name: sha256_file(root / name) for name in MODEL_FILES} != before:
            raise RuntimeError("The model files changed while updating the case code.")
        if outdated_files(root, active_root):
            raise RuntimeError("The updated case code does not match the active code.")
    except BaseException:
        shutil.rmtree(bundle, ignore_errors=True)
        archive.rename(bundle)
        raise
    return archive


def main(argv=None):
    """[REF docs/source/components/model/case_runtime.py.md]"""
    parser = argparse.ArgumentParser(description="Check or update the code bundled in saved cases.")
    parser.add_argument("cases", nargs="+", type=Path)
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args(argv)
    active = Path(__file__).resolve().parents[2]
    waiting = 0
    for case in args.cases:
        count = len(outdated_files(case, active))
        if count and args.update:
            print(f"{case.name}: updated {count} files. Previous code: {update_case_runtime(case, active)}")
        else:
            waiting += bool(count)
            print(f"{case.name}: " + (f"{count} files are outdated" if count else "current"))
    return 1 if waiting else 0


if __name__ == "__main__":
    sys.exit(main())
