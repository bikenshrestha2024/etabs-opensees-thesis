# Selection and sensitivity

[Source](diagonal_select.py) · [Run instructions](diagonal_screen.py.md) · [Trial hardware assumptions](layout_sizing.py.md) · [Load transfer references](nodal_sources.md)

First rank the 24 non-crossing whole-bay trials per damped layout by largest centre drift across 16 histories, then by mean drift and device force. The nominal grid is 4,500, 5,000 and 5,471 kN/(m/s)^0.4 per device. Include the original crossed reference at 5,471. Retest the leading eligible alternative at 115%, 85% and nominal C. The integration comparison uses maximum substeps of 2.5 and 1.25 ms and a 0.5% relative discrepancy guard on the [kernel](layout_kernel.py.md) peak outputs. This does not bound error in every local action.

At each trial use the larger of peak force and 1.15 times nominal C times the maximum piston speed raised to 0.4. Check across all three property sets, including the fastest low-C case. Add 10 mm to maximum absolute piston travel. Project screening limits are 3,000 kN per device and 125 mm one-way travel. These are assumptions to check with a manufacturer. [Twin devices](nodal_sources.md) transfer both forces to their shared connections.

| Model | Retained trial | C per device | Worst centre drift | Force bound per device | Travel with allowance |
|---|---|---:|---:|---:|---:|
| M2 | TwinIn | 5,000 | 0.9421% | 2,838.3 kN | 53.04 mm |
| M4 | TwinIn | 5,471 | 0.8791% | 2,859.3 kN | 48.12 mm |
| M6 | TwinIn | 5,471 | 0.8250% | 2,881.1 kN | 43.72 mm |

In M2, TwinYX at 5,471 reached 2,941.6 kN in the property runs but the speed envelope gave 3,006.4 kN. In M6 a common pin could take 5,762.3 kN under the conservative sum. Crossed and inward-pair peak drifts are close. Selection does not establish superiority in a nonlinear tower. [Midpoint cases](chevron_screen.py.md) were evaluated separately.

Check/ contains rankings, event envelopes, per-device files and the retained Kobe XY and YX time histories. Selected/ holds the candidate schedule, sources and ordered attempts. Partial attempts are disqualified. The [private review](nodal_review.py.md) rechecks the chosen pair and reports the bounds.

The [shared envelope and rating functions](diagonal_rating.py.md) also verify the [selected inverted V study](inverted_design.py.md). The earlier noncrossing diagonal search remains available for comparison.
