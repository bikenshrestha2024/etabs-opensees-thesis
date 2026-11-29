# Source-bound rigid-end offset sensitivity

The ETABS v23 native assignment table and the saved OpenSees source metadata agreed on the I offset, J offset and rigid fraction for all 1,312 assembled frame object IDs. Of those, 1,200 carry nonzero rigid offsets at fraction 1.0. The native table SHA-256 is `a06991ccf5fd5360e94b7e6040d614176e640e0c479251f394d2ae97ca8ea92e`. The native ETABS reaction target comes from the scoped `1. DL + LL` case in the [gravity replay checkpoint](20261129_AF39D189_NATIVE_GRAVITY_REPLAY.md).

The same existing OpenSeesPy 3.8.0 elastic runtime ran each trial through ten full-gravity increments with 32 physical supports. The identities of the 44 wall mesh points, assembly connectivity, native section modifiers and `1.0D + 1.0L` load factors were held fixed. The NBC 105:2025 Table 5-1 seismic-weight accounting remained independent. For the force-based zero-offset control, the existing runtime element was applied to the compiled no-offset elastic properties on the same frame sections. The experiment ran on source-bound disposable assemblies.

| OpenSees frame formulation | Rigid offsets | Maximum absolute vertical residual (kN) | RMS vertical residual (kN) |
| --- | --- | ---: | ---: |
| Existing Timoshenko replay | Zero | 768.045 | 408.712 |
| Force-based shear control | Zero | 768.053 | 408.711 |
| Force-based shear candidate | Source | 1,104.890 | 558.713 |
| Euler–Bernoulli control | Zero | 775.205 | 409.546 |
| Euler–Bernoulli candidate | Source | 1,122.718 | 567.412 |

Across all five models, the net vertical reaction agreed with ETABS within 7.7 × 10⁻⁹ kN. The maximum pointwise difference between the two zero-offset, shear-flexible OpenSees results was 0.0149 kN. Adding the same native offsets increased the ETABS residual in both controlled formulation pairs. The omitted offsets are a demonstrated conversion gap. Activating the existing implementations does not resolve the pointwise discrepancy, so the production settings were retained.

CSI applies rigid end length to bending and shear, retains full member length for axial and torsional deformations, and reports frame-end forces at the inner face of the offset. Test this same reference point when comparing element forces. [CSI ETABS End Length Offsets](https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Frame/End_Length_Offset.htm)

The next physical discrimination requires an ETABS solution with a verified physical cut or element group, member-end resultants transported to the same reference points, and evidence of internal wall-edge force transfer. Global equilibrium and this sensitivity study do not establish those local equivalences. [CSI ETABS Section Cuts](https://docs.csiamerica.com/help-files/etabs/Menus/Define/Section_Cuts.htm)
