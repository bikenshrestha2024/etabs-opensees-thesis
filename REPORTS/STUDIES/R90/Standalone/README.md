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

Native Tcl gravity balanced for all seven. Native M0 first-order and second-order static output was compared across 600 ULS and 200 SLS storey records, including the IS initial rows. A separate 25-level oscillator model exercised native Tcl ARPACK, response spectrum recovery and CQC in both states. Full-building native ARPACK remained unverified. The Tcl modal calculation was also checked using the OpenSeesPy sparse backend. That cross-check shares the modal solver with Python.

## Stability boundary

For each storey sum the vertical nodal loads above the level below it. For ESM use each case's D and L factors, design drift ratio and absolute storey shear. For the MRSM screening calculation use D + 0.3L, the larger edge design drift ratio and scaled storey shear in the same direction and eccentricity. Maximum P × drift ratio / V before division by R was 0.10459 or less for ESM and 0.06566 or less for MRSM. The separate IS initial column uses elastic second-order drift and gives at most 0.04324. These are dimensionless global screens.

IS 16700:2023 §7.3.10 p. 8 also divides the design expression by the response reduction factor R and limits θ to 0.2. The NBC-based design screens are below 0.2 even with a unit divisor. No independent Indian system factor, Indian spectrum, signed dynamic stability combination or foundation stiffness bound was established. Do not use this table to approve member capacities, Annex B, IS shear, damper sizing or nonlinear analysis.
