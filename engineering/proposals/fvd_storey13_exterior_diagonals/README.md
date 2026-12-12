# Storey 13 exterior diagonal FVD research case

The Storey 13 research case uses 20 diagonal positions. Eight X positions are in the outer continuation bays aligned with the core outriggers. The source classifies these as belt-truss braces. Twelve Y positions are direct core-to-perimeter outrigger braces. Each selected bay has two diagonals. Claude's earlier layouts targeted Storey 3 and the cap, and his later Storey 13 screen reused Storey 3 periods and proxy geometry. See the [prior sizing note](../../agent_edits/20261212_fvd_nonlinear_resize.md).

## Sizing and Kobe screening

The 30-mode OpenSees ULS elastic baseline used 32 physical supports, source-distributed seismic mass and the source seismic preload. The first dominant translation modes had periods of 1.596 s in X and 2.224 s in Y, with cumulative horizontal mass participation above 92% in each direction. This case uses the classified seismic-weight ledger. The separate 1D+1L gravity benchmark retains full live load.

The screening adapted Tan's linear vertical-tip model to the selected diagonal chords and used the same-source periods to tune the equivalent cantilever. Relative modal translations of both brace ends were projected onto each actual chord. The nonlinear screen used energy equivalence at the envelope of the Kobe axial amplitudes and selected a velocity exponent of 0.50. The spring estimate used the series-stiffness relationship with the screened terminal amplitude as the assumed total series deformation. Device and extender tests are still needed for this stiffness. [Tan et al. 2014](https://doi.org/10.1007/s11803-014-0231-3), [Malik and Kolay 2023](https://doi.org/10.1002/tal.2003), [De Domenico and Hajirasouliha 2021](https://doi.org/10.1007/s10518-021-01152-7).

| Axis | Candidate K (kN/m) | Candidate Cd [kN/(m/s)^0.5] | Peak axial force per link (MN) | Peak absolute piston displacement (mm) |
| --- | ---: | ---: | ---: | ---: |
| X | 297,672 | 23,447 | 3.46 | 4.62 |
| Y | 297,622 | 40,847 | 7.48 | 8.75 |

Both orientations of the [registered matched Kobe pair](../../../docs/ground_motions/seismomatch_20261104/matched_component_register.csv) were replayed over 40.94 s. The isolated OpenSees Maxwell links reproduced the independent force-equation replay within 0.001% peak force and 0.001 mm piston amplitude under imposed elastic terminal motion. Both force estimates exceed the nominal 2 MN single-device reference. The paper's 2 MN device has a different velocity exponent. The result leaves device count and load sharing open. [Özkaya and Gürbüz 2026, Table 6](https://link.springer.com/article/10.1007/s10518-026-02428-6) and the [OpenSees ViscousDamper manual](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html).

The independent [harmonic energy recheck](../../../LITERATURE/THESIS_VALUE_RECHECK.md#storey-13-fvd) found that the finite-stiffness links dissipate roughly 22.3% of the pure-dashpot target at the prescribed reference motion in both directions. The Tan result labels the vertical-tip surrogate. Validation of assembly-level damping needs the actual perimeter-column and belt-truss compliances and a coupled nonlinear model.

## Local review

The derived research case in the selected export's nonlinear results area holds the source-bound inactive override, baseline solver evidence and the combined workbook with a placement drawing and per-diagonal Kobe results. Review the FVD activation sheet for device, connection and nonlinear model gates. The numbered readiness workflow can export its checklist and a worksheet for each separate check. See the [readiness workbook source guide](../../../docs/source/components/model/readiness_workbook.py.md).

The derived case passed the source and record preflight. The isolated device replay is numerical evidence for the prescribed input. ETABS–OpenSees equivalence, project device tests and code acceptance remain unverified. The full coupled building NLTHA requires a reviewed force path and device qualification, nonlinear wall and frame properties, and damping allocation. The override stays inactive.
