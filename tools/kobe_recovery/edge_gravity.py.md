# Gravity checks for the proposed core edge beams

Run [the serial workflow](README.md#saved-edge-beam-gravity-option) in a fresh output directory. Each worker loads one source-bound variant, saves a new V118 data/config pair, reopens it through the Studio reader, builds a first-order elastic OpenSeesPy domain and runs five static load states in kN–m–s. Solver time here represents static load application. A failure writes a traceback and leaves an incomplete attempt for inspection.

Use the complete bundle. The source connectivity and original extraction files establish parent provenance. The assembled model, element map, Base_Transfer.json and Devices.json define the actual variant. A standalone model file does not include the runtime constraints or Maxwell replacements. Each variant retains 25 in-plane [rigid diaphragms](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html), the 100 coupling replacements and 400 top transfer stations. The parent modal grid retains 32 foundation supports. The 23 intermediate stations on restrained lines are tied to zero displacement. Their reactions are distributed to the line endpoints using the transposed displacement operators. The archived 44-point discretization is not mandatory for this remesh.

The worker uses the same project ULS elastic stiffness as the modal trial. Gravity applies full dead and live loads. Other states isolate gross self-weight, only the added weight, slab plus floor loads, and the configured preload with 30% live load. Mass factors stay unchanged. The three damped layouts keep the source diagonal weight allowance after Maxwell replacement. Added equipment mass is unknown. Static device force must be negligible.

[OpenSeesPy reactions](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html) are recalculated before each read. Each storey cut sums the lower [element resisting forces](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) across a plane 0.01 mm above the lower floor. First-storey cuts exclude direct base loads. Interior edge nodes balance applied vertical load with shell and beam forces. End nodes also include wall and other member forces. The two beam end forces must recover interior applied load plus net slab transfer. End joint loads are excluded from that sum. The checks use absolute numerical limits of 0.0001 kN and 0.01 kN·m for global equilibrium and 0.0001 kN for the local vertical checks. These are numerical checks only.

## Export 5 run on OpenSeesPy 3.8.0

| Layout | FVDs | Gross self-weight (kN) | 1D + 1L reaction (kN) | Seismic preload (kN) |
|---|---:|---:|---:|---:|
| M0 | 0 | 212237.937 | 322337.937 | 288737.937 |
| M1 | 0 | 212466.644 | 322566.644 | 288966.644 |
| M2 | 20 | 212466.644 | 322566.644 | 288966.644 |
| M3 | 0 | 212878.316 | 322978.316 | 289378.316 |
| M4 | 20 | 212878.316 | 322978.316 | 289378.316 |
| M5 | 0 | 213518.695 | 323618.695 | 290018.695 |
| M6 | 40 | 213518.695 | 323618.695 | 290018.695 |

All 35 cases balanced. Maximum absolute vertical errors were 1.89e-7 kN globally, 8.18e-8 kN at a storey cut and 2.38e-9 kN at an edge joint (upper bounds). The slab-only load was 128986.7124 kN. Columns carried 55.89–57.83% at the foundation. The wall lines carried the remainder.

All model and device hashes are in the private receipts. The revised geometry has no source EDB counterpart. Native ETABS equivalence, independently validated support distribution, member capacities and nonlinear acceptance remain unverified. The solver did not read live ETABS or modify the earthquake queue.
