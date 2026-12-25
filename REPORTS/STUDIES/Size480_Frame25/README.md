# Size480 independent moment frames

> Older braces: these results used SHS 400 × 400 × 16. The current common braces are SHS 350 × 350 × 20. [Same checks on the current sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md#same-sections-for-codex-and-claude).

**None of the seven saved reinforcement schedules clears the 25% strength screen.** Beam axial force, flexure and torsion interaction governs in both directions. The full-building checks and the Annex B sensitivity answer different questions.

| Layout | 25% X (kN) | 25% Y (kN) | X peak | Y peak | Beams over 1 of 500 | Columns over 1 of 450 | Governing beam |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 6219.63 | 6312.30 | 1.236 | 1.458 | 168 | 0 | 692 |
| M1 | 6658.83 | 6316.55 | 1.316 | 1.695 | 250 | 0 | 342 |
| M2 | 6224.70 | 6320.02 | 1.237 | 1.460 | 168 | 0 | 692 |
| M3 | 6832.73 | 6324.21 | 1.344 | 1.633 | 264 | 0 | 341 |
| M4 | 6529.29 | 6327.68 | 1.291 | 1.424 | 230 | 0 | 818 |
| M5 | 6963.15 | 6336.12 | 1.366 | 1.637 | 284 | 0 | 269 |
| M6 | 6591.61 | 6343.06 | 1.302 | 1.430 | 240 | 0 | 638 |

For M1 beam 342, START zone, top bars, the equivalent moment demand was 1,255.2 kN·m and the available resistance was 740.5 kN·m. The governing pair was `ESM_ULS_E_Y_PM_PARALLEL_YEplus`. The ESM prefix identifies the original combination from which the gravity term was recovered. The earthquake term uses independent frame actions.

[Summary and hashes](Summary.csv) · [All 28 equilibrium checks](Balance.csv) · [20,300 member checks](Members.csv) · [Local dashboard](Frame25.html) · [Method and instructions](../../../docs/source/components/nbc105/frame_quarter.py.md)

The column and shear results cover the actions screened. Joint strength, capacity-design forces, detailing, collectors, and second-order behaviour need separate verification. Maintain Size480 as the reference. Any reinforcement revision should envelope both independent and intact demands and trigger new joint and capacity-design checks.
