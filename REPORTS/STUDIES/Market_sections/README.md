# Exported sections and inverted-V comparison

## Reopening the study

Use the saved-layout selector in the main GUI or workbench 37. Select the parent of M0 through M6 once. Click a layout for its own checks or **M0–M6 ESM / MRSM** to run the linear set. Check the identity of the model before starting. Use **More tools** for the recorder dashboard, the Fe500 / Fe550 + SHS trials and the 14 Studio projects. The grade trial makes a fresh report in `REPORTS/Grade_review`. Open each named project through its companion Windows command file to keep the Direct OpenSeesPy controls. The two native Studio views are review copies. Their independent Run buttons do not reproduce the thesis solver.

Use the project Conda environment at the repository root. The files below refer to a private corrected wall-edge model, documented load declarations, registered motion folder and sizing archive. These inputs stay local. The motion and device links do not start time histories.

```powershell
python -m components.model.core_trial $source $study --widths .6 .6 .6 .6 --transfer-y .6 --fixed --compatibility-torsion --source-600 --trial-slab .15 --columns-mm 1100 1250 --inverted-v-steel --steel-width-mm 350 --steel-wall-mm 16 --declarations $declarations --motions $motions --sizing-archive $archive
```

Save site values at the study root. This trial used soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2. The two 12 m X lines and three 6 m Y lines give AwX 2.073174515 and AwY 2.203080332 m² here. Recompute for each new geometry. These site and system choices are inputs requiring project confirmation. Use an empty output folder for each trial.

```powershell
foreach ($layout in 'M0','M1','M2','M3','M4','M5','M6') {
    python -m components.model.run_all_checks "$study/$layout" --stages GRAVITY RAYLEIGH COMBINATIONS DRIFT MODAL MRSM IS_INITIAL DESIGN CHECK --states ULS SLS --site "$study/Site_Values.json" --update-case-code --workers 2
    if ($LASTEXITCODE -ne 0) { throw "Review the run for $layout" }
}
python -m components.nbc105.sizing_schedule $study --grade-review --output "$study/REPORTS/Grade_review/Full"
python -m components.model.linear_layout_matrix $study --core --reports
python -m components.ui.opensees_studio_run_all $study
```

The sizing command returns 1 for a completed report with review or failure flags. Verify the output files and read its messages. A failed process without a new report requires investigation.

## Model and comparison

The 22 December export provides M45, 600 × 800 mm beams, 1100 and 1250 mm square columns, 150 mm slabs, 600 mm walls and Fe345 SHS 350 × 350 × 16. The rounded SHS area is 20,918.18 mm² from the native section properties. The steel legs in this study are inverted V, about 4.84 m long on a 6 m bay. The original 7.10 m X arrangement has different axial paths. The shell strips above the doors are the coupling beams. No extra parallel stiffness or mass was added for a frame lintel. The model uses the corrected clear-length and wall-edge research branch. This is a section comparison. ETABS design ratios were unavailable and the historical support-by-support discrepancy remains open.

The 1.0D + 1.0L gravity check is separate from seismic weight. Storey 25 is occupied and carries ordinary floor live load. The building declarations exclude snow, fluid and soil actions and the stated vertical-action triggers. Check these declarations for any other building. The initial second-order sensitivity uses 1.2D + 0.5L ± 1.5E per BIS IS 16700:2023 §7.2(d) with NBC earthquake actions. Slab flexural factors follow the project's Table 5 convention. NBC combinations remain separate. IS §8.5.8 is a side comparison only.

### Coupling design limits

The 2,000 mm clear openings leave a 1,500 mm header above 2,300 mm clear height. Start with the adjoining wall width of 600 mm. The saved design checks the 33° diagonal shear area and equivalent moment demand. The additional equilibrium screen pairs N, V and M from the same cut and combination. For each diagonal it bounds area by (max(|V|, 2|M|/L) / sin α + |N| / cos α) / (1.74 fy) in consistent units. This is an engineering sensitivity. It does not resolve compatibility of an arbitrary moment distribution with two pin-ended diagonals. For MRSM the component sign envelope need not be simultaneous.

