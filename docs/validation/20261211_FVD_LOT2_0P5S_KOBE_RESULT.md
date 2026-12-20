# FVD lot 2 (Tan 2014), 0.5 s Kobe, XY and YX (2026-12-11)

**EXPLORATORY. Not design acceptance, not ETABS equivalence, not device qualification.**

- Model: MESH_04, nonlinear E-SFI-MVLEM-3D walls, PEER 2015/12 literature values, `PHYSICAL_32` support case, dt 0.01 s, Kobe pair, duration 0.5 s.
- Dampers: 20 FVD_MAXWELL diagonals at storey 3 (X 8, Y 12), alpha 1, from [the candidate](../../engineering/proposals/fvd_tan2014_lot2_storey3/README.md). The lot was marked `weight_reviewed` by the thesis author's chat instruction ("assumed verified"), **not** by an independent review, in a scratch copy of the model folder. The repo file stays unsigned.
- Source purity line: `FVD at 1370..1423 <- L116`.

| Orientation | Status | Accepted states | Failed attempts | Wall time |
|---|---|---|---|---|
| XY | TRUNCATED_DIAGNOSTIC | 51 (t = 0.5 s) | 0 | 840 s |
| YX | TRUNCATED_DIAGNOSTIC | 51 (t = 0.5 s) | 0 | 848 s |

`device_qualification_verified` is false. Damper force, stroke and velocity histories were not inspected here; forces of tens of MN per diagonal are expected from the unchecked theoretical Cd. A baseline XY-orientation run with both components active also completed 0.5 s (51 states, 0 failed attempts). It is not an X-only excitation test, so the earlier first-step wall failure is still untested.

Next: review the lot ([review package, archived](../../archive/review_packages/20261211_TO_BE_REVIEWED/README.md)), inspect damper histories, then the full record via the [hub](../00_NLTHA_WORKFLOW_HUB.md).

## Damper histories inspected (2026-12-11)
Source: `Device_Accepted_Step_History.csv` and `Device_Demand_Summary.csv` of each orientation (20 devices x 51 samples). Per-device peaks: [DEVICE_PEAKS.json](20261211_FVD_LOT2_0P5S_DEVICE_PEAKS.json).

| | XY | YX |
|---|---|---|
| Max device force | 74.9 kN (frame 1381) | 59.8 kN (frame 1391) |
| Max relative velocity | 5.5e-4 m/s | 5.3e-4 m/s |
| Max relative displacement | 0.19 mm | 0.16 mm |
| Non-finite values | 0 | 0 |
| Stroke ratio vs L158 reference | at most 2.1e-4 | same order |
| Maxwell energy residual | at most 2.3e-7 kN m | same order |

Reading:
- The dampers barely moved in this window. The first 0.5 s of the X record peaks at only 0.006 g (the record peaks at about 0.27 g near 4.7 s), so velocities are about 0.5 mm/s against the roughly 0.1 m/s that the theoretical Cd was sized for. **This run does not test the damper at design demand.** My earlier remark about tens of MN per diagonal applies at that design velocity, not here.
- Force is mostly spring-like: F is about K x u (468,000 kN/m x 0.19 mm is about 87 kN against 75 kN recorded), well below Cd x v (about 400 kN). That fits a Maxwell element (damper in series with the brace stiffness) at very low frequency content.
- Signed force-velocity work is positive for all 20 devices (energy absorbed), and the model energy residual is negligible.
- Sign and axis convention is `UNVERIFIED`, `energy_sign_approved` is false, and all histories are `DEMAND_ONLY` (no qualification). Fatigue was not requested.

Conclusion: the FVD elements are wired, finite and energetically consistent. Nothing yet shows damper performance. That needs the strong-motion part of the record (a full run, or a window around the peak, for example 2 to 10 s).
