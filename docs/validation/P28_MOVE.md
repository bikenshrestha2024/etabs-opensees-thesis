# P28 study • transfer floors, CHS and wall connections

**Decision, 26 December 2026.** Keep the [common R84 reference](20261226_SHS350x16_R84x15_SIZES/README.md) separate from the CHS experiment. Neither the tube alternatives nor the proposed connection details are released for construction. No new NLTHA was started for this comparison.

[Download the study directory](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/README.md) and open its index locally. The private desktop report includes ten IFC overlays and the same numerical tables.

## One design across seven configurations

Use the **R84 reference** for comparisons. Keep the 140 mm slab, M45 and Fe500, fixed openings and common reinforcement revision `20261226_114843`. The seven archived layouts have 0, 20, 0, 56, 36, 112 and 72 steel legs respectively. Use one 84 × 15 mm flat centred on each face of every SHS 350 × 350 × 16 mm steel leg. The separate inverted-V damper legs have no ribs. This selection keeps the reference reproducible. Its cyclic capacity is still open.

| Member | Physical section, mm | Modelled concrete peak, MPa | Peak strain magnitude | Limit reference |
|---|---|---|---|---|
| Ordinary beam | 480 × 1,000 | Confined core 37.67–46.20 | 0.002463–0.004834 | 0.005724–0.010144 |
| Column | 1,100 or 1,250 square | Confined core 50.73–58.76 | 0.006091–0.008321 | 0.008136–0.010135 |
| Shear wall | 600 with one central 28 mm plate, fy 345 MPa | End zones 49.78–73.26 | 0.005828–0.012349 | 0.009434–0.015402 |
| Beam and column cover, wall web | As above | 36.00 | 0.002 | 0.006 |
| Coupling beam | 600 × 1,500 explicit beam, no plate | Diagonal hinge | No independent concrete core or cover fibre law | Assess rotation and shear |

The [material cards](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Materials.csv) give the **paired** values from the configured section commands. The ranges describe actual bar and hoop variations. Never combine independent maxima as a section. The frame uses Concrete01 cover and Concrete04 core. The walls use ConcreteCM. The 36 MPa cylinder input comes from the 45 MPa cube grade. The limit column is the model reference strain, not a universal acceptance criterion. Eight saved M1 assignments agree on the compared properties. Other layouts are reconstructions. [Bar examples](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Bars.csv) are spot checks.

**Wall alternative.** In the [same-load historical comparison](../../REPORTS/STUDIES/R90/Standalone/Explicit/Plate_static.csv) a bonded 25 mm plate lowered the peak concrete shear proxy by 25.1–27.7% over 14 layout and axis combinations. Four individual piers increased slightly. This does not establish the necessity or adequacy of 28 mm. Corner angles might provide edge restraint and collect force, but their effect on distributed web shear has not been tested here. Compare any replacement at equal openings under revised mass, buckling, cyclic slip, anchorage and collector forces. See [plate review](R90_PLATE_REVIEW.md) and AISC §H6 below.

**Dampers.** Use the [reduced sizing inputs](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/FVD.csv) for research. Cd 5,200 kN(s/m)^0.4, α 0.4, series stiffness 362,478.46 kN/m. M2 and M4 each have 20 legs at 13 and M6 has 40 at 13 and 25. Peak estimated force and stroke by layout are 2,938 kN and 51.27 mm, 2,701 kN and 48.58 mm, and 2,783 kN and 45.75 mm. M2 leaves 62 kN to the proposed 3,000 kN rating. Check dynamic force, travel in both directions, velocity, temperature, tolerances, supports and manufacturer qualification before specifying the proposed 125 mm stroke. See the [ViscousDamper definition](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html).

## Why two reported strengths or forces differ

