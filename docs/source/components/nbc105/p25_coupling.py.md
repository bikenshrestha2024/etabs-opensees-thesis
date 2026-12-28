# P25 coupling reinforcement on paired end forces

[Source](../../../../components/nbc105/p25_coupling.py) · [Tests](../../../../tests/test_p25_coupling.py) · [Cages, openings and plate geometry](../../../validation/R90_PLATE_DETAIL.md)

The function **trial(name, a, m)** consumes the same verified linear action pairs and retained common bar schedule as the P25 member audit. It returns one row per physical beam, keeping the original design, loads and recorder files intact. Use the batch verification in p25_review before evaluating the trial. This is a static postprocessor. No nonlinear strength, damping or stiffness parameter is changed.

## Why a coupling flag appears

The retained check in combination_checks._coupling_beams only evaluates area along each diagonal. Reproduce its component-wise absolute gravity and earthquake envelope at one beam end and one pair. Magnitudes within that envelope need not be simultaneously reached. An absolute response-spectrum maximum does not establish the sign of the axial force.

1. Direct shear demand on one diagonal uses NBC 105:2025 Annex A Eq. 5.5.2(b), p. 79.
2. The project uses $V^*=\max(|V|,2|M|/L_s)$ to include a symmetric end-moment equivalent. The clear span is in metres for kN·m moments.
3. It evaluates $A_{sd}=1000(V^*/\sin\alpha+|N|/\cos\alpha)/(1.74 f_y)$ in mm² using kN and MPa. The project extends the shear equation to include axial demand conservatively in either sign. The standard requires resistance to earthquake-induced shear, moment and compression where §5.5(2) applies. The equivalent shear and combined interaction are engineering assumptions requiring review.

A pair is counted once if either end exceeds the provided area by the retained relative tolerance of 1e-9. The three mutually exclusive counters classify the first step at which the pair exceeds the limit. They describe arithmetic contributions. In particular, an axial-added flag does not establish a pure axial failure. The proposed schedule is screened on every coupling beam even if the special diagonal trigger is inactive.

## Common alternative for the seven layouts

| Position | Each diagonal | Confinement per group | Straight anchorage | Horizontal trim per edge |
|---|---|---|---|---|
| Below roof | 14 D36, 2 × 7 at 19° | Two D16 sets at 50 mm | 1,944 mm | 8 D36 with offset inside span |
| Roof | 24 D25, 3 × 8 at 8.25° | Two D12 sets at 30 mm | 1,350 mm | 8 D36 split into two rows |

Keep the 600 × 1,500 mm section, 2,000 mm clear opening, 600 mm wall and central 25 mm plate beside the opening. Use M45 and Fe500. Check 8 D32 vertical bars per jamb against the two interrupted wall grids. Table 4.3 gives 36 diameters for tension development, and §5.5(3) requires 1.5 times that length for diagonals. The wall plate stops at the opening. A projected anchorage margin includes the cage projection into the adjacent half-seat.

Below the roof, a straight trim path conflicts with the rising diagonal. The estimated offset changes sides over a 700 mm run. The assumed 183 mm shift needs transverse restraint, eccentricity checks, bend verification, sill continuity and coordination with actual plate anchors. The roof leaves a minimum of only 0.5 mm beyond the selected side allowances. This is an envelope calculation with very little reserve. No fabrication tolerance or full three-dimensional clash check is demonstrated.

## Reconciliation of the historical P25_run3 batch

The following counts apply only to **P25_run3** with plate steel unit weight 76.972865 kN/m³. Re-evaluate with the new mass ledger for later batches.

| Layout | Retained flags | Distinct beams flagged | Trial maximum |
|---|---:|---:|---:|
| M0 | 18 | 10 | 0.893053 |
| M1 | 38 | 22 | 0.949415 |
| M2 | 18 | 10 | 0.893815 |
| M3 | 64 | 40 | 0.974051 |
| M4 | 20 | 10 | 0.936674 |
| M5 | 134 | 60 | 0.989441 |
| M6 | 32 | 22 | 0.993070 |

The 700 beam rows covered 17,500 member and combination pairs. The retained 324 exceedances comprised 288 ESM ULS and 36 MRSM ULS. Eight already exceeded the shear-only diagonal requirement. The moment equivalent added zero and axial interaction added 316. No proposed diagonal force exceedance remained. All 700 proposed peaks agreed with the earlier Diagonal_trial.csv to within 1e-9. Governing force utilization occurred at M6 X6_Z93.5_gap14-16, left end, ESM_ULS_E_X_PM_PARALLEL_XEplus, with 11,699.33 mm² required against 11,780.97 mm² per diagonal.

The trial screens reinforcement area, isolated cage dimensions and nominal confinement. It cannot clear torsion, transverse forces, joint transfer, overstrength effects, critical wall planes through openings, base anchorage or actual clash-free detailing. Keep the original §5.5 force flags visible alongside this proposal. IS 16700 §8.5.11 face area is a separate reference. This trial gives no clearance for IS shear or Annex B. Re-evaluate adjacent members and update the hinge calibration before using a changed schedule in a nonlinear model.

**Source provisions.** Department of Urban Development and Building Construction, Nepal, [NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf), Annex A §4.3 pp. 67–69, Eq. 4.3.3, §4.4.3 Table 4.3 p. 74, §§5.5–5.6 pp. 78–79 and Fig. 5-1 p. 80. Bureau of Indian Standards, IS 16700:2023 §8.5.11 Table 7 p. 14, supplementary.