The 26° alternative allows more room for two cages and changes the axial force in each diagonal. Each storey uses the largest required area across the included layouts. The rectangular fit screen assumes 40 mm cover and inter-cage gap, 12 mm hoops and 20 mm aggregate. Check at least four bars per diagonal, special confinement per Annex A §4.3 at no more than 100 mm, concrete placement and interference with boundary and slab steel. Shared piers split at mid-length for the horizontal fit calculation. Straight anchorage for Fe500 in M45 needs 54 bar diameters at each end. The roof height check assumes a flush wall termination. It gives a lower bound on excess height, ignoring bar radii. A hook, head or raised return requires its own qualified detail. No such anchorage was assumed.

## Interpreting the tables

- [ETref_states.csv](ETref_states.csv) gives the paired force checks and peak drift by state. Count the combined design flags once per layout. Separate counts screen 2 m ligaments and the full walls. The wall and pier interpretations of §5.1(3) are not interchangeable.
- [ETref_redesign.csv](ETref_redesign.csv) applies the full 1.1 × 1.25 × 2 earthquake multiplier to axial force and moments in the adjacent members. Annex B covers steel structures. Applying this second screening calculation to hybrid RC members is a conservative comparison. The earlier yield cap is a research assumption. The Fe550 trial changes longitudinal column reinforcement only. Coupling area flags compare the saved diagonal bars to the extra equilibrium screen at each angle.
- [M3_ULS.csv](M3_ULS.csv) compares 33 ULS cases and the full 2.75 adjacent demand with Fe500. The pilots use the direct linear combinations and a separate centered stiffness check. Same6 and Same7 isolate thickness with resized columns. Same5 and XY56 change multiple frame dimensions relative to ETref. No result from these alternatives replaces a missing layout or limit state. SHS 500 × 16 means a square tube with a 500 mm side and 16 mm wall.
- Demand to capacity above 1.0 fails a strength check. The 0.70 and 0.80 thresholds screen for storey stiffness irregularity. A flag requires evaluation of the permitted analysis method and design response. It does not by itself indicate member fracture. The 0.60% drift check applies to SLS only. A completed solver job does not certify a member.

### Material and device evidence

Fe500 TMT is the reinforcement basis. Verify elongation above 14.5% and actual tensile-to-yield ratio at least 1.15. For the source Fe345 tube, confirm Annex B §2.1(b) equivalence against the mill certificate including specified yield no higher than 350 MPa, elongation at least 22%, Charpy energy at least 27 J at 0°C and tensile-to-yield ratio at least 1.15. Grade 350 is explicitly listed. A grade labelled 355 cannot simply be substituted. The steel trial changes nominal yield for a fixed force envelope and holds the buckling model constant. Recheck effective length, local slenderness, post-buckling, joints and gussets before selecting a product. Check bar availability, particularly bundled 36 mm bars, against stock and placing constraints. No supplier quotation or certificate was verified.

M2, M4 and M6 use the shared inverted-V device schedule. Force sensitivity uses the dashpot power law and an assumed 3,000 kN rating. Static and modal analyses cannot qualify stroke, dynamic force, cyclic heating or pin and anchor capacity. The separate [Kobe record study](../../../docs/validation/20261225_KOBE_TRIALS_480/README.md) covers a different schedule. No time history was started for this comparison.

## Findings from the completed reference

All 98 direct jobs finished. All seven layouts passed the 8 paired SLS groups. The largest SLS drift was 0.266715% and the largest ULS drift was 1.787618%, both in M2. These maxima combine ESM and MRSM screens. The worst drift did not govern member sizing.