1. **Match the model and bars.** [Common checks](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Common_checks.csv) bind each combination receipt to the corresponding model and design revision. The beam, column, coupling beam and wall design records have one common digest across M0–M6. There are 49 design cases and 25 reported groups per layout after pairing earthquake signs. The 455,575 checked instances include repeated zones over combinations. Zero flagged, peak 0.99998443. These are saved force checks with little numerical reserve. Slabs, joint detailing and full histories are outside this count. The separate per-method screens in core_review can choose different bars. For beam 287 START the common use is 0.99205434 under M3 and the M1-only ESM screen gives 0.99907512.
2. **Reconstruct strength from the actual design.** [Affected zones](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Hoop_limits.csv) record 168 zones on 56 beams per layout. M1 beam 379 MIDDLE, tags 100824 and 100825, used 506.02 kN analysis shear, 956.93 kN sway shear and 1,649.90 kN pull with 19.11 kN m torsion. Omitting pull when reversing the design stress gave a fictitious 566.42 mm depth. The corrected 951 mm restores the reported limit from 1,042.95 to 1,751.08 kN. No capacity was gained by changing bars. See [hoop_shear](../../components/nbc105/rc_section_design.py) and [history recovery](../../components/nonlinear_time_history/record_demands.py). Recheck old nonlinear results using simultaneous shear and torque. Keep raw torque and justify any redistribution separately.
3. **Match the cut.** For M1 beam 287, tag 100395 at I+, ESM_ULS_E_Y_POS_PARALLEL_YEminus, the native local actions (P, Vy, Vz, T, My, Mz) are (0, 0, 234.398, 4.812, −1,073.822, 0) in kN and kN m. Local axes are +Y, −X, +Z. Moving 0.625 m to the column face gives My = −927.324 kN m. R90 second-order end and face moments are −1,089.051 and −940.000 kN m. The CHS and deeper-beam trial gives −1,707.457 and −1,434.508 kN m. The [recorder audit](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Channels.csv) found zero differences above 10⁻⁹ in 3,584,520 extrema including case identity. It reads each raw force file once. Apply the I-end sign reversal and local basis first. CQC component bounds cannot identify a concurrent six-component force state.
4. **Match the strength basis.** [Brace 1235](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Brace_basis.csv) in M1 has 7,024.42 kN ESM and 5,592.28 kN MRSM compression against 7,875.06 kN, effective length 3.5674 m. All 592 R84 ratios reproduce. CHS used 4.8415 m with different buckling assumptions, second-order actions and changed mass. Its 7,805.34 kN ESM demand exceeds its separate 7,241.24 kN IS screen. Compare restraint, curve, material and free length before comparing ratios.
5. **Keep sensitivities visible.** The [common design envelope](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Separate_flags.csv) contains 142 beam zones and 36 column entries above one under uncapped Annex B §6.2. The separate IS 16700 §8.5.8 shear comparison has 32 wall entries and 72 coupling beams above one. Each shared row is counted once. Resolve applicability with the reviewer and qualify detailing, short piers, joints and plate connections independently.
6. **Compare like histories.** The [elastic results](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Elastic.csv) include more than one design revision. On the common schedule, XY at 5% with eight pairs, peak average is 0.901314. M5 coupling beam X6_Z2.3_gap8-10 reached 1.000846 for Kocaeli. Damper forces are outside that check. For nonlinear comparisons require a matched design, orientations, record, scaling, step time and completed receipt. M1 samples remain conditional. No all-record or all-member acceptance follows from the mean.

## How to use the models

Open **P28 · Whole building** in the main GUI or either linked Studio. With the active R84 model select **R84 linear review** for its own analysis or **CHS results, R84 & Revit** for the comparison. With the archived R90 P28 model the panel also offers **Set beam levels and run…**. This starts an isolated OpenSeesPy trial. Neither the Studio model tree nor a Tcl solve is a substitute for this trial. No retained script or project is overwritten.

From the repository in the project Conda environment the equivalent call is

```powershell
$env:MKL_THREADING_LAYER = "SEQUENTIAL"
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
python -m components.nbc105.p28_move_report ../outputs/Common480_SHS350x16_R90x14_P28 --levels 13 25 --workers 2
```

On the Windows Conda installation, set these process variables before loading NumPy or OpenSeesPy. A fresh mixed import without sequential MKL reproduced an Intel runtime collision. Never suppress duplicate runtime detection. The worker launcher sets these values and limits MKL to one thread per job. The two-worker study retained the mode count, tolerances and force precision. The recorder audit reuses the original results and reads each raw cut file once.

