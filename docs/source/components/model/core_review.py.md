# Pier and coupling force review

## Paired openings

The [1.5 m sensitivity](core_trial.py.md) requires both seven-layout studies, matching configuration, active steel, proposed FVD pairs, concrete sizes, node mapping and mesh incidence. The 2 m report must match its model and configuration hashes. OpeningMembers uses the combined design for each geometry. A lower utilization after automatic bar selection does not isolate demand. OpeningGroups gives counts by state and case. OpeningTransfer pairs physical IDs and counts a flag in either seismic method once. OpeningResponse gives signed relative changes in global response. OpeningPins contains independent maximum magnitudes of the six local frame end actions at the device attachment points. These are host demands. The FVD is inactive in linear analysis and its own capacities remain untested.

Both V orientations use Eq. 6.1.2. Changing the apex changes the set of adjacent members. Select them again by connectivity for every run.

## Brace checks in the combined dashboard

[Government of Nepal, DUDBC, *NBC 105:2025 Seismic Design of Buildings in Nepal*, Annex B §6.1.1, printed p. 93](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) distinguishes X (Eq. 6.1.1, strict lower and inclusive upper limits) and inverted V (Eq. 6.1.2, upper limit only). SteelBraces uses full pin-to-pin length, K = 1, and the least radius. The design screen retains E = 200 GPa and fy = 345 MPa. The source elastic modulus is 210 GPa. Verify actual plate grade and equivalence under Annex B §2, printed p. 86. A higher E increases both limits by about 2.47% without reversing either conclusion. An FVD is outside this test.

**AdjacentCapacity** uses the saved RC reinforcement common to each layout's ordinary load cases. Apply [§6.2, p. 94, Eqs. 6.2.1 and 6.2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) as a sensitivity for this mixed RC and steel system. Recover G and E by the half-sum and half-difference of each signed ULS pair. Apply 1.1 × 1.25 × 2 = 2.75 to E only. Check both correlated signs for ESM and all eight P, My, Mz sign permutations for the unsigned MRSM envelope. Retain the governing vector per adjoining physical member and method. P is positive in tension. The fraction locates the cut on the named segment from I to J.

Use column ends and clear beam zones including beam midpoint cuts. Interpolate between recorded ends at the column faces. For columns use the existing IS 456:2000 §§25.4, 39.3, 39.6 interaction routine. For beams use the sum of two moment ratios at the same axial force with separate strong-axis curves for each sign and the symmetric weak-axis bar coordinates. This linear interaction is a research screen. A force outside the computed curve is flagged. Neither this screen nor independent envelope peaks certify equilibrium after buckling.

**TrialBars** reruns bar selection in memory with the same concrete dimensions and 49 load files, changing only the ULS seismic axial and bending actions of attached members. A single trial design serves both methods. Only the governing zone's bars are shown. The analysis forces stay fixed. No bars are transferred to the saved design. Verify confinement, shear and torsion, development, cage continuity, joint capacity, brace material certificates, post-buckling actions and connection details separately.

The full linear review produces StoreySizes, MemberSizes and Devices. Read physical dimensions once for both limit states. Dimensions and counts refer to source objects. The mesh readback lists individual solver elements. Each layout needs four model-bound response rows. Both the model and configuration must match the stored files. Proposed FVDs appear separately, with the same parameters required at matching work points.

MemberChecks reports two independent preliminary ULS designs. Each uses factored gravity plus its own 16 earthquake combinations. The MRSM results come from the matched design. The ESM comparison uses the same section routines with the separate static action files. ESM sizes must not replace MRSM sizes. Three beam stations can refer to the same object. A case label in a sizing row is the one reported by that calculation. A blank label means no individual governing case was recorded. See the [design basis](../nbc105/reinforcement_design.py.md) for limits on concurrent demand and detailing.


**Locations** reports one row for each pier or coupling beam shared by all seven models. The M0 through M6 columns contain current demand divided by the applicable stress limit. The counts distinguish flags repeated across alternatives from distinct members in one building. The worst percentage reduction is based on envelope demand at fixed geometry.

