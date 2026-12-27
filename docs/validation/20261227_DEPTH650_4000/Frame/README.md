# Depth650_4000 ordinary frame

M45 concrete and Fe550 bars are used throughout the ordinary frame. All 450 column storeys have 1,300 mm square sections. The shear calculations limit transverse strength credit to 415 MPa. Storeys 13 and 25 have 3.80 m floor-to-floor heights. Each of the other 23 storeys is 4.00 m high, giving 99.60 m overall. The available height below beams is 2.95 m on ordinary floors, 2.85 m below deeper level-12 beams, 2.75 m below shallow beams at levels 13 and 25 and 2.65 m below deeper beams at level 13, before services or finishes.

## Thesis schedule

Use [Nominal/DirectPull](Nominal/DirectPull/README.md) for the unamplified RC study with nominal CHS imbalance. [EnvelopeLinks.csv](Nominal/DirectPull/EnvelopeLinks.csv) governs beam hoops across both support-reaction assumptions. This schedule replaces the earlier Corner25/DirectPull crossing layout. The separate Annex B checks below document limitations of the research model. They do not set the nominal reinforcement.

## Width and depth selection

[Width assignments](../ScreenWidths.json) and [depth assignments](../Depths.json) identify 750 spans. Twenty-eight spans form continuous deeper lines on levels 12 and 13. The release checks reject sections wider than deep and grade, geometry or hash mismatches. The two short storeys and all updated beam dimensions are also checked against every current segment and both section inertias. No force data from the preceding width study enter the calculation.

| Section, width × depth mm | Spans |
| --- | ---: |
| 650 × 1050 | 672 |
| 700 × 1050 | 4 |
| 750 × 1050 | 30 |
| 800 × 1050 | 8 |
| 850 × 1050 | 8 |
| 800 × 1150 | 4 |
| 900 × 1150 | 10 |
| 1100 × 1150 | 14 |

The preliminary [line screen](Previous_4m_DepthLines.csv) evaluated connected spans at the preceding analysis forces. This was a sizing aid only. All checks in this directory use the new model-specific force and quarter-frame archives. Through bars use the narrower support width for placement and must also clear minimum steel in the wider beam. The stored joint strength uses the greater opposing beam width under the project convention. Width transitions, reinforcement anchorage and joint confinement still require review.

## How to read these checks

Each branch selects a fresh schedule. The common schedule of a branch applies to all seven layouts. Never combine a beam cage from one branch with a joint or a column result from another. Each beam zone, column and joint direction is counted once in each common schedule.

| Folder | Action basis |
| --- | --- |
| Base/Direct | M0 alone, sized independently |
| Common/Direct | M0–M6, including the isolated moment-frame checks, without a stipulated residual brace load |
| Nominal/DirectPull | Thesis schedule with direct actions, nominal inverted-V imbalance, and corrected paths at mixed-depth joints |
| Corner25/DirectPull | Earlier arrangement with direct actions and the nominal inverted-V imbalance with staggered bar layers at the core return |
| Corner25/YieldCap | Same imbalance and a project sensitivity limiting the adjacent-member earthquake factor by estimated brace yield |
| Common/AnnexB | Same imbalance and the uncapped 2.75 adjacent-member earthquake factor |
| Detail/AnnexB | Same uncapped actions, revised floor-12 layers and bar track limits at the columns |

**Scope.** The checks include 750 spans represented by 3,300 segments, 450 column storeys and 900 directional joint checks. The strong-column comparison omits 36 roof directions. The frame relies on idealized transfer at joints and at the P36 interface. The 500 beam faces at 250 wall ends require separate anchorage verification. Projected bar clearances do not establish 3D constructibility, anchorage, coupler clearance or cyclic performance. A rigid diaphragm gives zero ordinary beam axial force here. Revisit axial transfer if the diaphragm changes. These results do not qualify a nonlinear model or provide construction approval.

### Width and utilization

[SpanRoles.csv](SpanRoles.csv) groups each span by its most demanding **role** across the included layouts. Apex spans take precedence, followed by other in-plane brace-adjacent spans, wall-to-column returns and the remaining column-to-column spans. M0 by itself has no steel braces. Source handles for dampers have no elastic brace stiffness. In the common layouts there are 56 apex locations and 60 other brace-adjacent locations.

