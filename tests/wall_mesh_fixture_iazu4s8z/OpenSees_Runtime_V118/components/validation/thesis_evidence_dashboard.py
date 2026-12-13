"""Read-only, fail-closed thesis NLTHA evidence identity dashboard.

Source SHA256 and stage identity do NOT constitute engineering or NBC design approval.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path
from components.inputs.output_contract import atomic_json, refuse_source_overwrite, _refuse_linked_output_target

STAGES = (
    ("00_PROVENANCE", "EDB/Excel/records/software source hashes"),
    ("01_ETABS_OPENSEES_GEOMETRY", "3D geometry, diaphragm, core openings"),
    ("02_MASS_AND_GRAVITY", "Mass, gravity and P-Delta balance"),
    ("03_RC_WALL_CALIBRATION", "RC core/coupling-beam/FSAM cyclic validation"),
    ("04_FRAME_AND_DEVICE_CALIBRATION", "RC, steel, FVD, BRB native benchmarks"),
    ("05_MODAL_DAMPING", "Modes, torsion and damping allocation"),
    ("06_NBC105_RECORD_PAIR_AUDIT", "Site, spectra, XY/YX source and record timing"),
    ("07_ZERO_X_Y_XY_DIAGNOSTIC", "First-step wall failure evidence"),
    ("08_FULL_XY_YX_NLTHA", "Full accepted histories, not shortened trials"),
    ("09_M0_M6_COMPARISON", "Paired, source-equivalent variant comparison"),
    ("10_REPORTING_AND_REVIEW", "Drift, twist, component energy and review"),
)
VALID = {"NOT_STARTED", "IN_PROGRESS", "BLOCKED", "EVIDENCE_READY", "VERIFIED"}

def sha256_file(path):
    """Return the SHA-256 digest of a file via the shared hashing helper. [REF docs/source/components/validation/thesis_evidence_dashboard.py.md (software rule; no external source)]"""
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)

def _valid_hash(x):
    """Check the syntax of an expected SHA-256 hexadecimal digest."""
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdefABCDEF" for c in x)


def _unique_json_object(pairs):
    """Reject ambiguous reviewer declarations rather than using the last key.

    [REF docs/source/components/validation/thesis_evidence_dashboard.py.md]
    """
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest JSON key: " + repr(key))
        result[key] = value
    return result


def _reject_json_constant(value):
    """Reject non-standard JSON constants in the evidence manifest."""
    raise ValueError("Invalid manifest JSON constant: " + value)

def _file_version(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def audit(manifest, *, manifest_dir, base_dir=None, evidence_paths=None):
    """Validate reviewer-declared evidence identity and ordered dependencies.

    A VERIFIED claim is screened only for referenced local file identities.
    It does not verify that the contents establish physical correctness.

    [REF docs/source/components/validation/thesis_evidence_dashboard.py.md (software rule; no external source)]
    """
    if not isinstance(manifest, dict) or not isinstance(manifest.get("stages"), dict):
        raise ValueError("Manifest must contain a stages object")
    unknown = set(manifest["stages"]) - {stage_id for stage_id, _ in STAGES}
    if unknown:
        raise ValueError("Unknown evidence stage(s): " + ", ".join(sorted(map(repr, unknown))))
    base = Path(base_dir or manifest_dir).expanduser().resolve()
    rows = []
    checked = {}
    previous_verified = True
    for stage_id, description in STAGES:
        item = manifest["stages"].get(stage_id, {})
        if not isinstance(item, dict):
            raise ValueError(stage_id + ": stage must be an object")
        declared = item.get("status", "NOT_STARTED")
        if not isinstance(declared, str) or declared not in VALID:
            raise ValueError(stage_id + ": invalid declared status " + repr(declared))
        evidence = item.get("evidence", [])
        if not isinstance(evidence, list):
            raise ValueError(stage_id + ": evidence must be a list")
        issues, seen = [], set()
        if declared == "VERIFIED" and not evidence:
            issues.append("Verified stage has no source evidence")
        for entry in evidence:
            if not isinstance(entry, dict):
                issues.append("Malformed evidence entry")
                continue
            raw = entry.get("path")
            if not isinstance(raw, str) or not raw.strip():
                issues.append("Missing evidence path")
                continue
            try:
                path = Path(raw).expanduser()
                if not path.is_absolute():
                    path = base / path
                path = path.resolve()
            except (OSError, RuntimeError, ValueError) as exc:
                # An unresolved input cannot be safely included in the
                # report destination protection set. Abort before publication.
                raise ValueError(f"{stage_id}: cannot resolve evidence path {raw!r}") from exc
            if evidence_paths is not None:
                evidence_paths.add(path)
            if path in seen:
                issues.append("Duplicate evidence path")
            seen.add(path)
            digest = entry.get("sha256")
            valid_digest = _valid_hash(digest)
            if not valid_digest:
                issues.append("Absent or invalid expected SHA256: " + raw)
            try:
                info = path.stat()
                if not stat.S_ISREG(info.st_mode):
                    issues.append("Evidence file not found: " + raw)
                elif valid_digest:
                    version = _file_version(info)
                    previous = checked.get(path)
                    if previous is None:
                        actual = sha256_file(path)
                        if _file_version(path.stat()) != version:
                            issues.append("Evidence file changed during audit: " + raw)
                            continue
                        checked[path] = (version, actual)
                    else:
                        previous_version, actual = previous
                        if previous_version != version:
                            issues.append("Evidence file changed during audit: " + raw)
                            continue
                    if actual.lower() != digest.lower():
                        issues.append("Evidence SHA256 mismatch: " + raw)
            except (FileNotFoundError, NotADirectoryError):
                issues.append("Evidence file not found: " + raw)
            except OSError as exc:
                # A missing permission or failed read is not verified evidence.
                issues.append(f"Evidence file unreadable: {raw} ({type(exc).__name__})")
        if declared == "VERIFIED" and not previous_verified:
            issues.append("Earlier stage not VERIFIED")
        verified = declared == "VERIFIED" and not issues
        evaluated = "VERIFIED_IDENTITY_ONLY" if verified else ("BLOCKED" if issues else declared)
        rows.append(dict(stage=stage_id, description=description,
                         declared_status=declared, evaluated_status=evaluated,
                         identity_verified=verified, evidence_count=len(evidence),
                         issues="; ".join(issues), engineering_accepted=False))
        previous_verified = verified
    # Recheck previously hashed evidence after the last stage. A later
    # file read may have coincided with mutation of an earlier source.
    # Abort publication rather than emit a mixed-version identity report.
    for path, (version, _) in checked.items():
        try:
            current = _file_version(path.stat())
        except OSError as exc:
            raise ValueError(f"Evidence file unavailable at audit completion: {path}") from exc
        if current != version:
            raise ValueError(f"Evidence file changed before audit completion: {path}")
    return dict(schema="thesis-evidence-dashboard-v1",
                status="EVIDENCE_IDENTITY_SCREEN_ONLY_NOT_NBC_DESIGN_ACCEPTANCE",
                stages=rows,
                all_stage_identities_verified=all(r["identity_verified"] for r in rows),
                engineering_accepted=False)

def _render_dashboard_png(result, path):
    """Render the fixed stage order and readable status labels with Agg."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    rows = result["stages"]
    colors = {"VERIFIED_IDENTITY_ONLY": ("Identity verified", "#205e4a"),
              "BLOCKED": ("Blocked", "#91372e"),
              "EVIDENCE_READY": ("Evidence ready", "#34486d"),
              "IN_PROGRESS": ("In progress", "#34486d"),
              "NOT_STARTED": ("Not started", "#465064")}
    fig = Figure(figsize=(10, 6.4), facecolor="#f7f8fa")
    FigureCanvasAgg(fig)
    fig.text(.07, .92, "Thesis evidence dashboard", fontsize=24, weight="bold", color="#18243a")
    verified = sum(row["identity_verified"] for row in rows)
    fig.text(.07, .86, f"{verified} of {len(rows)} stage identities verified", fontsize=12, color="#465064")
    fig.text(.07, .055, "File identity screen. Engineering acceptance requires separate review.",
             fontsize=10, color="#465064")
    ax = fig.add_axes([.07, .12, .86, .69])
    ax.set(xlim=(0, 1), ylim=(len(rows), -1))
    ax.axis("off")
    ax.axhspan(-1, 0, color="#e4e9f1")
    ax.text(.025, -.5, "Evidence stage", va="center", fontsize=10, weight="bold", color="#18243a")
    ax.text(.73, -.5, "Status", va="center", fontsize=10, weight="bold", color="#18243a")
    for i, row in enumerate(rows):
        ax.axhspan(i, i + 1, color="#ffffff" if i % 2 == 0 else "#eff2f7")
        number, _, _ = row["stage"].partition("_")
        ax.text(.025, i + .5, number, va="center", fontsize=10, color="#465064")
        ax.text(.085, i + .5, row["description"], va="center", fontsize=10, color="#18243a")
        label, color = colors[row["evaluated_status"]]
        ax.text(.73, i + .5, label, va="center", fontsize=10, weight="medium", color=color)
    fig.savefig(path, dpi=170)


