# lintel_shear_demand_from_etabs.py — Lintel shear envelope and diagonal trigger from ETABS spandrel forces

**Python source:** [tools/lintel_shear_demand_from_etabs.py](../../../tools/lintel_shear_demand_from_etabs.py)
**Current Git blob SHA:** 9787a03a8c4140febd3a7d726f42aaa92f909ba9
**Review status:** Source content was inspected for these specific behaviors. Run on the user's Storey_13_Spandrel_Forces.xlsx; physical validation not executed.

## What this file currently implements
Reads an ETABS "Spandrel Forces" table, keeps the Combination cases, takes the largest |V2| over both ends and all combinations per spandrel and storey, and writes JSON and CSV with tau_ve, the NBC 105:2025 Annex A 5.5.2(a) / IS 13920 Cl. 10.5.2 trigger (0.1 sqrt(fck) ln/D), Vn = Vu/0.87 and Asd sin(alpha) = Vu/(1.74 fy) for fy 415 and 500 MPa. The workbook is not copied or committed.

## Explicit assumptions and known deficiencies
- Envelope of the exported ETABS combinations as given (including P-Delta and response-spectrum combinations); factors of the combinations are as defined in the user's ETABS model and have not been checked here.
- Geometry (2.0 x 1.5 x 0.6 m, fck 55.8 MPa) is the lintel wall-object geometry from the export; the ETABS spandrel-to-bay mapping (S1-S4 against W21, W22, W37, W42) is not confirmed.
- The diagonal angle and bar layout are not in the table, so only Asd sin(alpha) is reported. Not a design.

## Proposed diagonal schedule (added)
For every lintel (including the 16 below the trigger) the tool adds a PROPOSED schedule: Asd per diagonal group = Vu/(1.74 fy sin alpha) with an assumed alpha of 33 degrees (atan((1.5 - 0.2)/2.0), 100 mm bar-centre cover) and fy 500 MPa (IS 13920 permits 415, 500, 550; the project grade is not in the repository), then the fewest even number of bars (at least 4, at most 16) from D16-D32. The minimum bar count is common practice, not a registered code value. The schedule is unreviewed: fit in the 0.6 m width, anchorage (1.5 x development length), confinement and bar grade must be checked by the engineer.
