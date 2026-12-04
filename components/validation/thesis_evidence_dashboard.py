"""Read-only, fail-closed thesis NLTHA evidence identity dashboard.

Source SHA256 and stage identity do NOT constitute engineering or NBC design approval.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import shutil
import stat
import tempfile
from pathlib import Path
from components.inputs.output_contract import refuse_source_overwrite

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
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdefABCDEF" for c in x)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate manifest key {key!r}")
        result[key] = value
    return result


def _file_version(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _check_file(path, expected_digest, checked):
    """Compare one expected hash to a stable file observation for this audit."""
    try:
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            return "Evidence file not found"
        if expected_digest is None:
            return None
        version = _file_version(info)
        previous = checked.get(path)
        if previous is None:
            actual = sha256_file(path)
            if _file_version(path.stat()) != version:
                return "Evidence file changed during audit"
            checked[path] = (version, actual)
        else:
            previous_version, actual = previous
            if previous_version != version:
                return "Evidence file changed during audit"
    except FileNotFoundError:
        return "Evidence file not found"
    except OSError as exc:
        return "Evidence file could not be read (" + (exc.strerror or type(exc).__name__) + ")"
    if actual.lower() != expected_digest.lower():
        return "Evidence SHA256 mismatch"
    return None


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
                path = (base / Path(raw).expanduser()).resolve()
            except (OSError, ValueError, RuntimeError):
                issues.append(f"Invalid evidence path: {raw!r}")
                continue
            if evidence_paths is not None:
                evidence_paths.add(path)
            if path in seen:
                issues.append("Duplicate evidence path")
            seen.add(path)
            digest = entry.get("sha256")
            if not _valid_hash(digest):
                issues.append("Absent or invalid expected SHA256: " + raw)
                digest = None
            issue = _check_file(path, digest, checked)
            if issue:
                issues.append(issue + ": " + raw)
        if declared == "VERIFIED" and not previous_verified:
            issues.append("Earlier stage not VERIFIED")
        verified = declared == "VERIFIED" and not issues
        evaluated = "VERIFIED_IDENTITY_ONLY" if verified else ("BLOCKED" if issues else declared)
        rows.append(dict(stage=stage_id, description=description,
                         declared_status=declared, evaluated_status=evaluated,
                         identity_verified=verified, evidence_count=len(evidence),
                         issues="; ".join(issues), engineering_accepted=False))
        previous_verified = verified
    return dict(schema="thesis-evidence-dashboard-v1",
                status="EVIDENCE_IDENTITY_SCREEN_ONLY_NOT_NBC_DESIGN_ACCEPTANCE",
                stages=rows,
                all_stage_identities_verified=all(r["identity_verified"] for r in rows),
                engineering_accepted=False)

def _check_report_targets(paths, protected_inputs):
    for path in paths:
        refuse_source_overwrite(path, protected_inputs)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Dashboard report destination must be a regular file: {path}")


def _publish_reports(staging, paths, protected_inputs):
    """Replace complete reports under a directory-scoped publication lock."""
    lock = paths[0].parent / ".stage37-publish"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError(f"Dashboard output is already locked for publication: {lock}") from exc
    backup = lock / "previous"
    recovery_required = False
    try:
        _check_report_targets(paths, protected_inputs)
        backup.mkdir()
        for path in paths:
            if path.exists():
                shutil.copy2(path, backup / path.name)
        published = []
        try:
            for path in paths:
                (staging / path.name).replace(path)
                published.append(path)
        except BaseException as exc:
            for path in reversed(published):
                saved = backup / path.name
                try:
                    if saved.exists():
                        saved.replace(path)
                    else:
                        path.unlink()
                except OSError as rollback_error:
                    recovery_required = True
                    exc.add_note(f"Could not restore {path}: {rollback_error}")
            if recovery_required:
                exc.add_note(f"Publication remains locked. Previous report copies are in {backup}")
            raise
    finally:
        if not recovery_required:
            shutil.rmtree(lock)


def _render_png(rows, path):
    """Render the fixed stage order and readable status labels with Agg."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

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


def save_reports(result, output_dir, *, png=False, protected_inputs=()):
    """Prepare the requested reports before replacing derived files.

    The same directory may be re-used. A render or serialization error leaves
    the previous reports intact. [REF docs/source/components/validation/thesis_evidence_dashboard.py.md]
    """
    out = Path(output_dir).expanduser()
    json_path = out / "Thesis_Evidence_Dashboard.json"
    csv_path = out / "Thesis_Evidence_Dashboard.csv"
    png_path = out / "Thesis_Evidence_Dashboard.png"
    paths = (csv_path, png_path, json_path) if png else (csv_path, json_path)
    protected_inputs = tuple(protected_inputs)
    _check_report_targets(paths, protected_inputs)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage37-", dir=out) as directory:
        staging = Path(directory)
        rows = result["stages"]
        (staging / json_path.name).write_text(
            json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
        with (staging / csv_path.name).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        if png:
            _render_png(rows, staging / png_path.name)
        _publish_reports(staging, paths, protected_inputs)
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
    payload = path.read_bytes()
    result = audit(json.loads(payload.decode("utf-8-sig"), object_pairs_hook=_unique_object),
                   manifest_dir=path.parent, base_dir=a.base_dir,
                   evidence_paths=protected_inputs)
    result["manifest_sha256"] = hashlib.sha256(payload).hexdigest()
    output = save_reports(result, a.output_dir, png=a.png, protected_inputs=protected_inputs)
    print(json.dumps({"status": result["status"],
                      "identity_verified": result["all_stage_identities_verified"],
                      "output_dir": str(output.resolve())}, indent=2))
    return 0 if result["all_stage_identities_verified"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
