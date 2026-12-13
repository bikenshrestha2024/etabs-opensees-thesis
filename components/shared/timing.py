"""Stage timing associated with every created/changed output, without corrupting CSV schemas."""

__release__ = '134'
import functools
import inspect
import json
import math
import os
import stat
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import CancelledError
from pathlib import Path
from datetime import datetime,timezone,timedelta
NEPAL=timezone(timedelta(hours=5,minutes=45))
_TIMING_LOG = "Processing_Timings_V130.jsonl"
def stamp():
    """Return a Nepal-local ISO 8601 timestamp with millisecond precision.

    References:
        [REF docs/source/components/shared/timing.py.md]

    Limitations:
        Wall time labels evidence; elapsed duration uses a monotonic clock.
    """
    return datetime.now(NEPAL).isoformat(timespec='milliseconds')

def _metadata_root(folder):
    """[REF docs/source/components/shared/timing.py.md] Keep generated
    sidecars under a structured metadata folder; leave historic files intact.
    """
    root=Path(folder)/"00_PROCESSING_METADATA"
    if root.is_symlink() or (root/"ARTIFACTS").is_symlink():
        raise ValueError("Linked processing metadata folder refused")
    return root


def _append_timing(folder, metadata, artifact_count):
    from components.inputs.export_mirror import require_unlinked_export_path

    log = require_unlinked_export_path(_metadata_root(folder) / _TIMING_LOG)
    log.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(metadata, artifact_count=artifact_count), allow_nan=False)
    with log.open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def _write_metadata(folder, files, metadata, *, hash_artifacts=False):
    root=_metadata_root(folder)
    root.mkdir(parents=True,exist_ok=True)
    records=root/"ARTIFACTS"
    index_path=root/"OUTPUT_TIMING_INDEX_V130.json"
    try:
        index=json.loads(index_path.read_text(encoding="utf-8")) if index_path.is_file() else {}
        if not isinstance(index,dict):
            raise ValueError("Malformed timing index")
    except (OSError,ValueError):
        index={}
    from components.inputs.output_contract import atomic_json
    count=0
    for path in files:
        if path.is_symlink() or not path.is_file():
            continue
        relative=path.relative_to(folder)
        if "00_PROCESSING_METADATA" in relative.parts:
            continue
        child=records/relative.parent/(relative.name+".processing.json")
        if any(p.is_symlink() for p in (child,child.parent,records)):
            raise ValueError("Refusing linked processing metadata target")
        record=dict(metadata,artifact=relative.as_posix(),size_bytes=path.stat().st_size)
        if hash_artifacts:
            from components.shared.file_hashing import sha256_file
            record["sha256"] = sha256_file(path)
        # The durable index below carries this same record; skip the sidecar fsync.
        atomic_json(child,record,durable=False)
        index[relative.as_posix()]=record
        count+=1
    atomic_json(index_path,index)
    _append_timing(folder, metadata, count)
    return count

def _snapshot_derived_files(folder):
    """Snapshot eligible artifact mtimes and sizes without scanning excluded trees.

    [REF docs/source/components/shared/timing.py.md]
    Do not follow directory symlinks or include timing sidecars and bytecode.
    """
    found = {}
    if not folder or not folder.is_dir():
        return found
    excluded = {'00_PROCESSING_METADATA', '__pycache__'}

    def on_error(exc):
        # Match pathlib's missing/inaccessible directory behavior without
        # suppressing unexpected filesystem errors.
        if not isinstance(exc, (PermissionError, FileNotFoundError, NotADirectoryError)):
            raise exc

    for root, dirs, files in os.walk(folder, topdown=True, onerror=on_error, followlinks=False):
        # These descendants were already excluded from the previous snapshot.
        dirs[:] = [name for name in dirs if name not in excluded]
        for name in files:
            if (name in excluded or name.endswith('.processing.json')
                    or name in ('Processing_Timings_V130.jsonl', 'OUTPUT_TIMING_INDEX_V130.json')):
                continue
            path = Path(root) / name
            try:
                info = path.lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            # A single non-following stat excludes links and special files.
            if stat.S_ISREG(info.st_mode):
                found[path] = (info.st_mtime_ns, info.st_size)
    return found


def _operation_folder(value):
    if isinstance(value, dict):
        value = value.get("output_dir")
    if not value:
        return None
    folder = Path(value).expanduser().absolute()
    if folder.is_file() or (not folder.exists() and folder.suffix):
        return folder.parent
    return folder