The stress bands use the highest zone value per span of equivalent shear stress divided by 4 MPa. Flexural use is shown separately because selecting the lightest feasible bars can produce a high flexural ratio even in a wide beam. `fixed_width_gt_650` and `fixed_width_gt_800` count spans above 4 MPa at illustrative 650 and 800 mm widths, respectively, if the current design shear V, torsional moment T and effective depth d are held. It solves 0.004 d b² − V b − 1600 T = 0 for b in mm, V in kN and T in kNm. `upper_width_gt_800` assigns the larger imbalance reaction to both supports. `gross_depth_bound_mm` substitutes D for d to show the optimistic geometric bound at the same actions. These diagnostics cannot authorize resizing. A change would alter the section resistance, capacity shear, stiffness, weight, periods and load distribution.

For a 4.70 m column-to-column clear span and a conservative 5.05 m clear return, D/L ranges from 0.223 to 0.245 and 0.208 to 0.228 respectively. Beam width-to-depth ranges from 0.619 to 0.957. The widest beam lies inside the 1,300 mm supporting column. These dimensions satisfy the proportion screen of [NBC 105:2025 Annex A §4.1.1, printed p. 60, Fig. 4-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83). That screen does not address economic sizing or the local transition to a 600 mm wall.

### Forces and reinforcement

- `Geometry.csv` and `Sources.csv` identify the current models, configuration files, force archives and 25% frame results. The input check requires 32 physical supports and distinguishes the additional wall mesh nodes. Gravity D + L and the NBC Table 5-1 seismic weight have separate fields.
- Each layout has 49 signed result folders. Combining positive and negative pairs gives 25 action groups. The isolated 25% moment frame adds 16 more with and without P–Δ, giving 41 groups per layout or 287 across seven. The independent `LoadFamilies.csv` table checks all three components of column P–M–M and the major beam bending direction, shear and torsion. Static cases preserve component signs together. MRSM component signs are bounded independently. The family shear is from analysis actions alone.
- `ByLayout.csv` restores the 1.4 opposing-strength contribution, each layout's simple-span shear from D + 0.5L, its actual CHS imbalance (where present) and its own torsion maximum for each zone of the shared cage. `LayoutFlags.csv` lists over-limit beam stress, beam flexure and column interaction results when present. The common envelope may exceed every individual layout if maximum torsion and shear arise in different models. The per-layout rows are a diagnostic and do not replace the common envelope. At an apex, ImbalanceEnvelope.csv independently checks the common maximum of simple-span gravity plus the maximum CHS contribution. The same-layout maximum can be lower when a different model governs gravity.
- `Beams.csv` uses the envelope of elastic shear, capacity shear and any applicable imbalance shear. The project retains 1.05 on elastic beam bending and on the governing shear before adding the torsional term. `BeamLinks.csv` and `ColumnConfinement.csv` list transverse reinforcement. Where EnvelopeLinks.csv exists, it checks the higher reaction at each support. An envelope_ok value of False retains the local links for reference and reports the failure.
- `Columns.csv` gives the direct P–M–M and shear checks. `ColumnCoordinates.csv` lists longitudinal bar centres. The mixed Ø36/Ø40 cage uses actual area and bar positions. `ColumnTorsion.csv` is a supplementary bound using independent peaks of column shear and torque with an equivalent-shear analogy from rectangular beams. It does not establish integrated P–M–M–T resistance. `Storeys.csv` shows joint demand relative to concrete and separately reports required joint steel.
- The nominal imbalance uses 70% of 345 MPa times the CHS gross area and the actual vertical direction cosine 3.8/√(3² + 3.8²). For CHS 406.4 × 20 with a 3 m horizontal projection this gives 4,601.918 kN, independently checked at every apex in Common/ApexLoads.csv. A residual share of 30% of nominal tension is a project assumption. [ANSI/AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) addresses expected compression in a particular braced system. A product-specific expected-strength and postbuckling check remains distinct from this assumption. `PullBounds.csv` shows larger force and lower residual sensitivities at the same bars.
- [NBC 105:2025 Annex A §§4.1.2–4.1.3, Figs. 4-2 to 4-4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) addresses longitudinal and transverse reinforcement. The simple-span gravity term uses D + 0.5L and the 1.4 factor applies to opposing end strengths. Column capacity shear uses the actual storey rise. The confinement check deducts the deepest attached ordinary beam at either joint from that rise. See [Annex A §§4.2–4.4, Fig. 4-7 and Eq. 4.4.1.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88). The column reinforcement ceiling here is 4%.
- [NBC 105:2025 Annex B §6.2, printed p. 94, Eqs. 6.2.1–6.2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) gives the adjacent-member comparison. The uncapped branch multiplies only the earthquake portion of axial force and bending by 1.1 × 1.25 × 2.0 in the ULS ESM and MRSM groups of the affected layouts. No blanket factor is applied to gravity, shear or torque. Application of the steel-structure annex to this hybrid frame requires an explicit design decision. The separate yield-capped factor is a sensitivity and cannot clear an uncapped flag.
- [IS 456:2000 §§38–41, Tables 19 and 20](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=88) supplies the sectional and shear equations used as supplementary design checks. The tension-side biaxial extrapolation requires review for highly stressed columns.

