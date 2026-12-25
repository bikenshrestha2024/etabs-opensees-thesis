# Size480 reinforcement and elastic stability review

> Older braces: these results used SHS 400 × 400 × 16. The current common braces are SHS 350 × 350 × 20. [Same checks on the current sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md#same-sections-for-codex-and-claude).

Open [Detail480.html](Detail480.html) locally or read [Summary.csv](Summary.csv) on GitHub. The [method, references, assumptions and rerun instructions](../../../docs/source/components/nbc105/size480_detail.py.md) describe what is covered.

The study retains Size480 and the previously analysed mesh. It uses the saved gravity, ESM and MRSM actions with fresh direct OpenSeesPy independent frame solves. The model is unchanged. Use the proposal separately from the source schedules.

| Check | Outcome |
|---|---|
| Former wall support gaps | 488 of 1,750 end records lacked a linked pier confinement detail. All now have a proposed cage. |
| Boundary reinforcement | Four M6 ends in the pier table had 4.021% steel, within 6% and above the 4% practical target. The shared schedule peaks at 3.351%, with 10 D32 at these boundaries. |
| Wall use | Maximum 0.9948 across 1,575 rows. The separate IS 16700 §8.5.8 comparison retains 460 shear flags. |
| Anchorage | 1,500 beam ends in the common schedule. Minimum nominal beam-to-wall clearance 11.5 mm in the tested row. |
| M2 column 985 | 36 D25 to 32 D32, interaction 0.9974 to 0.6285. Same change for 960, 1010 and 1035 in M2 and all four in M0. |
| Joint checks | 6,300 directional rows. Minimum non-roof column-to-beam strength ratio 1.2196. Include proposed transverse steel where needed. |
| Independent frame | Minimum elastic sway factor 7.0832 in M5. Maximum θ is 0.1636 for NBC and 0.2065 for the separate IS initial-load trials. Peak elastic amplification 1.168. |

A full 8-bar split trial raised M0 beam 542 to 1.018. The adopted trial splits only selected crowded lines and recomputes capacity using actual layer areas. Maximum beam use is 0.9800. Column use peaks at 0.9772. The compact public joint table omits solver node IDs. The local report retains them.

**Open engineering checks** include combined wall actions, coordinated 3D cage geometry, anchorage bends, development and splices, placement tolerances, slab steel and foundations. The IS shear flags have not been resolved by confinement. The elastic factor does not predict nonlinear collapse. This report cannot authorize construction or certify full compliance.