def _publish_reports(staging, paths, check_outputs):
    """Replace complete reports under a directory-scoped publication lock."""
    lock = paths[0].parent / ".stage37-publish"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError(f"Dashboard output is already locked for publication: {lock}") from exc
    backup = lock / "previous"
    recovery_required = False
    try:
        check_outputs()
        backup.mkdir()
        for path in paths:
            if path.exists():
                shutil.copy2(path, backup / path.name)
        attempted = []
        recovery_required = True
        try:
            for path in paths:
                _refuse_linked_output_target(path)
                attempted.append(path)
                os.replace(staging / path.name, path)
        except BaseException as exc:
            rollback_failed = False
            for path in reversed(attempted):
                # A remaining staged file means replacement did not commit.
                if (staging / path.name).exists():
                    continue
                saved = backup / path.name
                try:
                    if saved.exists():
                        os.replace(saved, path)
                    else:
                        path.unlink()
                except OSError as rollback_error:
                    rollback_failed = True
                    exc.add_note(f"Could not restore {path}: {rollback_error}")
            recovery_required = rollback_failed
            if recovery_required:
                exc.add_note(f"Publication remains locked. Previous report copies are in {backup}")
            raise
        else:
            recovery_required = False
    finally:
        if not recovery_required:
            shutil.rmtree(lock)


