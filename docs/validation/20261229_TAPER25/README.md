# Gorkha force and displacement comparisons

[Workbook, Word report and data](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_25/README.md) · [Seven-layout Taper17 evidence](../20261229_TAPER24/README.md)

This snapshot covers 14 Loma Prieta and 10 Gorkha P36 windows. The latest three are M1 YX, M6 XY and M2 YX for Gorkha, published in ffd00e80, 221ae88f and 10817af2 respectively. For each window the ZIP, Excel and Word downloads matched the recorded byte counts and SHA-256 digests. Published contains report metadata and Readback contains the independent download measurements. See the [original window receipts](../20261227_DEPTH650_4000/Build/Published) for the archive identities.

Run `python -B docs/validation/20261229_TAPER25/verify25.py` from the checkout with Python 3.11 or later. The offline check verifies the frozen files, report index, method counts, paired pier and plate results and device work. Run the [previous verifier](../20261229_TAPER24/verify24.py) for the static analyses. The historical Study25 scripts document processing from the separate local study workspace. Rebuilding from full histories needs that workspace. The verification scripts need only this checkout.

The P36 folder preserves the original method rows and compressed all-beam peaks. The indexed table adds three M5 explanations without changing numerical values or decisions. Checksums.json also identifies intermediate exports kept outside the repository. Hashes.json covers the evidence distributed here. The report index covers the workbook, Word file and their data tables.

A whole-pier shear screen, the sampled interaction of one plate cut and a concrete-only stress comparison use different demands and references. They do not give interchangeable section decisions. The nearest saved plate sample is explicitly identified when the all-step pier peak was between samples. M0 Gorkha YX has only three plate channels. The remaining recorder limitations are in Response.csv. The axial stiffness pair was still running at this cutoff.