The guided displacement trial must pair with the NBC beam-shell reference using the same opening IDs. The original beam trial still pairs with the wall-shell reference. ShearSummary counts both newly exceeded and newly cleared members independently and reports the largest current use and controlling combination per layout and member kind. Keep the per-member ShearChanges and Core tables with this summary.

The Core table records the shear case, independent axial minimum case and both cut locations. Positive axial minimum denotes compression. IS 16700:2023 §8.5.8, printed p. 13, requires a reduced ceiling if any checked combination puts the pier in tension. Every coupling beam uses the reduced ceiling. For M45 the IS 456 Table 20 maximum of 4 MPa becomes 2 MPa. At fixed section the excess is max(0, V − limit × b × d / 1000) in kN for mm and MPa. The required drop divides this excess by V. For headers, using overall D gives an optimistic ceiling and a lower bound on the required reduction. A cage or diagonal detail cannot cancel an exceedance.

ShearChanges matches layout, member and type across the two runs, allowing the critical face or load case to change. A reduction in shear can coincide with higher utilization if the axial sign changes. Demand and axial peaks are independent component envelopes. Keep the 16 MRSM cases and factored gravity distinct from diagnostic ESM. This is an earthquake screen with no wind envelope.

The Braces table includes saved design actions and member utilization where both model hash and strength case names match the wall review. A blank maximum indicates that there is no matching brace result. See Progress for member counts.

[Source](../../../../components/model/core_review.py) · [Build the trial](core_trial.py.md)

Use **Run all checks → Pier, coupling & pending loads** in the shared window. The snapshot reads published results across M0–M6. Missing runs, unassigned actions and excluded cases remain distinct. Check the batch column for live stage names and errors. The independent direct results include saved reruns if their model and configuration match. Placement rankings from the original core do not apply.

The table uses the full gravity strength case and sixteen signed ULS MRSM cases. Every row is checked against the current model, source factors, 32 physical reaction tags and wall cut identities. V is the absolute envelope on both faces. Compression is positive in N_min. The case for peak shear can differ from the minimum axial case. Spectrum component extrema need not occur together. The ULS static comparison is ineligible as the sole earthquake design method here.

| Check | Reference | Interpretation |
|---|---|---|
| Rectangular pier strips | [NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99), Annex A §§5.1–5.2, pp. 76–77 | Minimum 300 mm in coupled walls, length/thickness ≥4. Adopt 0.8 times strip length for shear depth. No assumed flange credit. |
| Wall geometry | BIS, IS 16700:2023 §8.5.1, p. 13 | At 3.8 m storey height the minimum is 190 mm. Recheck any changes to height. |
| Nominal shear | IS 16700:2023 §8.5.8, p. 13 and [IS 456:2000 Table 20](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=74) | M45 limit 4 MPa, halved for tension under any combination and for coupling beams. A compression-only result is conditional on complete loads. |
| Header detailing | NBC Annex A §§5.5–5.6, pp. 78–80, Fig. 5-1 and IS 16700 §§8.5.2, 8.5.4, 8.5.7 and 8.5.11, Table 7, pp. 13–14 | Actual diagonal anchorage, confinement, opening bars, gravity support and longitudinal steel limits require drawings. At span/depth 2/1.5 verify 1.2% at each face. |

A gross-depth stress below 2 MPa cannot establish beam capacity. Check actual effective depth against the reported minimum using the effective bearing width. The trial width of 1.6 m projects 550 mm on each side of a centred 0.5 m pier. No cantilevered seat, embedded steel or local strut-and-tie system has been designed. No approval is inferred from the trial.

Two fixed-demand sensitivities quantify this concern. For the reference trial grid only, the no-spread column divides shear by the narrower of the two adjacent pier widths or header width, times the gross header depth. This hypothetical area illustrates dependence on the support detail. It cannot determine actual joint or bearing stresses. For piers at b = L/4 and d = 0.8L, solving 1000V/(0.2L²) ≤ τ gives L ≥ √(5000V/τ) in mm with V in kN and τ in MPa. Changing strip length changes clear openings, mass and force distribution. Any proposed length needs a new model.

