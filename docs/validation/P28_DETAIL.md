# P28 reinforcement, brace ends and plate transfer

[Linear model](P28_LINEAR.md) · [Joint and stiffness study](P28_JOINT.md) · [Revit coordination](R90_REVIT.md)

**No tested schedule clears the combined design checks.** The Reserve reinforcement improves the linear beam and frame results. Saved M1 motions still exceed the beam shear and torsion screen. The Kocaeli window also exceeds the conditional whole-pier screen. Brace anchorage, wall stability and connector transfer remain open. Keep these trials separate from the reference sent for nonlinear analysis.

## Common dimensions and next tests

The evidence below uses `REPORTS/ALL_LAYOUTS/P28_detail` under `Common480_SHS350x16_R90x14_P28`. The linear reference batch is `20261226_105000_396531`. Dimensions are mm. The concrete and bar grades are M45 and Fe500. Preserve all 2,000 mm openings and 32 physical foundations.

| Member | Reference | Next check in a separate model |
|---|---|---|
| Beam | 480 × 1,000 | Start with Reserve. Test deeper sections at stressed zones on the same storeys in all layouts. |
| Column | 1,100 and 1,250 square | Check the two-perimeter individual bar arrangement and joint restraint. |
| Slab | 140 | Recheck supports, local punching, deflections and intersections if beam depth changes. |
| Wall | 600 overall, central 28 steel web between two 286 RC leaves | Check embedded perimeter steel, bow restraint and anchor groups with the actual cage. |
| Coupling beam | 600 × 1,500 explicit beam | Verify roof diagonal development at both ends and confinement against each steel web. |
| Brace | SHS 350 × 350 × 16, one 90 × 14 rib on each face | Trial a 323.9 OD × 35 CHS without ribs, with enlarged internal ends and a designed collector. |
| FVD | Cd 5,200 and exponent 0.4 where present | Retain until velocity, force, stroke, heat and attachments are verified in damped layouts. |

`RC/Layouts.csv` records the section and model identities. In M0 through M6 order the steel leg counts are **0, 20, 0, 56, 36, 112, 72** and the device counts are **0, 0, 20, 0, 20, 0, 40**. M1 alone cannot validate the dampers.

## Linear frame and confinement

[Beam checks and references](../source/components/nbc105/p28_beam_verify.py.md) · [Detail calculations](../../components/nbc105/p28_detailing.py)

`Beam/Summary.csv` covers 25 sets. P28, B90P90 and B75P75 cover every layout. Only M1 and M6 also have B90P75 and B75P90. These cases vary brace end and plate stiffness. The independent frame takes 25% of the larger directional ESM and scaled eccentric MRSM base shear. It includes 18 column bases and 500 spans between columns. Its gravity sway check is separate from the whole-building IS 16700:2023 §7.2(d) initial P–Delta case. Retain ULS ESM as a comparison, MRSM as the governing dynamic procedure and Annex B and IS shear as separate sensitivities.

| Peak utilization | Common | Reserve |
|---|---:|---:|
| Whole-building beam | 0.999910 | 0.975413 |
| Independent frame beam | 0.959199 | 0.940951 |
| Independent frame beam with gravity sway | 0.999868 | 0.975124 |
| Beam hoops | 0.999904 | 0.969174 |
| Whole-building column | 0.619379 | 0.619379 |

Reserve targets 1.025 times the paired beam actions during selection. The reported checks use original demands. The minimum non-roof column-to-beam moment ratio is 2.033. Four Y joint directions at elevation 45.6 m exceed the available hoops if framing confinement is removed. The maximum ratio drops from 1.348 to 0.904 in the alternate area check with eight D12 legs at 75 mm. Verify the actual joint width and link paths. The 550 proposed beam extensions reach 325 mm and would add an estimated 1,719.6 kN gross under Reserve before overlap deductions. The saved analysis excludes this change.