This requires the matching private P28 linear, joint, detailing, script and motion study inputs. It writes a fresh batch outside the source model and a report with file hashes only after all seven analysis archives are verified. Stop requests finish active jobs before the queue closes. The [solver](../source/components/nbc105/p28_move.py.md) checks input fingerprints and the [report](../source/components/nbc105/p28_move_report.py.md) checks all 32 support reactions, mass, member counts and spectral results.

## When the outrigger moves

Five north–south spans at each level were identified from the previous transfer study. Their low-end grid coordinates in metres are (6, 0), (12, 0), (18, 0), (12, 12), (18, 12). Selection follows endpoints and elevations. The [125 span map](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/Beams/Mapping.csv) avoids relying on an invariant object number. The [eleven candidate positions](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/Beams/Positions.csv) hold the cap at 25.

- **For a position-only comparison**, enter `sweep` to hold all 60 beams at 480 × 1200 mm, on odd levels 3–23 plus 25, in every layout including M0. This reduces the influence of changing beam stiffness. Schedule generation was checked for seven layouts. The 60-beam option has no published structural run here.
- **For a position-specific redesign**, enter the transfer and cap floors, for example `17,25`. The ten beams follow those floors in all layouts. This changes stiffness and dead load as well as the detail. Recheck neighbouring spans and the critical members on both sides of the new transfer band.
- **Actual outrigger relocation** requires rebuilding the brace and FVD endpoints, chevron apex, belt and cap topology, releases, load vectors, device properties and recorder mapping. Recheck mass and the new reactions before comparing demands. The level selector changes only beam sections on the verified original geometry. No relocated brace forces are inferred here.

## Completed trials

The retained geometry has M45, 1100 and 1250 square columns, 600 walls, 140 slab, explicit 600 × 1500 coupling beams, and one centred 28 mm plate per pier. Dimensions are mm. Openings and FVD locations are fixed. Cd 5200 and α 0.4 identify the proposed devices. No nonlinear viscous force or full-stroke verification is inferred from the linear solution.

The CHS trial replaces active steel legs only with nominal Ø323.9 × 35 over the existing pinned length. It uses ten 480 × 1200 beams at 13 and 25 per layout, 480 × 1000 elsewhere. The 550 gross exterior extension loads include signed moments and added mass. New keys, extra diagonal steel and longer post-solve extensions are excluded. Material availability, end detailing and connection stiffness remain to be verified.

| Layout | CHS legs | FVD legs | D + L kN | ESM ULS / SLS % | MRSM ULS / SLS % |
|---|---:|---:|---:|---:|---:|
| M0 | 0 | 0 | 313646.50 | 1.338 / 0.218 | 0.742 / 0.144 |
| M1 | 20 | 0 | 313883.26 | 1.109 / 0.197 | 0.680 / 0.138 |
| M2 | 0 | 20 | 313978.87 | 1.340 / 0.218 | 0.743 / 0.144 |
| M3 | 56 | 0 | 314309.43 | 1.070 / 0.192 | 0.670 / 0.136 |
| M4 | 36 | 20 | 314405.05 | 1.199 / 0.205 | 0.700 / 0.139 |
| M5 | 112 | 0 | 314972.37 | 1.048 / 0.189 | 0.669 / 0.134 |
| M6 | 72 | 40 | 315163.59 | 1.191 / 0.204 | 0.697 / 0.139 |

The [direct comparison](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/Layouts.csv) separates D + L gravity, the D + 0.3L preload and seismic weight. The horizontal mass excludes base contributions. The vertical entries include them. The archive’s earliest raw input cards retained an old preload field. The report uses measured ULS and SLS reactions, verified independently against the load patterns. The stale field did not enter the solver. Subsequent runs also update preload metadata and distinguish the original weight file hash from the new floor vector.

The maximum static balance discrepancy was 0.000221 kN. Eight signed initial cases per tower used 1.2D + 0.5L ± 1.5E. Peak amplification was 1.01869. The initial stability combinations exceed some member strength screens and remain visible as IS_INITIAL. They are separate from the NBC combinations. MRSM governs the project ULS comparison. Each state used 40 modes with at least 93.18% horizontal participation, both axes and three eccentricities. The 84 force factors range from 1.267 to 1.581. Drift was kept outside this force scaling. There are 252 static domain captures and 84 modal envelopes. Individual shell maxima were never summed into a signed modal pier demand.

