# Failing wall panels are lintel-type wall objects above openings (ETABS export check, 2026-12-11)

## What was checked

The panels that dominate the force changes while Newton fails past 2.48 s (OpenSees elements 110469 to 110476, `E_SFI_MVLEM3d`) were traced to the ETABS export `Assignment_Export_ULS_3_storey_latest.xlsx` (sheets `Wall Object Connectivity` and `Point Object Connectivity`, user upload, not committed) through the ETABS node ids in `ETABS_to_OpenSees_Element_Mapping.csv`.

## Result (read directly from the ETABS export)

- OpenSees elements 110469/110470 belong to ETABS wall object 831: Story17, bay W42, x 14 to 16 m, y = 12 m, z 63.1 to 64.6 m, 2.0 m wide, 1.5 m tall, 0.6 m thick. The OpenSees build splits it into two 1.0 m panels.
- Wall heights in the export are only 3.8 m (275 objects) and 1.5 m (100 objects). The 100 short objects are bays W21, W22, W37 and W42 on every storey (25 each): wall pieces at the top of the storey with a 2.3 m gap below them and no wall object in that footprint. User statement: these are shear wall above an opening, and the ETABS model itself had failed in shear at that location, so the wall size was increased.
- Span to depth of each piece is 2.0 / 1.5 = 1.33 (deep, shear-dominated coupling or lintel member).
- Geometry screen: all 3,400 OpenSees panels passed; no duplicate node sets; no frame element touches the failing panels' nodes. A coordinate-level overlap test between objects was not run. The opening schedule is still unverified (`UNVERIFIED_NO_MANIFEST`).

## What this does and does not say

The failing panels are the 100 lintel objects modelled as E-SFI-MVLEM-3D wall panels with 2 macrofibres each. That family is the one repeatedly showing 2 to 5 times force changes within one step while Newton fails. This is a strong lead, not a proof of cause: panel stress and strain state, and the isolated-panel replay (Newton versus line search, other convergence test, other linear solver), are NOT run.

## Coupling-beam values: NOT yet applied

L112 (Naish, Fry, Klemencic, Wallace 2013, ACI Structural Journal 110(6), DOI 10.14359/51686161) is in the master index as "Full reading pending" and the PDF is not among the uploaded files, so no effective stiffness, shear stiffness, deformation capacity or residual strength value has been taken from it. A web search returned only the abstract, which lists those parameters as topics. No value is entered from memory. Needed: the L112 PDF (and the L112 companion paper, Part I, if available), then values go through `verified_source_values` with their table or equation numbers.

## Candidate modelling change (not made; needs the user's approval and L112 values)

Represent the 100 lintel objects as coupling beams (for example a nonlinear beam element with a shear hinge or the L112 modelling approach) instead of E-SFI-MVLEM-3D panels, connected to the adjacent wall piers. This changes the physical model, so it must be documented as a model hypothesis and compared against the current panel model; no runner, material or solver setting was changed here.

## Update: L112 read; candidate coupling-beam parameters (not applied to the model)

The L112 PDF was supplied and its text read (digest `LITERATURE/PAPER_DIGESTS/L112_digest.md`; figures and Part I not checked). The lintels have ln/h = 2.0 / 1.5 = 1.33, **below** the range the paper tested (2.4 and 3.33) and modelled (2.0 to 4.0). Values below are candidates only, each with its source location; none is registered in code.

| Item | Value in L112 | Source location | Caveat for ln/h = 1.33 |
|---|---|---|---|
| Effective bending stiffness, full-scale beam, diagonally reinforced, with slab | 0.15 EcIg (0.12 to 0.14 EcIg at half scale; conclusion 0.15 to 0.20 EcIg) | Effective stiffness and scale text, Table 1, Conclusion 1 | extrapolation recommended only for 2.0 <= ln/h <= 4.0 |
| NZS 3101 effective stiffness | EcIeff = A Ec Ig / (B + C (h/ln)^2); with h/ln = 0.75 this gives 0.41 EcIg (ductility 1.25) and 0.12 EcIg (ductility 6.0) | Eq. (1) with its A, B, C | coefficients as printed in the paper; our computation |
| FEMA 356 / ASCE 41-06 | bending 0.5 / 0.3 EcIg; shear 0.4 EcAcw (FEMA 356) | Introduction | code values the paper shows to be stiff for tested beams |
| Plastic rotation and residual strength, diagonally reinforced, ln/h <= 2.0 | a = 0.045 (V/(tw lw sqrt(fc')) <= 6.0) or 0.035 (>= 8.0); b = 0.065 or 0.055; c = 0.30; CP 0.045 or 0.035 | Table 5 | applies if diagonal reinforcement is provided; reinforcement type of the thesis lintels is unknown |
| Median damage rotations, conventionally reinforced, 1.0 < ln/h < 2.0 | yield 0.85 %, DS1 1.37 %, DS2 2.64 %, DS3 4.28 % | Table 3 | applies if conventionally reinforced |
| Residual strength after strength loss | 0.3 Vn | text after Fig. 4 | tested beams 2.4 and 3.33 |

Open before any model change: the reinforcement type of the lintels (diagonal or conventional), the lintel reinforcement quantities, the opening schedule, and whether a coupling-beam representation connected to the pier panels (moment hinges or a shear hinge with slip/extension springs, as in the paper's Fig. 5) is accepted as the model hypothesis. The change would be in `components/model/assembly.py` (shell loop, `SHEAR WALL` branch) behind a default-off option, and each comparison run needs about 80 minutes to reach 2.5 s.
