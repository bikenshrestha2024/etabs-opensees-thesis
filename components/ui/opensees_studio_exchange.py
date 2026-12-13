"""Store model revisions and Studio runs under their originating ETABS assembly.

[REF docs/source/components/ui/opensees_studio_exchange.py.md]
"""
from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from hashlib import sha256
import csv
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from uuid import uuid4

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
from components.shared.file_hashing import sha256_file


_EDITIONS = {"openseespy": ".osmodel", "tcl": ".ospj"}
_DIGEST = re.compile(r"[0-9a-f]{64}")
_RUN_ID = re.compile(r"\d{8}T\d{12}Z_[0-9a-f]{8}")
_RESULT_FILES = ("Displacements.csv", "Reactions.csv", "Modes.csv", "Results.json", "Time_history.h5")


def _base(case):
    return dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                source_edb_sha256=getattr(case, "source_edb_sha256", None))


def _folder(case, kind):
    if not _DIGEST.fullmatch(case.model_sha256):
        raise ValueError("Invalid base assembly fingerprint")
    return require_unlinked_export_path(
        case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" /
        case.model_sha256 / "Exchange" / kind)


def _read_manifest(folder, case):
    path = require_unlinked_export_path(folder / "Exchange.json")
    content = path.read_bytes()
    record = json.loads(content)
    if (not isinstance(record, dict) or record.get("schema") != 1
            or record.get("base") != _base(case) or record.get("producer") not in _EDITIONS):
        raise ValueError("Studio record belongs to a different assembly or edition.")
    return record, sha256(content).hexdigest()


def _write_json(path, value, *, default=None):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, default=default)


def _revision(case, revision):
    if not isinstance(revision, str) or not _DIGEST.fullmatch(revision):
        raise ValueError("Invalid Studio project revision")
    folder = require_unlinked_export_path(_folder(case, "Revisions") / revision)
    record, digest = _read_manifest(folder, case)
    if record.get("revision") != revision:
        raise ValueError("Studio revision fingerprint differs from its path.")
    suffix = _EDITIONS[record["producer"]]
    path = require_unlinked_export_path(folder / f"Model{suffix}")
    return record, path, digest


def _model_summary(project):
    return dict(
        units=project.get("units") or project.get("meta", {}).get("units"),
        counts={key: len(project.get(key, ())) for key in
                ("nodes", "elements", "materials", "sections", "constraints", "diaphragms")},
        cases=[item.get("name", str(item.get("id", "")))
               for item in (project.get("analyses") or project.get("cases") or [])],
    )


def publish_revision(case, edition, project):
    """Record a complete native project with its edition and base fingerprint.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    if edition not in _EDITIONS:
        raise ValueError("Unknown Studio edition")
    payload = json.dumps(project, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    project_hash = sha256(payload).hexdigest()
    revision = sha256(f"{edition}:{project_hash}".encode()).hexdigest()
    folder = require_unlinked_export_path(_folder(case, "Revisions") / revision)
    if not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".revision-", dir=folder.parent) as temporary:
            staged = Path(temporary) / "Revision"
            staged.mkdir()
            (staged / f"Model{_EDITIONS[edition]}").write_bytes(payload)
            _write_json(staged / "Exchange.json", dict(
                schema=1, base=_base(case), producer=edition, revision=revision,
                project_sha256=project_hash, created_at=datetime.now(timezone.utc).isoformat(),
                summary=_model_summary(project)))
            try:
                staged.rename(folder)
            except OSError:
                if not folder.is_dir():
                    raise
    record, path, _ = _revision(case, revision)
    if record["producer"] != edition or sha256_file(path) != project_hash:
        raise ValueError("Published Studio revision does not match the project.")
    return revision


def _json_result(value):
    if is_dataclass(value):
        return {field.name: getattr(value, field.name) for field in fields(value)}
    if isinstance(value, Path):
        return str(value)
    if callable(getattr(value, "tolist", None)):
        return value.tolist()
    raise TypeError(f"Unsupported Studio result field type {type(value).__name__}")


def _write_result_tables(staged, result):
    tables = {}
    if type(result).__name__ == "StaticResults":
        for filename, ogunc_name, tcl_name in (
                ("Displacements.csv", "node_disp", "displacements"),
                ("Reactions.csv", "node_reaction", "reactions")):
            vectors = getattr(result, ogunc_name, None)
            if vectors is None:
                vectors = {tag: [values] for tag, values in getattr(result, tcl_name, {}).items()}
            if not vectors:
                continue
            path = staged / filename
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                width = len(next(iter(vectors.values()))[-1])
                writer.writerow(["Node tag", "Step", *[f"DOF {i + 1}" for i in range(width)]])
                for tag, steps in sorted(vectors.items()):
                    for step, values in enumerate(steps, 1):
                        writer.writerow([tag, step, *values])
            tables[filename] = sha256_file(path)
    if type(result).__name__ == "ModalResults":
        path = staged / "Modes.csv"
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Mode", "Eigenvalue", "Period (s)", "Frequency (Hz)"])
            if hasattr(result, "modes"):
                writer.writerows((mode.mode, mode.eigenvalue, mode.period, mode.frequency) for mode in result.modes)
            else:
                writer.writerows((i, value, period, frequency)
                                 for i, (value, period, frequency) in enumerate(
                                     zip(result.eigenvalues, result.periods, result.frequencies, strict=True), 1))
        tables[path.name] = sha256_file(path)
    return tables


def publish_run(case, edition, revision, kind, name, units, result, inputs):
    """Publish original result data and available recorders for one native run.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    record, project, _ = _revision(case, revision)
    if record["producer"] != edition or sha256_file(project) != record["project_sha256"]:
        raise ValueError("Run edition or project fingerprint differs from its revision.")
    root = _folder(case, "Runs")
    root.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "_" + uuid4().hex[:8]
    path = root / run_id
    with TemporaryDirectory(prefix=".run-", dir=root) as temporary:
        staged = Path(temporary) / "Run"
        staged.mkdir()
        artifacts = _write_result_tables(staged, result)
        data = staged / "Results.json"
        _write_json(data, result, default=_json_result)
        artifacts[data.name] = sha256_file(data)
        history = getattr(result, "h5_path", None)
        if history is not None:
            history = require_unlinked_export_path(Path(history).absolute())
            data = staged / "Time_history.h5"
            copyfile(history, data)
            artifacts[data.name] = sha256_file(data)
        status = "Stopped early" if getattr(result, "early_stop", False) else "Results recorded"
        _write_json(staged / "Exchange.json", dict(
            schema=1, base=_base(case), producer=edition, revision=revision,
            kind=str(kind), case_id=str(name), run_id=run_id, units=str(units),
            solver_status=status, inputs=inputs, artifacts=artifacts), default=_json_result)
        staged.rename(path)
    return path