NBC §§3.6 and 4.3, pp. 19–21 and 27 govern conditional actions. The geometry screen groups mesh segments by beam object. Review multi-object spans and cantilevers, prestress, column transfers and isolation against actual project documents. Missing liquid, snow or earth-pressure data do not establish zero load.

## Fixed core and initial analysis

The length rule of NBC 105:2025 Annex A §5.1(3), printed p. 76, uses the whole wall with its door openings, 12 m in X. `length_ratio` keeps the ratio of the single pier and `wall_length_ratio` that of the wall. Coupling beams are only the parts above the doors and have no wall length.

For every member, compare the largest absolute in-plane shear in ULS_GRAVITY with the same limit used for its full envelope. The gravity maximum may occur at a different face or elevation. Do not subtract these peaks to estimate the seismic component. A separate unfactored gravity run checks global equilibrium.

The Core table reports the NBC Annex A §5.2 rectangular pier stress ceiling separately from the IS 16700 §8.5.8 tension screen. The latter uses the minimum signed axial force across gravity and 16 ULS MRSM cases. It remains a limited envelope. The beam wall-limit comparison is a project sensitivity. NBC §5.5 uses diagonal design and confinement. The Anchorage table uses the trial 33° inclination and 36 diameter development assumption, 1.5 times that length into the piers. It checks centred straight-bar end positions and horizontal projections against the shortest pier, without allowing for transverse steel, adjacent openings or cover. Verify actual anchorage, simultaneous axial interaction and replacement steel on every edge under §§5.5–5.6 before design use.

## Column hoop selection and results

DesignFiles links the latest matching strength tables. Report original batch status independently of subsequent design exports, with column and joint flag counts.

## Recorder audit and stiffness review

ShearByMethod separates 1 factored gravity, 16 ULS ESM, 16 ULS MRSM, 8 SLS ESM and 8 SLS MRSM cases per layout. It freezes the supplementary reference from the 17-case ULS gravity and MRSM envelope. Counts overlap. SLS and ESM give demand comparisons only. The paired torsion comparison requires the same configuration apart from the validated candidate list.

## Section sizing and source wall

The section comparison uses Fixed G as its reference. It verifies topology, materials, supports, changes in section dimensions and other settings. The uniform rectangular mesh in this study contributes a quarter of each panel weight increment to each corner. Check vertical force increments against both saved gravity ledgers and mass changes at 9.81 m/s². This assembly check is separate from the NBC seismic mass calculation. The Sections table separates width, length, geometry and shear results. The 4:1 check is applied per pier as a review assumption.

The M5 sizing review reads complete gravity and ULS MRSM envelopes. It checks each additional pilot against the Fixed G parent and keeps layout and location keys separate.

NBCDesign lists only matching design tables that separate reference flags from NBC decisions. Rerun Design for a missing layout. IS 16700 §8.5.8 ratios are side references throughout the section comparison.

In References, follow **NBCDesign · wall** to Annex A §§5.1–5.2 and **NBCDesign · openings** to §§5.3–5.6. Check the bar arrangement against Figure 5-1 in Annex A. Keep that figure distinct from the building height figure in the main text.

**BraceNeighbours** follows NBC 105:2025 Annex B §6.2, printed page 94, Eqs. 6.2.1 and 6.2.2. For each ULS pair, half the sum recovers the gravity part and half the difference recovers the earthquake part. Apply 1.1 × 1.25 × 2.0 only to the earthquake part. The output gives independent absolute maxima of axial force and both moments across the recorded segment ends. These peaks cannot be used together for interaction. The table identifies adjacency by shared node ID with an active brace. Review any offset or link-mediated joint separately. Applicability to an RC outrigger frame and connection strength remain open.

When the latest reinforcement design includes both limit states, the recorder view reconstructs the separate MRSM ULS sensitivity from the original signed forces in memory. It does not link combined reinforcement files as the MRSM-only design. See [the schedule](../nbc105/sizing_schedule.py.md) for the combined checks.

## Inverted-V centre wall study

The core report distinguishes the two outer Y lines from the centre Y line. All three thicknesses are listed in order at the transfer storey. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.
