# Trial 3 frame and device checks

The M2 Kocaeli XY interval covers record time 2.125–9.625 s. M5 and M6 cover the same 41.785–49.285 s Gorkha XY interval. All three intervals are 7.5 s long. The clock in each table refers to the original record. Only the two Gorkha windows share the excitation. Changes to the system include the removal of 40 steel legs and their replacement by 40 dampers, so the effect of damper coefficient alone cannot be isolated.

## Reproduction

From the repository root, run `python -u -B -X utf8 docs/validation/20261231_REVIEW59/members59.py destination` with the archived T3 runs under `../outputs/OutriggerBeams/T3/Critical/Runs` and the frozen Study42 and Study45 helpers in their original folders. The script verifies the three pinned completion receipts, configuration and reinforcement bindings, histories and recorders. It reads no running job. It creates 20 tables in three subdirectories and checks existing tables byte for byte without replacing them. Layouts without devices or braces have no tables for those families. M6 has no above-one sampled PMM points and therefore no column flag file.

| Layout | Accepted states including gravity | Paired frame samples | Other states | Steel legs | FVD legs | Receiving beams |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M2 | 3,096 | 376 | 2,720 | 0 | 20 | 10 |
| M5 | 3,117 | 376 | 2,741 | 112 | 0 | 56 |
| M6 | 3,135 | 376 | 2,759 | 72 | 40 | 56 |

## Columns and beams

The Review 49 section method and T1 interaction routine compare the concurrent axial load and two end moments against the actual mapped 1,300 mm square M45 and Fe550 section. Compression is positive. Each job has 450 columns with 338,400 end-time comparisons. The axial series is cross-checked at every matched time. Both end signs are checked at completion. The PMM design comparison and the confined core strain screen measure different things. No dynamic joint history is available.

M2 exceeds the PMM reference at 87 points on the J ends of columns 200, 250, 199, 194 and 198 at storey 25. M5 exceeds it at eight points on the I ends of columns 8 and 48 at storey 14. M6 reaches 0.96237 at column 1009. All remain sampled comparisons. The intervening accepted states lack paired moments.

Each beam table covers 750 beams and 3,300 segments. The reported critical segment and record time refer to the highest sampled equivalent shear ratio for that beam. The project method combines simultaneous shear magnitude and 1.6 times the absolute torque divided by width, capping torque at the project's cracking value. The shear, strain and yield columns are individual envelope checks. A native yield flag indicates a strain reference crossing. It does not establish fracture.

Beam 287 on storey 13 governs the receiving beams in all three windows. Its sampled equivalent shear ratios are 0.67958 for M2, 0.91206 for M5 and 0.68314 for M6. At each actual receiver node, paired leg forces are projected along their initial chords at the same accepted instant. The largest absolute vertical projection is a diagnostic. The two leg forces in the table correspond to that instant. The independent peak shear with torque occurs at its own recorded time. This check does not resolve joint equilibrium or a hypothetical loss of all residual brace compression.

## Steel braces

The checks use CHS 406.4 × 20 mm with pin-centre lengths and the force and deformation limits stored for each brace. The brace count tables use unrounded ratios and inclusive thresholds. Columns labelled both and either give the intersection and union of member identifiers. Compression and tension maxima can occur at distinct times.

| Case | Reference | At or above | Compression | Tension | Both | Either |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| M5 | Nominal | 95% | 14 | 6 | 0 | 20 |
| M5 | Nominal | 100% | 13 | 3 | 0 | 16 |
| M5 | Design | 95% | 22 | 17 | 7 | 32 |
| M5 | Design | 100% | 19 | 10 | 2 | 27 |
| M6 | Nominal | 95% | 5 | 2 | 0 | 7 |
| M6 | Nominal | 100% | 4 | 1 | 0 | 5 |
| M6 | Design | 95% | 6 | 4 | 0 | 10 |
| M6 | Design | 100% | 6 | 4 | 0 | 10 |

The largest post-buckling shortening ratios are 0.21503 for M5 and 0.06301 for M6. The force comparisons above unity remain visible even though the deformation screens are within their limits.

## Dampers and energy

Installed devices use Cd 5,200, exponent 0.4 and a spring stiffness of 362,478.46 kN/m. The project force comparison allows 15% higher properties at 1.3 times speed. Travel uses 1.3 times the recorded terminal displacement plus 10 mm. The assumed limits are 3,000 kN and 125 mm. The recorded terminal motion cannot establish actual piston travel.

| Case | Maximum force | Maximum terminal travel | Force ratio | Travel ratio |
| --- | --- | --- | ---: | ---: |
| M2 | 2,059.07 kN on 710005 at 3.910 s | 23.80 mm on 710016 at 4.430 s | 0.87665 | 0.32752 |
| M6 | 1,916.91 kN on 710034 at 46.925 s | 22.34 mm on 710013 at 47.0975 s | 0.81612 | 0.31235 |

Each device history covers every accepted state. Signed force integrated against terminal motion agrees with the building device work to roundoff. Integration of force times velocity over time is an independent quadrature. The gap-free Maxwell estimate derives dashpot power from force and spring energy from the change in squared force divided by twice the stiffness. The residual uses the force–velocity integral. No sign was reversed. The recorded device sign convention remains unverified.

| Case | Force–travel work kJ | Force–velocity work kJ | Dashpot estimate kJ | Spring change kJ | Residual kJ |
| --- | ---: | ---: | ---: | ---: | ---: |
| M2 | 1,861.7741 | 1,861.8593 | 1,832.8922 | 28.9366 | 0.0305 |
| M6 | 2,582.7070 | 2,582.8445 | 2,548.9309 | 33.8664 | 0.0472 |
