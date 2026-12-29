# CHS force transfer and sensitivity

Keep the 406.4 × 20 mm tube as the reference for a future matched comparison. Do not release a different size on these checks. Increasing brace strength raises the pull on the beam at the apex of the inverted V. The receiver is already close to its assumed shear stress limit.

## Inputs and scope

P36 is the only nonlinear model here. M0 has no CHS. In M2 the dampers replace all host legs. Active CHS counts in M1, M3, M4, M5 and M6 are 20, 56, 36, 112 and 72 respectively. The checks exclude 20 replaced hosts in M4 and 40 in M6. The active apex, lower node, tube and orientation match Preview50 and Trial F. Match of geometry does not imply match of stiffness or response.

The first 40 completed P36 windows from Review 37 contain 28 with active CHS. The cumulative export retains the frozen rows and the Tables directory contains the original cut-time comparison. The two added Chi-Chi YX records are each four-second windows. Tables42 includes those two plus all 28, so do not add the two tables together. Each new run requires a matching P36 model, a completion record, monotonic finite accepted channels and a matching 4 s clock. Every raw brace series is checked against its envelope and against recorded step and column times. The three deformation ratios reproduce the existing 28 published ratios to within 0.0001 before applying the same historical equations to the final two windows.

The 42-window set gives 30 windows with CHS, 72,455 recorded states including initial states, 4,293,204 leg observations, 1,776 individual leg-window envelopes and 888 concurrent pair-window envelopes. In 58 of the 1,776 envelopes tension exceeded the historical gross yield reference and in 235 compression exceeded the historical buckling reference of 7,676.01 kN. These are inelastic response flags. Maximum historical shortening, extension and range ratios are 0.730173, 0.264079 and 0.344419. M5 Chi-Chi YX reached +8,410.54 and −8,188.01 kN. M6 Chi-Chi YX reached +8,370.45 and −8,165.94 kN. Neither changed the global deformation maxima. The original 28 windows, individual legs and synchronized pairs are identical in both sets.

## Physical and design assumptions

The P36 analysis used E = 210 GPa, G = 80.769 GPa and a 4.84149 m workpoint length with pinned ends, while the resistance calculation used E = 200 GPa and reduced face lengths. That increased the calculated resistance where the assumed restraint is unverified. For example a 3.440 m length gives 7,249.66 kN design compression. Use the existing Preview50 and Trial F basis CHS_IS800_PIN_V1 for the proposed scheme. Use E = 200 GPa, G = 76.923 GPa, K = 1.0 and the full distance between nominal pins, with no credit for gusset or framing restraint. Require the actual pin and gusset geometry to justify this. The two force-based corotational fibre elements and L/1000 initial bow model global response only. The nominal resistance is a comparison point, not a numerical cutoff. Connection flexibility, local buckling and fracture remain separate.

Under IS 800:2007 §§2.2.4.1, 6.2, 7.1.2.1 and 7.2, Tables 5, 7 and 10 as implemented by the project, assume cold-formed curve b provisionally, imperfection factor 0.34, γm0 = 1.10 and Fy = 345 MPa. KL/r = 35.39, D/t = 20.32, gross yield = 8,375.99 kN and nominal compression = 7,523.03 kN. Design tension from gross yield is 7,614.54 kN and compression 6,839.12 kN. Slenderness is below 6√(E/Fy) = 144.46. Verify section classification, net fracture, block shear, steel specification and measured properties, wall tolerances, gussets, welds, cyclic restraint and the surrounding collector path before acceptance.

