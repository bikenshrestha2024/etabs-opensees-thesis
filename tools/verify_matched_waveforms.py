"""Read-only verification of user-supplied SeismoMatch matched accelerograms.

Research audit basis: docs/ground_motions/seismomatch_20261104/
Uses only Python standard library. No waveform data is uploaded or modified.
Does not reproduce Newmark spectra: see the full numerical audit report.
No match to a nominal target is a substitute for original SeismoMatch logs.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.nbc105.constants import GRAVITY_M_S2  # noqa: E402
from components.nonlinear_time_history.soil_c_nltha_suite import EXPLICIT_REVIEW  # noqa: E402
from components.inputs.output_contract import (  # noqa: E402
    atomic_json, refuse_source_overwrite, _refuse_linked_output_target,
)

REGISTER = (ROOT / "docs" / "ground_motions" / "seismomatch_20261104"
            / "matched_component_register.csv")
CHECKOUT_EVENT_FOLDERS = {
    "Gorkha": "KATNP.HNE.NQ.01_a_EW_PEER_Gorkha",
    "Landers": "RSN879_LANDERS_LCN260",
    "Northridge": "RSN1086_NORTHR_SYL090",
    "Kobe": "RSN1120_KOBE_TAK000",
    "Kocaeli": "RSN1165_KOCAELI_IZT090",
    "Chi-Chi": "RSN1505_CHICHI_TCU068-E",
    "Hector Mine": "RSN1787_HECTOR",
    "Loma Prieta": "RSN767_LOMAP",
}
CHECKOUT_COMPONENT_FILENAMES = {"A": "X.txt", "B": "Y.txt"}


def _parse_matched_snapshot(path):
    """Return metadata and the ordered acceleration samples from the same bytes."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(str(source))
    payload = source.read_bytes()
    text = payload.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    first = "\n".join(lines[:8]).lower()
    if "time series matched accelerogram" not in first:
        raise ValueError(f"Not a confirmed matched SeismoMatch header: {source.name}")
    dt_match = re.search(r"time\s*step\s*:\s*([\d.eE+-]+)\s*s", first)
    if not dt_match:
        raise ValueError(f"Missing source time-step declaration: {source.name}")
    if not re.search(r"acc\s*\(g\)", first):
        raise ValueError(f"Acceleration source units not identified as g: {source.name}")
    header_dt = float(dt_match.group(1))
    if not math.isfinite(header_dt) or header_dt <= 0:
        raise ValueError("Invalid header dt")
    # Parse only after the verified time/acceleration column heading.
    # Once data begin, malformed lines cannot be silently dropped: that
    # could shift duration, change peak acceleration or corrupt XY/YX pairing.
    column_header = next(
        (i for i, line in enumerate(lines) if
         re.search(r"time\s*\(\s*sec\s*\).*acc\s*\(\s*g\s*\)", line, re.I)),
        None)
    if column_header is None:
        raise ValueError(f"Missing Time(sec) Acc(g) columns: {source.name}")
    time = []
    acceleration = []
    for lineno in range(column_header + 1, len(lines)):
        line = lines[lineno].strip()
        if not line:
            continue
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"Malformed data at line {lineno + 1}: expected exactly 2 columns")
        try:
            t, a = (float(fields[0]), float(fields[1]))
        except ValueError as exc:
            raise ValueError(f"Non-numeric waveform at line {lineno + 1}") from exc
        if not math.isfinite(t) or not math.isfinite(a):
            raise ValueError(f"Nonfinite waveform value at line {lineno + 1}")
        time.append(t)
        acceleration.append(a)
    if len(time) < 3:
        raise ValueError(f"Too few data samples: {source.name}")
    if abs(time[0]) > 1e-8:
        raise ValueError(f"Source time must begin at 0: {source.name}")
    max_dt_error = max(abs((b - a) - header_dt)
                       for a, b in zip(time, time[1:]))
    if any(b <= a for a, b in zip(time, time[1:])) or max_dt_error > max(1e-8, header_dt*1e-5):
        raise ValueError(f"Nonuniform or decreasing sample time: {source.name}")
    return {
        "name": source.name,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "samples": len(time),
        "dt_s": header_dt,
        "end_time_s": time[-1],
        "max_abs_acceleration_g": max(map(abs, acceleration)),
        "sample_dt_max_error_s": max_dt_error,
        "units": "g",
        "header_verified": True,
    }, acceleration


