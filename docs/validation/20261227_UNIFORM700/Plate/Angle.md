# U700 coupling beams and jambs

**Reject the 16.70° trial.** The nominal area check clears the four M5 level 4 flags, with only **3.91 mm²** of steel area and **0.202 mm** of calculated cover to spare at the controlling section. The proposed change leaves all 200 horizontal tie paths blocked in the tested detail. No schedule, geometry, solver input or approval status changed.

## Replay

[Header results](AngleHeaders.csv) cover M0–M6. Each layout has 100 headers, one gravity combination and 24 positive/negative pairs from the 49 U700 combination folders. The calculation evaluated **35,000 group and face combinations per schedule**. It reproduced all 700 saved indices, controlling groups and faces at the original angles. No controlling group or face changed in this trial.

Levels 1–9 keep 20 Ø32 bars per diagonal, in five 137 mm cells with four bars each and 25 mm between cells. Only the inclination changes, from 16.60° to 16.70°. The 785 mm overall cage height and 1,728 mm extension are unchanged. Higher levels retain the saved details. The project checks a 40 mm cover target.

| M5 header at level 4 | Original index | 16.70° index |
|---|---:|---:|
| X6, opening 8–10 m | 1.004799 | 0.999477 |
| X6, opening 14–16 m | 1.005081 | 0.999757 |
| X12, opening 8–10 m | 1.004799 | 0.999477 |
| X12, opening 14–16 m | 1.005081 | 0.999757 |

For X12 at 14–16 m, face 0, the ULS ESM paired X case with positive eccentricity gives 3,687.534 kN equivalent shear and 1,109.233 kN axial demand. The index computed from full-precision actions is 0.999756961. The required area equals approximately 16,081.05 mm² per diagonal. The nominal area is 16,084.95 mm².

At 16.69° the index increases to **1.000286**. At 16.71° the cover drops to **39.990 mm**. The ±0.01° perturbation illustrates sensitivity. The code does not supply this trial perturbation. Bisection over the tested interval places the simultaneous area and cover window at about **16.69541° to 16.70954°**. This leaves too little margin for the proposed detail.

## Jamb interference

[Jamb results](AngleJambs.csv) reuse the 200 physical seat identities. Each row uses the fresh [common boundary envelope](U700_CommonBoundaries.csv) at the pier immediately under the opening. The horizontal Ø8 link test allows movement across one fifth of the pier length and 25 mm working clearance. Even the smaller obstructed height of the two diagonal directions exceeds the trial 100 mm pitch. The minimum obstruction is 430.66 mm overall and 608.79 mm for the 72 modified seats.

All **76** gross-triggered seats and all **80** net-triggered seats are blocked. The net set includes the gross set. Levels 1–9 account for 56 and 60 respectively. The four extra net triggers occur on level 6. These 200 blocked routes identify interference with one proposed tie geometry. Only the triggered subset enters this boundary comparison. Keep required confinement and resolve the physical tie route, development, opening trim and plate interference before adoption.

## Basis

[NBC 105:2025, Annex A §§5.3, 5.5–5.6, printed pp. 77–80](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) addresses boundary reinforcement, diagonal bars, confinement, development and openings. Equation 5.5.2(b) gives the diagonal area from shear. The project additionally uses the larger of shear and twice the end moment divided by clear span, and adds the axial term by equilibrium. It uses absolute gravity plus absolute earthquake component bounds for each face and group. The net-section sensitivity subtracts the 36 mm plate from 600 mm gross thickness.

Run from the repository root with the project Python environment and the audited U700 exports. The script rewrites only its two Angle CSVs.

    python path/to/Plate/angle.py path/to/U700
