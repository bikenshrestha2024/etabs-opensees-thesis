# Export 5 Kobe fluid viscous damper results

## Full 40.94 s records

OpenSeesPy 3.8.0 completed the original braced and 40-device models under the registered Kobe XY and YX motions at 0.01 s. Each run contains 4,095 accepted states from 0.00 to 40.94 s and 32 physical support reactions with six components per support at every state. Both FVD runs contain 40 signed device responses per state. The summed support forces agree with the building-history forces to within 5.24 × 10⁻¹⁰ kN. The recorded positive magnitude of the frozen gravity reaction is 286,419.76 kN. The converter and both OpenSees Studio Results viewers expose all four saved cases on their source assembly.

The 40 gap-free Maxwell links replace 40 brace diagonals, with 20 at Storey 13 and 20 at the Storey 25 cap. The X bays are 3-AB, 4-AB, 3-GH and 4-GH. The Y bays are C-23, C-45, D-23, D-45, F-23 and F-45. Each level has 8 X and 12 Y devices. The host uses elastic frames and gross-shell walls, distributed seismic mass and zero inherent damping for this research control. The 40 Maxwell links provide the nonlinear device response. The gravity preload was frozen before motion and the 44 wall mesh points remained separate from the 32 ground restraints. The pilot includes the available geometric transformations under gravity. The separate signed earthquake initialization, evidence of spectrum matching and full nonlinear wall and frame acceptance remain open. [Native pilot and recorder settings](../../source/components/nonlinear_time_history/taylor_uls_pilot.py.md) · [OpenSees ViscousDamper material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

| Quantity | XY | YX |
|---|---:|---:|
| Peak roof displacement change, X / Y | −22.05% / −21.88% | −31.63% / −14.32% |
| Peak drift ratio change, X / Y | −30.93% / −28.89% | −33.93% / −27.11% |
| Peak total base force change, Fx / Fy | −39.71% / −48.48% | −36.49% / −54.71% |
| Peak gravity-relative base overturning resultant change | −19.17% | −38.88% |
| Peak gravity-relative base torsion change | −45.39% | −52.59% |
| Peak per-device axial force | 2,858.89 kN | 2,636.62 kN |
| Peak absolute piston travel, before 10 mm provision | 56.01 mm | 40.62 mm |
| Total dashpot dissipation | 114.860 MJ | 53.968 MJ |

Each change compares the absolute peak over the common duration for that case. Individual maxima can occur at different times. The base moments use all 32 force and moment vectors at each time about the same model origin. First sum the nodal moments plus each force's moment arm contribution. Then subtract the frozen gravity result for the dynamic increment and compute the concurrent horizontal overturning magnitude. The signed support actions and reference point are retained in the envelope tables. The frozen gravity reaction dominates the recorded total vertical force peak.

## FVD inputs, outputs and sizing

The model uses `K = 362,478.46 kN/m` for the finite series stiffness, `α = 0.4`, and a nominal coefficient of 6,283 in Group C and 5,471 in Groups D–F, in kN/(m/s)^0.4. The series terms are Taylor's 5,000 kip/in Maxwell spring (875,634.18 kN/m) and the trial extender `EA/L = 618,522.84 kN/m`. The project uses the original SHS 350×350×16 brace's exported E = 210,000 MPa and area 20,918.184 mm², over a 7,102.112 mm pin-to-pin chord. The original brace section and full chord are a trial extender assumption. The supplier's actual assembly section, stiffness and flexible length need confirmation. [Taylor Devices, *Fluid Viscous Dampers: General Guidelines for Engineers Including a Brief History*, 3.24 Edition, pp. 43–44, Fig. 7.1.18, Eq. 7.1.6 and Table 7.1.1](https://www.taylordevices.com/damper-manual/) · [Dario De Domenico and Iman Hajirasouliha, *Multi-level performance-based design optimisation of steel frames with nonlinear viscous dampers*, 2021, p. 5020, §2.2, Fig. 2 and Eqs. (1)–(2), DOI 10.1007/s10518-021-01152-7](https://doi.org/10.1007/s10518-021-01152-7)

The sizing calculation estimated a starting coefficient from five additional percentage points of equivalent damping at a dominant modal amplitude. It then stepped down through Taylor's discrete coefficients until the force, stroke and known-fit checks passed for one unit per diagonal. Its first force screen used the largest modeled terminal speed with the 40 braces removed and the FVDs inactive, over eight registered pairs in both orientations. Multiplying the trial coefficient by 1.15 and the speed raised to 0.4 reproduced these limits. The five-point addition, 2.5% inherent damping in that sizing screen and 10 mm travel provision are project assumptions. The dynamic full-domain research control described above uses zero inherent damping. [Taylor *C-Values* table, p. 1](https://www.taylordevices.com/custom/pdf/brochures/TaylorDevices_C-Values.pdf) · [Şenol Korkmaz and Murat Serdar Kirçil, *A Procedure for the Estimation of the Supplemental Damping for Design and Retrofit of RC Buildings with FVDs*, 2026, §3.2, Eq. (6), p. 12, Table 5 and Fig. 7, p. 13, DOI 10.3390/buildings16040711](https://doi.org/10.3390/buildings16040711)

| Group | Governing trial motion | Uncontrolled speed (m/s) | Selected coefficient / upper force (kN) | Next coefficient / upper force (kN) |
|---|---|---:|---:|---:|
| C | Hector Mine XY | 0.109923 | 6,283 / 2,987.45 | 7,230 / 3,437.73 |
| D | Kocaeli YX | 0.143958 | 5,471 / 2,897.73 | 6,283 / 3,327.81 |
| E | Chi-Chi XY | 0.116911 | 5,471 / 2,666.29 | 6,283 / 3,062.01 |
| F | Gorkha XY | 0.151249 | 5,471 / 2,955.57 | 6,283 / 3,394.24 |

All 40 dampers passed the nominal Kobe force and piston travel checks. The governing 2,858.89 kN is 95.30% of the 3,000 kN metric rating of Taylor 20870. The governing 56.01 mm travel plus 10 mm provision is 52.81% of its 125 mm one-sided stroke. The reduced-order upper-coefficient Kobe XY analysis reached 3,128.82 kN and 12 devices exceeded the metric rating. A one-step coefficient reduction in Groups C, D and F lowered that screening maximum to 2,933.60 kN, while increasing the peak Y drift from 1.159% to 1.264%. Confirm full-domain upper and lower properties, the governing motion suite, attachment strength, qualified device stiffness, and velocity, energy and thermal capacity before selecting hardware. The imperial stiffness manual's nominal 750 kip rating differs from the metric catalogue's 3,000 kN rating. These checks use the metric catalogue limit. [Taylor *FVD & Lock-Up Devices Dimensions*, metric catalogue, Rev. 2-2025, p. 1, model 20870](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1)

For the gap-free Maxwell link, signed piston displacement is terminal deformation minus spring force divided by K. Velocity follows the signed power law with the accepted force. The trapezoidal integral of force times piston velocity gives cumulative dashpot energy. Compare that dissipation plus the spring energy change with work from the signed force and terminal deformation. The largest recorded relative work-balance residual was 0.089% of the corresponding final dashpot energy. End forces are equal and opposite axial projections along the modeled I–J axis. Their envelopes are recorded per global component, with the corresponding times. This is the link's modeled action at each connection, with the full connection demand requiring its own geometry and load combinations. [OpenSees twoNodeLink force recording](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html)

## Saved result tables

- [Building peak comparison with six-component base results](Building_Peak_Comparison_With_Moments.csv), [common-origin overturning and torsion comparison](Building_Base_Moment_Comparison.csv), and [completion and recorder-count audit](Full_Record_Verification.csv).
- [Support reaction envelopes for all four cases](Physical_Support_Envelopes.csv).
- [All 80 nominal device-case demands](Device_Demands.csv), [nominal rating checks for all 40 devices](Kobe_Nominal_Sizing_Check.csv), [FVD axial end-action envelopes](Damper_Axial_End_Action_Envelopes.csv), and [dissipated energy by group and level](Device_Energy_By_Group_Storey.csv).
- [Adopted sizing inputs and workbook cells](FVD_Adopted_Inputs.csv) and [full-duration reduced-order coefficient alternatives](Kobe_Cd_Configuration_Comparison.csv).
- [Cumulative energy by level and sizing group](Kobe_FVD_Energy_Overview.pdf) and [governing-device history and hysteresis](Kobe_FVD_Force_Governing_103814.pdf).

The export's normal Analysis and Results views retain the complete synchronized native histories. These versioned tables preserve the all-configuration and all-device envelopes, with no need to check source model files or copied motion records into Git.

## Runtime and numerical accuracy

The original full-duration FVD workers were CPU-bound during the measured window. The first 0.12 s timing probe gave median FVD analysis and recorder times of 6.1725 s and 0.0702 s per interval. Keep the reaction and device recorders while testing faster algorithms. Independent records completed in 323.46 s with one worker, 169.74 s with two and 91.21 s with four in the short concurrency benchmark. The four-worker benchmark reached approximately 2.56 GiB aggregate working set. Apply those throughput observations to independent cases, with runtime for a full record dependent on motion intensity and concurrent work.

The native solver supports a Modified Newton start with Newton fallback, bounded step cuts at the same convergence tolerance, reusing completed cases and pausing and resuming the original live solver state. The cross-process checkpoint probe failed restoration at 0.05 s for this domain. Restarting a lost worker requires a fresh replay through gravity and the committed transient history. [OpenSees Modified Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/ModifiedNewton.html) · [OpenSees checkpoint test](../20261211_OPENSEES_DATABASE_RESTART_FEASIBILITY.md)

### Completed five-second native benchmark

All four native Kobe XY cases finished through 5.00 s. Each saved 32 supports and 40 devices at every accepted state. The standard 0.010 s Modified Newton case also finished the diagnostic tail through 5.50 s. The converter and both Studio editions displayed the same metrics, support reactions, Maxwell device histories and applied ground acceleration for all four cases.

| Algorithm | Global step (s) | Solver time through 5 s (min) | Peak device force (kN) | Peak piston travel (mm) | Total device energy (kJ) | Failed attempts |
|---|---:|---:|---:|---:|---:|---:|
| Newton | 0.0100 | 91.08 | 2,000.58 | 23.822 | 1,946.27 | 0 |
| Modified Newton | 0.0100 | 58.61 | 2,000.58 | 23.822 | 1,946.27 | 0 |
| Modified Newton | 0.0050 | 92.38 | 2,005.67 | 23.908 | 1,954.03 | 0 |
| Modified Newton | 0.0025 | 145.38 | 2,002.84 | 23.924 | 1,956.68 | 0 |

Solver time is the sum of timed transient solve attempts through the common 5 s endpoint. Total elapsed time includes setup, accepted-state recording, scheduled pauses and the 0.010 s Modified Newton tail where applicable. At the same 0.010 s step, Modified Newton used 35.64% less solver time and matched Newton's reported force, travel, displacement, drift and energy to the displayed precision. The test also verified pausing and resuming each live native process.

The 0.0025 s case is a numerical reference for this window. The table uses the largest sampled peak for each step and separately compares the signed histories at common 0.010 s timestamps. History differences are normalized by the maximum magnitude of the fine reference at common timestamps across the respective set of devices or stations.

| Quantity | Peak difference at 0.010 s | Peak difference at 0.005 s | Largest common-time difference at 0.010 s | Largest common-time difference at 0.005 s |
|---|---:|---:|---:|---:|
| Axial FVD force | −0.113% | +0.141% | 17.33% | 4.34% |
| Piston travel | −0.424% | −0.066% | 1.74% | 0.39% |
| Peak interstorey twist | −19.40% | −3.30% | 24.96% | 7.62% |
| X edge drift | +0.950% | +0.450% | 6.78% | 2.61% |
| Y edge drift | −0.742% | +0.093% | 2.06% | 0.67% |

For fast repeat checks use Modified Newton at the existing 0.010 s ceiling, retaining fallback and unchanged convergence criteria. For time-synchronized forces and torsional response, the half step gives materially closer histories in this window. Carry both refinements into a window containing the full-duration demand peaks before setting a production time step. The finest case here remains a numerical comparison, with further refinement needed for an independent convergence estimate. The NBC upper step is a limit based on the input digitization and modal periods. [NBC 105:2025 §9.3.2.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=70)

For the free-response check, the applied motion ramps to zero from 5.00 to 5.01 s, leaving 0.49 s of zero excitation through 5.50 s. Both sampled input components were within 6.72 × 10⁻¹⁴ m/s² of zero. The roof resultant moved from 515.60 mm to 155.94 mm while its speed rose from 0.488 m/s to 1.144 m/s. The 40 dampers dissipated another 619.90 kJ. This is a short free-response trace, and the endpoint remains in motion.

[Solver comparison figures](Five_Second_Pilot_Comparison.pdf) · [Solver timing and response summary](Verified_Runtime_and_Demand.csv) · [All reviewed peak and common-time comparisons](Verified_Time_Step_Accuracy.csv) · [Zero-input histories](Verified_Free_Response.csv)