def parse_matched(path):
    """Read SeismoMatch time/acceleration metadata without exposing samples."""
    return _parse_matched_snapshot(path)[0]


def read_checked_matched(source, row):
    """Return checked metadata and ordered acceleration from one byte snapshot.

    The SHA-256 covers the same bytes used for every returned sample. Registry
    identity is not spectral or engineering approval. [REF docs/programs/32_NBC105_PAIR_SPECTRUM_AUDIT.md]
    """
    record, acceleration = _parse_matched_snapshot(source)
    errors = []
    if record["sha256"] != row["matched_sha256"]:
        errors.append("SHA256_MISMATCH")
    if not math.isclose(record["dt_s"], float(row["matched_dt_s"]),
                        rel_tol=0, abs_tol=1e-10):
        errors.append("DT_MISMATCH")
    if not math.isclose(record["end_time_s"], float(row["matched_end_time_s"]),
                        rel_tol=0, abs_tol=1e-8):
        errors.append("DURATION_MISMATCH")
    if not math.isclose(record["max_abs_acceleration_g"],
                        float(row["matched_pga_g"]),
                        rel_tol=0, abs_tol=1e-5):
        errors.append("PGA_MISMATCH")
    return {**record, "event": row["event"], "component": row["component"],
            "status": "SOURCE_REGISTER_MATCH" if not errors else "MISMATCH",
            "errors": errors}, acceleration


def check_source(source, row):
    """Keep the existing metadata-only interface for source register audits."""
    return read_checked_matched(source, row)[0]