| Layout | ULS groups passing out of 17 | Saved member failures |
|---|---:|---|
| M0 | 17 | None |
| M1 | 5 | 16 braces |
| M2 | 17 | None |
| M3 | 13 | 10 braces and 3 wall piers |
| M4 | 13 | 8 braces |
| M5 | 13 | 6 braces and 1 wall pier |
| M6 | 13 | 4 braces |

M3's governing Y pier reached 4.724 MPa compared with 4.159 MPa. Each layout has 100 individual 2 m pier segments with a ratio of 3.33 at 600 mm. The connected wall lengths meet four times thickness. Confirm the physical classification and detail each jamb. The additional 4% target for boundary steel left four end-zone compression flags each in M0 and M2. Do not add these alternate-design counts to the saved member counts.

The [Excel schedule](Sizing_Schedule.xlsx), [Word review](Sizing_Schedule.docx), [recorder workbook](Recorders.xlsx) and [recorder report](Recorders.docx) are generated from the same baseline. The [coupling schedule](Coupling_schedule.csv) covers 28 headers per storey across all seven models. All 700 have the two 600 mm seats and matching widths. In the additional 26° area study the largest demand is 13,135 mm² per diagonal on storey 2 in M5. The 4 × 7 D25 arrangement gives 13,744 mm² per diagonal. This is congested and requires explicit confinement and placing drawings. The 26° cage cannot continue straight at a flush roof. A separate 16° roof calculation gives 4 × 6 D25 per diagonal, 1,350 mm anchorage and 163 mm vertical margin with the low end at bottom cover. Verify eccentricity and descending bar development. These angle trials do not change the linear stiffness or qualify a final detail.

### Controlled wall thickness trials

The [pilot comparison](Wall_trials.csv) and [diagonal envelopes](Wall_cages.csv) use M1 and M3, with a 500 mm M5 cross-check. Each tested model has 17 ESM and 16 MRSM numerical actions at ULS. These are first-order sizing sensitivities. Full gravity, second-order, ULS and SLS coverage across M0–M6 applies to ETref only. For ET5A, ET525, ET550 and ET575 all X and Y walls and the headers use one common width. Columns are 1300 and 1600 square, beams are 480 × 1000 except 600 × 800 at storeys 12, 13, 24 and 25, slab 140 and inverted-V steel SHS 400 × 400 × 16. The geometric tube fallback for this alternative uses idealized corners. Confirm section properties against a certified product. Opening widths stay at 2 m. All dimensions are mm unless marked otherwise.

| Wall mm | M3 worst brace ratio | M3 pier shear ratio | Minimum adjacent / three-storey stiffness ratio | M3 member flags |
|---:|---:|---:|---:|---|
| 500 | 0.942 | 0.905 | 0.7256 / 0.8031 | 0 |
| 525 | 0.962 | 0.885 | 0.7321 / 0.8106 | 0 |
| 550 | 0.982 | 0.865 | 0.7384 / 0.8178 | 0 |
| 575 | 1.002 | 0.852 | 0.7445 / 0.8247 | 4 braces and 4 columns |

Only 500 mm reaches a ratio of four when the 2 m pier is checked on its own. In M3, 525 mm has more brace reserve than 550 mm and more stiffness margin than 500 mm. The selected reinforcement reaches very high utilisation. The geometric and strength checks do not justify a common final selection.

M1 controls the steel. For 500, 525, 550 and 575 mm respectively, the failing brace counts were 6, 10, 12 and 12 with peak ratios of 1.095, 1.118, 1.140 and 1.162. In the separate 500 mm wall trial with SHS 450 × 450 × 16, six M1 braces still exceeded capacity. With SHS 500 × 500 × 20 and 500 X / 600 Y, M1 braces cleared the force check but six adjacent columns did not. The two variables changed together in that last comparison.

