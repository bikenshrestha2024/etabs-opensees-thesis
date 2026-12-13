# Isolated wall-panel coupon: solver-setting comparison (exploratory)

Status: EXPLORATORY_NOT_ACCEPTANCE. Script: `20261212_isolated_panel_coupon_script.py.txt` (rename to `.py` to run; needs OpenSeesPy and this repo on the path). Results: `20261212_isolated_panel_coupon_results.json` (108 runs).

## Set-up (assumptions, not project calibration)
- One `E_SFI_MVLEM_3D` quad, 5 macro-fibres, thickness 0.6 m, PEER 2015/12 B.3 web materials via `peer_single_source()` (not project M30/Fe500) and the repo's patch rho and element defaults.
- Base fixed; top nodes tied in the in-plane direction, top rotation free (cantilever-type), out-of-plane fixed. Axial stress sigma = 0, 3 or 6 MPa applied first.
- In-plane displacement control, 0.01 % drift per step, two-sided cycles to 0.25, 0.5, 1, 2 % drift (1500 steps). No dynamic loading, no mass, no neighbouring elements.
- Panels (width x height, from the preflight geometry): 112235 (0.4 x 2.3 m, failing at 2.55-2.66 s in the 0.04 Ec run), 110317 (1.0 x 1.5 m, lintel-type, in the 0.15 Ec ranking), 108574 (1.2 x 3.8 m, ground-storey, in the 0.15 Ec ranking).
- Compared: Newton, NewtonLineSearch, KrylovNewton, ModifiedNewton; NormDispIncr 1e-6 and 1e-5 (40 iterations), NormUnbalance 1e-3. One line-search retry per failed step; a second failure ends the run (FAIL at the stated drift).

## Result (OK = all 1500 steps completed)
- The isolated panel already fails on most settings: 110317 and 108574 fail for almost every combination, often at the first reversal (0.25-0.5 % drift). So the numerical fragility is in the panel element/material pair under cyclic in-plane drift, independent of the building, mass and dynamic integration.
- 112235: Newton and line search complete at sigma 0 and 3 MPa (3-51 recovered steps for Newton at 1e-6; line search 0-3) and fail at 6 MPa. KrylovNewton with NormDispIncr 1e-6 completed all three axial levels with no recovered step. Loosening to 1e-5 or using NormUnbalance did not help consistently.
- 108574: only KrylovNewton (1e-6 at 0 and 6 MPa; NormUnbalance at 0 and 3 MPa) completed.
- 110317: only one combination completed (Krylov, 1e-5, sigma 0).
- ModifiedNewton was worst.

## Reading and limits
- Supports the hypothesis that the panel tangent/material state at load reversal is a cause of Newton failure, with no dependence on lintel stiffness, mass or damping. It does not identify the mechanism (crack closure, dowel/friction term, Poisson/shear coupling, 0.6 m thickness with ~0.4 m width).
- KrylovNewton at tolerance 1e-6 is the most robust single setting here; in the building runs it was the third recovery stage. Candidate (not applied): try it before line search. Needs a building run before any claim.
- Coupon limits: PEER specimen materials and assumed rho; free top rotation; no neighbour confinement; the `iters` field in the JSON is not meaningful (ignore). A coupon failure does not prove the building element is wrong.
- Not an engineering acceptance result.

## Version 2: recovery-order comparison and top restraint (same day)
Script `20261212_isolated_panel_coupon_v2_script.py.txt`, results `20261212_isolated_panel_coupon_v2_results.json`. Same panels, axial stresses (0, 3, 6 MPa), materials and drift history. Convergence NormDispIncr 1e-6, 40 iterations. Per failed step the chain is tried in order and the run ends only if every algorithm fails.

| Top boundary | Recovery chain | Completed (of 9) | Recovered steps in completed runs |
|---|---|---|---|
| Free top rotation (cantilever) | Newton > LineSearch > Krylov (current default) | 6 | 728 |
| Free top rotation (cantilever) | Newton > Krylov > LineSearch (`KRYLOV_FIRST`) | 6 | 547 |
| Top rotation fixed (double curvature, closer to a pier or lintel between floors) | current default | 0 | - |
| Top rotation fixed | `KRYLOV_FIRST` | 1 | 114 |

Reading: ordering Krylov first does not change how many coupons complete, but cuts the number of recovered steps by about 25 % in the cantilever case. With the top rotation restrained all coupons fail early at either order, which is the more relevant restraint for wall piers and lintels in the building. This coupon is harsher than the building (drift to 2 % at 0.01 % per step, no neighbouring elements, PEER specimen materials, assumed rho), since the building ran to about 2.4 s with these panels. So coupon failure indicates sensitivity of the E_SFI_MVLEM_3D/FSAM pair at reversal under restrained rotation; it does not prove the building element is wrong, and the mechanism remains open. The building-level test is the `KRYLOV_FIRST` replays (see the lintel note).

## Literature leads from the web search (none read, no values registered)
- Breña and Ihtiyar (2011), J. Struct. Eng. 137(6), 665-676, DOI 10.1061/(ASCE)ST.1943-541X.0000316: four conventionally reinforced coupling beams under cyclic loading. Tables and curves not seen; candidate source for the conventional case at ln/h near 1.33.
- Mihaylov, Trandafir, Palios, Strepelias and Bousias (2021), ACI Struct. J. 118(4), 71-82: short coupling beams, axial restraint and loading history; postprint listed on ORBi (access may need a request).
- Poudel, Ameen, Lequesne and Lepage (2021, University of Kansas, SM Report 138): diagonally reinforced beams with axial restraint; reported about +30 % strength and about -10 % chord-rotation capacity with restraint (search snippet only).
- Paulay (1969) thesis, University of Canterbury repository, coupling of shear walls. Not read.
Next action: obtain and read these before using any number; add digests with location pointers only if publisher notices restrict reproduction.
