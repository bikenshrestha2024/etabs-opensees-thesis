# 4.000 m floor-to-floor · receiver and anchorage review

**Hold for connection redesign.** All checks below refer to the non-damped M0/M1/M3/M5 comparison with 800 × 1,050 mm beams, 1,300 mm square columns, M45 concrete, Fe550 reinforcement and round 406.4 × 20 braces. The 140 mm slab and ordinary beams leave 2.950 m clear beneath the beams. A steel receiver would reduce local clearances to 2.360 m beneath the side boxes and 2.310 m beneath the head. M0 needs no receivers. No earthquake records were run here.

## What the model contains

[Receipts](Receipts.csv) verify 188 leg identities, 94 apexes, 64 column stations, 40 wall legs, matching global identifiers, elevations, paired fixed and sliding directions, node weights and current model hashes. All four layouts include the declared receiver gravity and seismic weight. In the global analysis the 5 m pin-ended brace still loads a beam workpoint. A proposed alternative would collect the apex in a steel head and transfer through two side boxes to a sleeve on the column or a post at the wall return. Its restraint, offsets and contact elements are absent in the solver. Do not apply these two force paths simultaneously. The [RC-only estimate](../Frame/ApexGeometrySummary.csv) illustrates why a bypass matters.

An interleaved end geometry with a 293 mm lug envelope leaves 445 mm free shaft (965 mm between pins) at the column or 479 mm (999 mm between pins) at the wall. See [Geometry](Geometry.csv). The gross 5 m CHS therefore requires a revised stiffness, restraint and buckling model before any design adoption. This check does not establish pin contact, slotted-end resistance, fatigue life or weld capacity.

## Gravity and seismic weight

[WeightAudit](WeightAudit.csv) independently reconstructs [Mass](Mass.csv) and [Summary](Summary.csv). Side boxes and the head are counted once per paired bay. Sleeve and internal diaphragm are counted once per column station. A post is charged per wall leg. The separate [floor ledger](FloorHeight.csv) conserves both total weight and first vertical moment with equivalent loads on adjacent levels. Receiver allowances are explicit extra steel. The frame already includes its CHS shaft.

| M5 quantity | Gross or replacement contribution, kN |
|---|---:|
| 112 side boxes, 300 × 1,500 mm, webs 65 mm, flanges 90 mm, length 4,400 mm | 8,561.472 |
| 56 heads, 1,300 × 590 mm hollow section, 850 mm clear length | 1,381.933 |
| 36 stepped 70/150 mm sleeves on 1,300 mm columns | 4,634.741 |
| 36 internal diaphragms 400 mm thick, concrete replacement | 1,265.859 |
| 20 external 400 × 560 mm wall posts | 1,000.494 |
| 20 local 300 × 60 mm return allowances, concrete replacement | 54.305 |
| 56 apex fitting allowances at 80 kN | 4,480.000 |
| 112 foot fitting allowances at 45 kN, including nominal keys | 5,040.000 |
| **M5 additional weight** | **26,418.804** |

Steel density is 7.85 t/m³, with 9.81 m/s² used for allowances. Deduct existing 24.992618 kN/m³ concrete in the diaphragm and local return envelopes. The local 60 mm allowance includes a nominal 24 mm reinforcement beside a 36 mm plate. Strength calculations use the 36 mm plate alone. M5 includes 16,898.804 kN dimensioned steel and nominal net replacements, 2,149.278 kN nominal shoes and keys within the foot allowance, and 7,370.722 kN undimensioned fittings. The adopted total is 25.245 times the full modeled CHS shaft weight. Even excluding undimensioned fittings would leave 19,048.082 kN. This is too large to treat as incidental weight.

