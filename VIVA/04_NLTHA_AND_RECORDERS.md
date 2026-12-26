# How to defend a nonlinear time history

[Contents](README.md) · [Reference register](08_REFERENCES.md) · [Evidence card](09_EVIDENCE_CARD.md)

## What the solver advances

For uniform horizontal support acceleration in relative coordinates,

$$M\ddot u+C\dot u+f_{int}(u,\dot u,z,P)+B F_d=-Mr_x a_{gx}-Mr_y a_{gy}.$$

The internal variables $z$ store cyclic history. The gravity state $P$ changes equilibrium through geometric effects. $B$ maps device axial forces into nodal coordinates. If the FVD belongs to the internal resisting vector, omit the separate device term. Adding both counts the same force twice.

**Three different analyses.** The elastic time history in NBC §8 retains linear constitutive behaviour. A nonlinear damper on an otherwise elastic tower already introduces nonlinearity, but cannot demonstrate RC ductility. A building NLTHA under §9.3 needs credible post-elastic mechanisms, stiffness and strength change, pinching where significant, P–Delta and appropriate torsional response. Show the actual selected materials and parameters in the run receipt.

## Ground motion checks in the order I would present them

1. **Selection.** Explain magnitude, distance, mechanism, site conditions and hazard compatibility. The [Soil C register](../docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md) labels Gorkha, Landers, Northridge, Kobe, Kocaeli and Chi-Chi near-field and Hector Mine and Loma Prieta far-field. These are project classifications. Do not infer pulse content from the label.
2. **Identity.** Check original and matched A/B file hashes, units, first/last sample, sampling interval and orientation. Investigate Gorkha's 120 s original versus 322.94 s matched duration and the Loma Prieta sample-count discrepancy. Document endpoint treatment before analysis. Never silently discard or pad a sample.
3. **Target.** Under NBC §9.3.2.2 the nonlinear scaling target uses $C(T)/\Omega_u$. Evaluate between $T_n$ and $\sqrt{R_\mu}\,T_1$. For each direction determine the mode reaching 90% mass and its period. Repeat for the plated model. A change in stiffness can move the target window.
4. **Scaling.** Review original candidate factors, 0.33 to 3, and the smaller common factor for each orthogonal pair. Already matched project records in g use an extra spectral multiplier of 1.0. Convert g to m/s² once using 9.81. This conversion does not establish the original matching history. A final PGA ratio cannot recover it.
5. **Application.** Run both simultaneous horizontal components. XY assigns A to X and B to Y. YX swaps them. Preserve both signs and the common clock. The full eight-pair plan is 16 histories per layout per limit state, 112 over seven layouts or 224 for both states. The count describes planned coverage only.
6. **Duration and step.** Under §9.3.2.4, $\Delta t\le\min(\Delta t_{record},T_1/100,T_n,0.01\text{ s})$. With illustrative 0.005 s, 2.4 s and 0.14 s, the minimum is 0.005 s. Subdivision may be needed for sharp hysteretic events. Report the actual final committed time and any omitted tail. A short window cannot provide full-record peak or residual response.
7. **Statistics.** NBC §9.3.3 on printed p. 47 specifies maximum for fewer than seven and average for more than seven. The text leaves exactly seven unclear. Plan for eight complete pairs. Retain orientation-specific values and state how the two orientations become one event statistic. An envelope per event followed by a mean of eight is a conservative study convention where declared. Do not quietly average only converged records.

## Defend numerical quality

