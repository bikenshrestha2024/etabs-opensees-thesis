# What the 25 mm plate study establishes

[Plate sensitivity, anchorage and boundary assessment](../docs/validation/P25_H6.md) · [How to defend the plate choice](12_PLATE_DEFENCE.md)

[Contents](README.md) · [Results and schedules](../REPORTS/STUDIES/R90/Standalone/Plate25/README.md) · [Analysis assumptions](../docs/validation/P25.md) · [Nonlinear shear](11_NONLINEAR_ACCEPTANCE.md)

**Opening answer for the viva**

I compared seven layouts at fixed external dimensions. I replaced a 25 mm central strip of concrete with steel in each shear wall and accounted for the difference in weight. The elastic analysis assumes perfect bond. I kept dampers out of the linear stiffness comparison. I rechecked the original reinforcement first, then designed a single proposed schedule using all seven sets of actions. The new schedule met the recorded linear force checks. Local wall proportions, plate load transfer and detailing still need engineering review.

## The result I would project

P25_matched, 26 December 2026. Gravity is unfactored D + L. W is the active horizontal seismic weight. Drifts are maximum percentages in either direction with accidental eccentricity. Steel and FVD counts are legs. The last column counts repeated member-zone and case-pair flags.

| Layout | Steel / FVD | Gravity kN | W kN | ESM ULS % | MRSM ULS % | ESM SLS % | MRSM SLS % | Flags saved → proposed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0 / 0 | 311,287.72 | 275,908.05 | 1.370 | 0.752 | 0.222 | 0.146 | 714 → 0 |
| M1 | 20 / 0 | 311,484.61 | 276,104.94 | 1.139 | 0.686 | 0.200 | 0.138 | 54 → 0 |
| M2 | 0 / 20 | 311,620.10 | 276,240.43 | 1.371 | 0.752 | 0.222 | 0.146 | 722 → 0 |
| M3 | 56 / 0 | 311,839.00 | 276,459.33 | 1.099 | 0.675 | 0.195 | 0.137 | 72 → 0 |
| M4 | 36 / 20 | 311,974.49 | 276,594.82 | 1.230 | 0.708 | 0.208 | 0.140 | 438 → 0 |
| M5 | 112 / 0 | 312,390.28 | 277,010.61 | 1.081 | 0.678 | 0.192 | 0.135 | 134 → 0 |
| M6 | 72 / 40 | 312,661.26 | 277,281.59 | 1.226 | 0.708 | 0.208 | 0.140 | 112 → 0 |

The 25 mm plate adds 4,200.282 kN to gravity and 4,148.813 kN to W. The difference comes from the restrained-base mass convention. The original mass ledger and elastic geometry were checked against the sibling P25 export, including every source mass increment. The source agreement does not establish that a nonlinear run uses the proposed rebar.

The smallest reported directional modal participation was **93.308%**. Force scaling ranged from 1.26676 to 1.59411 in the preloaded response outputs. The largest signed initial P–Δ drift amplification was 1.01921. Check the separate member recovery scale when reporting design forces. Never scale the MRSM drifts by those force factors.

## Defending the reinforcement change

| Question | Answer based on the saved checks |
|---|---|
| What failed with the previous bars? | 1,922 ordinary beam and 324 coupling-beam force checks. Eight coupling flags arose under shear alone and 316 more under the axial interaction interpretation. The same member can occur in many combinations. |
| What changed? | Preserved the column longitudinal cages and lower bounds on beam top and bottom areas. Reselected beam bars and links across all layouts. Checked a net-concrete boundary mix and explicit diagonal cages. |
| How close is it? | The governing ULS MRSM result was M5 coupling beam X12_Z9.9_gap8-10 at 0.962743. The highest comparison was M1 beam 902, storey 9, ESM SLS, at 0.999463. Values are close to unity. Rounding to 1.00 conceals this distinction. |
| What carries the coupling action? | The proposed groups are 14 D36 per diagonal at 19° below the roof and 24 D25 at 8.25° at the roof. Check 8 D36 opening trim and 8 D32 jamb bars against the actual path. The roof side allowance remaining is 0.5 mm. This is a dimensional warning. |
| Did the walls and plates pass? | All 4,725 RC shear screens cleared. The M3 peak was 3.157 MPa under ULS ESM, versus 4.159 MPa for the M45 limit. The largest steel section proxy was 0.7916 of assumed 345 MPa in M5. Neither screen qualifies the composite mechanism. |
| What about the joints? | The 900 common joint directions met the modelled shear check. The hierarchy check covers 864 directions with 36 roof exemptions. The previous rejected shear alternative is preserved separately. |
| Are dampers qualified? | No. Cd 5,200 and α 0.4 identify the retained comparison. FVD force, velocity, stroke, temperature, cumulative energy, attachment and brace demands need the corresponding histories. No NLTHA was launched for this study. |

## Where I would stop a design claim

- The schedule cleared 449,275 force evaluations covering RC beam zones, columns, wall piers, coupling beams and active braces. Slab deflection and punching, damper certification, independent 25% frame resistance with the revised schedule, connections, foundation development and construction fit need separate evidence.
- There are 700 local 2 m segments below the 4.0 proportion screen. The gross ratio is 3.33. The continuous 12 m line and the local 2 m segment are different structural idealisations. An engineer must justify the effective wall classification or change geometry.
- The proposed Annex B §6.2 adjacent-member comparison has 294 ESM and 102 MRSM flags. IS §8.5.8 depth-based ULS comparisons have 704 ESM and 590 MRSM flags. These are different checks from the recorded NBC member-force table. Do not add the counts or declare the checks inapplicable solely because results are unfavourable.
- Each of seven layouts has 150 nominal plate junctions in the coordination export. Check stiffening, interface transfer, studs, edge welds, restraint of bent trim, boundary actions and tolerances. There is no as-built connection design here.
- For nonlinear wall shear, identify the governing material, record length, combination, strain gates and source of the capacity before quoting a ratio. A plate-only estimate cannot be reported as RC resistance. Read the [assessment audit](11_NONLINEAR_ACCEPTANCE.md).

The [native comparison](../REPORTS/STUDIES/R90/Standalone/Plate25/Native_gravity.csv) covers all node displacements, element-end force vectors and 32 support reactions under gravity in both engines. The seismic results were solved with OpenSeesPy. A native Tcl seismic comparison remains separate.