### Depth transitions

The soffits of a 1,050 and 1,150 mm beam differ by 100 mm even at the same slab elevation. At the 28 orthogonal joints with unequal depths, all crossing checks use one top-of-beam datum. The detailed branch places the deeper beam outer layer closer to the surface and the shallower one 65 mm farther inward. Upper layers alternate at a nominal 130 mm pitch in each direction. For lower layers the 100 mm soffit step permits 80 mm pitch within each beam, with the deeper bars below the shallow ones. Both the capacities and effective depths are recomputed from these positions. `DepthTransition.csv` checks the actual intervals for both faces, including unequal diameters. These are projected checks of ordinary beam bars only.

### Floor-12 wall returns

[Detail/AnnexB](Detail/AnnexB/) keeps the concrete dimensions and signed actions. The alternative places the two Y layers between the X layers at the four core corners. Distances are measured from the upper or lower face, as applicable. The outside X bars start at 37 mm with a 12 mm link and 25 mm nominal cover. Their 32 mm diameter leaves 25 mm up to the first Y bar at 94 mm. Two Ø40 Y bars with a 40 mm vertical gap occupy at most 120 mm. Where present the second X layer starts at 239 mm. This arrangement leaves at least 25 mm between crossing bars before adding any wall, splice or anchorage reinforcement. The clearances provide no allowance for construction tolerance when the calculated gap is exactly 25 mm. The final 3D connection design remains open, especially at the embedded steel plate.

### What is counted as unresolved

The nominal imbalance, the yield-limited sensitivity and the uncapped adjacent-member check are distinct. A branch with `Unassigned.csv` did not find a compatible cage for those spans. The branch stops there. There is no strength result for the missing schedule. A valid lower-demand branch cannot close an unresolved higher-demand branch.

The column sensitivity is triggered by tension and bending, where the project extends the linear sum of two uniaxial ratios beyond the compression scope of IS 456 §39.6. `ColumnOptions.csv` retains the original axial and simultaneous moment combinations. Cage D is the 56-bar baseline, 44Ø40 + 12Ø36. Option E moves bars to the perimeter, 68Ø32 + 16Ø25 + 4Ø40. E does not leave Ø40 through tracks at 25 mm clearance. F and G exceed the 4% ceiling of NBC 105 Annex A §4.2.2, even though both remain below 4.4%. None of E, F or G is an adopted solution. No joint, anchorage or development credit is taken for them.

`TensionCompatibility.csv` checks the retained compressed-wedge and steel constitutive laws on one strain plane for each governing D-cage tension case. The total compression-positive axial force is held while the neutral-axis depth and orientation are both varied. The integrated major-to-minor moment ratio must equal the simultaneous demand ratio. The result is the radial demand divided by resistance **at that axial force**. It does not scale the axial force with the moments. Integration splits the section at each projected corner and the concrete stress plateau. At each station it removes the concrete displaced by bar steel. The independent 256² and 768² area sums check the numerical integration. `AllTensionVectors.csv` extends the comparison to all over-limit tension vectors for D, retaining the earthquake multiplier, signs and section end.

