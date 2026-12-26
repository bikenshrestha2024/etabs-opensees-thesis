# Mock oral examination

[Contents](README.md) · [Evidence card](09_EVIDENCE_CARD.md)

Practise each answer in 20 seconds. Have a colleague stop you after the first sentence and ask for a figure, a clause or a run ID.

## Mechanics and models

**1. Why add an outrigger to an existing core?**
It mobilizes a tension–compression couple in perimeter columns to resist overturning. Sketch the lever arm and trace both axial forces to the foundations. Show the resulting increase in local transfer forces as well as any drift reduction.

**2. Is M0 the independent 25% frame?**
M0 still contains the concrete core. The independent frame exercise needs its own resistance model, gravity load path, second-order check and design shear target.

**3. What does M4 isolate relative to M2?**
It adds the steel belt at 13 while keeping the same 20 device positions. The added mass and redistributed pin motion influence the comparison.

**4. If M6 wins, can you attribute the result to the roof location?**
M6 also doubles the device count relative to M4. Test a fixed device budget at alternative elevations to separate the effects.

**5. Why two column sizes in a uniform comparison?**
Uniformity means the same physical column receives the same section across alternative layouts. Colour the model by actual assignment and compare element schedules.

**6. Why replace the shell spandrel with a beam?**
An explicit shear-flexible beam gives interpretable end actions and rotation for a short link. Verify the interface arms against a local model. Check for parallel shell stiffness, duplicate mass and artificial fixity at jambs.

**7. How do you choose a mesh?**
Refine around openings and transfer zones. Compare period, global drift, integrated cut shear, equilibrium and end rotations. A corner stress spike alone can increase with refinement.

## Calculations and design

**8. Can ESM passing prove the 95 m building adequate?**
The ULS method restrictions in NBC §3.2 matter. Use ESM here for reference and comparison. Demonstrate the governing dynamic analysis and other applicable checks separately.

**9. Why might MRSM shear rise after scaling while drift stays unchanged?**
NBC §7.5 applies the minimum base shear adjustment to force quantities. Keep the displacement branch and its applicable amplification separate. Show raw and scaled values.

**10. Can you obtain a design base reaction by adding all peak supports?**
Individual peaks need not occur together. Sum compatible reactions before modal combination, or sum signed support histories at each time step before taking the peak.

**11. Why distinguish initial P–Δ and drift stability?**
The initial gravity and lateral combination is a specified analysis state. A drift stability index interrogates the response. Keep their load factors separate and check for repeated amplification.

**12. Why does strengthening beam steel create shear flags?**
Developing a larger probable end moment increases equilibrium shear and may raise joint demand. Recalculate the hierarchy, joint forces, anchorage and links for the final cage.

**13. Does a plate solve the short pier?**
It changes stiffness and force sharing. The 2 m by 0.6 m geometric ratio remains 3.33. A separate, documented classification or geometry decision is needed.

**14. How could the steel share go up yet the RC demand worsen?**
A stiffer composite wall can attract a larger total shear. Compare signed RC and plate components on the same cut, load case and model revision.

**15. Can you ignore Annex B because most of the tower is concrete?**
Identify the steel subsystem and its actual role in resisting earthquake forces. Show the separate brace and adjoining-member review. A formal applicability decision must accompany any exclusion.

**16. Can the diagonal cage resist simultaneous compression?**
Show equilibrium with the actual bar angle and coincident axial force, shear and moment. Separate the NBC diagonal requirement from the research interaction assumption. Check available length, confinement and interference.

## Nonlinear evidence

**17. Why could a damper increase floor acceleration?**
The device changes the rate and timing of force transfer. Higher modes or concentrated transfer forces can increase local acceleration even where peak relative displacement falls.

**18. Is multiplying a half-intensity response by two valid?**
Yielding, unloading, stiffness degradation and the fractional velocity exponent break proportionality. Use the required input intensity and solve the system again.

**19. How do you distinguish a failed solution from collapse?**
Inspect the last stable state, force residuals and step history. Repeat with smaller steps and a verified algorithm. Report unresolved records and the physical instability evidence independently.

**20. Why rotate XY to YX?**
The two structural axes differ. Swapping components probes orientation sensitivity. Preserve timing and signs and label the transformation. Two orientations of a pair remain one earthquake observation.

**21. What would establish a faster solver is equivalent?**
Use identical inputs on the same machine, repeated timings and matched completed duration. Compare history shapes, critical peaks, residuals, energy and governing members with tolerances set in advance.

**22. How would you calibrate pinching?**
Fit unloading, reloading, strength loss and loop area against matching cyclic tests. Reserve independent cycles or specimens for validation. Report sensitivity if the data cannot identify the parameters uniquely.

**23. How do you prove output coverage?**
Reconcile active tags against recorder manifests, then parse the files for expected components, times and units. Demonstrate one member traced from physical ID to a signed force and check that it enters the resultant once.

**24. Why include BRBs later?**
A yielding core offers displacement-dependent dissipation and different residual deformation and maintenance demands. Compare identical locations, calibrated devices, costs and matched input pairs. Report it as a future study until analysed.

**25. What result could change your conclusion?**
A governing infeasible member, a stroke exceedance, a sensitivity to record choice or a change in ranking after adding plate mass could reverse the preferred scheme. State the conditions that would cause you to reject it.
