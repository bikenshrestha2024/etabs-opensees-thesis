# P28 · Whole-building load paths in M0–M6

[Offline dashboard](../../REPORTS/STUDIES/R90/Standalone/Plate28/index.html) · [All tables](../../REPORTS/STUDIES/R90/Standalone/Plate28) · [Revit layers](R90_REVIT.md)

**Retain the 28 mm plate and 90 × 14 mm ribs as the research baseline. Structural release remains open.** Changing to 70 × 18 alone did not change the calculated linear load path. The completed nonlinear windows show excessive brace shortening. In Kocaeli the lower X pier also exceeded the plate-only project check.

## One system, one load pattern

Take the positive branch of ESM_ULS_E_Y_PM_PARALLEL_YEplus in M1. Hold its sign and eccentricity fixed as each model recalculates its own response. This is a diagnostic ULS ESM comparison. Negative axial force denotes compression in this example. Local signs follow the recorder orientation. The two frame members meet brace 1239 at node 1235. The core cuts illustrate redistribution across the floor.

| Signed action | Baseline | 70 × 18 | Half brace stiffness | Half plate stiffness | Both halved |
|---|---:|---:|---:|---:|---:|
| Brace 1239, P, kN | −7,024 | −7,024 | −4,547 | −7,392 | −4,830 |
| Beam 332, My, kN·m | 1,197 | 1,197 | 1,483 | 1,258 | 1,573 |
| Column 230, P, kN | −16,310 | −16,310 | −15,321 | −16,928 | −15,909 |
| Pier Y12, z = 45.6–49.4 m, in-plane V, kN | 5,642 | 5,642 | 2,700 | 6,727 | 3,381 |
| Coupling beam X6, z = 47.9 m, opening 8–10, in-plane V, kN | −661 | −661 | −659 | −653 | −654 |

[Transfer floor](../../REPORTS/STUDIES/R90/Standalone/Plate28/Transfer_floor.csv) follows opposite ends of the reference leg, attached frame segments, level 13 piers and coupling beams and the lower X pier. It uses M1 brace 1239 and M6 brace 1242. End 0 means I, bottom or left. End 1 means J, top or right. ESM retains the signed branch governing absolute brace axial load. MRSM reports absolute component envelopes at a common pattern. Modal maxima need not occur together. [Interaction](../../REPORTS/STUDIES/R90/Standalone/Plate28/Interaction.csv) instead tracks each family's individual baseline critical cut for each component. The cross term equals the combined percentage change less the two individual percentage changes. Do not assemble a joint free body from independent peaks.

Four exterior ribs at the face centrelines of SHS 350 × 350 × 16 add 5,040 mm² for either option. The sharp-corner area is 26,416 mm². Calculated second moment drops from 522.06 to 510.58 million mm⁴. The model releases both bending axes at both ends. With the same axial stiffness, all 204 tracked reference actions were unchanged by R70. This cannot resolve local face buckling. A restraint model must distinguish deformation of the full tube flat, the rib and the weld. Use measured end restraint and actual clear length, connection flexibility, imperfections, cyclic steel and joint force histories before assigning improved restraint. The reported whole-face buckling comparison has no independently matched shell-test file here.

## Member checks and sensitivity

The primary schedule has 750 beams split into 1,750 reinforcement zones, 450 columns, 225 piers and 100 physical coupling beams per layout. The 3,300 frame beam segments map once to those zones. Steel leg counts are 0, 20, 0, 56, 36, 112 and 72 in order. Device counts are 0, 0, 20, 0, 20, 0 and 40. Damper sizing retains Cd 5200 and exponent 0.4. The FVD, joint and slab schedules are prior evidence. A viscous damper's force, stroke, connections and thermal demands require the actual dynamic response. No new damper qualification follows from elastic force checks.

Each baseline has 49 signed load folders reduced to gravity and 24 positive/negative pairs. The original and proposed roof reinforcement both had zero primary exceedances across 449,275 zone or member checks. The largest unrounded beam use was **0.99998443** at M1 beam 877 END under SLS ESM X. This gives almost no margin. Peak column, brace, pier and coupling beam uses were 0.60798, 0.89158, 0.73073 and 0.99707. The separate 572 mm net RC wall shear screen covers 7,875 baseline and 9,000 sensitivity entries including SLS, all within the selected limits. The gross member section and the net shear sensitivity test different assumptions.

The 50% modulus reductions are analyst-selected brackets at unchanged geometry and mass. They are independent full member-force solves for **M1 and M6**. The plate remains tied to the concrete, so the reduction does not model actual slip. No degraded run is claimed for the other five layouts. R70 and each stiffness trial recompute both limit states and check 40 modes and their own base shear scaling.

| Trial | M1 flags / distinct beam IDs | M6 flags / distinct beam IDs |
|---|---:|---:|
| Baseline and R70 | 0 / 0 | 0 / 0 |
| Brace50 | 0 / 0 | 4 / 2 |
| Plate50 | 136 / 78 | 512 / 100 |
| Both50 | 160 / 82 | 676 / 126 |

The 676 M6 entries span 244 zones. Of these 676, bending alone crossed the limit in 576 and equivalent torsion pushed another 100 above it. At beam 657 START, storey 2, tag 102055, Y negative eccentricity, the ESM ULS magnitude ratio progresses from 0.96776 to 0.98020, 1.07681 and 1.08910 for baseline, Brace50, Plate50 and Both50. The Both50 face demand is approximately 831.49 + 17.98 kN·m against 779.98 kN·m. Keep beam torsion and joint demands in the system comparison even when the redesign targets brace stability.

