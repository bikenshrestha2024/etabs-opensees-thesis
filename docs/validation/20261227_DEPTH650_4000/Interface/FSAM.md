# Depth650_4000 | Nonlinear wall subassembly

**Numerical feasibility demonstrated for sixteen small static loads. Earthquake checks remain on hold.** Each fresh first-storey model has the same elastic frames and four elastic coupling beams as the [matched tests](README.md), with the project nonlinear wall and P36 laws. [The common design](../MemberChecks/Common.json) supplies the M45 and Fe550 reinforcement after matching all seven model hashes and release markers.

| Load | Mesh | End strips | K, GN/m | ΔK vs Parent with design lengths | Wall kN | P36 inside wall kN | Object 626 kN |
|---|---|---|---:|---:|---:|---:|---:|
| X | Parent | OnePanel | 26.63536 | -0.081% | 7.33144 | 2.29936 | 0.10840 |
| X | Parent | DesignLength | 26.65703 | +0.000% | 7.33360 | 2.29932 | 0.10846 |
| X | Edges | OnePanel | 27.71956 | +3.986% | 7.84288 | 2.35479 | 0.10474 |
| X | Edges | DesignLength | 27.74133 | +4.068% | 7.84460 | 2.35474 | 0.10485 |
| Y | Parent | OnePanel | 46.34112 | -0.006% | 8.56478 | 2.15824 | 3.05336 |
| Y | Parent | DesignLength | 46.34408 | +0.000% | 8.56488 | 2.15823 | 3.05380 |
| Y | Edges | OnePanel | 46.02924 | -0.679% | 8.57482 | 2.24374 | 2.82811 |
| Y | Edges | DesignLength | 46.03320 | -0.671% | 8.57495 | 2.24375 | 2.82868 |

The X and Y probes apply 10 kN separately at the diaphragm master with no preload. K is load divided by the corresponding displacement. The Edges variant splits the central return at 2.5 m and includes 48 translation links. The Parent variant keeps the unmodified nonlinear wall mesh without those links. OnePanel uses the default single mesh panel at each end. DesignLength uses the bar schedule widths, including 800 mm per end on each 4 m pier. Read effects separately at matched geometry or matched end lengths. The largest relative cut-to-support or support-to-applied error was 6.99e-11. [Raw values](FSAM.csv) · [Input identities](Schedule.json).

The script installs E_SFI_MVLEM_3D with five starting strips, ConcreteCM, SteelMPF and FSAM, all-end confinement, 564 mm concrete and the project's corrected out-of-plane stiffness option. The paired P36 shells use the nonlinear J2 law. The same four node tags are checked in native order. E-SFI returns the top pair in the opposite order to ASDShellQ4. The solve uses Transformation constraints, RCM, UmfPack, Newton and a displacement increment tolerance of 1 × 10⁻¹¹ with 30 iterations allowed. This single-increment test measures near-origin stiffness. It does not validate cyclic composite action, strength, the global runtime or history recorders.

## Shortened storeys

The [eight upper probes](ShortFSAM.csv) apply the same 10 kN forces to the two M0 specimens in the [shortened-storey comparison](ShortStoreys.md). These use the reinforcement at the relevant level, design-length end zones, a 2.30 m lower panel in Edges and artificial restraints at the lower cut. Objects 614 and 379 had the largest absolute changes under Y in the matched elastic probes. The table compares the split mesh against Parent. The largest relative support or cut discrepancy at these levels was 7.86e-10.

| Level | Load | Parent GN/m | Edges GN/m | Change | Object | Parent kN | Edges kN |
|---|---|---:|---:|---:|---|---:|---:|
| 13 | X | 29.74973 | 30.92486 | +3.950% | 614 | 0.10517 | 0.10344 |
| 13 | Y | 50.93894 | 50.36450 | -1.128% | 614 | 2.92747 | 2.68699 |
| 25 | X | 29.63990 | 30.82259 | +3.990% | 379 | 0.10553 | 0.10367 |
| 25 | Y | 49.91729 | 49.37057 | -1.095% | 379 | 2.98595 | 2.73947 |

Across all 16 probes the largest component errors for external and cut equilibrium were 1.29e-08 kN and 2.68e-07 kNm about the global origin. A single confined material law covers each end strip. See [cover and confinement](Projection.md#cover-and-confinement) for the physical limitations.
