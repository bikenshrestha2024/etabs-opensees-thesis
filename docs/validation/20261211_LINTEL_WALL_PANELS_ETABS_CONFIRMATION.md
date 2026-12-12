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

## Update: low aspect ratio coupling-beam literature (L180, L181) and the stiffness bracket

Two further papers were supplied and read (digests `L180_digest.md`, `L181_digest.md`; figures not checked; both added to the master index with pointer-only notes).

**L180, Vu, Li and Beyer (2014), Engineering Structures 76, 371-382.** Effective stiffness ratio kappa = Ie/Ig in percent (equivalent flexural stiffness that reproduces the combined flexural and shear drift) with l/d the aspect ratio, rho in percent and fc' in MPa:
- Conventional, Eq. (30): kappa = 0.67 (1.8 l/d + 0.4 (l/d)^2) (0.9 + 0.7 rho_v + 1.1 rho_s) (0.5 + 11/fc').
- Diagonal, Eq. (31): kappa = 0.65 (1.6 + 0.9 l/d) (0.4 + 1.7 rho_sd) (0.7 + 14/fc').
- Both equations were re-evaluated here against the paper's own tabulated predictions (Paulay B311 5.16 against 5.15; Binney B395 4.00 against 4.01) before use.
- Tested beams with l/d 1.0 to 1.5 (Table 5, diagonal) show kappa_exp of 1.2 to 4.1 percent (CB-2A 1.24, D30 2.60, Galano P05 to P12 3.2 to 3.5, B395 4.07).
- For the lintels (l/d = 1.33; reinforcement unknown) the equations give kappa of 2.9 to 4.7 percent for a conventional layout (rho_v 0.5 to 0.9, rho_s 0.5 to 1.0, fc' 30 to 40 MPa) and 2.4 to 6.3 percent for a diagonal layout (rho_sd 0.5 to 1.5, fc' 30 to 40 MPa). These ranges are scenario values, not lintel data.
- Definition caution: for the same Naish specimens Table 5 gives kappa_exp 7.2 percent (CB24F) while L112 gives about 12 percent at yield, so L180 and L112 stiffnesses are not interchangeable. The 0.15 EcIg from L112 is the upper end for l/d 2.4; at l/d 1.0 to 1.5 the literature value is several times lower.

**L181, Galano and Vignoli (2000), ACI Structural Journal 97(6), 876-885.** 400 x 150 mm beams, shear span to depth 0.75 (clear span to depth 1.5), rho_l 0.524 percent, concrete 40 to 54 MPa. Monotonic Table 2: conventional (P01) yield rotation 8.42e-3, ultimate 50.89e-3 rad, ductility 6.04; diagonal (P05, P10) ultimate 65.41e-3 and 62.04e-3 rad, ductility 7.77 and 8.00; rhombic (P13) 83.63e-3 rad, ductility 9.31. The conventional layout failed abruptly by stirrup failure shortly after yield; diagonal layouts kept strength to larger rotation. No effective-stiffness ratio or hinge model is given.

**Reinforcement type (adopted as literature default, not lintel data).** The user's instruction was to take the layout from the literature. A web extract of ACI 318-19 states that coupling beams with ln/h below 2 are to carry two intersecting groups of diagonal bars (the code text and its shear-stress condition were not checked here), and the tests above favour diagonal layouts at this aspect ratio, so the diagonal case is the primary scenario and the conventional case the alternative.

**Consequence for the replays.** The elastic-lintel candidate scales shell E (membrane and shear together), which matches the L180 equivalent-stiffness definition better than the L112 flexural value. The L112-based 0.15 factor is therefore the stiff bracket and about 0.04 the literature value for l/d 1.0 to 1.5. The replay at 0.15 is running; the 0.30 replay was stopped and replaced by one at 0.04. These are diagnostic runs of a model hypothesis: they have no yield or capacity limit, are not ETABS equivalence and are not an acceptance model.

## Elastic-lintel comparison replay: interim result (to 2.39 s)

Run `lintel` (all 100 lintel wall objects as ElasticMembranePlateSection at 0.15 Ec, Kobe RSN1120, dt 0.01 s, default recovery):

- First Newton rejection at 2.38 s (baseline: 2.48 s). NewtonLineSearch recovered that step; progress reached 2.39 s with `failed_attempts=1`.
- Top force-change panels in the 2.35-2.38 s snapshots are ground-storey wall panels (108562-108568, 113771/113773, 112777, 114248/114253/114255/114262; z = 0-3.8 m, x = 6 and 12 m). None of the 44 distinct ranked elements belongs to a lintel wall object.

Reading: with the lintels elastic at 0.15 the Newton failure was not removed and moved earlier, and the leading panels are base panels. This weakens the lintel-only hypothesis. The lintel association in the baseline (63 % of top-30 slots at t >= 2.5 s) stands as an association, not a proven cause. Run `lintel04` (factor 0.04) was at 2.20 s with no failures when this note was written; its result is pending. Not an engineering acceptance result.

## Elastic-lintel comparison replays: result at stop (both runs ended by container restart)

Neither run finished: `lintel` (0.15 Ec) stopped at 2.46 s, `lintel04` (0.04 Ec) at 2.66 s. Scratch run logs and snapshots are not committed.

- 0.15 Ec: Newton rejected at 2.38, 2.39, 2.42 (line search also failed), 2.44, 2.45, 2.46 s (first rejection earlier than the 2.48 s baseline).
- 0.04 Ec: no failure to 2.61 s; Newton rejected at 2.62 and 2.64 s, recovered by NewtonLineSearch (first rejection later than the 2.48 s baseline).
- Force-change ranking in the failing windows: 0 of 570 ranked slots are lintel wall objects. 0.04 Ec window 2.55-2.66 s: panels 112235, 112233, 112249, 112263, 112261, 111887, 111873, 111901 (x 12-12.8 m, y 6 m, z 60.8-68.4 m). 0.15 Ec window 2.38-2.46 s: 110429, 110430, 110480 (y 12 m, z 44.1 m), 110315, 110317 (x 10 m, y 6 m, z 44-48 m), ground panels 108574, 109455, top panel 114071.

Reading: over-stiff lintels contribute (softer lintels delayed the first failure), but they are not the sole cause; the failure moves to ordinary wall panels. Open: isolated-panel test (Newton vs line search vs other convergence settings) and a 0.04 Ec rerun to 3.0 s. Not an engineering acceptance result.