def _read_audit_register(register):
    """Read the legacy generic eight-pair register with unambiguous fields."""
    with Path(register).open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh, strict=True)
        required = {"event", "component", "source_filename", "matched_sha256",
                    "matched_dt_s", "matched_end_time_s", "matched_pga_g"}
        headers = reader.fieldnames or []
        if not required.issubset(headers) or len(headers) != len(set(headers)):
            raise ValueError("Missing or duplicate matched-register columns")
        rows = list(reader)
    if len(rows) != 16:
        raise ValueError("Expected exactly 16 registered matched components")
    if any(None in row or any(row.get(k) is None for k in required) for row in rows):
        raise ValueError("Malformed matched-register row")
    keys = [(r["event"], r["component"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate event/component in register")
    names = [r["source_filename"] for r in rows]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Two components share a source filename")
    if any(not name or Path(name).name != name or name in (".", "..")
           or "/" in name or chr(92) in name or ":" in name for name in names):
        raise ValueError("Unsafe source filename in matched-record register")
    events = {event for event, component in keys}
    if len(events) != 8 or not all(event.strip() for event in events) or set(keys) != {
            (event, component) for event in events for component in ("A", "B")}:
        raise ValueError("Expected eight complete A/B pairs")
    return rows


def audit(matched_dir, register=REGISTER):
    """Check complete register, filenames, source hashes, dt and pair pairing."""
    directory = Path(matched_dir).expanduser().resolve()
    if not directory.is_dir():
        raise NotADirectoryError(str(directory))
    return _audit_rows(directory, _read_audit_register(register))


def _source_paths(directory, rows, *, checkout_layout=False):
    """Locate the registered components. [REF docs/ground_motions/seismomatch_20261104/RUNBOOK.md]"""
    if not checkout_layout:
        return [directory / row["source_filename"] for row in rows]
    if {row["event"] for row in rows} != CHECKOUT_EVENT_FOLDERS.keys():
        raise ValueError("Checkout layout requires the eight tracked events in the register")
    return [directory / CHECKOUT_EVENT_FOLDERS[row["event"]]
            / CHECKOUT_COMPONENT_FILENAMES[row["component"]] for row in rows]


def _audit_rows(directory, rows, *, source_paths=None):
    """Evaluate the already validated register rows without reopening the CSV."""
    by_event = defaultdict(list)
    records = []
    if source_paths is None:
        source_paths = _source_paths(directory, rows)
    for row, filepath in zip(rows, source_paths, strict=True):
        if row["component"] not in ("A", "B"):
            raise ValueError("Only A and B horizontal components allowed")
        nested = filepath.parent != directory
        source_label = filepath.relative_to(directory).as_posix() if nested else str(filepath)
        identity = {"event": row["event"], "component": row["component"], "source": source_label}
        try:
            if filepath.resolve().parent != filepath.parent:
                raise ValueError("Source resolves outside its expected matched directory")
            rec = check_source(filepath, row)
            if nested:
                rec["source"] = source_label
            records.append(rec)
            by_event[row["event"]].append(rec)
        except FileNotFoundError:
            records.append({**identity, "status": "SOURCE_NOT_FOUND", "errors": ["SOURCE_NOT_FOUND"]})
        except (ValueError, OSError, RuntimeError) as exc:
            records.append({**identity, "status": "PARSE_FAILURE", "errors": [str(exc)]})
    pairs = []
    for event in sorted(set(r["event"] for r in rows)):
        components = by_event[event]
        status = "COMPLETE" if len(components) == 2 and all(
            x["status"] == "SOURCE_REGISTER_MATCH" for x in components) else "INCOMPLETE"
        dt_equal = bool(len(components) == 2 and math.isclose(
            components[0]["dt_s"], components[1]["dt_s"],
            rel_tol=0, abs_tol=1e-10))
        duration_equal = bool(len(components) == 2 and math.isclose(
            components[0]["end_time_s"], components[1]["end_time_s"],
            rel_tol=0, abs_tol=1e-8))
        if not dt_equal:
            status = "PAIR_DT_MISMATCH_OR_MISSING"
        if not duration_equal:
            status = "PAIR_END_TIME_MISMATCH_OR_MISSING"
        pairs.append(dict(event=event, status=status,
                          same_sampling_interval=dt_equal,
                          same_end_time=duration_equal,
                          explicit_end_time_policy_required=not duration_equal))
    errors = [r for r in records if r["status"] != "SOURCE_REGISTER_MATCH"]
    pair_warnings = [p for p in pairs if p["status"] != "COMPLETE"]
    # SHA integrity, pair synchronization, and NBC design approval are three
    # different statements. An expected one-sample Loma mismatch must remain
    # visible rather than being reported as all eight pairs synchronized.
    source_integrity = "MATCH" if not errors else "FAIL"
    pair_integrity = "SYNCHRONIZED" if not pair_warnings else "REVIEW_REQUIRED"
    return {
        "audit_schema": "SEISMOMATCH_MATCHED_16_COMPONENT_REGISTER_V1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records), "pair_count": len(pairs),
        "records": records, "pairs": pairs,
        "source_discrepancies": len(errors),
        "pair_synchronization_review_count": len(pair_warnings),
        "source_integrity_status": source_integrity,
        "pair_synchronization_status": pair_integrity,
        "status": ("SOURCE_DISCREPANCIES" if errors else
                   "SOURCE_INTEGRITY_PASSED_PAIR_REVIEW_REQUIRED" if pair_warnings
                   else "SOURCE_AND_PAIR_INTEGRITY_PASSED"),
        "nbc105_scale_factor_033_to_3_verified": False,
        "nbc105_common_lower_factor_verified": False,
        "nbc105_modal_spectral_interval_verified": False,
        "independent_target_spectrum_pass": False,
        "units_in_opensees_kNmS": {
            "additional_matched_waveform_scale": 1.0,
            "g_to_m_per_s2": GRAVITY_M_S2},
        "warnings": [
            "Matched PGA ratio is not original SeismoMatch scaling factor.",
            EXPLICIT_REVIEW["Gorkha"],
            "Loma Prieta 0.005 s end mismatch requires explicit policy.",
            "Waveform provenance alone cannot approve NBC105 code compliance.",
        ]}



def markdown_report(report):
    """Human-readable review sheet; never labels a waveform check NBC PASS."""
    verified = {(row["event"], row["component"]) for row in report["records"]
                if row["status"] == "SOURCE_REGISTER_MATCH"}
    lines = [
        "# Matched earthquake input audit — source integrity",
        "",
        "**Overall source status:** " + report["status"],
        "",
        "**Source hashes:** " + report["source_integrity_status"],
        "",
        "**Pair synchronization:** " + report["pair_synchronization_status"],
        "",
        "All matching quality values remain conditional. No original SeismoMatch "
        "scale-factor or modal interval approval is implied.",
        "",
        "| Earthquake pair | Both components verified | Same dt | Same end time | Review |",
        "|---|---|---|---|---|",
    ]
    for pair in report["pairs"]:
        both_verified = all((pair["event"], component) in verified for component in ("A", "B"))
        lines.append("| " + pair["event"] + " | " +
          ("Yes" if both_verified else "Check component rows") +
          " | " + ("Yes" if pair["same_sampling_interval"] else "No/unknown") +
          " | " + ("Yes" if pair["same_end_time"] else "No/unknown") +
          " | " + pair["status"] + " |")
    lines += [
        "", "## Per-component source verification", "",
        "| Event | Component | Samples | dt (s) | PGA (g) | SHA and format status |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in report["records"]:
        lines.append("| " + row["event"] + " | " + row["component"] +
          " | " + str(row.get("samples", "-")) +
          " | " + str(row.get("dt_s", "-")) +
          " | " + str(row.get("max_abs_acceleration_g", "-")) +
          " | " + row["status"] + " |")
    lines += [
        "", "## Mandatory outstanding review", "",
        "- NBC 105:2025 §9.3.2.2 original SeismoMatch X/Y factors and lower-of-two rule not verified.",
        "- Verify the actual C(T)/Omega_u target normalization and Tn90 to sqrt(R_mu)*T1 interval.",
        "- " + EXPLICIT_REVIEW["Gorkha"],
        "- Loma Prieta A/B 0.005s mismatch requires documented synchronization/end-time policy.",
        "- Source waveform provenance is separate from gravity, wall, FVD, BRB and full-duration NLTHA approval.",
        "", "## Import rules", "",
        "- Already matched Acc(g): additional spectral scale 1.0; convert g to m/s2 with Path factor 9.81.",
        "- Two horizontal components simultaneously in both XY and YX, in fresh model domains.",
        "- Never silently trim, pad, resample, interpolate or spectrum-rematch a registered file.",
        "", "## Sources", "",
        "- NBC 105:2025 official DUDBC PDF, §4.1 and §9.3.2.",
        "- docs/ground_motions/seismomatch_20261104/README.md",
        "- docs/ground_motions/seismomatch_20261104/matched_component_register.csv",
        "",
    ]
    return "\n".join(lines)


def _write_markdown_report(path, report):
    """Publish a derived Markdown report atomically, with shared link guard."""
    target = Path(path)
    _refuse_linked_output_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    _refuse_linked_output_target(target)
    fd, name = tempfile.mkstemp(prefix=".writing_", suffix=".partial", dir=target.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(markdown_report(report))
            stream.flush()
            os.fsync(stream.fileno())
        _refuse_linked_output_target(target)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--matched-dir", type=Path, required=True)
    p.add_argument("--checkout-layout", action="store_true",
                   help="Read event-folder X.txt and Y.txt files from Input_Records_V141")
    p.add_argument("--register", type=Path, default=REGISTER)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--markdown", type=Path,
                   help="Optional independent Markdown review report")
    opts = p.parse_args(argv)
    directory = opts.matched_dir.expanduser().resolve()
    if not directory.is_dir():
        raise NotADirectoryError(str(directory))
    rows = _read_audit_register(opts.register)
    source_paths = _source_paths(directory, rows, checkout_layout=opts.checkout_layout)
    tracked_sources = [ROOT / "Input_Records_V141" / folder / name
                       for folder in CHECKOUT_EVENT_FOLDERS.values()
                       for name in CHECKOUT_COMPONENT_FILENAMES.values()]
    sources = [opts.register, REGISTER, *source_paths, *tracked_sources]
    outputs = [opts.output, *([opts.markdown] if opts.markdown is not None else [])]
    def check_outputs():
        for output in outputs:
            refuse_source_overwrite(output, sources + [p for p in outputs if p is not output])
            _refuse_linked_output_target(output)
    check_outputs()
    report = _audit_rows(directory, rows, source_paths=source_paths)
    check_outputs()
    atomic_json(opts.output, report)
    if opts.markdown:
        check_outputs()
        _write_markdown_report(opts.markdown, report)
    print(json.dumps({"status": report["status"], "pairs": report["pair_count"],
                      "pairs_needing_review": report["pair_synchronization_review_count"],
                      "sources": report["record_count"],
                      "output": str(opts.output)}, indent=2))
    # Return 3 for physically inconsistent pair end times even when source
    # hashes match. A caller must explicitly review and accept the policy.
    if report["source_discrepancies"]:
        return 2
    return 3 if report["pair_synchronization_review_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
