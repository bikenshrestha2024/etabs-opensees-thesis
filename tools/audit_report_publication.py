"""Stage and refresh a repository audit's named report files.

[REF docs/source/tools/audit_report_publication.py.md]
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path


class _AuditRecoveryRequired(OSError):
    """An incomplete rollback needs the retained staging directory."""


@contextmanager
def _publication_lock(output):
    """Keep the lock file so every publisher locks the same file on disk."""
    lock = require_unlinked_export_path(output / ".audit-refresh.lock")
    with lock.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OSError(f"Could not acquire the audit refresh lock for {output}: {exc}") from exc
        yield


def _publish(staging, output, overview, rendered):
    if overview not in rendered:
        raise FileNotFoundError(f"Audit overview was not staged: {overview}")
    files = [*sorted(rendered.keys() - {overview}), overview]
    targets = []
    for index, relative in enumerate(files):
        pending = require_unlinked_export_path(rendered[relative])
        if not pending.is_file():
            raise FileNotFoundError(f"Audit report was not staged: {relative}")
        target = require_unlinked_export_path(output / relative)
        backup = staging / f"b{index}"
        if target.exists():
            if not target.is_file():
                raise ValueError(f"Audit report destination is not a file: {target}")
            shutil.copy2(target, backup)
        targets.append((pending, target, backup))

    recovery = {
        target.relative_to(output).as_posix(): {
            "staged": pending.name,
            "backup": backup.name if backup.exists() else None,
        }
        for pending, target, backup in targets
    }
    (staging / "map").write_text(json.dumps(recovery, indent=2), encoding="utf-8")
    try:
        for pending, target, _ in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            pending.replace(require_unlinked_export_path(target))
    except BaseException as exc:
        unresolved = []
        for pending, target, backup in reversed(targets):
            if pending.exists():
                continue
            try:
                require_unlinked_export_path(target)
                if backup.exists():
                    backup.replace(target)
                else:
                    target.unlink(missing_ok=True)
            except (OSError, ValueError):
                unresolved.append(target.relative_to(output).as_posix())
        if unresolved:
            raise _AuditRecoveryRequired(
                f"Audit refresh rollback could not restore {', '.join(unresolved)}. "
                f"Recovery files and their map are in {staging}"
            ) from exc
        raise


@contextmanager
def stage_audit_refresh(directory, *, overview):
    """Render in private staging and replace the overview after its companions.

    [REF docs/source/tools/audit_report_publication.py.md]
    Yield a function mapping relative report names to short staging paths.
    """
    output = require_unlinked_export_path(directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    temporary = tempfile.TemporaryDirectory(prefix=".a", dir=output, delete=False)
    staging = Path(temporary.name)
    rendered = {}

    def stage_path(relative):
        name = Path(relative)
        if name.anchor or not name.parts or ".." in name.parts:
            raise ValueError(f"Expected a relative audit report path: {relative}")
        return rendered.setdefault(name, staging / f"r{len(rendered)}")

    keep_recovery = False
    try:
        yield stage_path
        with _publication_lock(output):
            _publish(staging, output, Path(overview), rendered)
    except _AuditRecoveryRequired:
        keep_recovery = True
        raise
    finally:
        if not keep_recovery:
            temporary.cleanup()