To reproduce an intermediate thickness set the four widths and the transfer thickness to the same value in metres, omit `--source-600`, set `--trial-slab .14 --columns-mm 1300 1600 --deep-beams --shallow-floors 45.6 49.4 91.2 95 --steel-width-mm 400 --steel-wall-mm 16 --layouts M1 M3` and keep `--fixed --compatibility-torsion --inverted-v-steel`. Use a new study and the updated wall areas. The pilot runs used 48 modes for combination recovery. The floor rows in Wall_cages cover M1 and M3 only. The 16° alternative at storey 25 is a separate trial.

The earlier 480 × 1000 mm study with smaller 1100/1250 columns, 600 mm walls and a 140 mm slab was also checked using its saved actions. Under the additional full 2.75 comparison M3 and M5 each had ten column failures after redesign. Its published paired force results and the additional hybrid-frame checks cover different demands. See the [previous run](../../../docs/validation/20261225_KOBE_TRIALS_480/README.md).

## Shear walls under NBC 105:2025 Annex A §5

[Wall_section5.csv](Wall_section5.csv) summarises 225 pier-storey rows per model. The **Wall clauses** worksheet contains the 1,575 reference rows. ETref uses saved M45 and Fe500 schedules. ET5A and ET525–575 are M1/M3 ULS pilot schedules with the alternate frame and full adjacent demand described above. They are not a controlled thickness-only comparison with ETref. Counts are design locations, not independent walls or individual combinations.

- **§5.1, printed p.76.** The coupled-wall minimum is 300 mm. The connected 6 and 12 m lines clear the minimum L/t of four. If the 2 m jambs must qualify independently, their maximum thickness is 500 mm. At 525/550/575/600 mm the ratios are 3.810/3.636/3.478/3.333. Keep this classification open until continuity and load paths through the openings are verified. The 5.1_flags column uses connected length and the piers_below_4 column records the separate local test.
- **§5.1(4–10).** Both horizontal and vertical bars are required on each face here. At 600 mm the minimum across the two curtains in each direction is 1,500 mm²/m. The lowest scheduled web amount was 1,508 mm²/m. Maximum scheduled pitch was 200 mm against a 400 mm cap for a 2 m strip. Largest longitudinal diameter was 36 mm against 60 mm. Confirm actual curtains and continuous support to designed foundations on drawings.
- **§5.2, Eqs. 5.2.1–4, p.77.** With rectangular effective depth 0.8L the M45 ceiling is 4.159 MPa. All four exceedances in ETref are storey 13, ESM ULS Y. M3 at Y6 and Y18 reaches 4.368 MPa at the bottom. At Y12 the top reaches 4.724 MPa for M3 and 4.390 MPa for M5. These sections require redesign. Extra horizontal bars cannot clear this ceiling. Check the effective section again if flanges participate.
- **§§5.3–5.4, p.78.** For M45 check boundary initiation above 9 MPa and continuation until below 6.75 MPa using gross elastic stresses. The screen uses the saved boundary requirement, 0.2L zones, compression resistance, transverse steel area, 0.8–6% vertical steel and saved bending utilisations. Four rows each in M0, M2, M4 and M6 exceed the practical 4% congestion target. Confirm confinement per §4.3, bar fit and axial–moment interaction before adoption.
- **§§5.5–5.9, pp.78–80.** See the separate coupling checks and Fig. 5-1. Verify cuts through all openings, four-edge replacement steel split equally, full-storey vertical trim and horizontal development past the opening. Joint margin compares scheduled vertical steel with Eq. 5.7. Confirm crossing bars at actual joints, horizontal anchorage, §4.5 splices and foundation details. These checks remain open even when the numerical columns have no flags.

## Uniform 500 mm wall and inverted-V brace trials

[ULS wall and brace results](IVstudy.csv) records the governing section, shear combination, brace, and design flags for each run. The first seven rows use a 500 × 500 × 20 catalogue tube (IV520). The remaining five use a nominal 400 × 400 × 20 tube (IV420). M0 and M2 have no steel braces. Their IV520 rows apply unchanged to the tube comparison. Blank brace fields mean no active steel brace.