This comparison identifies potential conservatism. The formal status is unchanged. The check adopts the 0.0035 concrete extreme compression strain and the project's monotonic design curve for Fe550. It requires review of strain limits, low-cycle fatigue, confinement, bond and splice continuity. It cannot certify the available tensile strain. See [IS 456:2000 §38.1 and Fig. 23A](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf), [NBC 105:2025 Annex A §§4.2.2–4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88) and the pressure and sensitivity tables for the actual limits.

### What a reinforcement change can repair

For each flagged beam, BarLimits.csv computes an optimistic lower bound on effective depth. It replaces the two end moment capacities by the minimum strengths needed to resist their envelope, then checks both sway senses and the unchanged gravity, analysis, nominal imbalance and torsion terms. This can combine different governing records at the two ends because the same pair of physical end strengths must work in every layout. A bound greater than gross depth excludes a solution by rebar changes alone under the retained rules. D − 45 mm gives a second optimistic bound for this search. Even the lightest bar option is Ø20 with at least 37 mm to the outer longitudinal bar. All stated limits hold the existing demands fixed.

For each flagged tensile column, TensileLimits.csv compares the larger moment with an upper bound. Uniform yielding of symmetric bars in tension gives no centroidal moment. At the actual net tension, any loss of steel tension and any concrete compression can contribute a lever arm no larger than 650 mm. Therefore the maximum absolute moment about either centroidal axis is bounded by 0.65 times the difference between gross steel yield tension and the actual applied net tension. This bound is deliberately optimistic and cannot prove a pass. The held-action 4% test excludes axial tension resistance from concrete.

### Column dimension and congestion sensitivities

[Annex A §4.2.2(c), printed p. 65](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88) limits the longitudinal column ratio to 0.04. The note on practical congestion of wall boundary reinforcement has a different scope. Option H uses 56Ø40 + 8Ø25 at 4.3964% in the 1,300 mm section, so it is **ineligible**. The H rows apply only to flagged tension columns and retain a separate anchorage hold. The all-action comparison uses all 41 groups per layout on those columns. The tension-vector comparison additionally checks simultaneous strain equilibrium on each baseline over-limit tensile demand.

The fixed-action section alternatives retain the current gravity and earthquake demands. The 1,350 mm section uses 56Ø40 + 4Ø25. The 1,375 and 1,400 mm sections use 60Ø40. None changes the active 1,300 mm dimensions. Rerun mass, shear distribution, moments, joint sizes, confinement, anchorage and opposing bar alignment for any physical change. These are numerical sensitivities, with all local details on hold.

### Current comparison

The project retained its prescribed 1,300 mm columns. The direct common branch controls beam flexure at the level-22 start of #458 in M2. The detailed, uncapped branch uses heavier end bars required by the adjacent-member bending check. All 56 residual beam stress flags are governed by the capacity shear from those opposing end strengths. They include 36 zones in 18 spans at level 12 and 20 in eight spans at level 13.

| Common bar schedule | Beam flags | Column flags | Joint flags | Peak equivalent stress (MPa) |
| --- | ---: | ---: | ---: | ---: |
| Direct, no prescribed imbalance | 0 / 1,738 | 0 / 450 | 0 / 900 | 3.15978 |
| Direct with nominal brace imbalance | 0 / 1,778 | 0 / 450 | 0 / 900 | 3.91480 |
| Capped sensitivity with nominal imbalance | 32 / 1,778 | 0 / 450 | 0 / 900 | 4.49916 |
| Uncapped, initial | 56 / 1,778 | 4 / 450 | 0 / 900 | 5.09275 |
| Uncapped, detailed | 56 / 1,778 | 4 / 450 | 0 / 900 | 4.96090 |

