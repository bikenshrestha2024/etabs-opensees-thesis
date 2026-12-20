# M6 Kobe · Earlier nonlinear histories

Snapshot taken 20 December 2026 at 09:21:11 Nepal time (UTC+05:45). **None of the three histories reached the 40.94 s target.** Original XY exhausted its recovery attempts. The other two progress records showed dynamic analysis in progress. Their last accepted states are provisional. This snapshot excludes subsequent trials.

## Models and numerical settings

All three used the full 25-storey nonlinear model with 32 supports, five gravity increments, 2.5% Rayleigh damping and 40 fluid viscous dampers (FVDs), 20 each at levels 13 and 25. The damper law used a series stiffness of 362,478 kN/m, a coefficient of 5,471 kN/(m/s)⁰·⁴ and a velocity exponent of 0.4.

The original models included four interpolated transfer points along each coupling header at 20%, 40%, 60% and 80% of its span. Shared-joint XY used only the existing common header and slab nodes. YX interchanged the two horizontal ground-motion components relative to XY.

The runs used Newmark integration (γ = 0.5, β = 0.25), a displacement-increment norm tolerance of 10⁻⁸ and a 48-iteration limit. Rejected steps could be retried and bisected. The original bisection depth limit was five. Shared-joint XY allowed seven for full 10 ms intervals and five otherwise.

## Progress and measured speed

| Run | Last accepted (s) | Status | Accepted increments | Rejections through last acceptance | Smallest accepted step (ms) | Dynamic hours | Wall seconds per increment | Simulated seconds per wall hour |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Original XY | 2.8015625 | Failed | 298 | 18 | 0.3125 | 2.357 | 28.47 | 1.189 |
| Original YX | 3.4500000 | Partial | 495 | 132 | 0.1250 | 9.096 | 66.15 | 0.379 |
| Shared-joint XY | 3.1931250 | Partial | 408 | 88 | 0.3125 | 6.663 | 58.79 | 0.479 |

Original XY recorded four further rejected attempts at 0.3125 ms, bringing its total to 22. Newton line search, Newton, Krylov Newton and modified Newton all failed to advance from the last accepted state toward 2.81 s.

Speed uses the recorded dynamic elapsed time through the last accepted state, including retries. The increment count excludes the initial state. Different response windows and concurrent workloads limit timing comparisons.

## Common accepted time of 2.800 s

| Run | Wall 405 bottom Fz (kN) | Lower jamb vertical strain (µε) | Largest absolute FVD force (kN) | Cumulative FVD work (kJ) | Maximum free force residual (kN) | Maximum free moment residual (kN·m) |
|---|---:|---:|---:|---:|---:|---:|
| Original XY | +9,624.48 | −294.8 | 533.54 | 54.128 | 15.86 | 36.34 |
| Original YX | +11,712.88 | −300.2 | 1,061.49 | 77.448 | 93.76 | 189.08 |
| Shared-joint XY | +7,972.16 | −242.2 | 444.91 | 51.973 | 95.52 | 319.72 |

The shared-joint XY case had lower wall Fz and lower maximum device force than original XY at this instant. Its maximum free force and moment residuals were larger. All three samples were recorded directly at 2.800 s.

## Last accepted state of each run

| Run | Wall 405 bottom Fx (kN) | Bottom Fz (kN) | Lower jamb vertical strain (µε) | Increment norm | Maximum free force residual (kN) | Maximum free moment residual (kN·m) |
|---|---:|---:|---:|---:|---:|---:|
| Original XY | −3,459.31 | +9,678.43 | −297.5 | 5.16 × 10⁻¹¹ | 15.88 | 7.65 |
| Original YX | −19.17 | −989.52 | +1,104.7 | 8.52 × 10⁻⁹ | 23.59 | 129.56 |
| Shared-joint XY | −4,559.42 | +33,788.31 | −1,210.9 | 3.33 × 10⁻⁹ | 9.62 | 7.57 |

Wall forces retain the recorder signs. Residuals are the largest absolute assembled components across free equations. They can occur away from wall 405. The [wall replay](m6_wall405_replay.py.md) matched several earlier local force changes to crack activation. It did not establish the cause of the original XY stop.