Apply [NBC 105:2025 Annex B §§2, 3 and 6](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=108) as a conditional steel bracing benchmark. A mixed RC outrigger with FVD substitutions requires justification of system applicability. Check the alternative steel criteria including yield at most 350 MPa, Fu/Fy at least 1.15, elongation at least 22% and 27 J at 0 °C. The [inverted V requirements](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=115) motivate an apex pull of 1.25 Fy Ag × 3.8/L = 8,217.71 kN without compression support, a one-leg horizontal projection of 6,487.67 kN and a connection force benchmark of 11,516.98 kN. Check beam continuity, lateral restraint, gravity without brace support, column interaction, amplified seismic actions where applicable and local concrete anchorage separately. The joint and collector forces have no verified capacities here. For the analytical approach see [Uriz and Mahin, PEER 2008/08, chapter 4](https://peer.berkeley.edu/publications/2008-08).

## Sizing tradeoff

All 50 existing Trial F axial checks by method and sign are rescaled to unchanged demands. See Methods and Options. The baseline maximum of 0.773655 is M1 leg 1232, ESM ULS. The pull sensitivity leaves the direct, torsional, gravity and capacity forces fixed, retaining the project 1.05 shear multiplier and receiver lever arms. The 1,168 mm receiver reaches 0.994648 and the shifted 1,175 mm set reaches 0.960820. At Fy = 350 MPa the former reaches 1.008393. At 22 mm tube thickness and Fy = 345 MPa the two rise to 1.084087 and 1.047909. Even a higher-strength tube can therefore force receiver redesign. The 335 MPa option is a hypothetical tube yield stress only, unrelated to the plate certification.

A theoretical 19 mm tube lowers these receiver stress ratios to 0.949561 and 0.916916, at ESM brace use 0.811831 and 4.75% lower axial stiffness. This arithmetic comparison does not establish availability, ductility, buckling cycles, wall demand, beam flexure, or the response to a change in section. Rebuild the whole model and recheck the paired directions before any change. Do not credit assumed reductions in nominal strength or wall thickness as a means of reducing the receiver design force.

## Synchronized transfer

Use positive brace N for tension. The vertical load down on the receiver is (Nleft + Nright) × 3.8/L and the signed horizontal projection is (Nright − Nleft) × 3/L. Both use the same accepted sample. This approximation projects lower half axial forces onto original chords. It excludes transverse shears, moment transfer, geometric rotation and joint offsets. The attached column values are concurrent positive-compression readings where a column starts at the corresponding node. A blank means no corresponding column there. A negative minimum vertical projection is uplift.

M1 Gorkha XY beam 287 reached 2,980.54 kN down at 47.365 s with legs −4,691.64 and +8,489.07 kN, or 36.27% of the capacity pull. At that instant column 49 at lower node 1207 registered 15,638.56 kN compression. The maximum absolute horizontal projection was 10,335.88 kN for M1 Chi-Chi XY beam 379 at 36.0525 s. Do not combine these independent peaks. The observed pull cannot replace the capacity-design action. The historical deformation comparisons retain the P36 face-length convention and expected factor 1.10 in the postprocessor. That factor differs from the 1.25 capacity action. The [range study](https://doi.org/10.1016/j.tws.2018.06.005) has no calibration here below KL/r of 50. These truncated windows cannot establish fatigue life.

At the M5 Gorkha XY wall peak, 47.4575 s, four upper-floor feet project over the affected pier in plan. Nodes 1220 and 1221 at z = 48 m have signed Y projections of −3,682.11 and −3,344.23 kN. These are upper-level loads at that instant. They do not partition the section shear at storey 2. See M5AtPeak. Do not subtract them from total wall force or infer a concrete or plate force.

## Reproduce without a solver

Use Python 3.11+ with NumPy and psutil. Start in the thesis repository root. Keep the repository reports, compressed Review 37 validation files, and original sibling outputs folder containing Depth650_4000/Cases, Study28/Preview50/Cases and Study33/TrialF/Cases. No live controls or solver imports are used. Use fresh output directories. The historical scripts run with assertions enabled.

```powershell
$src = '../outputs/Study38/Braces'
python "$src/audit.py" "$src/Recheck40"
python "$src/options.py" "$src/Recheck40"
python "$src/cut_time.py" "$src/Recheck40"
python "$src/audit.py" "$src/Recheck42" --extend
python "$src/options.py" "$src/Recheck42"
```

Assignments contains model hashes. Inputs identifies source records and SHA-256 values. Legs lists force and displacement extremes per leg per window. Pairs records concurrent forces at two distinct extrema. Summary and Windows aggregate peak values. Options and Methods are fixed-action checks and M5AtPeak is tied to the original M5 window. Historical material and response conventions are in components/nbc105/reinforcement_design.py and components/nonlinear_time_history/{buckling_braces,record_demands,full_recorders}.py.