def save_reports(result, output_dir, *, png=False, protected_inputs=()):
    """Prepare all requested reports before publishing individual files.

    Serialize report publication and restore prior reports on a replacement
    failure. Publish JSON last. Each replacement is atomic individually.
    [REF docs/source/components/validation/thesis_evidence_dashboard.py.md]
    """
    out = Path(output_dir).expanduser()
    names = ["Thesis_Evidence_Dashboard.json", "Thesis_Evidence_Dashboard.csv"]
    if png:
        names.append("Thesis_Evidence_Dashboard.png")
    targets = [out / name for name in names]
    sources = tuple(protected_inputs)

    def check_outputs():
        for target in targets:
            refuse_source_overwrite(target, sources + tuple(
                other for other in targets if other != target))
            _refuse_linked_output_target(target)
            if target.exists() and not target.is_file():
                raise ValueError(f"Dashboard report destination must be a regular file: {target}")

    check_outputs()
    out.mkdir(parents=True, exist_ok=True)
    check_outputs()
    # Stage on the destination filesystem so os.replace is atomic per file.
    # A generation failure, including optional plotting, leaves earlier
    # published reports unchanged. Concurrent path mutation is not excluded.
    with tempfile.TemporaryDirectory(prefix=".dashboard_", dir=out) as directory:
        staging = Path(directory)
        atomic_json(staging / names[0], result)
        with (staging / names[1]).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(result["stages"][0]))
            writer.writeheader()
            writer.writerows(result["stages"])
            stream.flush()
            os.fsync(stream.fileno())
        if png:
            _render_dashboard_png(result, staging / names[2])
        _publish_reports(staging, [*targets[1:], targets[0]], check_outputs)
    return out


def main(argv=None):
    """Parse arguments, audit the evidence manifest and save the dashboard reports. [REF docs/source/components/validation/thesis_evidence_dashboard.py.md (software rule; no external source)]"""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--base-dir")
    p.add_argument("--png", action="store_true")
    a = p.parse_args(argv)
    path = Path(a.manifest).expanduser().resolve()
    protected_inputs = {path}
    manifest_bytes = path.read_bytes()
    manifest = json.loads(
        manifest_bytes.decode("utf-8-sig"),
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant,
    )
    result = audit(manifest, manifest_dir=path.parent, base_dir=a.base_dir,
                   evidence_paths=protected_inputs)
    result["manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    result["manifest_source_binding"] = "EXACT_PARSED_JSON_BYTES"
    out = save_reports(result, a.output_dir, png=a.png, protected_inputs=protected_inputs)
    print(json.dumps({"status": result["status"],
                      "identity_verified": result["all_stage_identities_verified"],
                      "output_dir": str(out.resolve())}, indent=2))
    return 0 if result["all_stage_identities_verified"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