| Run | Input (kJ) | Gravity work (kJ) | FVD work (kJ) | Signed balance error (kJ) | Peak absolute error / peak absolute input | Largest absolute FVD force at last state (kN) | Peak absolute FVD force to date (kN) | Peak absolute link movement to date (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original XY | 3,148.07 | +77.86 | 54.17 | +2.80 | 0.1425% | 535.05 | 1,015.36 | 6.22 |
| Original YX | 6,268.99 | −955.81 | 320.64 | +2.56 | 0.0862% | 1,179.25 | 1,458.59 | 10.97 |
| Shared-joint XY | 7,259.94 | −657.97 | 240.53 | +4.46 | 0.0558% | 1,184.82 | 1,513.56 | 9.16 |

The signed balance error equals input plus gravity work less kinetic energy, Rayleigh dissipation, structural strain and hysteretic energy, and device work. The percentage divides the two separate absolute peaks over each accepted window. Every accepted state, including time zero, supplied 40 device readings. Link movement includes the series spring deformation.

These figures combine the progress, iteration, wall gauge, device and energy records truncated at each reported acceptance time. A small energy error and a passing displacement test can coexist with local imbalance. The partial peaks cannot establish full-record demand, device adequacy or building acceptance.

## Later snapshot before hibernation

At the 20 December 2026, 09:33 Nepal time snapshot, the two older workers were paused in memory. Shared-joint XY had accepted **3.195 s** and original YX **3.450 s**. The audit used complete 0.01 s boundaries through **3.19 s** and **3.45 s**, respectively. Original XY remained stopped. Both optimized shared-joint trials were checked through the same first 0.20 s, even though their receipts had advanced further.

| Run | Accepted (s) | Checked through (s) | Checked increments | Retries | Wall 405 Fz (kN) | Vertical strain (µε) | FVD force (kN) | Free force (kN) | Free moment (kN·m) | Gap (kJ) | Gap / input (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original XY | 2.8015625 | 2.80 | 296 | 13 | +9,624.48 | +1,765.16 | −1,015.36 | 168.534 | 374.855 | 4.48547 | 0.14305 |
| Original YX | 3.450 | 3.45 | 495 | 132 | +21,827.98 | +2,297.33 | −1,458.59 | 184.062 | 496.135 | 6.31650 | 0.08621 |
| Shared-joint XY | 3.195 | 3.19 | 402 | 80 | +33,801.07 | +1,776.95 | +1,513.56 | 161.595 | 319.719 | 4.46448 | 0.05577 |
| Optimized XY | 0.410 | 0.20 | 20 | 0 | +7,328.08 | −222.38 | −20.7285 | 0.010402 | 0.000076 | 0.001478 | 0.10301 |
| Optimized YX | 0.250 | 0.20 | 20 | 0 | +7,576.72 | −229.25 | −19.5786 | 0.021680 | 0.000136 | 0.001471 | 0.10119 |

Only the accepted column uses the full progress receipt. All other quantities use the checked window, including every accepted subdivision. Wall Fz, vertical strain across both jambs and five rows, and force across 40 dampers retain the signs of their largest absolute readings. Free residuals and energy gaps are separate absolute peaks. Gap / input uses the peak absolute input as denominator. These peaks can occur at different times.

### Matched shared-joint XY through 0.20 s

The [matched comparison](m6_step_compare.py.md) covered 21 common samples including zero. Both runs took 20 full 10 ms steps without retries. The optimized trial used 65 iterations versus 80 for the reference, an 18.75% reduction. Its displacement tolerance was 10⁻⁷ with a 24-iteration ceiling and adaptive halving through depth seven. The reference used 10⁻⁸ and 48 iterations.

| Response | Signed difference at largest absolute discrepancy | Magnitude as % of reference peak |
|---|---:|---:|
| Roof X (m) | +3.939 × 10⁻¹⁰ | 0.00003475 |
| Roof Y (m) | −3.149 × 10⁻¹⁰ | 0.00007346 |
| Storey drift ratio X | −5.599 × 10⁻¹¹ | 0.00023445 |
| Storey drift ratio Y | −2.990 × 10⁻¹¹ | 0.00028059 |
| FVD force (kN) | −0.00018656 | 0.00090003 |
| Wall 405 Fz (kN) | −0.00027234 | 0.00000372 |
| Device work (kJ) | −2.424 × 10⁻⁸ | 0.00049566 |

Differences subtract the reference from the trial at the same time and location. The peak free force residual increased from 0.001714 to 0.010402 kN and the peak moment residual from 0.00000345 to 0.00007583 kN·m. Both peak energy gaps were about 0.10301% of peak input. The early window exercised no cutbacks. It cannot establish strong-motion accuracy or elapsed-time savings. The older YX header connections differ, so a matched YX comparison remains unavailable.

The hold summary uses the archived response table, individual progress snapshots and matched XY comparison. See the [committed-state reader](m6_committed_summary.py.md) and [hold monitor](m6_reference_hold.py.md).
