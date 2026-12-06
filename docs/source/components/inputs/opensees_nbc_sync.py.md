# components/inputs/opensees_nbc_sync.py

**Purpose:** read-only NBC 105:2025 source-input synchronization with OpenSees-exported geometry/hashed directional Rayleigh results primary, source-matched Excel secondary, and read-only existing-ETABS OAPI geometry fallback.

**Main launcher:** [05_NBC105_INPUT_SYNC.py](../../../../05_NBC105_INPUT_SYNC.py)  
**Runbook:** [22_NBC105_OPENSEES_FIRST_INPUT_SYNC.md](../../../programs/22_NBC105_OPENSEES_FIRST_INPUT_SYNC.md)

## Main functions

- `_source_snapshot(export_dir,state)`: requires one matching ULS/SLS assembled JSON and story CSV, runs existing source-aware `import_project_inputs`; returns wall Aw candidates and explicit uniform/nonuniform/conflict status. No NBC design certification.
- `read_etabs_wall_profile(export_dir,sap=None)`: opt-in ETABS API geometry cross-check. Requires matching active source EDB. Only Get* methods and temporary unit changes; never Save/OpenFile/RunAnalysis, never modifies earthquake load/response-spectrum factors.
- `export_sync_report(report,output_dir,template=None)`: writes a fresh JSON source evidence file and new XLSX with a dedicated audited wall geometry tab. Original template and its calculator/scaling sheets are unchanged.
- `synchronize(...)`: orchestration and review status.
- `main(argv)`: argparse CLI.

## Input validation and acceptance

The user-provided 2026-11-06 OpenSees export may contain partial-height wall openings; if first-storey slice signatures differ, `aw_candidate_m2` remains null and a human must reconcile wall piers/openings before engineering use. Completed historical ETABS scaling workbook values are NOT reused across EDB identities without proof.

OpenSees Rayleigh evidence is only populated when the earlier model/weight/state hash screen succeeds. A current gravity PASS alone is insufficient.

## Regression checks

`tests/verify_opensees_first_nbc_sync.py`: uniform OpenSees source, nonuniform opening, original Excel copy preservation, output collision, mock ETABS read-only calls/restored units, wrong EDB rejection.

Native ETABS 23 and actual project model data are not exercised by GitHub CI.

## 2026-12-04 — evidence-output preflight
Check both downstream Aw decision filenames before publishing upstream Excel/JSON; the direct writer checks both before either write. Nonfinite JSON is rejected before workbook save. Existing links at output filenames are rejected. This is not a multi-file transaction or a concurrent-directory mutation guarantee. No Aw formula, grouping, load or Rayleigh calculation changes. Regression: `tests/verify_opensees_first_nbc_sync.py`.

### Live-session unit restoration follow-up
The optional COM fallback now refuses to change display units if original units are unavailable or invalid. A nonzero restoration status or exception propagates as a failed fallback, rather than returning successful geometry. Mock regressions cover both failure paths; actual ETABS v23 verification remains pending. No geometric or code equation changes.


## 2026-12-04 — bounded source snapshots and exclusive output publication

The assembled JSON and story-weight CSV are fingerprinted before import and checked again before returning the snapshot. A changed file or changed EDB reference blocks the snapshot instead of assigning a new SHA to previously imported values. Model digests used for grouped/manual evidence and the result come from the initial snapshot. Hashing delegates to the existing streaming SHA-256 owner. This is a before/after identity screen, not a filesystem transaction; other imported inputs, workbook caches and the native EDB still require independent checks.

Lexical linked paths (including detectable junctions) are refused for the export root, fingerprints, template and report destinations. New Excel and text files use exclusive creation, not replacement. Existing template review-sheet names are rejected; nonfinite grouping JSON fails before publication. A disk failure can leave an incomplete new file; no four-file atomic transaction is claimed. A nonzero status in the coordinate COM tuple is rejected; the mock does not qualify the native ETABS v23 API or all other COM return layouts.

Regression: `tests/verify_opensees_first_nbc_sync.py`. The Aw equations, geometry policy, units and adoption priority remain unchanged. No measured end-to-end speedup or native acceptance claimed.


### Critical thesis input follow-up

The snapshot now fingerprints the optional connectivity, assignment audit and model configuration before/after import as well as the assembled JSON and seismic weight ledger. The additive `source_sidecar_sha256` field records the actual digests or null for absent optional files. A changed or newly created sidecar blocks the snapshot. This does not bind every workbook, EDB, cached Rayleigh file, or native session to a transactional snapshot. Calculator/scaling role isolation and current-Aw gating are implemented in the shared workbook importer; see its source guide. No change to NBC equations or candidate grouping policy.


### 2026-12-05 — EDB fingerprint gate for grouped wall candidates

Where accessible, the native EDB bytes are hashed before import and rechecked before snapshot return. The grouped wall candidate uses the initial EDB digest, not a later unrelated hash. If fingerprinting is unavailable or fails, no source-linked two-12m grouping is promoted; other explicitly provisional geometry remains available. A failed grouping operation discards partially populated grouped evidence. Manual grouping is not read without an EDB fingerprint. EDB changes during the snapshot reject the report. An additive top-level source EDB SHA is recorded (null when unavailable). This is file identity only, not proof of the active unsaved COM session, native shell connectivity or physical response. Two synthetic regressions cover changed EDB bytes and unreadable EDB fingerprints.

The manual grouping template retains the EDB digest and limit state from its source snapshot. It checks the EDB again before creating output and refuses to write if the digest has changed. The template still requires review before it can be used as source grouping evidence. Regression coverage is in `tests/test_grouped_wall_aw_ubc_seaoc.py`.

The optional ETABS geometry comparison first checks the story endpoints against its configured tolerance. It then compares every slice boundary within the common elevation range. This keeps a small endpoint offset within tolerance from producing a sample beyond one source's geometry. Regression coverage is in `tests/verify_esm_opening_etabs_crosscheck.py`.

The optional ETABS read checks the on-disk EDB hash before and after extracting geometry. Synchronization requires the same available digest in the OpenSees snapshot and the ETABS read before comparing wall sections. If the digest is absent or differs, the ETABS profile remains separate review evidence and the comparison reports the identity issue. A matching digest does not identify unsaved in-memory ETABS edits. Regressions in `tests/verify_opensees_first_nbc_sync.py` exercise a changed file during extraction and a mismatch across reads with a simulated COM session.
The canonical export's `00_SOURCE_MANIFEST/PROJECT_CONTEXT.json` records its
original EDB digest. Synchronization rejects an on-disk EDB that differs from
that recorded digest before using assembled input values. An older export
without the recorded digest still yields a geometry diagnostic, with the
optional ETABS comparison's source identity reported as unverified. The
grouping template stores both digests and indicates whether the current file
matches the recorded export digest. A missing recorded digest is visible
even when the EDB file itself is readable.
