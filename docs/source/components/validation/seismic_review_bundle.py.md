# Consolidated seismic evidence review package

**Canonical source:** [`components/validation/seismic_review_bundle.py`](../../../../components/validation/seismic_review_bundle.py)

## Purpose

The `bundle_seismic_review` function saves a review snapshot and upload ZIP for the selected ESM or MRSM calculation. Project ESM publishes to `03_ESM/REVIEW_SNAPSHOTS` and `03_ESM/07_EXPORT_ZIP`. The SHA-256 manifest lists each collected file and the original paths of byte-identical files. `RESTORE_DUPLICATES.py` reconstructs the duplicate paths in an extracted ZIP.

The archive contains `Source_Provenance`, `OpenSees_Direct`, `ETABS_Linked`, `ETABS_Native` when supplied, and the normalized Excel template under `Comparisons`. When a historical ESM path points to the same case as an existing canonical run, both selections collect the canonical results and the exact legacy case's original evidence. The batch status and logs accompany the selected run when each recorded runner path and SHA-256 matches.

ESM provenance comes from the selected model export's top-level artifacts, with its own organized ETABS export as a fallback. The scanner skips historical reviews and other model builds. The manifest lists individual ESM files above the existing 150 MiB upload limit before any staging.

Automatic and manual ESM and MRSM reviews reuse an existing snapshot and ZIP when the source files, normalized template rows, and evidence manifest match and the archive passes integrity checks. The template fingerprint covers cell data, so a new Excel timestamp alone has no effect. Changed evidence or a damaged archive produces a new revision with its own saved path. MRSM retains case-local review publication.

The expanded snapshot and ZIP are staged under their destination directories. The exporter reads and verifies each archive member before publishing either artifact. Exclusive ZIP publication preserves a competing archive and rolls back the new snapshot on failure. The locators update after publication succeeds. [Shared output contract](../inputs/output_contract.py.md)

## Engineering data contract and limitations

An original ETABS-linked calculation workbook (source Aw and adopted period) is not a response result from ETABS analysis. The separate ETABS Native tab remains blank absent native ETABS results, and must not be represented as validated. The code does not read or alter source EDBs.

The ESM solver now exports original-point crosswalk plus all-node displacement increments, plus a model-hashed metadata sidecar. The normalized collector includes only current-state/model-verified ESM records and differentiates cumulative *applied* floor forces from section-cut *recovered* story shear. OpenSees CQC envelopes are peak modal combinations; they are not simultaneous signed responses. Source `etabs_comparison.save` and `etabs_direct_api.extract_from_sap` remain the explicit native comparison route, after case, location, and response basis review.

**Validation gate:** no source model/EDB/hash/case/spectrum/scale/mass/stiffness equivalence is established merely because an archive exists. ESM eligibility (NBC105:2025 §3.2.1), site Vs30, and Excel Aw openings remain separate mandatory review gates. MRSM native ETABS comparisons require verified mapping, and unsolved/missing native results are not replaced with zero.

## Test

`python tests/verify_seismic_review_bundle.py`; the CI quality workflow executes this regression, source-guide inventory, gravity audit and broader controls. The native Windows ETABS integration is still a project-specific manual verification step.

## Security and packaging

No cloud upload occurs. The ZIP is created locally, not automatically published. Original source data, EDB and users' other private folders are not mutated. The reconstruction helper verifies SHA256 before copying content. Exclude previous evidence bundles and long-recursive scanner paths to avoid runaway copies and incorrectly inflated uploads.


## 2026-11-23 — Stage-owned new review files from legacy selections

The selected native/legacy analysis-output folder remains a **read-only source** for historical case evidence. `stage_review_owner(export_dir, selected_output, stage)` maps new review publication under the owning `03_ESM` or `05_MRSM` stage when the GUI selected an old `OpenSees_Analysis_Results` location or another stage within the same export. Existing canonical run folders preserve their own local `07_EXPORT_ZIP`; explicit outside-export custom locations remain opt-in overrides. The ESM legacy route comparison writes to `03_ESM/COMPARISONS`, and seismic review ZIPs to `<stage>/07_EXPORT_ZIP` with snapshots in `<stage>/REVIEW_SNAPSHOTS`. No existing files are moved or invalidated; see `tests/test_stage_owned_seismic_legacy_routing.py`. This is **folder provenance only**, not native structural acceptance.

## 2026-11-23 — canonical ESM versus case-local MRSM evidence ZIPs

For the source export's `03_ESM/RUNS/ULS|SLS/<model>` selected response directory, automatic **ESM** evidence now publishes review snapshots to `<export>/03_ESM/REVIEW_SNAPSHOTS` and ZIPs to `<export>/03_ESM/07_EXPORT_ZIP`. An arbitrary selected subdirectory inside the same ETABS export cannot create a fresh `Seismic_Review_Packages` or `07_EXPORT_ZIP` under an ESM solver-run folder. This restores the same stage-level output owner used by ESM's combined exporter.

An explicitly selected external ESM output directory remains an override. Existing source and legacy ZIPs remain available.

Temporary-filesystem coverage for ESM routing is in `tests/test_stage_owned_seismic_legacy_routing.py`.

# Canonical MRSM review folders

Select the MRSM run or its `02_RESULTS` folder to collect the same evidence and reuse an unchanged archive. The expanded review lives under `06_REVIEW/Seismic_Review_Packages`, with its ZIP and archive pointer under `07_EXPORT_ZIP`. The review includes the selected run's input manifest, logs, results and reports. It excludes timing sidecars, prior packages and unrelated rebuilt model files. The packager checks the original model digest when the case manifest records it and verifies staged archive contents before publication.

A canonical MRSM review also includes the approved native ETABS CSV and its mapping and provenance when the original EDB, assembled model, CSV and mapping hashes agree and a reviewed response row matches a saved MRSM case, axis and state. The archive preserves the verified CSV bytes. In the absence of such evidence, the comparison template remains available for later review.
