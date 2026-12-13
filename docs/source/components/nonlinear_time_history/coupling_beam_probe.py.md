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

## Building trial, 13 December 2026

[Run settings](building_exploratory.py.md#kobe-xy-w42-trial) · [Substep tolerance](runner_and_gui.py.md#w42-sensitivity-control-in-the-shared-stepper)

Only the Storey 17 W42 bay changes. The full building uses two elastic bending segments and the paired Pinching4 springs described above. Six massless elastic offsets connect top and bottom nodes, including the lower midpoint with original mass. The offsets use the existing candidate's numerical area of 10 m² and inertias of 10 m⁴. Finite stiffness avoids chaining [Transformation constraints](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/constraint/TransformationMethod.html) through diaphragm slaves. This differs from the strip's exact rigid links. The strip reactions above apply to that static test only.

The runtime map replaces AREA:831 panels 110469 and 110470 with beams 9000001–2, springs 9000003–4 and offsets 9500000–5. All 7,000 shell floor elements, the other 3,398 wall panels and the 32 physical support tags remain. Stiffness-proportional Rayleigh damping excludes the springs and offsets. The original lower midpoint receives mass-proportional damping. Review spring slip in metres and J-end vertical shear in kN. The largest absolute shear in the corrected runs was about 89.2 kN, below the first transferred point of 539 kN. The run did not exercise the post-yield envelope.

### Kobe XY, ULS, UmfPack

OpenSeesPy 3.8.0. Fresh runs with the same source model and bidirectional record hashes, 2.5% inherent damping, scale 1 and a 5 ms integration step. Refined windows start at 2.50 s. All values below are Storey 24 absolute X acceleration in m/s². Each run targets only the first 2.605 s of the 40.94 s input. The panel control is an archived result. LS means NewtonLineSearch first from the time shown. The other rows try Newton first.

| Bay | Window step | Base tolerance | LS first from | Rejected attempts | 2.590 s | 2.605 s |
|---|---:|---:|---:|---:|---:|---:|
| Original panels | 5 ms | 1e-6 | — | 19 | −2.21447 | +5.11236 |
| W42 | 5 ms | 1e-6 | — | 7 | +0.29175 | +11.04114 |
| W42 | 5 ms | 1e-5 | — | 0 | −0.41371 | −0.07623 |
| W42 | 5 ms | 1e-6 | 2.565 s | 0 | −0.41447 | −0.07544 |
| W42 | 2.5 ms | 1e-6 | — | 0 | −0.40000 | −0.10253 |
| W42 | 2.5 ms | 1e-5 | — | 0 | −0.39986 | −0.10246 |
| W42 | 1.25 ms | 1e-6 | — | 13 | −0.39582 | failed at 2.592734375 s |
| W42 | 1.25 ms | 1e-6 | 2.590 s | 0 | −0.39582 | −0.10882 |

The original W42 oscillation started on the recovered 2.570 s step, before the first bisection. The quarter-step control developed the same symptom on the recovered 2.59125 s step. Each LS replay matched all horizontal accelerations exactly through the corresponding pre-failure time. Changing the first algorithm preserved the tested tolerance and avoided both failed attempts. This isolates a sensitivity to the solver path. The internal cause of the response after rejection remains unresolved.

The two 2.5 ms trials used active tolerances of 2.5e-7 and 2.5e-6 in the refined window. Their largest difference across all storeys and horizontal axes was 0.002713 m/s². The tighter 2.5 ms and LS 1.25 ms trials shared 543 times (including zero). Maximum differences were 0.025411 m/s², 0.003335 mm translation, 2.97e-7 drift ratio and 18.30 kN shear (rounded up). The 1.25 ms LS trial used 6.25e-8 in the window. Independent velocity, displacement and absolute-acceleration identities checked every accepted step. No smoothing or interpolation was used.

Keep 1e-6 as the comparison basis. The 1e-5 result is a sensitivity check. A stable short window cannot establish accuracy later in the record, YX response, equivalence to ETABS, cyclic calibration or transfer of a verified P-Delta initial state.
