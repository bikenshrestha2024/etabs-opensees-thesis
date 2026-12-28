# P28 · Brace and wall connection study

Download this folder and open [index.html](index.html) locally. Select M0–M6 or All above the member table. Read the [methods, reference values, design limits and design basis](../../../../../../docs/validation/P28_JOINT.md) before using the schedules. The retained P28 design has not been replaced. No new NLTHA was run.

| Question | Tables |
|---|---|
| Which checks govern? | [Summary](Summary.csv), [paired results](Checks.csv), [exceedances](Flags.csv), [proposed beam schedule](Bars/Beams.csv) |
| Where did the forces move? | [Fixed cuts](Interaction.csv), [transfer floor](Transfer_floor.csv), [end travel](End_travel.csv), [apex reaction](Apex.csv) |
| How did the building respond? | [Drifts and masses](Response.csv), [scaling](Scale_comparison.csv), [recorders](Captures.csv) |
| How much can be credited locally? | [Signed bottom cuts](Plate_cuts.csv), [transfer assumptions](Transfer/Summary.csv), [restraint](Transfer/Sparse_restraint.csv), [weld development](Leg/Development.csv), [motion coverage](Leg/History.csv) |
| What remains separate? | [Annex B](Annex_B.csv), [IS shear](IS.csv), [coordination](IFC/Summary.csv), [geometry hashes](IFC/Index.csv) |

B and P indicate percentages of nominal brace EA and steel-layer modulus. ULS and SLS are ultimate and service limits. Force and moment units are kN and kNm. Coordinates use m unless marked mm. Percent columns are percentages, utilization and amplification are ratios. Blank fields mean a check is inapplicable or absent. Counts can repeat the same member across pairs. Engineering limits must be checked before rounding. The full report under the local P28 study includes links to the private geometry. Large arrays, motion files, models and IFC geometry stay out of Git.