Both sets use M45, Fe500 reinforcement, uniform 500 mm walls, 500 × 1,500 mm shell coupling beams (width × depth) over the 2 m openings, 140 mm slab, 1,300/1,600 mm square columns and 480 × 1,000 mm beams except 600 × 800 mm at 12, 13, 24 and 25. Follow the intermediate trial instructions above with all five wall inputs at 0.5 m, the required layouts, and `--steel-width-mm 400 --steel-wall-mm 20` or `--steel-width-mm 500 --steel-wall-mm 20`. Use the registered device links on damped layouts. Each run used 17 ULS gravity and ESM combinations plus 16 ULS MRSM combinations with 48 modes requested. The reported adjacent-member sensitivity uses the full 2.75 earthquake factor (Annex B §6.2) without a brace yield cap. These first-order runs do not extend the earlier ETref SLS or second-order results to the new sections.

Using the five IV420 rows plus the two unbraced controls gives zero flags across 1,575 wall locations and 296 active braces. M3 governs wall shear at 3.955 MPa (ratio 0.951), M1 governs brace compression (ratio 0.987). The other recorded strength flags are also zero. The Excel and Word files describe the earlier ETref study. Use IVstudy.csv for this follow-up.

**Limits on selection.** M3 with the larger tube exceeded the Annex A §5.2 M45 ceiling at the centre Y pier on storey 13. For the smaller tube M1 governs brace compression at 8,936 kN against 9,054 kN using ideal sharp corners, area 30,400 mm², K = 1, Fy = 345 MPa and hot-finished curve a. Using curve c with the same section and force gives only 8,495 kN and a ratio of 1.052. Confirm the delivered section, corner radii, material, effective length and fabrication route before using that margin. The 500 mm tube uses rounded catalogue properties and curve c. The comparisons include changes in both stiffness and buckling assumptions. Brace axial and slenderness checks do not establish local stability, gusset resistance, collector reinforcement, FVD performance or detailing compliance.

The smaller tube improves the centred ULS X stiffness ratios at storey 12 to 0.6822 in M3 and 0.6812 in M5. Both remain below 0.70. The ratios to the next three storeys at levels 10 and 11 also remain below 0.80. Carry these irregularities through the analysis and detailing review. The table covers strength checks only.

## Sources

1. Department of Urban Development and Building Construction, Government of Nepal. [NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Printed §§3.4 and 3.6, Table 3-1, §5.2 Table 5-1, §5.4.1.2 p.33, §5.5.3 p.37, §§6–7. Annex A §§2.1–2.2 p.58, §4.4.3 Table 4.3 p.74, §§5.1–5.9 pp.76–80, Fig. 5-1. Annex B §§1–2 pp.81,86 and §§6.1–6.2 pp.93–94. [DUDBC index](https://dudbc.gov.np/pages/building-code/).
2. Bureau of Indian Standards. IS 16700:2023, *Criteria for Structural Safety of Tall Concrete Buildings*, §7.2(d) and Table 5. IS 456:2000, *Plain and Reinforced Concrete — Code of Practice*, §6.2.3.1 for trial modulus and §§38–41 for section strength. IS 800:2007, *General Construction in Steel — Code of Practice*, §7.1.2.1 for supplementary compression resistance. Verify applicable amendments before design use.
3. APL Apollo, [Column Brochure 2026, SHS table, PDF p.30](https://new.aplapollo.com/files/Column_Brochure_2026_Final_Low_Res.pdf#page=30). Used only for the tabulated geometry of 450 × 16, 500 × 16 and 500 × 20. [Panchakanya reinforcement range](https://panchakanya.com/MAN_Steel_Rebar) and [Bheri RMC concrete range](https://www.bherirmc.com.np/faq) are market leads. Catalogue dimensions do not confirm local stock or seismic material suitability.
