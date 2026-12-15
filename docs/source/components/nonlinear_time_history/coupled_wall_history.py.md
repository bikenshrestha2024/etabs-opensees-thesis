# W42 coupled-wall time-history diagnostic

[Python source](../../../../components/nonlinear_time_history/coupled_wall_history.py) · [Coupling-beam and slab probes](coupling_beam_probe.py.md) · [OpenSees Studio workflow](../../../programs/OPENSEES_STUDIO.md)

## Model and sources

This diagnostic isolates the source W42 bay at Storey 17. It reads ETABS areas 541 and 565 for the two piers and area 831 for the lintel. The source lintel lies at global Y = 12 m, spans X = 14–16 m and extends from Z = 63.1 m to 64.6 m. It is 0.6 m thick. Lower pier cuts are at Z = 60.8 m. The cut fixities are experimental boundary conditions for this local model. The full-building 32 physical supports and 44 wall mesh points are outside this model.

| Model input | Source or calculation |
|---|---|
| Geometry, node and shell IDs, concrete unit weight | Selected Export 5 assembly and configuration, pinned to the source EDB and both JSON SHA-256 values. Storey 17 W42 geometry and shared edges are checked by the existing slab-strip selector. |
| Wall constitutive formulation | Kristijan Kolozvari, Cristián N. López and Leonardo M. Massone (2023), *Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls*, *Engineering Structures* 294, article 116700, formulation section, Eq. (1). `E_SFI_MVLEM_3D` is the four-node element with coupled axial, flexural and in-plane shear response. Each source quad uses five equal-width macrofibers, a numerical discretization choice for this probe. [DOI 10.1016/j.engstruct.2023.116700](https://doi.org/10.1016/j.engstruct.2023.116700) · [OpenSees element and recorder reference](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html) |
| ConcreteCM, SteelMPF and FSAM panel card | Kristijan Kolozvari, Kutay Orakcal and John W. Wallace (2015), *Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading*, PEER Report 2015/12, Appendix B.3, printed pp. 90–91, specimen RW-A15-P10-S78. The existing verified-value register supplies the unconfined web material throughout. Project reinforcement, confinement and wall strength are pending. No DOI for the technical report. [PEER report](https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf) · [Material source set](material_source_sets.py.md) |
| Coupled-wall layout and hinge idealization | Negin A. Tauberg, Kristijan Kolozvari and John W. Wallace (2019), *Ductile Reinforced Concrete Coupled Walls: FEMA P695 Study*, UCLA SEERL 2019/01, §3.1 pp. 49–58, Figs. 3.1 and 3.7. Section 3.2.2, pp. 74–76 and Fig. 3.20 documents coupled-wall validation against the Santhakumar specimen. The explicit lintel variant uses rigid end offsets, elastic flexural segments and nonlinear midspan shear. No DOI for the technical report. [UCLA report](https://www.pankowfoundation.org/site/assets/files/2040/ductile_reinforced_concrete_coupled_walls_-_ucla_final_report_-_july_24_2019.pdf#page=58) |
| Numerical shear hinge backbone and beam flexure | Kyoungyeon Lee (2022), *Seismic Response of Eighteen-story Core Wall Building with Force-limiting Connections and Low-damage Coupling Beams*, UC San Diego, §2.6, p. 57, Fig. 2-19, and pp. 59 and 62, Tables 2-17 and 2-19. The existing W42 beam function uses the tabulated Floor 17 curve from the verified register. Each of the two series springs uses half the original stroke ordinate to keep the original series stiffness. The source and transfer limits are documented in the coupling-beam probe. No DOI for this thesis. [UC San Diego thesis](https://escholarship.org/uc/item/2gk8101w) |
| Gravity and seismic excitation | Only source wall self-weight, lumped equally at the four nodes of each panel, is used for the diagnostic preload and for the nodal translational mass. The complete lintel's weight and source mass nodes are retained in both variants. Gravity is solved and frozen first. The locally registered Kobe Soil C A/B histories are checked against both SHA-256 values. XY uses A on X and B on Y. YX swaps them. The native Path factor is 9.81 m/s² per g. |
| Solver | OpenSeesPy, UmfPack, Newton, Newmark average acceleration and NormDispIncr at 1e-7. The shared interval advance allows same-tolerance retries with alternate algorithms and substeps. An accepted state also has to advance the native clock correctly. The diagnostic omits additional viscous damping. There is no whole-building axial preload or P-Delta claim. |

The reference `PANEL` case leaves the two existing E-SFI lintel quads connected to the pier mesh. The `BEAM` case replaces those two quads with the existing W42 beam and paired Pinching4 springs, retaining both source midpoint nodes as connected mass points. Both cases omit slabs, columns, wall returns, diaphragms, outriggers and other floors. The test asks whether this cut can advance under the two original horizontal records with the specified local inertia and gravity. It does not recreate the forces that the full building applies to the bay.

## Running and reading results

Open **W42 coupled-wall time history** from the converter's OpenSees Studio workbench or the linked case picker in either Studio edition. Select the lintel type, orientation and duration. The desktop uses a 0.005 s analysis step. Choose a working parent folder outside the selected export. Each run has its own output folder and solver log. The linked Analysis case lists and Results viewers display the completed run under the matching source assembly.

For a CLI check, select a complete export that already has the registered Kobe pair linked, and use a fresh output folder for each invocation.

```powershell
python -m components.nonlinear_time_history.coupled_wall_history EXPORT NEW_OUTPUT --representation BEAM --orientation XY --seconds 1 --dt 0.005 --check-only
python -m components.nonlinear_time_history.coupled_wall_history EXPORT NEW_RUN --representation BEAM --orientation XY --seconds 1 --dt 0.005
python -m components.nonlinear_time_history.coupled_wall_history EXPORT NEW_FULL_RUN --representation BEAM --orientation XY --dt 0.005 --publish
```

- `W42_Wall_Diagnostic.json` records the source fingerprints, selected ETABS objects, coordinates, local cuts, nodal gravity loads, frozen gravity balance, solver state, last accepted time and numerical acceptance scope.
- `W42_Wall_History.csv` records excitation, pier top displacements and absolute horizontal accelerations, signed global cut forces, and either the lintel end vertical forces or the two hinge slips and shear forces. The reported pier cut vertical force includes self-weight. The retained local cut nodes are not the project's foundation supports.
- `W42_Wall_Metrics.csv` contains per-channel absolute peaks. A peak in one column need not occur at the same time as another. The viewer exposes the history for simultaneous comparisons.

A failed run keeps its diagnostic receipt and all completed samples in the working folder. A fresh solve is required after failure or process exit. Published results have a verified identity and file hashes on the owning export. An archived experimental or NBC acceptance status is never inferred from numerical convergence.

## Native check on Export 5

On OpenSeesPy 3.8.0, the 1 s smoke for each geometry completed. The four 0.005 s Kobe XY/YX runs then each reached 40.94 s with 8,188 accepted steps and zero failed attempts. Applied local self-weight was 272.919 kN, with maximum gravity closure under 0.001 kN. The largest explicit hinge force was 16.02 kN and the largest spring slip was 0.0342 mm. These demands are below the transferred Lee curve's initial 539 kN yield point and 1.15 mm half-slip ordinate. The isolated test therefore exercised the initial shear response of the beam; project yielding and degradation remain unverified.

Both alternatives converged under these local cuts. The full-building stall remains open because the local test lacks the actual wall interaction forces, slab/diaphragm constraints, overturning axial cycles and calibrated reinforcement state. Replay the original full-building accepted boundary histories at the cut to distinguish demand-transfer effects from a local constitutive or assembly issue.
