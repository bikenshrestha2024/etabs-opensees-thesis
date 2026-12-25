# R90 linear response check · 25 December 2026

Use [the standalone guide](../../../../docs/source/components/model/portable_linear.py.md) to rerun the analysis. The geometry is the retained Common480 SHS350×16 study with 90×14 ribs and Cd 5200 where installed. Elastic checks give no credit for damper action.

[States.csv](States.csv) lists all 14 layout and limit-state combinations with their model hashes. [Scaling.csv](Scaling.csv) lists all 84 axis and eccentricity cases. Drift columns in Scaling are ratios. The ESM and IS peaks are axis envelopes repeated for comparison with each MRSM case.

| Check | ULS | SLS |
|---|---:|---:|
| ESM peak drift | 1.4217% | 0.2189% |
| MRSM peak drift | 0.7713% | 0.1452% |
| NBC drift screen | 2.50% | 0.60% |
| Minimum participating mass | 93.57% | 92.91% |
| MRSM force multiplier | 1.2814–1.6474 | 1.3197–1.4019 |

M2 Y governed all four drift envelopes. The maximum case in the stored precision for MRSM is Y_Eminus. The opposite eccentricity is effectively tied. ULS ESM is a reference. All 84 raw MRSM shears were lower than ESM. After scaling every base shear matched its directional reference. No §7.5 multiplier was applied to displacement.

## Verification

OpenSees 3.8.0. Standalone Python functions solved all seven full gravity models, the 1.2D + 1.5L cases, 168 signed NBC static cases, 56 IS initial cases and 84 MRSM cases. The isolated assembly and standalone calculations use the same source assumptions. Comparison against the matched project runs found maximum absolute discrepancies below 0.000001 kN for ESM and scaled storey shear and below 1e-9 in peak drift ratio. This checks implementation consistency. It cannot establish that the original loads or boundary assumptions are correct.

Native Tcl gravity balanced for all seven. Native M0 first-order and second-order static output was compared across 600 ULS and 200 SLS storey records, including the IS initial rows. A separate 25-level oscillator model exercised native Tcl ARPACK, response spectrum recovery and CQC in both states. The Tcl modal calculation was also checked using the OpenSeesPy sparse backend. That cross-check shares the modal solver with Python.

## Stability boundary

For each storey sum the vertical nodal loads above the level below it. For ESM use each case's D and L factors, design drift ratio and absolute storey shear. For the MRSM screening calculation use D + 0.3L, the larger edge design drift ratio and scaled storey shear in the same direction and eccentricity. Maximum P × drift ratio / V before division by R was 0.10459 or less for ESM and 0.06566 or less for MRSM. The separate IS initial column uses elastic second-order drift and gives at most 0.04324. These are dimensionless global screens.

IS 16700:2023 §7.3.10 p. 8 also divides the design expression by the response reduction factor R and limits θ to 0.2. The NBC-based design screens are below 0.2 even with a unit divisor. No independent Indian system factor, Indian spectrum, signed dynamic stability combination or foundation stiffness bound was established. Do not use this table to approve member capacities, Annex B, IS shear, damper sizing or nonlinear analysis.

## Native modal and common member verification

[Native_modes.csv](Native_modes.csv) records elapsed time inside native ARPACK on the Windows OpenSees 3.8.0 build. Several cases ran concurrently. Timings exclude assembly and gravity. The original 40-mode request stalled. The updated request converged through mode 67 and kept the first 40 in every state. Across the 14 runs the maximum relative period difference versus OpenSeesPy was 2.34 × 10⁻¹¹. Both horizontal mass sums also matched within 1e-6 percentage points plus 1e-7 relative tolerance. No change was made to the sections, mass, damping or force scale rules.

[Native_M6.csv](Native_M6.csv) compares the full **M6 ULS modal stage** with the saved standalone Python response using the same ESM reference shears. Native Tcl calculated the preloaded modes, spectra, CQC and scaling. All six directional cases matched for raw and scaled shear, multiplier, peak drift, participation, storey profiles, reactions and 329,664 element force and moment components per case. The array comparison used absolute tolerance 1e-6 plus relative tolerance 1e-7 in the corresponding units (kN, m, kN·m and ratios). Only M6 ULS received this full native modal force comparison. The other native checks cover eigenvalues and participating masses.

[Members.csv](Members.csv) summarizes the [signed common reinforcement review](../../../../docs/validation/R90_FIXED_SECTIONS.md#recheck-the-common-r90-bars-from-the-gui). The 449,275 paired checks include repeated members and beam zones. None exceeded the primary force limits. The largest use was 0.9998843 on M6 storey 25, pier X6_Z91.2-93.5_X6-8, ULS ESM 0.9D ± Ex. MRSM governs the ULS design.

| Separate comparison | ULS ESM | ULS MRSM |
|---|---:|---:|
| Annex B §6.2 adjoining member flags, uncapped multiplier 2.75 | 286 | 114 |
| IS §8.5.8 pier shear flags, any saved tension | 467 | 378 |
| IS §8.5.8 coupling beam shear flags, estimated effective depth | 460 | 388 |

All 296 active inverted-V steel legs met the §6.1.1 slenderness screen. No strength credit was taken for dampers. Each layout has 100 short local pier segments under the separate local length interpretation and four common boundary details above 4% within the 6% numerical cap. All 700 openings have estimated trim demands and unresolved face schedules. These calculations do not close the separate flags or establish code compliance. NLTHA was not run.
