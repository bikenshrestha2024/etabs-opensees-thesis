# 2026-12-01 — timing snapshot source review and attestation reconciliation

Reviewed source: `components/shared/timing.py`, exact blob `97a8a86778ebfbbdb14a2c8575d02b1336a064d8` at candidate `e00f8f5001d8b30aa7d580cfbd7f064bc2fe9733`. Source inspection is AI-assisted, not independent or native engineering acceptance.

The wrapper still binds arguments, resolves the selected output directory, captures before/after snapshots, records new/changed files, preserves the original return/exception, records elapsed monotonic duration and routes sidecars to the unchanged metadata writer. The snapshot now prunes only previously excluded metadata/bytecode directories, uses non-following lstat for regular files and retains size/mtime comparison. Existing limitations include same-size/same-mtime rewrites and non-atomic scans during concurrent external file changes. No change to solver physics or numerical tolerances.

Evidence: [headless CI run 46604744900](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46604744900), exact candidate head, **2530 passed, 7 skipped, 1268 subtests passed**, zero failures. The integrated audit [46604744855](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46604744855) rejected the stale old attestation; it is not bypassed. The source blob was reread and the previous attestation is retained verbatim below, with the current CSV row tied to the tested source and existing timing regressions. Fresh integrated CI remains mandatory.

Original November review: [20261117_TIMING_METADATA_FILE_DISCOVERY_REVIEW.md](20261117_TIMING_METADATA_FILE_DISCOVERY_REVIEW.md). Benchmark methodology and limitations: [timing source guide](../../docs/source/components/shared/timing.py.md).

Superseded CSV record (historical evidence, not current approval):

```csv
components/shared/timing.py,timed_outputs,7a4c1614ddb9bcff39034edd7c741b3df14645eb,AI_SOURCE_REVIEW_20261117,REVIEW_MAIN/08_SOFTWARE_SECURITY/20261117_TIMING_METADATA_FILE_DISCOVERY_REVIEW.md,tests/test_timing_metadata_structure.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```

Windows junction/reparse behavior, full workflow timing and native EDB/OpenSees engineering equivalence remain NOT_VERIFIED. No independent reviewer available.
