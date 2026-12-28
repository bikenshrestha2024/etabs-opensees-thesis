# Shortened storeys at the outrigger and cap

**The two 3.80 m storeys remain sensitive to wall connectivity.** Eight isolated elastic solves use the brace-free M0 model. They test the local geometry and preserve the differences in beam sections between levels 13 and 25. They cannot establish truss reactions, member capacity or building drift.

| Upper level | Load | Edges GN/m | Parent GN/m | Change | Wall object with largest absolute shift | Edges kN | Parent kN |
|---|---|---:|---:|---:|---|---:|---:|
| 13 | X | 24.1440 | 23.4712 | -2.787% | 496 | 75.69 | 64.97 |
| 13 | Y | 31.3328 | 31.8144 | +1.537% | 614 | 210.04 | 245.62 |
| 25 | X | 24.0905 | 23.4181 | -2.791% | 355 | 75.82 | 65.07 |
| 25 | Y | 30.3756 | 30.8192 | +1.460% | 379 | 216.57 | 253.32 |

Each specimen retains the actual 18 columns, 132 beam segments, 280 floor panels, four coupling beams and upper diaphragm. Level 13 has ten 1,150 mm deep frame beams. Level 25 has none. Both use a 1,500 mm coupling beam depth. The Edges mesh applies 48 translation links and eight splits at 2.30 m above the cut. Parent keeps the unsplit panels and omits these links. Both use the same elastic laws as the [first-storey comparison](README.md). All eight cases start from zero load.

The base of each specimen is a section cut at level 12 (48.0 m) or 24 (95.8 m). The diagnostic fixes only the 32 unique nodes matching the plan positions and restraint flags of the physical foundation supports. These are artificial cut restraints. The tower still has its original foundations. Each top diaphragm receives a separate 1,000 kN force in X or Y. The largest relative support-to-load or cut-to-support residual was 1.62e-13. The signed object forces include the P36 web.

[Forces, gaps and checks](ShortStoreys.csv) and [source identity](ShortStoreys.json). Reproduce with the project Python environment and `python -B ../outputs/Depth650_4000/Interface/upper.py` from the repository root.
