# Review 57 · Trial 3 coupling diagonals

**The 0.94 maximum is reproducible for the revised elastic comparison. Anchorage length alone also fits the nominal 2 m seat.** Those two checks leave a tight roof projection, wall reinforcement conflicts, transverse restraint and nonlinear response unresolved.

The updated Trial 3 table has 72 headers with Ø32 diagonals. The other 28 retain Ø36. This supersedes the earlier Trial 3 roof description of 10Ø36 at 9.6° for this check. The audited table is `OutriggerBeams/T3/Tables/WallAndHeader.json`, SHA-256 `de2161854a32a4e15ecae0a62a33da68d6d22568c90780d00b73ac137ba8f157`. The model has a 600 mm M45 wall, Fe550 bars, 55 mm central plates on storeys 1–5 and 36 mm above, with 600 × 1,500 mm coupling beams over 2 m openings. The plate stops at the opening. Each outer pier provides 2 m. Each shared 4 m pier allocates 2 m per header.

## What the ratios measure

|Storeys|Bars per slope|Angle|Design V, kN|T3 elastic|Old simultaneous samples|Old independent peaks|
|---|---:|---:|---:|---:|---:|---:|
|1–10|14Ø32|24.75°|4,511.19|0.94295|1.46994|1.48096|
|11–17|10Ø32|27.75°|3,583.67|0.83025|1.47421|1.51851|
|18–24|6Ø36|29.00°|2,833.54|0.82871|1.34593|1.35997|
|25|12Ø32|10.15°|1,627.62|0.85399|1.01796|1.01917|

**Trial 3 elastic.** All 100 checks are below 1 for this comparison. M5 governs at the left face of X12_Z14.5_gap8-10, storey 4, ESM_ULS_E_X_NEG_PARALLEL_XEplus. V = 3,758.13 kN, N = −1,054.59 kN and M = −3,767.67 kNm give 0.94295456. The script uses 33 ULS action sets per layout, 231 files and 46,200 faces. Static actions remain paired by combination, object and face. MRSM uses the greater absolute value from corresponding signed pairs for each component, equivalent to |G| + |E| in the [Trial 3 comparison](../20261230_OUTRIGGER_BEAMS/check_trials.py). Those components are CQC envelopes. The TBI model supplies elastic actions. The revised bar table supplies the denominator.

**Earlier buildings.** Applying the new bar strengths to 59 archived motion intervals places 90 of 100 openings over one at a simultaneous saved sample and 91 over one using independent maxima. These are fixed-force comparisons. None measures a nonlinear response of the revised Trial 3 building. The largest sample comes from L5R40 M5 Kocaeli YX at 4.245 s, object 463, X6_Z46.5_gap8-10 on storey 12. The magnitudes are 4,005.83 kN shear, 2,322.90 kN axial and 4,060.95 kNm face moment. The independent maximum occurs in a different opening under common T1 M3 Loma Prieta XY. Old hinge strengths limited these archived shears. Shear alone exceeds the 0.87 design comparison in 88 openings. The maximum shear ratio of 1.14944 corresponds to 1.000014 of nominal hinge strength. This is close to yield and does not establish cyclic failure.

For each combination or sample, the index is max(|V|, 2|M|/L) divided by 1.74 fy As sin α, plus |N| divided by 1.74 fy As cos α, with consistent units. L is 2 m and As is per diagonal. Archived face moment takes the larger end magnitude from the midspan action and ±V L/2. The equation is a project interaction comparison. [NBC 105:2025 Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102) gives the diagonal shear equation and requires the diagonals to resist the other applicable actions. The study checks both signs of axial force conservatively.

## Where the geometry becomes tight

For two bar columns in each inclined group, nominal width is 3d + 2t and height is (n − 1)d + 2t, with bar diameter d and tie diameter t. The bar and tie counts come from the table. Actual row positions and intersections are assumptions. Using the project's 1,920 mm working seat and extending the [Table 4.3 Fe500 length for M40 and higher](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) in proportion to yield gives 1.5 × 36 × 550/500 = 59.4 diameters. This is a Fe550 sensitivity. The table has no Fe550 row.

With height H normal to the bar, the horizontal projection uses 59.4d cos α + H sin α / 2. The face ordinate uses 1,000 tan α + H/(2 cos α). Add 59.4d sin α to check the vertical tip. Face and roof clearance include 40 mm cover. The interior tip uses half the shortest floor spacing, 1,900 mm.

