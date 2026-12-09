# ETABS-linked Excel adapter — source guide

Source: [etabs_linked_excel.py](../../../../components/equivalent_static/etabs_linked_excel.py)

## Role
The ESM GUI's **ETABS Linked Equivalent Static** mode invokes `run_etabs_excel()`. It loads the user-selected original Windows ETABS NBC 105 integrated Python engine without embedding or replacing the engineering formulas. ETABS OAPI reads the existing EDB; the original calculator workbook is copied and populated, and the original engine computes the X/Y Aw, adopted T, C and k.

## Input provenance
User-selected EDB, workbook (.xlsx), legacy Python engine, separate output folder. No ETABS analysis or EDB edits and no response-spectrum scaling. Generated workbook and provenance audit contain SHA256 source identities, wall count, condition and numeric results.

## Validation
A correct Excel output is not a completed model-equivalence or NBC 105 design-acceptance check. Independently check pier/spandrel opening geometry, ULS/SLS, ETABS vs OpenSees seismic weights, modal periods and base reactions. Tests: [dual ESM adapter smoke checks](../../../../tests/verify_esm_dual_module.py).

## Engineering limitation
Original source engine and workbook are selected locally; they have not been tested in GitHub-hosted CI against the user's Windows ETABS model.

## Direct wall thickness check (2026-11-07)

`direct_wall_thickness_inventory(sap)` reads every wall-oriented area object's property and its **numeric** `PropArea.GetWall` thickness. Section names such as "Outrigger Wall 250" are never parsed. `check_excel_wall_thickness` compares each Excel `NBC Calculator!G<row>` thickness the original engine wrote against those values (0.5 mm tolerance). The result is stored in the provenance JSON as `direct_thickness_check`. A MISMATCH sets the audit status to `THICKNESS_MISMATCH_DO_NOT_USE`, and the ESM and modal windows then refuse to use that Aw.


## ESM route identity and reviewed wall basis

The grouped workflow checks the source EDB hash and uses the linked engine's native first-storey wall audit and verified wall rows. The legacy all-storey plan projection can put real lintel shells over their own door gaps. The grouped adapter checks the native vertices of excluded spandrel shells along each door and rejects intrusion below the door head. It records the first-storey geometry with the generated workbook, selects the static spectrum and checks the calculated Aw against the reviewed grouping. The original calculator remains the source template. The auto comparison verifies completed direct case files, linked workbook and EDB hashes, model fingerprint, matching Aw and matching code inputs before publishing Aw, adopted period, k and Cd.


## 2026-11-23 — Stage-owned new review files from legacy selections

The selected native/legacy analysis-output folder remains a **read-only source** for historical case evidence. `stage_review_owner(export_dir, selected_output, stage)` maps new review publication under the owning `03_ESM` or `05_MRSM` stage when the GUI selected an old `OpenSees_Analysis_Results` location or another stage within the same export. Existing canonical run folders preserve their own local `07_EXPORT_ZIP`; explicit outside-export custom locations remain opt-in overrides. The ESM legacy route comparison writes to `03_ESM/COMPARISONS`, and seismic review ZIPs to `<stage>/07_EXPORT_ZIP` with snapshots in `<stage>/REVIEW_SNAPSHOTS`. No existing files are moved or invalidated; see `tests/test_stage_owned_seismic_legacy_routing.py`. This is **folder provenance only**, not native structural acceptance.


## Reading completed direct ESM batches

When the ETABS-linked route finishes after the direct route, the comparison reads the newest applicable batch receipt from the source export's `03_ESM/STATUS` or the selected case's historical `ESM_Runner_Status`. A shared receipt must identify a runner in the exact selected limit-state folder or its historical counterpart. A matching mixed ULS/SLS batch is reviewed as a whole. Newer incomplete or unbound receipts block the comparison when their scope cannot be excluded. An explicit output outside the export uses only its own `ESM_Runner_Status`. The comparison checks the saved result, source model, and linked workbook before publishing. [Output routing regression](../../../../tests/test_esm_single_output_owner_20261123.py)
