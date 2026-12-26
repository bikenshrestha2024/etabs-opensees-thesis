# P25 · 25 mm embedded wall plate

[Embedded boundary weight, revised coupling bars and rib positions](Boundary/README.md) · [Placement guide](../../../../../docs/validation/P25_BOUNDARY.md)

**Fixed openings retained.** See the [plate sensitivity dashboard](Details/index.html), [H6 and connector assumptions](../../../../../docs/validation/P25_H6.md), [short-pier options](Details/Piers/index.html), [roof alternatives](Details/Roof/README.md) and [Revit layers](../../../../../docs/validation/R90_REVIT.md). The new geometry studies are separate from the original matched results. The [gross mesh replay](Details/Piers/Layouts.csv) supplements the archived net shear table.

[Results by layout](../../../../../VIVA/PLATED_RESULTS.md) · [Method and rerun commands](../../../../../docs/validation/P25.md) · [Viva](../../../../../VIVA/README.md) · [Dashboard file](P25.html)

Download or open the local folder to use the dashboard. The GUI version links the large private beam scripts and Revit files at their original locations.

| Question | Evidence |
|---|---|
| What changed? | [Common proposal versus retained](Comparison.csv), [retained force results](Combinations.csv), [proposed force results](Proposed_checks.csv) |
| What was solved? | [Gravity, P–Δ, drift and scaling](Response.csv), [paired engine gravity](Native_gravity.csv), [source match](Source_check.csv), [recorder and layout inventory](Coverage.csv) |
| What size and reinforcement? | [Beam zones](Proposed_beams.csv), [columns](Proposed_columns.csv), [joints](Proposed_joints.csv), [net wall boundaries](Proposed_boundary.csv), [diagonals and opening trim](Diagonal_trial.csv) |
| What remains open? | [Local proportions](Piers.csv), [roof](Detail_Roof_split.csv), [trim](Detail_Trim_offset.csv), [wall cages](Detail_Piers.csv), [rejected trial](Detail_Beam_flags.csv), [joint comparison](Detail_Joints.csv) |
| What is the wall demand? | [Net concrete](Proposed_net_shear.csv), [steel section proxy](Plate.csv) |
| Are alternative provisions met? | [Annex B adjacent members](Proposed_Annex_B.csv) and [IS shear](Proposed_IS.csv) have unresolved flags. The depth_use field is the main depth comparison. The all_uls_tension_use and any_combination_use fields show additional tension classifications. |

The batch is P25_matched. The 49 signed cases per layout give 25 pairs including gravity once. The tables reflect one proposed common schedule and distinct sensitivities. Detail_Piers includes the earlier 10D32 + 2D28 option for comparison. Proposed_boundary carries the net 8D32 + 4D28 dense option. Neither is an issued bar drawing. [Earlier fixed-force trials](../Explicit/README.md) remain archived separately.
