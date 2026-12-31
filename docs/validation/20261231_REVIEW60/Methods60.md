# Trial 3 M0 frame audit

This comparison covers the completed Loma Prieta XY part 1 ULS window from 4.355 to 9.855 s. Member table times use the original earthquake clock. The baseline has no steel braces, fluid viscous dampers or leg-pair receivers. The model geometry, brace register, device register, frame channels and energy balance agree on their absence. Dynamic joint histories are unavailable.

## Coverage

The window contains 2,258 accepted states including gravity equilibrium. Frame forces were sampled at 276 matched times including the final state. The other 1,982 states lack simultaneous frame moments and torsion. Member references below unity therefore cannot rule out peaks between samples.

## Column interaction

The Review 49 section method and T1 interaction routine check the installed 1,300 mm square M45 and Fe550 sections at both ends of 450 columns. The calculation uses the mapped bar coordinates and the simultaneous axial force and two bending moments. Axial compression is positive. The script checks axial values against the corresponding accepted states and verifies the end-force signs against the final element actions.

The design interaction reference exceeded one at 123 of 248,400 end-time points. All eight affected ends were J ends on storey 25. The confined strain and member yield references are separate envelope checks.

| Column | Peak interaction | Record time (s) | Samples above one | Member yield reference |
| --- | ---: | ---: | ---: | ---: |
| 193 | 1.35663 | 9.835 | 13 | 1.27346 |
| 200 | 1.28011 | 8.735 | 16 | 1.19866 |
| 199 | 1.25802 | 6.895 | 36 | 1.11407 |
| 250 | 1.19701 | 8.735 | 12 | 1.02601 |
| 195 | 1.18416 | 9.835 | 9 | 1.00562 |
| 194 | 1.15138 | 8.715 | 22 | 1.04487 |
| 249 | 1.08679 | 6.855 | 9 | 0.91148 |
| 197 | 1.08466 | 9.835 | 6 | 0.89727 |

## Beams

The 750 beam rows cover 3,300 segments. The critical segment and time identify the largest sampled ratio of equivalent shear to strength for each beam. The project method combines the simultaneous shear resultant with 1.6 times the absolute torque divided by width, using the project cracking torque cap. Separate shear, core and yield columns are member envelopes.

The maximum equivalent shear ratio is 0.76826 for beam 810 on storey 5, at approximately 8.535 s. The maxima on storeys 12, 13 and 25 are 0.72376, 0.68919 and 0.66739 respectively. The native strain reference flagged yielding on 1,479 segments across 677 unique beams. Yield flags alone cannot establish bar fracture.

## Reproduction

From the repository root, run `python -u -B -X utf8 path/to/members60.py destination`. It expects the completed M0 archive in `../outputs/OutriggerBeams/T3/Critical/Runs` and the original Study42 and Study45 helper scripts. It checks the completion digest, member histories, input and model bindings before reading the response. Beam shear strengths use the run's installed reinforcement schedule directly. No external linear demand envelope enters the frame calculations. The script creates four CSVs under the destination's M0 folder and checks existing copies byte for byte without replacing them.