## Decisions and limitations

1. The [independent R84 archive](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Linear_members.csv) has 24,379 entries for each method with no saved flags. These include beam zones, columns, joints, walls, explicit coupling beams and applicable braces. They exclude connector approval and nonlinear acceptance. The sampled M1 XY records still lack completion receipts. The maximum observed Kocaeli shortening screen reaches 2.394 without local restraint and 1.539 with restraint. Chi-Chi and Loma Prieta also exceed the restrained screen. The whole pier reaches 1.021 of the conditional steel-only screen while the plate’s modelled share reaches 0.532 in Kocaeli. The 248 beam segment changes on 56 members confound a rib-only comparison. Check [common durations](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Matched.csv) and the unmatched entries in Runs.csv.
2. In the CHS study, revised bars reduced flagged beam zones from 72 to zero for ULS ESM, 26 to zero for SLS ESM and 27 to zero for the ULS preload plus modal bound. The largest revised ratio outside IS_INITIAL was 0.99251. The separate sway proxy reached 0.99128. See [the reinforcement schedule and its assumptions](../source/components/nbc105/p28_move_members.py.md). A preload plus absolute envelope does not replace signed load combinations, a fresh joint, column and wall design, or the full capacity-shear check.
3. Eight M1 ULS ESM legs exceed the separate IS curve-c axial check at 35 mm, peak 1.078. The AISC axial screen peaks below one there. At the same forces 38 mm retains four flags and 40 mm clears the axial comparison at 0.965, but increases area about 12.31% and inertia about 9.01%. The plain-end development proxy remains above one. No global 40 mm response or material availability is asserted. Annex B and IS wall shear remain [separate sensitivities](P28_DETAIL.md).
4. [Revised hook projections](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/Beams/Hook_loads.csv) are 450 mm at the five level 13 ends and 275 mm at five roof ends. They require another 15.12 kN per tower plus moments. Full joint fit, development and rerun of this change remain open. Under the separate saved P28 force set, the diagonal cage trial reduces 128 outer gaps below 25 mm to zero with 26 mm minimum. A projected margin does not qualify the congested hoop arrangement. The fixed openings retain the previous local short-pier exception.
5. The [K220 alternative](../source/components/nbc105/p28_collector_trial.py.md) uses 220 square caps 25 thick and 40 × 80 blades. With the four-edge fixture the peak is 46.8 kN/key. The free-edge peak reaches 921.4 against a 149.2 kN bearing proxy. The keys alone add 7342.72 kN per tower. The revised diagonal bars add another 110.77 kN before hoops. The [3150 paired ESM cuts](../../REPORTS/STUDIES/R90/Standalone/Plate28/Move/Plate.csv) provide a linear projection only. The largest plate shear was 12.94% of its expected transfer target. Actual perimeter force transfer, local and overall buckling restraint, welds, concrete group failure, cyclic slip and revised building mass remain unresolved. See [Revit coordination](R90_REVIT.md) for the 469-part sample.

## Sources

- Government of Nepal, [NBC 105:2025, Seismic Design of Buildings in Nepal](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), §§3.6, 5–7, especially §7.5 and Annex A §§5.1–5.5, printed pp. 76–79. See the [project load basis](P28_LINEAR.md) for effective wall areas and eligibility.
- Bureau of Indian Standards, IS 16700:2023, *Criteria for Structural Safety of Tall Concrete Buildings*, §7.2(d), initial stability case. See [brace-path assumptions](../source/components/nbc105/p28_brace_path.py.md) and [deformation comparisons](../source/components/nbc105/p28_leg.py.md) for screening conventions.
- AISC, [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181), §§D2.7 and H6, commentary Fig. C-H6.2. The study’s custom details are hypotheses and require independent qualification.
- OpenSeesPy, [elasticBeamColumn](https://openseespydoc.readthedocs.io/en/stable/src/elasticBeamColumn.html). The trial preserves end releases and adjusts gross section properties and equivalent gravity loads. See [direct source](../../components/nbc105/p28_move.py).