Apply [NBC 105:2025, Annex A §§4.1–4.5 and §5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=95), printed pp. 60–79. Use the larger horizontal projection under §4.4.2(b), check the hook independently and verify splice locations. The following are local schedule checks.

- `RC/Beams.csv` covers 1,750 zones. The close-link option uses 75–100 mm spacing. All face and quarter-continuity screens clear. Recheck the revised links after the motion comparisons below.
- `RC/Columns.csv` retains 120 paired-bar rows among 450 columns. For individual bars use the **Redistribute** comparison in `Beam/Single_Columns.csv`. Two nested perimeters retain steel area and reach 3.988% maximum. Confirm inner bar restraint and tie paths. D40 would need 1,440 mm at 36 diameters against 1,400 mm available in the central half of the clear height.
- `RC/Boundary.csv` checks 1,575 pier rows with separate loops in each leaf. D16 links at 65–70 mm clear the local area and pitch screens. On the net RC area 315 rows exceed the 4% practical guide, peaking at 4.218%. The 700 fixed 2 m ends retain a length-to-thickness ratio of 3.33 against the project threshold of 4. Keep the geometry exception visible.
- `RC/Diagonals.csv` checks 700 coupling beams including 616 requiring diagonal reinforcement in this schedule. The 28 roof proposals cover 56 ends. The smallest computed straight-seat margin over 1.5 development lengths across the table is 200 mm. Actual bends, stud and boundary-bar clashes, overlapping hoops and the end force path still need verification.

## What the M1 windows establish

[Concurrent force method](../source/components/nbc105/p28_window_check.py.md) · [Saved motion reader](../source/components/nbc105/p28_history.py.md)

**Sampled paired demand** takes the resultant of both shears and the absolute torsion at the same saved time for each tag. The 0.02 s sampling may miss intermediate peaks. **Separate upper bound** uses the all-step maximum of each component independently. The maxima can occur at different times. Their combination bounds the project's monotonic utilization calculation and cannot identify a physical simultaneous force vector. Recorder rounding can reverse the last digit. The check maps 3,300 beam tags to Reserve zones by verified member identity. It reuses earlier motion responses with a proposed capacity schedule.

| M1 ULS XY window | Paired peak | Upper peak | Flags paired / upper | Beam 331 paired |
|---|---:|---:|---:|---:|
| R90 Chi-Chi, 5.5 s | 1.333 | 1.334 | 2 / 2 | 0.647 |
| R90 Kocaeli, 3.5 s | 1.277 | 1.277 | 3 / 3 | 0.704 |
| Apex Kocaeli, 3.5 s | 1.827 | 1.858 | 8 / 9 | 1.199 |
| Apex Northridge, 6.5 s | 1.652 | 1.684 | 12 / 14 | 1.057 |

`Window/Beam.csv` places the highest paired value at beam 379, tag 100825. The link search in `Window/Hoops.csv` clears ten of 15 flagged zones at fixed upper demand. Beams **287, 303, 311, 321 and 331** still reach the IS 456:2000 Table 20 maximum shear stress screen. Stronger links alone cannot remove that limit. Beam 287 needs up to 1,105.45 mm effective depth at the current width. A **480 × 1,200** trial would give about 1,126.5 mm if its 73.5 mm bar offset were unchanged. Recalculate demand, effective depth, stiffness, gravity, joint hierarchy and clearances before selecting it.

The critical Apex Kocaeli X pier at elevation 6.1 m carries **16,388.92 kN total** at 1.18 s, including **1,738.23 kN** in the plate. The separate plate peak there is 2,351.76 kN. Under [AISC 341-22 §H6.5, Eq. H6-1, p. 9.1-126](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180), the conditional steel resistance is 0.90 × 0.60 × 345 × 28 × 4,000 / 1,000 = 20,865.6 kN. Applying the project's 1.30 record-mean factor to this single window gives **1.02109** and 28.59 mm equivalent thickness at fixed demand. This is a sensitivity only. Do not sum concrete and steel capacities or use the smaller plate share to clear the whole-pier demand. Confirm the record suite, boundary and stability assumptions before using that resistance.

