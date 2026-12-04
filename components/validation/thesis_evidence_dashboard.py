"""Read-only, fail-closed thesis NLTHA evidence identity dashboard.

Source SHA256 and stage identity do NOT constitute engineering or NBC design approval.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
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
    base = Path(base_dir or manifest_dir).resolve()
    rows = []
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
                if not path.is_file():
                    issues.append("Evidence file not found: " + raw)
                elif valid_digest and sha256_file(path).lower() != digest.lower():
                    issues.append("Evidence SHA256 mismatch: " + raw)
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
    return dict(schema="thesis-evidence-dashboard-v1",
                status="EVIDENCE_IDENTITY_SCREEN_ONLY_NOT_NBC_DESIGN_ACCEPTANCE",
                stages=rows,
                all_stage_identities_verified=all(r["identity_verified"] for r in rows),
                engineering_accepted=False)

def _render_dashboard_png(result, path):
    """Render the identity-only plot; always release the figure."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = result["stages"]
    values = [int(r["identity_verified"]) for r in rows]
    fig, ax = plt.subplots(figsize=(11, 7))
    try:
        ax.barh(range(len(rows)), values,
                color=["#297d61" if v else "#b74b4b" for v in values])
        ax.set_yticks(range(len(rows)), [r["stage"] for r in rows])
        ax.invert_yaxis()
        ax.set_xlim(0, 1.15)
        ax.set_xticks([0, 1], ["Missing or unverified", "Identity verified"])
        ax.set_title("Thesis evidence identity only — NOT engineering approval")
        for i, r in enumerate(rows):
            ax.text(values[i] + 0.02, i, r["evaluated_status"], va="center", fontsize=8)
        fig.tight_layout()
        fig.savefig(path, dpi=170)
    finally:
        plt.close(fig)


def save_reports(result, output_dir, *, png=False, protected_inputs=()):
    """Prepare all requested reports before publishing individual files.

    Preserve the Excel UTF-8 BOM and the existing report schema. Each final
    replacement is atomic, but the group is not a filesystem transaction.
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
        check_outputs()
        for name, target in zip(names, targets):
            _refuse_linked_output_target(target)
            os.replace(staging / name, target)
    return out


def main(argv=None):
    """Parse arguments, audit the evidence manifest and save the dashboard reports. [REF docs/source/components/validation/thesis_evidence_dashboard.py.md (software rule; no external source)]"""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--base-dir")
    p.add_argument("--png", action="store_true")
    a = p.parse_args(argv)
    path = Path(a.manifest).resolve()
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
    save_reports(result, a.output_dir, png=a.png, protected_inputs=protected_inputs)
    print(json.dumps({"status": result["status"],
                      "identity_verified": result["all_stage_identities_verified"],
                      "output_dir": str(Path(a.output_dir).resolve())}, indent=2))
    return 0 if result["all_stage_identities_verified"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