[Envelopes](Envelopes.csv) finds no unintended solid-envelope overlaps among the 260 principal M5 receiver parts and the ordinary frame and wall boxes tested. Sleeves intentionally enclose their host columns. This check excludes bars, couplings, shoes, gussets, pins, welds, slab openings and tolerances. The estimated M5 return overlaps with existing steel and other returns amount to about 3.04 kN. The unslotted diaphragm allowance neglects 118–176 kN of possible deductions for pumping and bar holes. Current full 5 m shafts weigh 1,046.51 kN versus 94.45 kN for the exposed short stubs alone. Pin ends and transitions must be measured before any reduction. Retain all weights when interpreting current runs. Less steel, changed clearances or a different load path require new global analyses.

## Force transfer and interaction

[HostSummary](HostSummary.csv) rolls up the 49 gravity, ESM and MRSM folders for each braced layout. Gravity is one case. Each ESM positive and negative pair maintains signed simultaneity. Each MRSM pair produces an independent component bound, giving 37 evaluated rows per location in total. The [detailed column](HostColumn_M5.csv) and [wall](HostWall_M5.csv) records include the controlling family and host identifiers. Files with M1 and M3 suffixes cover the other layouts.

| Layout | Centred pad | Diaphragm plus host P–M | In-plane wall plus elastic P36 share | In-plane wall, all force to P36 |
|---|---:|---:|---:|---:|
| M1 | 0.382 | 0.856 | 0.412 | 0.545 |
| M3 | 0.340 | 0.854 | 0.386 | 0.550 |
| M5 | 0.357 | 0.933 | 0.406 | 0.579 |

These are comparative demand ratios. The column estimate interpolates global actions at each diaphragm interface, subtracts the opening and all 56 bar holes and adds absolute bending stresses about both axes. The local vertical pressure also carries 1.5 times an estimated receiver weight. The in-plane plate sensitivity sums absolute elastic axial and shear contributions at matching cuts, bounding the sign of the cross term in the von Mises stress. The reference shares are based on equal strain and the full-plate alternative. The calculations may count already applied brace and dead-load effects twice. They cannot validate actual shear flow into the wall, confinement, concrete splitting or individual studs.

Separately, a capacity sensitivity uses +11,517 and −10,470 kN axial states, zero and 30% and 54% residual compression. These values use project multipliers on 345 MPa steel and are unverified upper scenarios. They are independent of demand. [PairedEquilibrium](PairedEquilibrium.csv) includes imposed head-offset couples and checks all six wrench components at both ends. Its maximum residual is below 1.3 × 10⁻⁹ kN·m. [Steel](Steel.csv) gives gross-section utilization up to 0.761. The separate combination of host and independent capacity envelope reaches 1.570. This conservative sum flags 42 of 64 stations considering gravity and ULS and 46 if serviceability host cases are included. It is a sensitivity, not a prescribed load combination.

## Governing open details

* **Guidance.** Eight signed pairs of opposed pads measure 650 × 1,250 mm each. Equal stiffness and common friction signs give 0.966, but a graded continuous liner gives 1.175 in [Bearing](Bearing.csv). [AdverseGuides](AdverseGuides.csv) checks independent friction signs and 256 corners per set of pad tolerances. With ±10 mm head offset, side stiffness ratio 1/1.5 to 1.5, upper pad stiffness half of lower and ±5% independent pad stiffness, the peak is 0.941 at friction 0.05. A hypothetical backup sliding surface capped at friction 0.10 gives 0.976. A hard jam at either shoe gives 1.749, and twice the pad tolerance already raises the backup to 1.028. No guide travel, preload, friction or cyclic qualification has established those conditions.
* **Wall post.** [AdversePosts](AdversePosts.csv) uses only 2.475 m of effective X seam and 2.900 m Y seam. At the backup bound, the post and P36 seam reach 0.876 and 0.920. A jam reaches 2.395 and 2.948. Verify the separate transverse shear, yaw, roll, seam weld, transition to boundary steel, concrete anchors and compatibility at perpendicular jambs.
* **Confinement.** [Perforations](Perforations.csv) checks all four candidate cages against 52 mm holes and a 340 mm pumping opening. Straight bars have 6–8 mm nominal radial play. A 400 mm solid internal diaphragm interrupts at least five 75 mm or six 60 mm link planes. Straight-bar fit does not resolve those transverse conflicts. Local strength and confinement need a new load-transfer design.
* **Alternative anchorage.** [CollarOptions](CollarOptions.csv) screens positive bearing on external cast shoulders under a 19.407 MN vertical upper demand. At 24 shoulders per face, 1,100 mm effective width, 30 mm projection and 50 mm root, uniform sharing gives 0.370 gross bearing and requires 3.68 MPa average root shear. Half sharing doubles each demand. Do not cut into the 40 mm cover. A projecting collar reduces available sleeve thickness unless the outside dimensions change. No breakout, confinement, dowel, splitting, local bending, weld or fatigue acceptance follows from this sensitivity.

