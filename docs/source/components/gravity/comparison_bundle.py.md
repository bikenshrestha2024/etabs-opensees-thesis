# Gravity evidence bundle — source guide

Source: [comparison_bundle.py](../../../../components/gravity/comparison_bundle.py)

Read-only tool. Packages actual assembled ETABS→OpenSees source-export audit files and existing OpenSees gravity-result JSON, with optional independently exported ETABS JSON. Each copied source receives a SHA256 fingerprint, including oversize files that were not included in the ZIP. Does **not** run either solver or silently assume matching loading.

Outputs: `Gravity_ETABS_OpenSees_Evidence.zip`, `Gravity_ETABS_OpenSees_Evidence/EVIDENCE_MANIFEST.json`, copied source audits, and direct numeric CSVs for OpenSees nodes, support reactions and 12-component beam local end actions (when recorded).

The GUI **Bundle gravity evidence ZIP** button supplies the source export, run folder and optional ETABS results. The ETABS JSON structure is preserved verbatim for independent normalization. Missing data are explicitly inventoried. Source loads, member force directions and stiffness properties still require the matching ETABS case for validation.

The publisher reuses a checked review folder and ZIP when the selected run, source files, ETABS reference and report contents match. A changed evidence set gets the next version. The application log is a snapshot, with later entries available in `01_LOGS`. The generated support workbook’s values are also kept in CSV and JSON, so Office save timestamps do not generate a new version. The generic case scan skips processing sidecars, review folders and prior uploads. Solved results, solver logs and comparisons keep their owning paths.

The archive export is a data capture step, NOT a pass/fail engineering equivalence test. See [gravity comparison instructions](../../../review/GRAVITY_ETABS_COMPARISON.md). Regression: [verify_gravity_comparison_bundle.py](../../../../tests/verify_gravity_comparison_bundle.py).
# Workbook evidence and archive layout

The Gravity GUI publishes the expanded evidence under `06_REVIEW/Gravity_Evidence` and its versioned archive under `07_EXPORT_ZIP/Gravity_Evidence_Upload`. The publisher stages each artifact on its destination filesystem, checks the ZIP CRC, and uses the shared exclusive report publisher for the ZIP. If publishing the ZIP fails, the publisher rolls back the newly expanded folder. An archive created by another process keeps its name and contents, and a retry can select the next revision. The GUI updates `LATEST_GRAVITY_UPLOAD.txt` after the publisher returns a complete pair. [Shared report output contract](../inputs/output_contract.py.md)

Before reusing a revision, the publisher checks that the regular files in the expanded folder and the unique ZIP entries each match `packaged_files`, `EVIDENCE_MANIFEST.json`, and the three package notes. It then checks the recorded SHA-256 values and compares the manifest and notes between the two outputs. Missing, extra, linked, or duplicate entries in the applicable output prevent reuse. The previous revision remains available and the publisher builds or reuses a verified revision. Keep supplemental evidence beside the package folder so the automatic reuse check can verify the original inventory.

`LATEST_GRAVITY_UPLOAD.txt` stays in the workspace as a navigation pointer. The collector excludes it from uploads, including when a legacy flat solver run shares the workspace root. Changing the pointer alone no longer triggers a new archive.

The organized archive reads the selected saved case and its digest-matched comparison when available. Current slab formula manifests bind model data, config and workbook digests. Older manifests can still be included as `legacy_config_bound` evidence.

The selected solver case supplies `direct_comparison` when its direct ETABS results are available. The evidence folder and ZIP store one copy of each byte-identical artifact. The manifest's `archive_aliases` maps each additional logical path to its stored member and records the byte count and SHA-256. `EVIDENCE_FILE_PATHS.txt` shows the same path mapping. Distinct artifacts retain their own entries.

The primary 32-support scorecard accepts workbook-derived vertical reaction screening when the original workbook SHA and every saved OpenSees reaction and ETABS point mapping agree. An unsolved 76-support sensitivity case is optional for the primary package. Source fixity, local reaction differences and overall ETABS equivalence remain independent checks.

## 2026-12-05 — bind the 76-point diagnostic pair

Before substituting a separately solved 76-point diagnostic result, require full-gravity profile on both runs, a nonempty matching recorded model path, and the established applied-load comparison. If either run supplies solver fingerprints, both must carry identical model/input maps with valid script, data, config and topology hashes; the script hash must agree with the map, and the topology SHA must agree with the exact bytes parsed for this audit. Conflicting or partial fingerprints block substitution and are reported as missing comparison evidence; raw results remain packaged. Two old runs without any recorded solver hashes retain their historical diagnostic table, explicitly labelled LEGACY_UNBOUND_DIAGNOSTIC with missing required source-identity evidence. This verifies recorded agreement and the selected topology, not current native EDB/workbook identity or physical equivalence. No change to force calculation or 32/44 classification. Regression: `tests/verify_gravity_comparison_bundle.py`. Isolated Python replay of the old and proposed selection logic: 1/5 passed before, 5/5 after; actual production CI pending.
