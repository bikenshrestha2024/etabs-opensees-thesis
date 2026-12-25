# Size480 joint and shear review

> Older braces: these results used SHS 400 × 400 × 16. The current common braces are SHS 350 × 350 × 20. [Same checks on the current sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md#same-sections-for-codex-and-claude).

Open [Cages480.html](Cages480.html) locally for 14 rotatable views and [Summary.csv](Summary.csv) for layout totals. See [calculation method and limitations](../../../docs/source/components/nbc105/size480_cages.py.md). This separate research proposal leaves the previously analysed geometry, stiffness, load cases and original cages intact.

| Layout | ULS ESM pier flags | ULS MRSM pier flags | Peak IS ratio | Separate coupling flags | Ends with <10 mm nominal vertical bar clearance |
|---|---:|---:|---:|---:|---:|
| M0 | 66 | 52 | 1.539 | 60 | 86 |
| M1 | 60 | 48 | 1.660 | 60 | 324 |
| M2 | 66 | 52 | 1.540 | 60 | 86 |
| M3 | 68 | 58 | 1.708 | 60 | 384 |
| M4 | 62 | 52 | 1.624 | 52 | 516 |
| M5 | 74 | 60 | 1.743 | 68 | 608 |
| M6 | 64 | 54 | 1.641 | 60 | 284 |

All 460 original pier flags persist in ULS ESM, including the 60 whose largest recorded shear was at SLS. The MRSM set is a subset of the ESM set. No gravity-only exceedance was found. The worst pier is M5 X6, X10–14 m, level 2. Demand is 6,692.5 kN or 3.486 MPa versus 2 MPa. A 42.6% shear reduction at fixed geometry would be required. The 420 coupling comparisons are additional all-state gross-depth screens.

The revised proposal has zero computed beam, column and directional joint strength exceptions. Peak utilization is 0.9949 for beams and 0.9772 for columns. Minimum non-roof column-to-beam ratio is 1.2196. The joint trial found no sampled overlaps in the selected paths, with 60 zero-clearance contacts and 2,288 end records below the 10 mm coordination target. Resolve tolerances and reconcile full bar paths, including couplers, slab mats, column ties, perpendicular cages and opening reinforcement. Review NBC §4.4.2(b) before adopting hook projections.

No beam has space for two full separate lap groups under the adopted exclusions. Avoid laps in yielding regions. Qualify mechanical connectors and plan staggered continuity. The M45 foundation starter trial reserves up to 1,475 mm or 1,799 mm with the yielding sensitivity. These depths address anchorage only. The minimum recorded ULS vertical support reaction is −13,482 kN at M5 support 13. Check foundation uplift and restraint with simultaneous design forces and geotechnical information. Site class alone cannot establish foundation capacity.

These are proposed local details, not construction drawings. The public joint table omits solver node IDs. No NLTHA ran.