class OperationTimer:
    """Measure one software operation without scanning its artifacts.

    [REF docs/source/components/shared/timing.py.md]
    Use finish for a handled outcome or a process observed by a caller.
    """

    def __init__(self, folder, stage, *, kind="processing"):
        self.folder = _operation_folder(folder)
        self.stage = stage
        self.kind = kind
        self.started = stamp()
        self.clock = time.perf_counter()
        self.finished = False

    def finish(self, status="completed", *, error=None):
        if self.finished:
            return
        self.finished = True
        elapsed = time.perf_counter() - self.clock
        finished_at = stamp()
        metadata = dict(stage=self.stage, started_at=self.started, finished_at=finished_at,
                        elapsed_seconds=elapsed, status=status,
                        error=str(error)[:1000] if error is not None else None,
                        operation_kind=self.kind, time_scope="Elapsed wall-clock operation time")
        if self.folder and self.folder.is_dir():
            try:
                _append_timing(self.folder, metadata, 0)
            except (OSError, ValueError) as exc:
                print(f"[TIMING METADATA ERROR] {self.stage}: {exc}", flush=True)
        print(f"[TIMING] {self.stage} | {status} | elapsed={elapsed:.3f} s | "
              f"start={self.started} | finish={finished_at}", flush=True)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc is None:
            self.finish()
        else:
            cancelled = isinstance(exc, (KeyboardInterrupt, CancelledError))
            self.finish("cancelled" if cancelled else "failed",
                        error=f"{exc_type.__name__}: {exc}")


def operation_timing(folder, stage, *, kind="processing"):
    """Create a lightweight timer for use as a context manager.

    [REF docs/source/components/shared/timing.py.md]
    """
    return OperationTimer(folder, stage, kind=kind)


def timed_operation(stage, argument):
    """Time a callable using one of its arguments as the output directory.

    [REF docs/source/components/shared/timing.py.md]
    """
    def decorate(function):
        signature = inspect.signature(function)

        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            with operation_timing(bound.arguments[argument], stage):
                return function(*args, **kwargs)
        return wrapped
    return decorate


def _operation_rows(root):
    from components.inputs.export_mirror import is_linked_path
    from components.inputs.output_layout import ALL_STAGE_FOLDERS, LEGACY_STAGE_ALIASES

    excluded = {
        "06_REVIEW", "07_EXPORT_ZIP", "90_UPLOAD_PACKAGES", "REVIEW_MAIN",
        "REVIEW_SNAPSHOTS", "OPENSEES_RUNTIME_V118", "__PYCACHE__",
    }
    stages = {name.casefold(): key for key, name in ALL_STAGE_FOLDERS.items()}
    stages.update({name.casefold(): key for name, key in LEGACY_STAGE_ALIASES.items()})
    seen = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        current = Path(directory)
        dirs[:] = sorted(name for name in dirs
                         if not name.startswith(".") and name.upper() not in excluded
                         and "EVIDENCE" not in name.upper()
                         and not is_linked_path(current / name))
        if current.name == "00_PROCESSING_METADATA":
            dirs[:] = []
        if _TIMING_LOG not in files:
            continue
        log = current / _TIMING_LOG
        if is_linked_path(log):
            continue
        relative = log.relative_to(root)
        module = stages.get(relative.parts[0].casefold(), "PROJECT")
        try:
            info = log.stat()
            identity = (info.st_dev, info.st_ino)
            if identity in seen:
                continue
            seen.add(identity)
            with log.open(encoding="utf-8-sig", errors="replace") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        elapsed = row["elapsed_seconds"]
                        if (not isinstance(row.get("stage"), str) or not row["stage"]
                                or isinstance(elapsed, bool) or not isinstance(elapsed, (int, float))
                                or not math.isfinite(elapsed) or elapsed < 0):
                            continue
                    except (ValueError, KeyError, TypeError, OverflowError):
                        continue
                    yield (
                        module, row["stage"], str(row.get("operation_kind", "processing")),
                        str(row.get("status", "unknown")), elapsed,
                        str(row.get("started_at") or ""), str(row.get("finished_at") or ""),
                        relative.as_posix(), str(row.get("error") or ""),
                    )
        except OSError:
            continue


