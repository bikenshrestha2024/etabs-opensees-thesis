# 37 — Thesis Evidence Dashboard

**Entry point:** [34_THESIS_EVIDENCE_DASHBOARD.py](../../34_THESIS_EVIDENCE_DASHBOARD.py). Core: [thesis_evidence_dashboard.py](../../components/validation/thesis_evidence_dashboard.py).

A stand-alone, read-only **stage and file identity screen** for the thesis. It does not run OpenSees or ETABS, and does not qualify NBC 105 compliance. It uses a user-authored manifest containing stage status and independently recorded SHA256 of actual local evidence files. Missing files, changed SHA256 and premature stage VERIFICATION are blocked. The status `EVIDENCE_READY` is never promoted automatically.

Example manifest (replace each stage after actual experiments with its own files and hashes):

```json
{
  "stages": {
    "00_PROVENANCE": {"status": "BLOCKED", "evidence": []},
    "01_ETABS_OPENSEES_GEOMETRY": {"status": "NOT_STARTED", "evidence": []}
  }
}
```

Run from repository root:

```powershell
python 34_THESIS_EVIDENCE_DASHBOARD.py --manifest "D:/Thesis/Audits/thesis_evidence.json" --output-dir "D:/Thesis/Audits/Dashboard" --png
```

Outputs: `Thesis_Evidence_Dashboard.json`, `Thesis_Evidence_Dashboard.csv` (open in Excel), optionally `Thesis_Evidence_Dashboard.png` (Matplotlib). Exit code **2** means the identity screen is incomplete, not a solver failure; exit code **0** only means that all user-declared stage evidence file identities matched and were declared verified, NOT that the engineering passed.

For a reference evidence entry, compute the independent file digest using Windows PowerShell `Get-FileHash -Algorithm SHA256 "D:/Thesis/..." `. For a stage to be declared VERIFIED, attach its actual evidence (for example ETABS source exports and comparison, native gravity/modal logs, native wall experiment overlay, accepted full time histories). These SHA digests do not analyze physical response.

Review existing native analysis/calibration gates under `components/nonlinear_time_history/`, especially `full_record_gate.py`, `soil_c_physics_preflight.py`, `variant_comparison.py` and `device_recording.py`. This dashboard is an organizational record only.

Required engineering order: 00 provenance → 01 3D geometry → 02 gravity/mass → 03 wall calibration → 04 frame/device calibration → 05 modal/damping → 06 NBC paired-motion audit → 07 ZERO/X/Y/XY diagnostic → 08 complete XY/YX NLTHA → 09 M0–M6 comparison → 10 reporting/review.

Primary standards and interpretation source: [DUDBC NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Refer to the repository's `docs/00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md` clause ledger for project-specific claimed §9.3 requirements, and independently verify every quoted clause against the actual issued code PDF; foreign standards are supplementary unless adopted by the project authority.

### Manifest integrity and diagnostics

Use unique JSON object keys at every nesting level and standard JSON values only. Duplicate keys and non-standard NaN/Infinity constants cause a validation error before any report is written. An unresolvable evidence path also aborts publication because the input cannot be protected safely. A resolved but unreadable file blocks its stage and subsequent declared VERIFIED stages; the dashboard continues to produce diagnostics. Re-run after correcting the source or access permission. No engineering acceptance is inferred.

### Report publication and manifest provenance (2026-12-04)

The CLI report records `manifest_sha256` from the exact parsed JSON bytes, including any BOM. An audit hashes a stable resolved evidence file once. It checks the file metadata around the read and when another entry reuses that digest. Separate runs read the evidence again. Keep source evidence stable during evaluation.

The command stages JSON, Excel-compatible UTF-8 BOM CSV and optional PNG on the destination filesystem. The PNG presents the stage descriptions and evaluated states in a table. The command checks for aliases to source files and among reports, and rejects linked output paths. A directory lock serializes final writes. CSV and requested PNG are replaced first, with JSON published last. Normal replacement errors restore files already replaced. Each replacement is atomic individually. An abrupt interruption or failed rollback can retain the lock and previous copies in `.stage37-publish/previous`. Inspect that directory and restore the prior report set before clearing the lock and rerunning. Use a fresh output directory when supplying reports to outside readers, who may otherwise see publication in progress. A run without PNG leaves any earlier PNG in place.

### 2026-12-06 — final evidence-version consistency (Module 34)

After all stage references have been processed, recheck the device, inode, size, nanosecond mtime and ctime of every successfully hashed evidence path. If a previously hashed file disappears or has a different observed version, abort the audit before publishing new JSON/CSV/PNG reports; preserve previously published reports. Stable files are still hashed only once per audit; no additional full-file hash pass. The stage schema, dependency order, normal incomplete-stage diagnostics and identity-only/non-approval meaning remain unchanged. This is a final metadata consistency screen, not an atomic snapshot or a guarantee against changes after the final check, filesystem races or metadata-preserving mutations. Use immutable local evidence when generating reports. Regression: `tests/verify_thesis_evidence_dashboard.py`.
