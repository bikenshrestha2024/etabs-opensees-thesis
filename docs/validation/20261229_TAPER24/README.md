# M0–M6 elastic checks and the first Gorkha XY pier flags

[Workbook and report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_24/README.md) · [Previous six-layout review](../20261229_TAPER23/README.md) · [M5 Gorkha XY source](../20261227_DEPTH650_4000/QuickResults/Runs/03_M5_Gorkha_XY/README.md)

From the checkout root, run `python -B docs/validation/20261229_TAPER24/verify24.py` with Python 3.11 or later and assertions enabled. The verifier reads archived results only. Keep the Taper20, Taper22 and Taper23 studies alongside this folder. The generation scripts depend on the original local study environment.

## Evidence

- M4 adds 13 elastic stages, two modal sets, 12 spectrum cases, 148 signed and envelope source files, an independent quarter-load frame and seven reinforcement options at each of storeys 6 and 20. Actions preserves the original source digests. Model hashes distinguish all trials from P36.
- The 64 new M4 wall cuts and 192 previous cuts reproduce bending and torsion at the same section. The bending factors 1.005 and 1.05 are study settings. The 7Ø32 option at storey 6 requires checks of placement, confinement, development and force transfer. It has no approval for adoption.
- P36 includes the unannotated publisher-based method table, receiver data and 69,300 beam segment strain records. The report table keeps every ratio, status, role and run name. It clarifies the M5 whole-pier screen and the two horizontal steel labels. The native required steel field is blank where RC stress exceeds the limit.
- Readback records streamed SHA-256 and byte checks for the Gorkha XY M4 and M5 archives and the four matching Office files. The two GitHub result commits are 0df69ac9 and e82918aa. The offline verifier checks the receipts without downloading the archives again.

## Interpretation

The 1.30 demand multiplier belongs to this project's screen. [ANSI/AISC 341-22 H6.1 and H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) condition the plate shear resistance on the structural system, boundary members and web restraint. A plate embedded in the numerical wall does not by itself verify those conditions. Review connectors, elastic buckling restraint, anchorage and cyclic transfer. The plate trial holds force constant and cannot establish a passing wall section. The seven Taper17 layouts have no matched nonlinear acceptance record in this snapshot.