## Brace and connection

[Brace comparison, calculations and IFC limits](../source/components/nbc105/p28_brace_path.py.md) · [Ribs and weld development](../source/components/nbc105/p28_leg.py.md)

`Brace/Summary.csv` compares nine candidates against 1,072 force envelopes on 296 legs. R90 reaches 0.938 axial use and 1.265 for the full flat without credit for intermediate restraint. The CHS trial reaches **0.421** width, **0.970** axial and **0.991** transferred movement use. The movement check applies old displacements to a different member using [AISC 342-22 Table C3.4, pp. 38–39](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70) by analogy. The narrow margin requires a new structural solution with the actual joint restraint.

The 35 mm tube trial uses a 200 mm internal taper to an 85 mm thick end land, 50 mm long. Matching full-penetration weld and base-metal screens give 0.755 for the [AISC 341-22 §F2.6c](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=128) transfer target and 0.798 for the separate Annex B comparison. Independent bending reaches 0.951. Combined actions, rotation, weld qualification and the embedded collector remain open. Doubling the vertical component of the larger target gives a conservative apex tie requirement of 76,183 mm² at 0.9 Fy. This is an independent bound. The member-axis mass estimate adds 223.4 kN in M5 alone. The IFC shows tube geometry only.

## Wall plate and connector transfer

[Panel, weld and anchorage calculations](../source/components/nbc105/p28_plate_path.py.md) · [AISC 341-22 Commentary Fig. C-H6.2](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=455)

The four-edge panel calculation imposes affine shear, with 100 or 400 kN/mm stud springs and assumed perimeter stiffness. At 70,000 kN/mm per metre of edge, `Plate/Summary.csv` gives distinct shank ratios for three force bases.

| Load basis | Highest shank use |
|---|---:|
| Signed paired ESM steel forces, 6,300 cuts | 0.0384 |
| Recorded net-wall magnitudes assigned to the fixture, 28,125 cuts | 0.0849 |
| Expected steel web transfer target, 0.6 Ry Fy t b | 0.4037 |

The net-wall assignment cannot establish simultaneous steel and concrete demand. The independent collective transfer fixture reaches **3.258**. Under the expected web target a single head reaches 0.895 at 1 mm assumed bow and 2.359 at 2 mm. Sharing between two heads would require evidence of strip capacity, anchorage, deformation compatibility and group breakout resistance.

