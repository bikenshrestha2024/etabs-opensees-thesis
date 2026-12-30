# Storey 25 column comparison at fixed forces

[Source](../../../../validation/20261230_T1_INTERACTION/column.py) · [M2 member audit](../20261230_FVD_T1/members.py.md) · [Section comparison](../../../../validation/20261230_REVIEW49/Columns/pmm49.py)

Run from the repository root with Python 3.12 and assertions enabled. Use a new destination outside the live study. The script needs the original local T1 model, elastic result folders, verified reinforcement, nonlinear histories and previous M2 summaries. It starts no analyses and changes no job or queue.

```powershell
python -u -B -X utf8 docs/validation/20261230_T1_INTERACTION/column.py ../outputs ../outputs/T1_INTERACTION/ColumnReplay
```

## Geometry and evidence

Columns 193 and 199 extend from 95.8 to 99.6 m at plan coordinates (0, 6) and (24, 6) m. End I is the lower end. Each 1,300 mm square M45 column has 20 Fe550 bars of 36 mm diameter. The installed transverse schedule records 12 mm links at 75 mm pitch. The 24-bar variant adds one bar at each face midpoint. The 28-bar variant uses the existing project cage with eight more bars than the original. The steel increases by 4,071.5 and 8,143.0 mm², respectively. Neither alternative changes the solved frame. The check leaves redistribution, confinement, tie arrangement and reanalysis open.

The model, configuration, schedule and elastic summary are checked against separate layout receipts. Each finished interval binds its identity, completion and binary member history. A second SHA-256 value binds the concatenated lowercase hexadecimal hashes for the five recorder files in FILES order. Column tags, axial sign, native extrema, time stamps and final actions reconcile to the stored inputs. M0 through M3 share the input motions and schedule. Their Loma Prieta XY ULS windows span 4.355 to 9.855 s. This comparison includes no matched M4 or M6 nonlinear histories.

## Reading the six tables

- **ColumnEnds.csv** contains all 900 installed M2 ends and eight additional rows for the two alternate cages on the two selected columns. **ColumnFlags.csv** lists the five observed M2 values above one, all at the upper end of 193.
- **CommonEnds.csv** contains both ends of 193 and 199 for three cages and four completed layouts. The M2 subset repeats the corresponding rows of ColumnEnds for comparison. Count it only once. Each layout has 276 simultaneous member records, with 2,274, 2,262, 2,249 and 2,275 axial states for M0 through M3 respectively.
- **ColumnBars.csv** specifies each bar coordinate in millimetres, individual area and total steel for each cage.
- **ColumnElastic.csv** gives 180 governing rows across M2, M4 and M6 for the same selected ends and cages. Each row retains the governing case and earthquake signs in axial, My, Mz order. The 49 saved folders give 121 vectors per end after gravity and signed ESM and MRSM combinations. **ColumnEvidence.csv** gives the verification hashes and installed peaks for those folders. Reconstructed elastic uses match the published values except where the separate 25% frame controls in the archived summary. This affects other columns only, 36 in M4 and 40 in M6. No extra frame solve was launched.

## Simultaneous samples and bounds

**sample_max** uses coincident recorded compression, My and Mz from the member history. **above** counts samples exceeding the project interaction reference. **upper_bound** uses each accepted axial value and the two independent native absolute end moment maxima. Each moment is multiplied by 1.00001 and increased by 0.0001 kNm to allow for printed precision. At fixed axial load the interaction terms increase with moment magnitude. Taking the larger result from that corner and zero moments also covers the low eccentricity branch. The comparison allows 1e-7 in peak ratio for decimal versus float32 axial precision. **bound_above** counts axial states whose enclosure crosses unity. A bound over one is inconclusive. The independent extrema cannot establish an actual coincident overload or its time.

In the four windows, the installed 193 J exceeds unity in M0, M1 and M2. The installed 199 J exceeds unity in M0. The global sampled peak with 24 bars is 0.883291, while the bound at 199 J reaches 1.015472 in M0 and 1.010955 in M2. With 28 bars the largest sampled ratio is 0.767110 at 193 J and the largest bound is 0.876872 at 199 J, both in M0. These ratios describe a fixed-force numerical comparison only.
