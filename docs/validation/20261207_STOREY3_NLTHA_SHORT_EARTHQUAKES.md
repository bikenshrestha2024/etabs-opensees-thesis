# Short earthquake response on the transferred Storey 3/25 model

The Windows OpenSeesPy 3.8.0 trials use the completed Storey 3/25 reference transfer, the conventional layout and the registered Soil C horizontal pairs at an additional scale of 1.0. Each building orientation starts from its own frozen seismic gravity state and uses a 0.005 s transient step. The 32 physical foundations and 44 wall-mesh points retain their separate roles. The separate full-gravity benchmark remains 1.0D + 1.0L. The short records screen numerical startup and response recording. [Model transfer](20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#windows-transfer-and-independent-openseespy-run) · [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

## Conventional building

All eight registered earthquakes completed both orientations in the conventional building. Kobe reached 0.100 s with 21 accepted states per orientation, and the other seven reached 0.050 s with 11 states per orientation, including time zero. The sixteen cases had zero rejected transient attempts under the declared 10⁻⁶ displacement-increment tolerance. Their recorded X/Y input acceleration samples agreed with the registered A/B values at each accepted time under the declared unit conversion. The two window lengths should be kept visible in comparisons. [Response contract](../source/components/nonlinear_time_history/lot_comparison.py.md#compare-a-short-diagnostic-window)

Each table value is the largest absolute response across both orientations and both horizontal directions in the stated window. Each maximum can come from a different time or direction.

| Earthquake | Window (s) | Roof travel (mm) | Interstorey drift (%) | Base shear (kN) | Roof reversals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gorkha | 0.050 | 0.00193 | 0.00001068 | 12.345 | 0 |
| Landers | 0.050 | 0.02557 | 0.00014562 | 175.260 | 0 |
| Northridge | 0.050 | 0.09984 | 0.00064116 | 825.245 | 0 |
| Kobe | 0.100 | 0.26517 | 0.00098284 | 702.874 | 0 |
| Kocaeli | 0.050 | 0.07355 | 0.00042923 | 530.170 | 0 |
| Chi-Chi | 0.050 | 0.02771 | 0.00015813 | 190.709 | 0 |
| Hector Mine | 0.050 | 0.02589 | 0.00015476 | 192.028 | 0 |
| Loma Prieta | 0.050 | 0.08597 | 0.00049732 | 608.542 | 0 |

Each completed orientation records signed roof and storey displacement, interstorey displacement and drift, the six gravity-relative base-reaction sums, local frame I/J actions, ordinary-brace axial force and extension, and wall-panel edge actions and travel. The eight response ZIPs bind their CSV digests and accepted clocks to the solver results. Their combined verified output contains 70,560 building rows, 1,423,352 component rows, 3,560,144 normalized curve points and 170,624 branch checks. Whole-core shear and overturning moment about a specified common origin require their own section-cut recovery.

Every completed orientation has the synchronized histories of 3,300 beam segments, 450 columns, 112 conventional braces and 3,400 wall elements. The source assigns all 112 steel objects the generic brace category. A separate exact-ID join displays 20 conventional-outrigger, 36 belt-truss and 56 cap-truss candidates. The candidate groups are a reporting layer and leave the source model and design assignments intact.

### Interpreting reversals and nominal thresholds

None of the 32 roof displacement–base shear traces reversed within these first windows. Local beam and column moment–curvature and some brace and wall edges show branch separation at the same travel or curvature. The largest observed separations over both Kobe orientations were 0.8013 kNm for beam section-1 bending, 0.0745 kNm for column section-1 bending and 8.0712 kN for a wall-edge force channel. Branch separation describes the saved path. The two-axis loading, local force pairing, preload, and concrete unloading state influence the path.

The largest nominal threshold fractions across the eight initial windows occurred in Kobe. The conservative section-1 steel strain bounds reached 12.75% for beams and 9.37% for columns. The exact-area axial force screens were 4.12% for outrigger candidates, 4.08% for belt candidates and 5.17% for cap candidates. The monitored first macro-fiber of one wall panel reached 3.04% of its aligned nominal steel yield strain. Its largest Kobe positive principal strain proxy was 0.077% of the active ConcreteCM tensile peak strain. None reached its nominal threshold in the sampled channels. Concrete cracking and softening, reinforcement away from section 1, and the constitutive state of other wall macro-fibers remain open. The frame comparison uses the total accepted response including frozen gravity.

An independent read of the separate full run's accepted Kobe XY prefix used 301 states through 1.500 s and 501 through 2.500 s. At 1.500 s, roof X had reversed twice and roof Y once, with maximum equal-travel base-shear gaps of 4,626.60 and 561.51 kN. At 2.500 s the respective counts were six and four, and the largest sampled gaps were 23,241.86 and 10,658.13 kN. By 2.500 s the nominal fractions reached 51.28% for beams, 37.68% for columns, 29.01% for outrigger candidates, 16.95% for belt candidates, 25.94% for cap candidates and 6.15% for the monitored wall steel. The monitored wall tensile proxy reached 44.50% of its modeled peak-strain input. No nominal threshold crossed in the checked channels. Dynamic base shear includes velocity- and acceleration-dependent effects. This prefix has only the XY orientation and remains separate from the paired short trials.

### Gorkha and Loma Prieta source review

- **Gorkha.** Both registered matched files agree on 322.940 s at 0.005 s. The KATNP E–W and N–S native SMC series contain 64,590 samples at 200 Hz. The local native raw and processed files match the CESMD archive members byte for byte. The full processed PEER records contain 64,590 samples at 0.005 s, ending at 322.945 s. Their values reproduce the processed acceleration SMC ordinates after conversion from cm/s² to g, with maximum rounding error below 5.0 × 10⁻⁹ g. For both channels the 6,001 values in the older 0.020 s PEER files are sample-for-sample copies of the interval 35.000–65.000 s in the full 0.005 s PEER files. The older headers stretch that 30-second subset to 120 s. The project owner confirmed the full CESMD-derived KATNP data as the source for the short diagnostic and identified the Soil C dual shear-wall spectrum as the SeismoMatch target. The matched files contain one fewer sample per channel than the full PEER files, and their tails after 120 s correlate above 0.996 with those of the full PEER files. The exact SeismoMatch endpoint operation and matching factors still require the matching-session record. The registered matched waveforms retain their own samples and times. [CESMD KATNP record inventory](https://www.strongmotioncenter.org/cgi-bin/CESMD/apktable.pl?iqrid=lamjung_us20002926)
- **Loma Prieta.** The original pair differed by one sample and the registered matched pair preserves that difference. The matched A component ends at 39.975 s and B ends at 39.980 s. The project owner agreed that the 0.005 s difference could be neglected for this check. Stage 38 uses its reviewed endpoint policy to append one in-memory zero to A at 39.980 s. The extension is outside the requested 0.050 s diagnostic window. Both source files retain their original samples. Review sensitivity to the actual tail before drawing residual-displacement conclusions from a full-duration case.

## Isolated three-law response

All eight registered pairs ran in a separate virgin biaxial fixture in OpenSeesPy, in both orientations, with conventional Steel01, a Maxwell FVD and a Steel02 BRB law. Each combination used an initial 0.050 s window and a 0.500 s peak-centered window at a 0.001 s step. The test used 150 kN·s²/m per axis and parallel springs of 12,000 and 18,000 kN/m. Each window started from rest and retained the registered acceleration samples at its source timestamps. The fixture stayed within the common recorded span and required no additional source samples. The 96 cases and 192 recorded axis histories passed the short-fixture clock, finite-response and force-balance checks. The largest measured equilibrium residual was 2.0 × 10⁻⁸ kN.

Neither steel law crossed its nominal threshold in the initial 0.050 s windows. For each earthquake the two steel laws crossed a nominal threshold in the stronger window in at least one direction and orientation. The FVD showed a velocity-dependent force gap from 25.23 to 27.00 kN across the eight peak-window tests. Each crossing is timed from the start of its own isolated window. A peak-centered test starts from a different material and gravity state than the running building. Its timings apply only to the fixture.

| Earthquake | Source start (s) | First Steel01 threshold (s) | First BRB threshold (s) | Largest FVD branch gap (kN) |
| --- | ---: | ---: | ---: | ---: |
| Gorkha | 46.365 | 0.182 | 0.182 | 26.998 |
| Landers | 11.040 | 0.050 | 0.050 | 26.778 |
| Northridge | 3.700 | 0.126 | 0.127 | 25.699 |
| Kobe | 5.700 | 0.084 | 0.086 | 25.751 |
| Kocaeli | 3.460 | 0.059 | 0.060 | 25.719 |
| Chi-Chi | 34.930 | 0.118 | 0.121 | 26.499 |
| Hector Mine | 6.210 | 0.060 | 0.062 | 25.228 |
| Loma Prieta | 4.435 | 0.068 | 0.069 | 25.768 |

The fixture response parameters are the previously documented illustration. The building device lots remain pending source-ID replacement assignments and the actual connection and device properties. A like-for-like FVD versus BRB comparison needs a common replacement set. If the planned FVD subset and BRB set differ, the comparison includes the placement effect. [Three-lot workflow](../source/components/nonlinear_time_history/lot_comparison.py.md#compare-a-short-diagnostic-window)

## Literature and follow-up

- L006 PEER 2015/12 Appendix B.3 supplies a single RC wall specimen material card. The frame transfer uses its research material basis with illustrative beam and column reinforcement and unconfined sections. Use accepted strains or native constitutive states at each relevant integration section to establish material onset. [PEER 2015/12](https://peer.berkeley.edu/publications/2015-12) · [Concrete01 documentation](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Concrete01.html)
- L007 compares E-SFI-MVLEM-3D specimen lateral force, displacement, shear and flexural contributions. The building's panel edge force versus relative travel is a local response. For wall inelastic onset, retain the active macro-fiber steel channels and a native concrete cracking or crushing indicator before widening the claim. [E-SFI-MVLEM-3D paper](https://doi.org/10.1016/j.engstruct.2023.116700)
- L053 Figure 4.11 documents an isolated round-pipe cyclic buckling benchmark. The exploratory straight Steel01 axial trusses use nominal steel and source areas, so this axial screen covers nominal tension and compression force. Brace buckling, fatigue and fracture require a compatible member and connection model. [PEER 2008/08](https://peer.berkeley.edu/publications/2008-08)
- L011 Table 6 reports the Taylor 17170 damper and extender assembly. Keep its spring, coefficient and exponent attributed to that assembly. For a project FVD, record force, whole-link displacement and velocity, and device work on the assigned axis. Whole-link speed and internal dashpot speed have distinct definitions. [L011](https://doi.org/10.1007/s10518-026-02428-6) · [ViscousDamper documentation](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)
- L012 Tables 2, 4 and 5 give different specimen and frame inputs. The numerical reference supplies a Steel02 law and storey-varying core areas. A project BRB onset or fatigue check also needs the verified yielding length and actual core and connection basis. Steel02 has a smooth transition around the nominal limit. [L012](https://doi.org/10.1016/j.soildyn.2025.109700) · [Steel02 documentation](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html)

For the next inelasticity check, extend the continuous conventional building histories from the beginning of each motion through a stronger segment on both orientations. Preserve the preload and state history, then compare signed material and section histories at matching source IDs. Review Gorkha and Loma Prieta processing and the device replacement schedules before comparing the three building lots. [Component literature integration](20261207_COMPONENT_LITERATURE_INTEGRATION.md)

L039 separates numerical verification from experimental validation. The checked clocks, equilibrium and response files verify these numerical diagnostics. Specimen tests and project calibration remain separate sources of evidence for the building model. [Schwer, verification and validation](https://www.witpress.com/elibrary/wit-transactions-on-the-built-environment/84/15718)
