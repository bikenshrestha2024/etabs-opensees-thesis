# coupling_beam_probe.py — Lintel as shell panels versus beam with rigid links

**Python source:** [components/nonlinear_time_history/coupling_beam_probe.py](../../../../components/nonlinear_time_history/coupling_beam_probe.py)
**Current Git blob SHA:** 7bf775a4a76b59f4fe582a7d78f43dcc7857ff2d
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed beyond the elastic checks below.

## Original elastic probe
An isolated, linear-elastic, in-plane one-storey probe of the storey-1 wall line y = 6 m from the V156 export: pier x 6-8 m, opening x 8-10 m, pier x 10-14 m, storey 3.8 m, lintel z 2.3-3.8 m, t = 0.6 m, E = 33.54 GPa, nu = 0.2. The piers are one shell mesh. The lintel is (A) two shell panels with shared nodes, as the repository does now, optionally with an elastic stiffness factor, or (B) an ElasticTimoshenkoBeam between the pier faces tied to the pier-edge nodes with rigidLink('beam'), with a bending factor and a shear factor, or none. It reports roof drift, lateral stiffness and the vertical base reactions of the two piers (the coupling couple). `dispbeam_ignores_shear` shows which element responds to shear stiffness.

## Explicit assumptions and known deficiencies
- No reinforcement, hinge, capacity, damping or nonlinearity. Not a coupling-beam model for acceptance.
- One storey with the lintel top at the loaded level: the real lintel also has wall above it. Absolute numbers are not building values.
- The rigid link constrains the three pier-edge nodes to the beam end, which stiffens the pier edge over the lintel depth. This is the usual practice but it is a modelling choice.
- Bending factor 0.15 (L112, full-scale effective stiffness) is outside the paper's tested ln/h range (2.0-4.0); here ln/h = 1.33. Shear factors are sensitivities, not values.
- The mesh is coarse; results move 5-10 percent with one refinement.

## Results (1000 kN lateral, coarse / refined mesh; stiffness in kN/m)
No lintel 3.41e6 / 3.18e6. Shell lintel, gross: 7.33e6 / 6.74e6; shell lintel x0.15: 5.21e6 / 4.83e6. Beam, gross: 6.87e6 / 6.40e6; beam 0.15 bending, full shear: 5.58e6 / 5.29e6; beam 0.15 bending, shear x0.1: 4.77e6 / 4.53e6. Pier axial couple (kN): shell 292 / 279 gross, 164 / 155 at 0.15; beam 274 / 268 gross, 182 / 183 at 0.15, 97 / 101 with shear x0.1.
Element check (2 m cantilever, 100 kN): dispBeamColumn tip deflection 4.72e-5 m for both aggregated shear stiffnesses (Euler-Bernoulli 4.71e-5); ElasticTimoshenkoBeam 6.62e-5 m (analytic 6.62e-5) and 2.38e-4 m with shear area x0.1.

## Hinge pushover (added)
`run_hinge_pushover(vn_kN)` replaces the lintel by two elastic Timoshenko halves with a mid-span zero-length shear spring (Hysteretic envelope from `components/sections/coupling_beam_hinge.py`: TBI stiffness, Naish Table 5 plastic rotations) and pushes the storey to a roof drift by displacement control. The piers stay elastic, so base shear above lintel yield is not a building result. DisplacementControl failed with the Transformation handler here, so this run uses the Penalty handler (elastic stiffness within about 2 percent of the Transformation case). Vn is an input. Result shape for Vn 1500 and 4000 kN: the hinge force caps at Vn, falls to 0.3 Vn at a plastic rotation near b (0.065 for ratio <= 6), and stays flat at 0.3 Vn beyond. These Vn values are sensitivities, not design capacities.

## Case 3 W42 slab-strip check

Run the opt-in comparison from the repository root using an archived Case 3 model folder and the Kobe run's model-bound material assignment.

~~~powershell
python -m components.nonlinear_time_history.coupling_beam_probe --case3-model STAGED_MODEL_FOLDER --material-assignment KOBE_XY/Research_Material_Assignment_V161.json --output W42_Slab_Transfer.json
~~~

