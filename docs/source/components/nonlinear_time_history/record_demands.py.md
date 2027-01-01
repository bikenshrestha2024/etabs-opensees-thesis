# Check of every member over all earthquake records

[Source](../../../../components/nonlinear_time_history/record_demands.py) · [Runs](damped_outrigger.py.md) · [Short trials](peak_window.py.md) · [Design](../nbc105/reinforcement_design.py.md) · [Damper sizes](../sections/damper_sizing.py.md) · [Run form](../ui/studio_damped_nltha.py.md) · [Tests](../../tests/test_record_demands.py.md)

It reads the newest finished nonlinear run of each layout and record, compares every member with its limit and shows the largest use beside the size of the member. It starts no analysis.

```powershell
python -m components.nonlinear_time_history.record_demands "<folder with M0 to M6>"
```

In both Studios and the main window press **Check all records** in the damped NLTHA form. The Excel workbook, Word report, table and five figures go to `REPORTS/ALL_LAYOUTS/EARTHQUAKE_RECORDS`.

| Member | Demand | Limit |
|---|---|---|
| Storeys | Largest drift of the two floor edges | 2.5% at ULS, NBC 105:2025 §5.5.3, printed p. 37 |
| Beams, columns, wall ends | Compression strain of the confined core | Strain at hoop fracture of the designed hoops |
| Beams, columns | Shear, both directions together | Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630. Reference beside it: design shear strength of concrete and hoops, IS 456:2000 §40, up to the stress limit of the section |
| Walls | Strain of the horizontal bars, largest of all panels of a wall element | Yield strain fy / Es, 0.0025 for Fe500. Deformation check of NBC 105:2025 §9.3.3.2, printed p. 48 |
| Walls | Compression strain of the diagonal concrete, both strut directions | 0.0035, IS 456:2000 §38.1(b). Deformation check of the same clause |
| Walls | Shear angle of a pier, area-weighted mean of the element peaks | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of the same clause |
| Walls | Shear on the planes through the openings, all piers of a wall together at one instant, over the net area | Expected strength, [PEER 2017/06](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) Eq. 4-2, p. 4-29, with the least horizontal bars of its piers |
| Walls | Shear of all walls of one direction in a storey, and of every pier, with the safety margin of tall building codes | 1.3 Q at most 0.75 × 0.9 Vne. [Project rule](aci_wall_shear.py.md) from ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190. NBC has no wall shear rule for nonlinear runs |
| Walls | Vertical strain at the wall ends | 0.005 for the concrete and 0.01 for the bars, ACI 318-25 §A.11.3.2.1(c) and (d), p. 630. The shear strength above holds only below them |
| Walls | The same shear as a stress on 0.8 of the net area, shown as a screen | 0.62√fck, NBC 105:2025 Annex A §5.2 and §5.6(1), printed pp. 77 and 79 |
| Walls | Minimum horizontal reinforcement for plated piers within the independent plate screen. A failed plate check stays open. Plain RC piers need the full valid design area | Horizontal steel of the design |
| Walls | Hypothetical solid RC reinforcement under total shear, only below the Annex A §5.2 stress ceiling | Horizontal steel of the design |
| Coupling beams | Hinge rotation after yield | Rotation at which strength loss starts, 35 to 45 mrad, [Naish et al. 2013 Table 5](../sections/coupling_beam_hinge.py.md). Both sides leave out the elastic bending of the beam. A small number means that the beam has just yielded, not that it carries little shear. The run report lists shear over strength and the state of every beam |
| Braces | Shortening after the buckling load, extension after tension yield | [ANSI/AISC 342-22 Table C3.4](buckling_braces.py.md), pp. 38–39, life safety, with the clear length of the brace design. Deformation check of NBC 105:2025 §9.3.3.2 |
| Braces | Way from the longest to the shortest state. Side value | [Expected fracture of hollow tubes](buckling_braces.py.md#fracture), Ashwin Kumar and Sahoo 2018, p. 359. The model has no fracture |
| Steel plates | Largest shear in the plate of a pier, from every accepted step | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Largest vertical strain | 0.005 in compression and 0.01 in tension, the limits of the wall around the plate, ACI 318-25 §A.11.3.2.1(c) and (d), p. 630. The plate yields at 0.0017 |
| Steel plates | Side value: axial force, bending and shear of the plate at the same time. Runs from 27 December 2026, 23:30, save them | 1.1 Fy without a safety factor (ANSI/AISC 341-22 Table A3.2, p. 9.1-6), lowered by the shear stress, M/Mp + (N/Np)². At 1 the plate yields |
| Beams, columns | Side value: shear, for beams with torsion | Real strength: the hoops alone at their yield strength, at most 10√f'ce, ACI 318-25 §A.11.3.2, p. 630, §18.6.5.2, p. 333, §18.7.6.2.1, p. 340, and §22.5.1.2, p. 442 |
| Walls | Side value: shear in the concrete of a plated pier, the total less the plate at the same moment | Expected strength 1.5 (2√f'ce + ρ fy) of the concrete, ACI 318-25 §A.11.3.2.1.1, p. 630 |
| Coupling beams | Side value: shear. A beam whose hinges yield stays at 1.00 | Shear at which the hinge yields |
| Columns | Side value: axial compression with gravity | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7. It is written for factored design forces |
| Braces | Tension and compression | Yield and buckling strength. A force near 1.0 means that the brace has reached its strength, not how far it went |
| Dampers | Force and stroke with the design margins | Assumed rating of 3,000 kN and 125 mm |

| Rule | Reason |
|---|---|
| The mean is taken for each member by itself, and the highest of these means counts | The worst member changes from record to record. A mean of those peaks belongs to no member (NBC 105:2025 §9.3.3, printed p. 47, averages a response quantity) |
| Side values are named and never decide | The design limit of Annex A §5.2, the brace forces and the walls as if they had no plate inform the reader. Another check decides |
| Values kept beside a run are read again when a limit changes | An old limit would stay in a new report otherwise |
| The largest value and the mean of the records are both given | NBC 105:2025 §9.3.3, printed p. 47, takes the largest of fewer than 7 records and the mean of more than 7. It does not name exactly 7, so the largest is taken there |
| Only runs of the present model count | An older size would mix two buildings |
| A full record or a [short trial around the largest demands](peak_window.py.md) counts, any other piece does not | A piece without the peak says nothing about the size |
| Two intervals of one pair and order are two rows, and a full record replaces both | They show different moments of the same record |
| A newer run of the same record replaces the older one | One value for each record |
| The solver number of a frame is its place in the model plus 100001 | The design counts from 0 and the solver from 1. The bars of the neighbour would be compared otherwise |
| Use the smaller of the scheduled top and bottom effective depths for beam shear | Either face can be in tension during a reversal. The two depths come from the installed reinforcement geometry |
| For columns and older beam schedules without either face depth, recover depth from design stress and the [shear the hoops were chosen for](../nbc105/rc_section_design.py.md) | Include brace pull where it governed the original design stress |

NBC 105:2025 §9.3.3.2, printed p. 48, judges members of a nonlinear run by their deformation. A wall fails in shear when its horizontal bars yield or when its diagonal concrete crushes, so both strains are checked. NBC gives no number for them. The yield strain and 0.0035 are chosen on the safe side, because confined wall ends can take more. The wall shear stress and the strength of the braces come from the linear design and serve as further checks. A brace is meant to yield or buckle before the members beside it (Annex B §6.1, printed p. 93), so a use of 1.0 there is no failure of the building.

The sources, the results and the options are in the [note on wall shear](../../../validation/20261225_WALL_SHEAR_NLTHA/README.md).

The values of a run are kept beside it in `Record_Demands.json`, so a second call is fast. Nothing here is a design approval.

## Real strengths in nonlinear runs

User rule of 31 December 2026: every factor of a nonlinear run is given with the strength that the member really has. Bending and axial force use the confined concrete of the model, steel uses its real yield strength, and a member that may yield is judged by its strain or its rotation. The unconfined design strength belongs to the linear checks and appears in a nonlinear report only as a named reference.

- `expected_shear_strengths` gives the hoops at yield and decides for the shear of beams and columns. `shear_strengths` keeps the design strength with safety factors as a named reference (`side` in `CHECKS`). A design saved without its steel grade keeps the lower design strength on both rows. Hoops do not raise the shear strength of concrete in the codes, so no confined value is given for shear.
- `damper_demands` gives the largest force and stroke of the dampers, each with the storey where it happened.
- `plate_strains` reads the vertical strain of the plate layer in every accepted step.
- `concrete_share` subtracts the plate force from the pier force at the same moment. A run without saved plate forces has no row.

The [review of the finished Trial 3 runs](../../../validation/20261231_NONLINEAR_STRENGTH/README.md) uses all of them.

## Effective depth in the Depth650 study

For each beam zone, `shear_strengths` takes the smaller of `top_effective_mm` and `bottom_effective_mm` from the installed reinforcement design. Both must be positive and below the gross depth. A missing or invalid face stops the report when the other face is present. The same capacity in kN applies to shear alone and to shear combined with torsion.

The [link schedule calculation](../../../validation/20261227_DEPTH650_4000/Frame/envelope.py) checks both faces and two brace reaction assumptions. It multiplies the governing static shear by 1.05 before adding the torsion contribution. Dividing the original nominal demand by this envelope stress understated the effective depth. For example, M2 beam 520 at END has a controlling depth of 989 mm. The earlier calculation returned 751.08 mm. The correction preserves the static margin, hoop pattern and recorded forces. The revised shear basis invalidates earlier cached demand rows on the next report.

## Beams with torsion

`beam_shear_torsion` adds the torsion of the same moment to the shear of a beam. IS 456:2000 §41.3.1 gives the equivalent shear V + 1.6 T/b. The model keeps the beams elastic in torsion. In a frame the torque of a real beam stops rising when the beam cracks, ACI 318-25 §22.7.3.2, printed p. 462, so the torsion counts up to the cracking torque of Table 22.7.5.1, printed p. 464. For the 480 × 1,000 mm beam in M45 that is 155 kN·m.

In the finished M1 runs with 90 × 14 mm ribs the largest use rises from 0.87 to 0.93 in Kocaeli and from 0.77 to 0.87 in Chi-Chi. With the stronger trial bars it stays at 1.11 and 1.15, because shear alone decides there.

## Walls with a steel plate

The separate project screen applies total shear against a resistance marked **plate alone** when plate resistance sets the reference. This label describes the denominator. The physical partition requires [simultaneous forces](composite_shear.py.md). Gross RC comparisons give no information about the actual steel fraction. The bar equation ends at the concrete stress ceiling. Never use the former extrapolation after a plate screen exceedance.

## Review 61

The historical wall_concrete_share key is retained for compatibility. Total shear less the simultaneous plate shear includes the RC and any jamb links. Use distinct signed component histories to isolate RC. The reference stays ancillary.