def read_exchange_run(case, path):
    """Read only a complete run from the selected base assembly's exchange.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    path = require_unlinked_export_path(Path(path).absolute())
    if path.parent != _folder(case, "Runs").absolute() or not _RUN_ID.fullmatch(path.name):
        raise ValueError("Run path is outside the selected Studio exchange.")
    record, digest = _read_manifest(path, case)
    revision, _, _ = _revision(case, record["revision"])
    if record.get("run_id") != path.name or revision["producer"] != record["producer"]:
        raise ValueError("Studio run and model revision disagree.")
    return {**record, "run": str(path), "manifest_sha256": digest, "stage": "STUDIO",
            "state": record["kind"], "model_sha256": case.model_sha256}


def exchange_runs(case):
    """List native runs from both editions for the given ETABS lineage.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    root = _folder(case, "Runs")
    result = []
    if root.is_dir():
        for path in root.iterdir():
            if _RUN_ID.fullmatch(path.name) and not is_linked_path(path):
                try:
                    result.append(read_exchange_run(case, path))
                except (OSError, ValueError, KeyError, TypeError):
                    continue
    return sorted(result, key=lambda row: row["run_id"], reverse=True)


def exchange_revisions(case):
    """List exact native project revisions recorded by either Studio edition.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    root = _folder(case, "Revisions")
    result = []
    if root.is_dir():
        for folder in root.iterdir():
            if _DIGEST.fullmatch(folder.name) and not is_linked_path(folder):
                try:
                    record, path, digest = _revision(case, folder.name)
                    if path.is_file():
                        run_id = record["created_at"]
                        result.append({**record, "project_path": str(path), "manifest_sha256": digest,
                                       "run": str(path.parent), "run_id": run_id, "stage": "STUDIO_REVISION",
                                       "kind": "Model revision", "state": "Model revision",
                                       "case_id": record["revision"][:12], "solver_status": "Model snapshot",
                                       "units": "Native project units"})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
    return sorted(result, key=lambda row: row["created_at"], reverse=True)


def revision_artifacts(case, row):
    """Verify the immutable revision before it is opened or previewed.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    record, project, digest = _revision(case, row["revision"])
    if digest != row["manifest_sha256"] or sha256_file(project) != record["project_sha256"]:
        raise ValueError("The published Studio model revision changed.")
    return project.parent / "Exchange.json", project


def write_revision_review(case, row):
    """Make an editable native copy of a verified revision for the linked launcher.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    _, origin = revision_artifacts(case, row)
    root = _folder(case, "Working_copies")
    root.mkdir(parents=True, exist_ok=True)
    copy = root / f"{row['revision'][:12]}_{uuid4().hex[:8]}"
    with TemporaryDirectory(prefix=".working-", dir=root) as temporary:
        staged = Path(temporary) / "Copy"
        staged.mkdir()
        target = staged / origin.name
        copyfile(origin, target)
        if sha256_file(target) != row["project_sha256"]:
            raise ValueError("The Studio revision changed during copying.")
        _write_json(target.with_suffix(".materials.json"), dict(
            model_sha256=case.model_sha256, studio_project_sha256=row["project_sha256"],
            source_revision=row["revision"], studio_edition=row["producer"]))
        staged.rename(copy)
    return copy / origin.name


def exchange_artifacts(case, record, *, verify=True):
    """Read back a Studio result and its original model by verified digest.

    [REF docs/source/components/ui/opensees_studio_exchange.py.md]
    """
    current = read_exchange_run(case, record["run"])
    if current["manifest_sha256"] != record["manifest_sha256"]:
        raise ValueError("The published Studio run changed.")
    path = Path(current["run"])
    revision, project, _ = _revision(case, current["revision"])
    verified = []
    for name in _RESULT_FILES:
        artifact = require_unlinked_export_path(path / name)
        if (name in current["artifacts"] and artifact.is_file()
                and (not (verify is True or artifact == verify)
                     or sha256_file(artifact) == current["artifacts"][name])):
            verified.append(artifact)
    if project.is_file() and (not (verify is True or project == verify)
                              or sha256_file(project) == revision["project_sha256"]):
        verified.append(project)
    verified.append(path / "Exchange.json")
    return tuple(verified)