def write_operation_timing_report(folder):
    """Publish one project workbook with ranked processing and timing details.

    [REF docs/source/components/shared/timing.py.md]
    """
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    from components.inputs.output_layout import existing_export_root
    from components.inputs.export_mirror import require_unlinked_export_path

    root = existing_export_root(folder)
    rows = sorted(_operation_rows(root), key=lambda row: (-row[4], row[0], row[1], row[5]))
    if not rows:
        raise ValueError("This project has no operation timing records.")
    by_operation = defaultdict(list)
    for row in rows:
        if row[2] != "ui_dispatch":
            by_operation[row[:2]].append(row)

    workbook = Workbook()
    ranking = workbook.active
    ranking.title = "Ranking"
    ranking.append(("Module", "Operation", "Runs", "Completed", "Failed", "Cancelled",
                    "Total (s)", "Longest (s)", "Average (s)", "Other outcomes"))
    totals = []
    for (module, stage), group in by_operation.items():
        statuses = Counter(row[3].casefold() for row in group)
        durations = [row[4] for row in group]
        count = len(group)
        total = sum(durations)
        completed, failed, cancelled = (statuses[key] for key in ("completed", "failed", "cancelled"))
        totals.append((module, stage, count, completed, failed, cancelled, total,
                       max(durations), total / count, count - completed - failed - cancelled))
    for row in sorted(totals, key=lambda row: (-row[6], -row[7], row[0], row[1])):
        ranking.append(row)

    details = workbook.create_sheet("Operations")
    details.append(("Module", "Operation", "Kind", "Outcome", "Elapsed (s)",
                    "Started", "Finished", "Timing log", "Error"))
    for row in rows:
        details.append(row)
    for sheet, numeric in ((ranking, (7, 8, 9)), (details, (5,))):
        for cells in sheet.iter_rows(min_row=2):
            for cell in cells:
                if cell.data_type in ("s", "f", "e"):
                    cell.data_type = "s"
                elif cell.column in numeric:
                    cell.number_format = "0.000"
    style_workbook(workbook)

    report = require_unlinked_export_path(root / "09_SOFTWARE_DIAGNOSTICS" / "Operation_Timings.xlsx")
    report.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".operation_timings_", suffix=".xlsx", dir=report.parent)
    os.close(fd)
    try:
        workbook.save(temporary)
        os.replace(temporary, report)
    finally:
        Path(temporary).unlink(missing_ok=True)
        workbook.close()
    return report, len(rows)


def timed_outputs(stage,argument,*,hash_artifacts=False):
    """Record stage duration and new or changed derived artifacts.

    Args:
        stage: Human-readable processing stage.
        argument: Wrapped function argument identifying the output folder.
        hash_artifacts: Include the SHA-256 of each changed output in its sidecar.

    Returns:
        Decorator preserving the wrapped function's result and exception.

    References:
        [REF docs/source/components/shared/timing.py.md]

    Limitations:
        A rewrite with unchanged size and mtime cannot be detected by this
        metadata snapshot; it is not a cryptographic provenance check.
    """
    def decorate(function):
        @functools.wraps(function)
        def wrapped(*args,**kwargs):
            bound=inspect.signature(function).bind(*args,**kwargs);bound.apply_defaults();value=bound.arguments.get(argument)
            if isinstance(value,dict):value=value.get('output_dir')
            folder=Path(value).resolve() if value else None
            if folder and (folder.is_file() or (not folder.exists() and folder.suffix)):folder=folder.parent
            before=_snapshot_derived_files(folder)
            started=stamp();clock=time.perf_counter();status='completed';failure=None
            try:return function(*args,**kwargs)
            except BaseException as exc:
                status='failed';failure=f'{type(exc).__name__}: {exc}';raise
            finally:
                elapsed=time.perf_counter()-clock
                metadata=dict(stage=stage,started_at=started,finished_at=stamp(),elapsed_seconds=elapsed,status=status,error=failure,time_scope='Entire named processing stage, not individual file-write latency')
                if folder and folder.exists():
                    try:
                        after=_snapshot_derived_files(folder)
                        files=[p for p,signature in after.items()
                               if before.get(p)!=signature]
                        _write_metadata(folder,files,metadata,hash_artifacts=hash_artifacts)
                    except Exception as exc:print(f'[TIMING METADATA ERROR] {stage}: {exc}',flush=True)
                print(f'[TIMING] {stage} | {status} | elapsed={elapsed:.3f} s | start={started} | finish={metadata["finished_at"]}',flush=True)
        return wrapped
    return decorate


class StageTimer:
    """Record an explicit stage and its changed immediate output files.

    Args:
        folder: Output directory.
        stage: Human-readable processing stage.

    References:
        [REF docs/source/components/shared/timing.py.md]

    Limitations:
        Snapshot comparison is metadata evidence, not solver acceptance.
    """
    def __init__(self,folder,stage):
        self.folder=Path(folder);self.stage=stage;self.clock=time.perf_counter();self.started=stamp();self.finished=False
        self.initial_files = self._artifact_stats()

    def _artifact_stats(self):
        artifacts = {}
        for path in self.folder.glob('*'):
            if (path.is_symlink() or not path.is_file()
                    or path.name.endswith('.processing.json')
                    or path.name.startswith(('OUTPUT_TIMING_INDEX', 'Processing_Timings'))):
                continue
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            artifacts[path] = (info.st_mtime_ns, info.st_size)
        return artifacts

    def finish(self,status='unconfirmed — inspect solver exit log'):
        if self.finished:return
        self.finished=True;elapsed=time.perf_counter()-self.clock
        data=dict(stage=self.stage,started_at=self.started,finished_at=stamp(),elapsed_seconds=elapsed,status=status,time_scope='Entire processing stage, not individual write latency')
        self.folder.mkdir(parents=True,exist_ok=True)
        files = [path for path, stat in self._artifact_stats().items()
                 if self.initial_files.get(path) != stat]
        _write_metadata(self.folder,files,data)
        print(f'[TIMING] {self.stage} | {status} | elapsed={elapsed:.3f}s | start={self.started} | finish={data["finished_at"]}',flush=True)