* Establish gravity, reactions and initial state before the first excitation step. Inspect axial load, initial drift and unbalanced force. Explain any static load held during the transient.
* Show the time integrator, its coefficients, solution algorithm, test type, tolerance, maximum iterations and fallback log. Krylov–Newton accelerates iterative equilibrium. It supplies no new physical damping law. Compare against the same input, time step, state and tolerances before claiming a speed gain.
* Report peak drift and its timing, residual drift at a defined rest interval, absolute floor acceleration, wall shear, hinge rotation, device stroke, force and dissipated energy using the reference and a finer step. Show absolute differences for near-zero quantities. Check the whole response curve when a few similar peaks hide phase errors.
* Select viscous damping for the undamped structural portion using the actual modes. With Rayleigh damping, $\xi_j=a_0/(2\omega_j)+a_1\omega_j/2$ for compatible modal stiffness. Plot the damping curve at the higher modes. Account explicitly for hysteretic and device work. Audit artificial damping forces in rigid links and softened elements.
* A failed nonlinear step leaves a partial trajectory. Preserve the log, identify the last committed state, restore a verified state or rebuild and replay. Keep partial output outside the accepted event set.

## Recorder plan and duplicate checks

Use this table as a **coverage test** against the live recorder manifest. It specifies evidence to request, without claiming that every element supports every channel.

| Entity | Minimum evidence | Typical mistake |
|---|---|---|
| Every physical node | Tag, coordinates, connected objects, six applicable displacement components, velocities, relative accelerations and known input clock | Counting diaphragm slave mass twice or hiding restrained channels |
| Foundations and constraints | All physical reactions and moments, applied loads, retained/constrained DOFs, constraint transfer diagnostics | Adding multipoint constraint forces to foundation resultants a second time |
| Beams and columns | Both end vectors in one declared local convention, section station, $N,V_y,V_z,T,M_y,M_z$, deformation and any plastic rotations | Adding opposite cuts of one member |
| Confined core, cover and steel | Actual material tag, section location and fibre coordinates, stress and strain histories at critical extreme fibres and bars | Requesting fibre response from an elastic member or labelling a cover fibre as core |
| Conventional braces and ribs | Leg-end action, axial shortening and drift, cyclic response, buckling indicators, connection and apex forces | Treating a gross-section rib as an independently recorded plate local buckle |
| FVD and future BRB | Pin displacements projected on the axis, relative velocity, axial force, work, cycle count and material state where supported | Keeping the removed conventional host active |
| Wall and steel plate | Panel local axes, membrane forces and bending resultants, corner forces, steel and RC components, pier cuts at both ends and openings | Combining independent peaks or summing shell resultants as if already integrated forces |
| Coupling beams | Left and right actions, centre deformation, chord rotation, hinge response, wall face transfer | Counting both beam halves and the original header shells |
| Slabs, diaphragms and openings | Shell forces per unit length, moments, diaphragm transfers, local edge demand and re-entrant corner convergence | Interpreting a peak singular nodal value as a finite design force |

For OpenSees UniformExcitation, reconstruct absolute translational acceleration at each time from relative acceleration plus the applied support acceleration in that direction. A recorder already adding the time series needs no second addition. Do not add two independent maxima.

**Minimal audit algorithm**

1. Join the physical object map to the solver inventory. Split elements may share a parent. Each physical action has one primary recovery route per cut. Preserve constraint and transfer tags in separate diagnostic groups.
2. Form unique keys from run, domain, layout, event, orientation, state, entity tag, station or end, component, coordinate frame and committed time. Use a separate namespace for node and element tags. Require zero duplicate keys.
3. Compare requested, supported, recorded and omitted channels. Missing files, nonfinite values, missing time intervals or unexplained zero traces require investigation. A physically absent device is N/A.
4. For a pier, sum signed nodal forces on one face, transform to common axes and transport moments with $\mathbf M_O=\sum(\mathbf M_i+\mathbf r_i\times\mathbf F_i)$. Check against an independent section cut. Track corner links separately.
5. Compare the number of samples with the committed time base. A 0.02 s output interval can miss a peak in a 0.005 s analysis. Keep full-step extrema with timestamps and concurrent vectors even if a smaller time-series export is needed for plotting.

**Question to ask yourself**
If the residual wall force is calculated as $V_{total}(t)-V_{plate}(t)$, what else is in the first channel? In the earlier M1 diagnostic, the residual included connecting links. Calling it pure concrete stress would overstate the evidence. See the [signed-force audit](../components/nbc105/r90_plate_audit.py).
