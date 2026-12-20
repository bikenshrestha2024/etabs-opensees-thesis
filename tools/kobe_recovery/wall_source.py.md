# Research trial for the plane stress concrete update

The [437-step point reconstruction](wall_point.py.md) and [native single-element test](wall_replay.py.md) isolate the jump in the [wall cut](m6_joint_reform.py.md). A prescribed strain history cannot predict a free junction's motion. Check the surrounding elements again after rebuilding.

## Why a branch matters

The reviewed [OpenSees implementation, lines 377–438](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L377-L438) tests a reduction of the effective stress. When neither reduced driver passes its current threshold, the implementation discards the plastic increment and uses the original stress. The reduced drivers still govern that first damage update. A zero increment at the next evaluation computes the drivers from the original stress. The damaged stress can then change at fixed total strain. In the captured step the compressive driver fell from 26,948.561 to 11,307.529 kPa against a 24,777.003 kPa threshold.

The proposed change restores both drivers only in this discarded branch. The [derivative calculation, lines 807–853](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L807-L853) follows the same positive multiplier condition as the stress calculation. This avoids dividing by the zero sentinel. This is a project hypothesis. It leaves the damage curves, plastic parameter, wall cards, mesh and convergence limits intact. A change to damage timing can still change the load path, peak strains and convergence. The branch switch can remain nonsmooth.

R. Faria, J. Oliver and M. Cervera, [“A strain-based plastic viscous-damage model for massive concrete structures”](https://cervera.rmee.upc.edu/papers/1998-IJSS-strain-based.pdf#page=7), *International Journal of Solids and Structures* 35(14), 1533–1558 (1998), [DOI 10.1016/S0020-7683(97)00119-4](https://doi.org/10.1016/S0020-7683(97)00119-4), p. 1539, Eqs. 25–27, describes the plastic flow assumption and the role of β. The paper's Fig. 4, p. 1547 is a different concrete example. The paper supplies no project M45 test or implementation patch. The [OpenSees manual §3.1.9.28](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) specifies the argument order. Its four defaults are software defaults. Use the project's separate fitted cards and native coupon checks.

## Rebuild

The [Windows workflow](../../.github/workflows/wall-research.yml) applies [wall_source.py](wall_source.py) to a disposable checkout of the pinned revision. Both upstream revision and original material blob must match. It builds and smoke tests a separate binary and logs the source, Python module and Intel DLL hashes. Retention is one day. The [runtime guide](wall_runtime.py.md) covers isolation. No project inputs enter the build.

Build recipe adapted from the [upstream Windows job](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/.github/workflows/build_cmake.yml). Only the research branch and the two listed build inputs trigger this job. Review upstream license and Intel installer terms before reproducing it.

## Verified build and replay

[Windows build 50649359582](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/50649359582) completed on 20 December 2026 from [the pinned patch commit](https://github.com/bikenshrestha2024/etabs-opensees-thesis/commit/b8d4ee15bd76745494e84b3dab688fe716ecac50). Both Tcl and Python smoke tests passed. Each hash below is SHA-256. Verify new builds against their own trusted receipts because compilation metadata can change.

| File | Verified digest |
|---|---|
| Patched source | `93d948175067382c2d5a82452e588da2e6f9ea4e5a57f51b65ff37c32cc7ae55` |
| Temporary archive | `7267af7eaceca17b2c51d03bf901a908859ae287dc0a6080138a4fd6038407a6` |
| opensees.pyd | `0aff93502de3e195f645072e44391fbe7ac596e6fcddf3634f06fff080d23397` |
| libiomp5md.dll | `999e2141f7e6c20e7b5fc78b0e0a47aaf40e219f611e77d2423bbd4f0aaabd7e` |

The separately loaded extension matched the restored predictor within 1.82 × 10⁻¹¹ kPa over the 437 measured strain states and both holds. Neither hold altered the stress. The direct quad strain getter still returned zeros. The [single-element test](wall_replay.py.md) therefore reconstructs imposed strains from independently checked displacements.

Both orderings in the [reassembled joint test](m6_joint_reform.py.md) reached 0.8325 s after the same prescribed increments. The surrounding structure could move. The final in-plane stress at the original integration point was −26.458 MPa in the X direction, compared with −26.407 MPa for the imposed point history. Different strains explain why these two should be checked separately.

| At 0.8325 s | Original solver | Research build |
|---|---:|---:|
| Layer vectors changed on first reassembly out of 112 | 1 | 0 |
| Absolute stress change at fixed strain (MPa) | 1.791801 | 0 |
| Node 3967 Y imbalance (kN) | −55.6331 | +2.73 × 10⁻¹² |
| Node 3967 Z imbalance (kN) | +32.0501 | −1.59 × 10⁻¹² |

The largest free force component in the rebuilt cut at that instant was 9.69 × 10⁻⁹ kN. The end force and moment checks were 9.09 × 10⁻¹³ kN and 1.91 × 10⁻¹⁴ kN·m. The originally failing station now balances. See [the full reversal test](m6_joint_inertia.py.md) for limits on extrapolating this observation.