The refined edge projection reaches 6.1885 kN/mm. A **30 mm receiving section** at assumed Fu ≥ 460 MPa gives 0.997 in a pure-shear comparison per [AISC 360-22 Table J2.5 and §J4.2](https://www.aisc.org/2022spec). The receiver is separate from the 28 mm web. Check all four edges, concurrent active concrete, local buckling, cyclic slip and mixed loading per AISC 341-22 §§H6.5–H6.6. The stud option adds about 1,008 kN per tower. The trial of two D16 U-bars per head adds about 12,073 kN and should be dropped pending a workable group detail. Neither mass is in the reference.

## Recorder scope

[Index code](../../components/nbc105/p28_channels.py) · [Reference recorder coverage](../source/components/nbc105/p28_recorders.py.md)

`Channels/Index.csv` identifies 1,008 files across the three shared stiffness cases and seven layouts. Each set has four gravity or preload files, eight initial P–Delta, 16 ULS and eight SLS ESM, and six MRSM per limit state. Each element belongs to one recorded family. The reader checks tags and vector widths before aligning complete end vectors. `Channels/Critical.csv` lists 14,166 independent extrema with source file and identity. Use original files to recover simultaneous actions. Static records include signed global end forces and moments plus six nodal displacement and rotation components. Spectral rows contain CQC element magnitudes. They provide no signed history or simultaneous node vector. Neither these extrema nor the IFC layers qualify a nonlinear model, damper or connection.

## Trial depth and simultaneous actions

The [selective depth schedule](../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/RC/Selective.csv) retains 480 × 1,000 at eight members with a tie-only option and uses 480 × 1,200 over the complete lengths of **287, 303, 311, 321 and 331** at level 13. Across these 39 zones, the largest upper utilization is 0.99110. The 1,150 mm trial still reaches 1.02689. With the deeper sections limited to those five members, the effective-depth minimum face area screen remains clear. Using 1,200 mm at all 13 members would leave 15 zones short on that criterion. These are fixed-action calculations using the M1 windows, with no inferred response in other layouts.

The [span check](../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/RC/Spans.csv) traces all 35 locations. It deducts 625 mm at the column and allows 300 mm at the wall from the 6,000 mm centreline spacing. This gives 5,075 / 4 = 1,268.75 mm under [NBC 105:2025 Annex A §4.1.1(c), printed p.60](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=83). Confirm the interface and actual support projections. Added gross self-weight is about 2.4 kN/m before overlaps. Deepening the five beams changes the joint depths, gravity loads, section stiffness and splice zones. The stub IFC assumes the reference depth. Recompute the global response and all strength and detailing checks before adoption.

## Scope of saved motion review

The project scan at 2026-12-26 06:58 UTC found 244 model-owned attempts and 41 loose archived summaries. Among 209 nonlinear RC folders, 112 had no completion receipt, 52 represented windows, 38 lacked a recorded start and full-record evidence, and seven reported a full gate without a verified start. Another 35 folders concern elastic towers. These are folder counts, not independent full histories. The files establish the model and motion identities, not who initiated the calculation. No new NLTHA ran here.

The new R84 M1 Kocaeli and Chi-Chi attempts had no completion receipts at the cutoff. They are separate from the R90 and Apex studies. [The previous rib comparison](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/Leg/Sections.csv) puts the 84 × 15 rib alone at 0.813, but the unsupported full flat stays at 1.265 for R84, R70 and R90. That ratio is a section slenderness screen, not a measured buckling force.

Four P28-family M1 windows had matched receipts. All four used a different beam schedule in 1,210 of 1,750 normalized zones. Each Apex schedule split ten middle zones into extra entries, all compared. [Material events](../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/History/MaterialEvents.csv) distinguish active RC strain channels from missing data. Per motion, all 3,300 beam and 450 column segments had core and cover responses. The 3,200 wall panels split into 750 core and 2,450 cover observations. None of these four windows reported core crushing. Of 100 coupling hinges per window, 90–94 were marked yielded. Peak hinge rotation was 6.42% of the stored strength-loss threshold. The hinge record supplies no confined fibre history for that member. The project must still verify cyclic behaviour, failure criteria and the complete duration with the adopted bars. No current P28 FVD layout has a matched full record here.

## Running and checking the comparison

From the main GUI or either Studio choose **P28 · Whole building → Sizes & confinement**. To reproduce the study choose **Check detailing** or run `python -m components.nbc105.p28_detail_report "<P28 study root>"` from the repository in the project Conda environment. The job requires the original model hashes, private arrays and baseline and joint receipts. Current comparisons are pinned to the stated batch. If a new baseline supersedes it, reconcile the source sets before rerunning. The workflow reads only completed responses and creates an isolated dated folder. It shares a single read of the 25 sets for both bar studies. It does not launch time histories.

The two end-to-end runs returned the same numerical CSV files for all shared checks. Each IFC changed its timestamp and ownership time. No geometry record changed. The [public offline report](../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/README.md) also includes the later span and state audits. Attribute and reference checks against Revit 2027 IFC2X3 covered 43,739 entities in seven layers. The common 550 end envelopes clear one another. No native Revit clash detection, bar placement approval, cyclic weld tests or site material certificates are implied.