|Storeys|Nominal working-seat margin mm|Nominal face margin mm|Critical adjusted margin mm|
|---|---:|---:|---:|
|1–10|100.02|2.34|−5.49 at face|
|11–17|163.32|3.08|−4.97 at face|
|18–24|1.23|41.36|−1.39 at seat|
|25|15.11|375.92|−9.26 at roof|

The roof has only 0.95 mm vertical reserve in the nominal calculation. The adjusted comparison includes ±0.1° and the previous review's projected corner allowance, 10 mm overall for Ø16 hoops with Ø32 bars and 4 mm for Ø10 hoops with Ø36. These are placement sensitivities, with no claimed universal tolerance.

* A 128 mm group clears the project's nominal strip by at least 16.5 mm. That calculation reserves the wall face steel and one gap at the central plate. Providing 25 mm clear at **both** edges leaves a 1.5 mm deficit in the bottom five storeys, before the wall hoop. With the Ø12 wall hoop projected separately and corner allowance included, 72 headers have a width conflict, reaching 23.5 mm at the base. The exact wall hoop path is unavailable. Clearances here are explicit placement assumptions.
* The two diagonal groups fit at the beam crossing after reserving 40 mm cover, a Ø10 perimeter hoop, Ø12 side bars and 25 mm clearance on each face. Each slope enters a different leaf. The estimated out-of-plane couple e V cot α and torque e N tan α still need a transfer path. No contribution is assigned to concrete, ties or the plate to cancel them.
* The edge comparison reserves half the interrupted horizontal reinforcement of both curtains per edge under Annex A §5.6. It allows 25 mm clear between replacement Ø20 bars and retains the 1,500 mm header datum. Current web bars estimate the full-height vertical replacement. The reservation conflicts with 96 face projections. It is a conservative test of packing, with no credit for unverified adjacent bars.
* The rectangular confinement check applies §4.3 with the indicated two overlapping links, a shared central row or rows and covered gross dimensions. With nominal 550 MPa transverse yield the four nominal hoop area ratios stay below one. At the requested 415 MPa credit they are 1.13716, 0.96104, 1.29783 and 1.19726 in ascending storey groups. Three groups covering 72 beams exceed the available area. The Ø10/32 arrangement leaves 22 mm clear, below the chosen 25 mm for 20 mm aggregate. The width-based pitch limit is 32 mm on the 128 mm core or 52 mm using the covered dimension. Neither strut interpretation certifies hook placement.

## What can be improved

A same-depth Ø32 sensitivity uses 14, 10, 8 and 12 bars at 24.25°, 27.25°, 28.50° and 9.75°, respectively. It tests Ø16 links at 41 mm and includes the corner and angle allowances. The minimum horizontal seat margin becomes 13.07 mm, the face margin 6.07 mm and the tip margin 11.26 mm. The largest hoop area ratio at 415 MPa falls to 0.95332 and the T3 elastic ratio reaches 0.96207. **This still does not fit the whole detail.** The 41 mm pitch exceeds 34.5 mm on the core interpretation, the base width deficit remains 23.5 mm, and the old simultaneous maximum rises to 1.49605. The elastic and geometric gains alone cannot support adoption.

The second search varies coupling depth from 1,500 to 2,400 mm with one offset group per slope or mirrored groups on both sides. The [Review 56 geometry grid](../20261230_REVIEW56/README_diagonal.md) retains the more demanding M50 hoop-area sizing bound with 415 MPa tie credit. T3 concrete remains M45. No mirrored layout fits both the tested wall lane and beam crossing. At storey 1 the offset 2,400 mm case with 38Ø28 gives a floor bound of 0.94327 only under the gross pitch interpretation. It leaves a 1,600 mm opening, requires very dense reinforcement and has unresolved lateral transfer. This is not a recommended replacement. A revised load path or changed jamb layout needs verification before another building comparison.

## Files

Run `python -B -X utf8 docs/validation/20261230_REVIEW57/diagonal57.py` from the repository with the original local inputs. Each existing output must match byte for byte. No analysis, worker or queue is started.

* `DiagonalSources57.csv` identifies 231 T3 action files and their model, config and schedule hashes. The archived reader independently checks 59 signed-history files and peak envelopes before taking magnitudes.
* `DiagonalChecks57.csv` gives one row per opening, including the governing layout, case, event, clock, projections, force ratios and clearances.
* `DiagonalRepair57.csv` gives the 100 same-depth Ø32 alternatives.
* `DiagonalRemedy57.csv` gives the 900 depth and symmetry combinations. Where width fit is zero the ratios belong to an infeasible arrangement. Remaining transfer checks stay open even where the ratio falls below one.
