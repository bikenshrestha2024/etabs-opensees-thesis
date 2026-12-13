# coupling_beam_probe.py — Lintel as shell panels versus beam with rigid links

**Python source:** [components/nonlinear_time_history/coupling_beam_probe.py](../../../../components/nonlinear_time_history/coupling_beam_probe.py)
**Current Git blob SHA:** 7bf775a4a76b59f4fe582a7d78f43dcc7857ff2d
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed beyond the elastic checks below.

## What this file currently implements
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