## Analysis basis

- The 32 foundation reactions, full D + L gravity benchmark, seismic weights and initial P–Δ checks are separate. The ledger includes the centred 28 mm plate once in each plated wall. Plate-only trials do not change the fixed openings. Effective wall areas use 2.073174515 m² and 2.203080332 m². The first-order member combinations and second-order drift runs retain distinct source receipts. Initial IS 16700:2023 §7.2(d) uses the project's 1.2D + 0.5L ± 1.5E check. Initial maximum amplification was 1.01857.
- NBC 105:2025 §§3.6, 5–7 provide the project combination, weight, period, drift and response spectrum basis. MRSM governs the project ULS review. The ESM comparison also provides the scaling reference. Force scaling uses max(1, ESM shear / raw MRSM shear) per direction and eccentricity. See [response](../../REPORTS/STUDIES/R90/Standalone/Plate28/Response.csv) for the independent member-force and drift solver results. Peak Y drift in M2 was 1.34949% and 0.21905% ESM, 0.74582% and 0.14480% MRSM, ULS then SLS. The smallest baseline participating mass was 93.19%.
- NBC Annex A §§5.1–5.2 and 5.5, printed pp. 76–79, inform wall shear and diagonal detailing. The unchanged 2 m by 600 mm end piers retain 700 local geometry exceptions. The previous 56 frame roof ends remain separate from coupling diagonals. [Roof option](../source/components/ui/p28_anchorage.py.md) uses 24 D20 per diagonal, 13.75°, 1,080 mm anchorage and twin D16 hoops at 50 mm. All eight common roof projections fit in this proxy. The rechecked peak roof use is 0.94034. The 128 narrow hoop clearances remain under review. The earlier boundary flanges conflict with 3,064 proposed bars. Keep those older alternatives separate.
- [Annex B](../../REPORTS/STUDIES/R90/Standalone/Plate28/Annex_B.csv) §6.2, printed p. 94, is a separate uncapped adjacent-member sensitivity with 286 ESM and 108 MRSM flags. [IS shear](../../REPORTS/STUDIES/R90/Standalone/Plate28/IS.csv) has 1,088 ESM and 876 MRSM flags in the depth_use comparison. Counts apply to rows and the specified column only. Applicability and complete design remain open.
- [Connector and stability calculations](../source/components/nbc105/p28_connectors.py.md) apply AISC 341-22 §H6 and AISC 360-22 §I8. The revised two-face grid avoids 3,284 cage conflicts. The 383,198 proposed studs are impractically dense and still reach 3.258 times the shank limit under the upper elastic transfer test. The coupon uses assumed transfer demand. The building model has no individual connector forces. Verify the actual RC contribution, boundary and edge transfer, spacing, breakout, welds and post-buckling tension. The candidate adds 1,008.016 kN per tower plus the separate cage revision. Neither proposed increment is in the reported building weights. Reanalyse if adopted.
- [History evidence and assumptions](../source/components/nbc105/p28_history.py.md) separate AISC 342-22 deformation screens from the new-building design. The Kocaeli and Chi-Chi M1 ULS XY windows cover 3.5 and 5.5 seconds. Their maximum brace shortening uses were 1.872 and 1.743. Applying 70 × 18 limits to the same response gives 1.181 and 1.100. The Kocaeli plate-only local pier use was 1.021. Do not average windows, credit a complete record, or infer a passing NLTHA suite. The earthquake records and histories remain under the separate nonlinear workflow.

## Reproduction

Open a matching P28 case in the main GUI or either Studio adapter and choose **P28 · Whole building**. Use **Member and interaction results** to read saved evidence. **Run M0–M6** creates a separate linear batch. Stop waits for the active processes. The equivalent command from the repository with the project Conda interpreter is

```powershell
python -m components.nbc105.p28_pipeline "../outputs/Common480_SHS350x16_R90x14_P28"
```

The command requires the seven local model folders, corresponding load ledgers and reviewed schedules. The [recorder audit](../source/components/nbc105/p28_recorders.py.md) covers 252 static captures and 84 MRSM envelopes. All 238 saved reaction cases matched on six components at each support. Fourteen additional preloads were checked for weight. Explicit coupling beams use two Timoshenko segments and an elastic joint. Separate 3,400 steel and 3,400 RC panels share nodes. The two layers represent composite materials. They do not count as separate physical piers. This batch used OpenSeesPy. Both Studio project formats are review interfaces. Native Tcl numerical parity and native Revit import were not tested in this batch.

Primary references include the Government of Nepal, *NBC 105:2025 Seismic Design of Buildings in Nepal*, BIS, *IS 16700:2023 Criteria for Structural Safety of Tall Concrete Buildings*, and AISC, [*Seismic Provisions for Structural Steel Buildings*](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180), [*Specification for Structural Steel Buildings*](https://www.aisc.org/aisc/publications/current-standards/aisc-360/) and [*Seismic Provisions for Evaluation and Retrofit of Existing Structural Steel Buildings*](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70). See the linked calculation notes for assumptions and page references. This research analysis does not constitute full codal verification.
