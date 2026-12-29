# Depth650 evidence for the 30-window sizing review

[Review and download files](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_27/README.md) · [Previous trial evidence](../20261229_TAPER26/README.md) · [Raw publications](../20261227_DEPTH650_4000/)

Run `python -B docs/validation/20261229_TAPER27/verify27.py` from a full checkout with assertions enabled. It reads only local evidence, the report index and previous snapshots. The check covers report hashes, Office integrity, quoted values, archived model IDs, 30 receipts, the four additional result sets, 99,000 segment rows and 22,500 beam peaks. Large histories remain in their original release assets. Use the URLs and SHA-256 in Windows.csv. Readback stores the twelve fresh download checks for M5/M6 Gorkha YX and M0/M1 Chi-Chi XY.

## Reproduction boundary

The Study27 scripts are the postprocessors used for this specific snapshot. The offline verifier is independent of the solver. Regenerating the source tables requires the original working tree and completed histories under outputs, the previous study templates, the Taper17 exports and the original Office build environment. Keep earlier study directories and frozen IDs. The scripts do not submit jobs.

1. Inventory/audit_sizes.py compares exported P36 and Taper17/Cage17 models to the completed inputs. modal27.py checks the archived nonlinear motion and initial modes.
2. WallStudy/wall27.py recalculates gross RC checks and samples simultaneous N, M and V. grade27.py verifies scalar interaction values at the nominal controlling times. envelope27.py reads the same recorded channels independently and searches all times and cuts at each trial strength and gauge. The 335 MPa case is a sensitivity assumption. No certified grade is inferred.
3. collect27.py, gorkha27.py and compare27.py reconstruct the P36 audit. P36/MethodChecks.csv is the raw extract. The report annotates the M5 shear event while preserving the source ratios. Compare whole-pier peaks and sampled steel resultants separately.
4. Study27/issue27.py and add_tabs.py prepare the workbook. Run ver21.mjs with the artifact runtime and pkg21.py with the spreadsheet skill path. report27.py writes the Word study. Inputs include the accompanying References.csv and Decisions.csv from the report folder and the previous Study26/Axial tables.

The revised plate envelope does not update stiffness, mass, gravity or dynamic demand. Approval requires matched reanalysis and an applicable composite design basis. The two in-plane-only and six shear-only histories remain marked for repeat.