## References and reproduction

1. [Nepal NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=90), Annex A §§4.2.3 and 4.3, especially Eq. 4.3.1, for transverse and special confining reinforcement. The tighter spacings checked here come from the project frame schedule.
2. [ANSI/AISC 360-22, Specification for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a360-22w.pdf#page=216), §J8, Eq. J8-1, used as a comparative full-area concrete bearing pressure only, without area enhancement. Reference pressure is 0.65 × 0.85 × 30 = 16.575 MPa. The 30 and 35 MPa cylinder strengths are separate assumed sensitivities. M45 does not establish either cylinder value. A base-bearing expression does not qualify a cyclic side pad or keyed jacket.
3. [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178), §§F2.3, H6.3, H6.5c–d and H6.6c–d. The brace expected-force approach is a sensitivity pending system classification. The composite wall requires independent boundary, buckling, connection and anchorage checks.
4. [G. Minafò, Analytical modelling of force transmission in axially loaded RC columns with indirectly loaded jackets, Engineering Structures 181 (2019), 15–26](https://doi.org/10.1016/j.engstruct.2018.12.004), for the dependence of jacket transfer on interface action. No empirical capacities were taken from this paper.

Run scripts with project Python from the repository root using assertions. The input generator mass.py uses older layout identifiers as a topology seed only. It assembles the 4.000 m quantities afresh. The independent host.py --quick check then requires signed model configuration and receiver identities in the new Cases folder. Run bearing.py, pads.py, release.py, adverse.py, wall_post.py, adverse_posts.py, equilibrium.py, cages.py, anchors.py, audit.py, host.py and summary.py. The local mechanics.py kernel reproduced 375 existing side-box checks exactly with the new geometry. The final host.py run requires complete saved force combinations. No script in this directory starts a structural solve.


## Actual common cage assignments

[AssignedPerforations](AssignedPerforations.csv) checks station coordinates, storey, complete frame schedule and individual bar coordinates. [ScheduleChecks](ScheduleChecks.csv) aggregates per layout. The areas and section moduli below deduct only the holes for the assigned bars and the central opening. The stress estimates use the tighter of separate axial and bending maxima or a scaled full-section bound. Each row spans the same 64 physical column stations across M1/M3/M5. Never sum counts across alternatives.

| Common case | Cage A / B / C / D | Minimum interrupted link planes | Nominal plus host bound | Capacity plus host bound | Above 1 in latter |
|---|---|---:|---:|---:|---:|
| Direct | 64 / 0 / 0 / 0 | 320 | 0.8665 | 1.4780 | 36 |
| DirectPull | 64 / 0 / 0 / 0 | 320 | 0.8665 | 1.4780 | 36 |
| AnnexB | 30 / 8 / 0 / 26 | 346 | 0.9128 | 1.5564 | 36 |
| YieldCap | 38 / 0 / 0 / 26 | 346 | 0.9128 | 1.5564 | 36 |

The 36 stations exceeding the capacity sensitivity are the 18 at M3 and 18 at M5 at the mid-height outrigger. This does not clear any of the 64 confinement conflicts. Reproduce after the four schedules are available using assigned.py then verify_current.py. The latter checks model and configuration hashes, schedule hashes, coordinate hashes, complete action-row counts and the duplicate mass interface files.
