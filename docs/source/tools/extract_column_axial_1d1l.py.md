# extract_column_axial_1d1l.py — source documentation

**Python source:** [tools/extract_column_axial_1d1l.py](../../../tools/extract_column_axial_1d1l.py)
**Output used:** [docs/validation/20261202_COLUMN_AXIAL_1D1L_REBUILT.json](../../validation/20261202_COLUMN_AXIAL_1D1L_REBUILT.json)

## What it does
Builds the complete elastic model from a rebuilt export folder with `OPENSEES_GRAVITY_PROFILE=GRAVITY_1.0D_1.0L` (100 % dead plus 100 % live), runs the gravity preload and writes the compression force of every column (max of N_i and -N_j, kN) with section name and gross area. [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]. The NBC 105:2025 Table 5-1 seismic weight is a different case and is not used.

## Verification
The stored result came from the container rebuild of `Saved_Project_V156`: 32 physical supports, 20 load steps, applied and reaction totals 320047.788933 kN, total-reaction equilibrium error 1.8e-14 percent, 450 columns (300 of 1100x1100, 150 of 1250x1250). Compression ranges: 1100 section median 4805, 90th percentile 8592, maximum 11497 kN; 1250 section median 5873, 90th percentile 10807, maximum 11820 kN (4 of the 1100 columns carry about zero axial load).

## Limits
The rebuild uses default assembler policies (gross beam length, joint weight audit only), so its applied total is 8680 kN (2.8 percent) above the user's primary run (311367.31 kN). Column forces are therefore approximate. The solver PASS is a total-reaction balance only: no per-joint comparison at the 32 supports, no ETABS comparison, not native acceptance. Needs an export folder that is not stored in the repository.

[Module documentation index](../00_SOURCE_GUIDE_INDEX.md)
