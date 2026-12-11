# FVD lot 2 (Tan 2014), 0.5 s Kobe, XY and YX (2026-12-11)

**EXPLORATORY. Not design acceptance, not ETABS equivalence, not device qualification.**

- Model: MESH_04, nonlinear E-SFI-MVLEM-3D walls, PEER 2015/12 literature values, `PHYSICAL_32` support case, dt 0.01 s, Kobe pair, duration 0.5 s.
- Dampers: 20 FVD_MAXWELL diagonals at storey 3 (X 8, Y 12), alpha 1, from [the candidate](../../engineering/proposals/fvd_tan2014_lot2_storey3/README.md). The lot was marked `weight_reviewed` by the thesis author's chat instruction ("assumed verified"), **not** by an independent review, in a scratch copy of the model folder. The repo file stays unsigned.
- Source purity line: `FVD at 1370..1423 <- L116`.

| Orientation | Status | Accepted states | Failed attempts | Wall time |
|---|---|---|---|---|
| XY | TRUNCATED_DIAGNOSTIC | 51 (t = 0.5 s) | 0 | 840 s |
| YX | TRUNCATED_DIAGNOSTIC | 51 (t = 0.5 s) | 0 | 848 s |

`device_qualification_verified` is false. Damper force, stroke and velocity histories were not inspected here; forces of tens of MN per diagonal are expected from the unchecked theoretical Cd. The X-only baseline 0.5 s run also completed (51 states, 0 failed attempts); the earlier first-step wall failure was not reproduced.

Next: review the lot ([TO_BE_REVIEWED](../../TO_BE_REVIEWED/README.md)), inspect damper histories, then the full record via the [hub](../00_NLTHA_WORKFLOW_HUB.md).