The two zone counts come from dividing the same 750 spans. Imbalance checks separately capture the middle sections at inverted-V intersections. The direct bar arrangement leaves four projected crossing flags. The earlier Corner25 layout with imbalance leaves four projected column crossing flags and four wall crossing flags. The revised Nominal layout clears all eight and retains nominal strength. Its peak stress is 3.94149 MPa. The detailed uncapped schedule clears the projected gaps while retaining the strength failures. The capped search also required mixed bars at the return because the Ø25-only scheme was infeasible. The [link envelope](Corner25/LinkSummary.csv) upgraded 16 patterns in each nominal and capped branch. All 32 failed capped stress checks remain flagged even when more hoops cannot cure the section stress. The first in-process link summary used a fixed row count and could stop on an over-capacity zone. The final aggregate verifies the number of unique actual zones, including failed rows.

At the wall end of #288 on level 12, the detailed design compares 4,868.09 kN capacity shear against 1,683.80 kN analysis shear. The 1.05 shear factor and 294.79 kNm torsion produce the governing 4.96090 MPa. The link demand ratio peaks at 1.38948 at the start of #322. [Minimum depths](Detail/AnnexB/BarLimits.csv) exceed gross depth in 24 zones of 12 spans. The largest lower bound is 1,207.58 mm.

Level-12 columns 50, 70, 210 and 230 exceed the retained uncapped interaction limit. At #230 the M1 stability-Y action gives 24,314.04 kN tension and 5,779.65 kNm major moment. Even the [optimistic bound](Detail/AnnexB/TensileLimits.csv) gives 5,221.16 kNm at the 4% limit. The retained interaction ratio is 1.27928. [Simultaneous equilibrium](Detail/AnnexB/TensionCompatibility.csv) gives 1.24625 on that vector. This issue survives the strain-plane refinement.

### Held-action results

The [replayed D-cage options](Detail/AnnexB/ColumnOptions.csv) and [alternate dimensions](Detail/AnnexB/ColumnSectionTrials.csv) retain each component's sign and the 287 groups. The last numeric column uses the 40 over-limit vectors from the four baseline pressure columns and the [independent plane integration](Detail/AnnexB/TensionVariants.csv). All entries retain a tension anchorage hold. The sensitivity involving 4.3964% is restricted to the four pressure columns.

| Side, mm | Bars | Steel | Linear interaction | Simultaneous strain | Status |
| ---: | --- | ---: | ---: | ---: | --- |
| 1300 | 44Ø40 + 12Ø36 | 3.9945% | 1.27928 | 1.24625 | Baseline fails |
| 1300 | 56Ø40 + 8Ø25 | 4.3964% | 0.94781 | 0.90959 | Outside NBC limit |
| 1350 | 56Ø40 + 4Ø25 | 3.9690% | 0.96847 | 0.94141 | Held actions only |
| 1375 | 60Ø40 | 3.9880% | 0.85554 | 0.81685 | Held actions only |
| 1400 | 60Ø40 | 3.8468% | 0.83735 | 0.79969 | Held actions only |

The [layout replay](Detail/AnnexB/ByLayout.csv) tests each model with the same uncapped reinforcement. M1, M3 and M5 each have the same four column failures and 48 beam shear flags in 22 spans. M0, M2, M4 and M6 have no column failures and 56 beam flags in 26 spans. M0 has no brace action. Its inherited, stronger bars require higher capacity shear under the retained rule, explaining the difference from the [independently sized base case](Base/Direct/ByLayout.csv). The [imbalance audit](Detail/AnnexB/ImbalanceEnvelope.csv) shows a maximum 61.93 kN increase when separate gravity and residual-force maxima govern.

### Reproduction

Run from the project checkout that generated Cases. Set `$F` to the path of this Frame folder beside the fresh Build and Cases directories. Keep Python assertions enabled. The scripts require the direct OpenSees conda environment. The isolated frame solver and postprocessing write only the local study files.

```powershell
python -B "$F/test_scope.py" --assembled
python -B "$F/test_families.py"
python -B "$F/test_frame.py" --integration
python -B "$F/test_spans.py"
python -B "$F/test_stagger.py"
python -B "$F/orchestrate.py"
python -B "$F/aggregate.py"
python -B "$F/nominal.py"
```