The comparison extracts source wall object 831 in W42 at Storey 17, the adjacent pier meshes, and four original slab cells from areas 153 and 876. The two variants use the same floor mesh, ULS slab stiffness, and archived material card for the piers. The exterior slab strip edges and pier bases are fixed local cuts in both variants. The first variant uses the two existing nonlinear E-SFI wall quads. The second uses two beam-column halves with explicit nonlinear vertical shear at the center. The trial retains the three original slab-edge nodes. Rigid offsets connect the wall and slab edges to the beam axis. The center slab node loads a retained midpoint between two shear springs in series. Each spring has half of the tabulated displacement ordinates. This recovers the original initial shear compliance under equal series force and lets both sides carry the central load without a rigid vertical shunt. Yielding and degradation under unequal spring forces still need component and bay-level validation.

Kyoungyeon Lee, *Seismic Response of Eighteen-story Core Wall Building with Force-limiting Connections and Low-damage Coupling Beams*, UC San Diego, 2022, supplies the node and shear-hinge arrangement in §2.6, p. 57, Fig. 2-19, and the research hinge figures in pp. 59 and 62, Tables 2-17 and 2-19, Floor 17. The source prints an FU/FY formula in Table 2-17 that does not reproduce the point forces in Table 2-19. The probe uses the explicit tabulated force and slip values in kN and mm. It converts mm to m, then halves each slip for the two series springs. The positive branch is mirrored. Cycle-based stiffness degradation is a numerical assumption. Where Table 2-17 gives no deformation or strength degradation, the probe sets those damage coefficients to zero and uses gE=10 as a numerical input. The beam uses the source concrete elastic modulus and project section geometry, with Lee's flexural expression extrapolated to the W42 aspect ratio. Reinforcement, anchorage and axial-restraint evidence are still required for project strength or cyclic acceptance. [Lee's thesis](https://escholarship.org/uc/item/2gk8101w)

Tauberg, Kolozvari and Wallace's *Ductile Reinforced Concrete Coupled Walls: FEMA P695 Study* (2019), §3.1.3, p. 58, Fig. 3.7, supplies the related elastic beam and explicit midspan shear model. For a conventional-detail cyclic comparison with geometry close to W42, see the CB-1 and CB-3 specimen tests in Breña and Ihtiyar (2011), Tables 1–2, pp. 667–668. The beam calibration in this trial remains Lee's specimen transfer. [FEMA P695 report](https://www.acifoundation.org/Portals/12/Files/PDFs/FEMA-P695-Final-Report.pdf) · [Breña and Ihtiyar, DOI 10.1061/(ASCE)ST.1943-541X.0000316](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0000316)

### Native static result

OpenSeesPy 3.8.0, UmfPack, ten equal load increments, NormDispIncr at both 1e-6 and 1e-5. Each increment used one Newton iteration at both tolerances. Six square metres of slab contribute 64.493 kN, including 24.000 kN Live at its full factor. Loads come from the source slab uniform-pressure audit and physical slab self-weight. Only the selected slab loads are included in this transfer test.

| Option | Both pier cuts (kN) | Slab outer cuts (kN) | Central slab-edge downward transfer (kN) | Max absolute force closure error (kN) |
| --- | ---: | ---: | ---: | ---: |
| Existing E-SFI panels | 25.604 | 38.890 | 12.448 | 0.000093 |
| Separate nonlinear shear beam | 22.429 | 42.064 | 2.048 | 0.000444 |

The results match between tolerances for each model. The separate beam carries a smaller share into the piers and shifts transfer toward the wall ends. Global equilibrium and local vertical interface recovery were both checked. This isolates the floor-to-lintel path. Loads outside the selected slab strip, including lintel self-weight, are outside the local test scope. The JSON records source hashes, boundary node tags, individual cut reactions, interface forces and displacements. Independent native ETABS equivalence, project cyclic calibration, and building-level integration are open.
