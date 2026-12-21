# M6 inverted V at storey 13 · smaller steps and longer Kobe records

[Source](refined_inverted.py) · [Tests](../../tests/test_refined_inverted.py) · [Sizing and load path](inverted_review.py.md) · [Numerical and physical limitations](opening_462_sources.md)

This check isolates the time step in one subassembly under imposed biaxial motion. It retains the two M6 legs from grid 3–BC, the apex at node 4860 and the original coupled wall openings 462 and 710. The lower supports and prescribed upper floor prevent two-way feedback with adjacent storeys. The 0.30% resultant drift filter is a study window with no acceptance significance.

## Reproduction

From the private One_Metre directory, follow the [native worker instructions](damped_cut.py.md) for both XY and YX. Use each orientation's own damping receipt and a separate destination for every case under `Joint_Review/Consistency/KobeReversal/{group}/{axis}_{divisions}`. Keep the full nonlinear solver settings and existing diagnostic scans enabled. Then use the reviewed checkout on PYTHONPATH.

| Group | Native mode | C per unit in kN/(m/s)^0.4 | Divisions per 10 ms | Report |
|---|---|---:|---|---|
| Corrected | `--common --through 7` | 5,200 shared | 2, 4, 8, 16, 32 | Common_cut |
| Beyond | Historical only | 6,200 archived | 2, 4, 8, 16, 32 | Beyond |
| Inverted | Historical only | 6,200 archived | 8, 16, 32 | Refined_Inverted |

Earlier local analyses used a [duplicate live factor](m6_joint_trial.py.md). The comparison excludes the original Common directory. Corrected runs require the versioned gravity receipt, model digest, matching helper digest and an independent reconstruction of the apex load at every accepted time. At node 4860 sum the vertical beam, slab, damper, inertia and damping terms and subtract the reported residual. This must recover the once-factored applied load within 10⁻⁸ kN, an arithmetic guard. See the [full preload force split](attachment_path.py.md). Archives below retain the legacy 0.09 live factor solely for diagnosis.

```powershell
python -B -m tools.kobe_recovery.refined_inverted --common
python -B -m tools.kobe_recovery.refined_inverted --archive
python -B -m tools.kobe_recovery.refined_inverted --beyond
```

The [reader](refined_inverted.py) writes HTML and JSON under Joint_Review/Consistency/NodePhases. The 3.60 s report requires all six complete histories. Both 7 s reports list incomplete cases separately and compare only adjacent completed resolutions. A changed schedule, history checksum, axis, clock, missing scan, failed local balance or mismatched experiment stops publication. Each report lists the exact input digests. Open the history links for signed forces, accelerations, moments and hot spots.

## Reading a reversal

Use a finer grid on the same motion and compare signed force at common accepted times. For each opening evaluate ΔV = ΔFz,right − m Δaz − ΔD + Δr. The fixed gravity term cancels. Inertia uses the model masses at nodes 16822 and 17029, damping uses the saved local Rayleigh terms and r is the recorded vertical equilibrium residual. Also integrate signed spring shear against slip using every accepted subdivision. An unfinished cycle can retain recoverable work. The [wall check](wall_scan.py.md) associates through-thickness stress changes with incident nodes, distinct from a nodal material response. [Damper replay](force_replay.py.md) integrates measured link rates independently to separate internal device integration error from changes in the imposed and solved motion.

* Applied Technology Council for NIST (2017), [*Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I – General*, NIST GCR 17-917-46v1](https://doi.org/10.6028/NIST.GCR.17-917-46v1), [§§5.2.2.2–5.2.3, pp. 5-6–5-7](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88). Repeat with half the time step. This reference supplies no project-specific kN threshold.
* B. Chalarca, A. Filiatrault and D. Perrone (2022), [*Parametric study and prediction models of the seismic response of single-degree-of-freedom structural systems equipped with Maxwell material fluid viscous dampers*](https://doi.org/10.1016/j.istruc.2022.06.051), Structures 43, pp. 388–406, Eq. 2. The replay borrows the constitutive equation. Both per-leg coefficients and assembly stiffness come from the [M6 schedule](inverted_design.py.md).
* OpenSees [Newmark method](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html) and OpenSeesPy [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) distinguish the global 0.5/0.25 average-acceleration scheme and the local Maxwell integrator.

## Archived 3.60 s comparison with C = 6,200

The smaller step reduces the maximum discrepancy at both openings and legs. Each cell below gives the largest absolute difference between simultaneous signed values during higher drift, followed by the corresponding maximum over **all** shared times. The two maxima can occur at different times.

| Kobe | Step pair (ms) | Higher / total paired times | 462 (kN) | 710 (kN) | Largest leg difference (kN) |
|---|---|---:|---:|---:|---:|
| XY | 1.25 → 0.625 | 270 / 2,881 | 3.55534 / 3.55534 | 2.11165 / 2.69738 | 0.014409 / 0.014409 |
| XY | 0.625 → 0.3125 | 539 / 5,761 | 2.05059 / 2.05059 | 0.35635 / 0.80804 | 0.006103 / 0.010384 |
| YX | 1.25 → 0.625 | 75 / 2,882 | 0.28665 / 2.04714 | 0.00525 / 4.19094 | 0.013126 / 0.026469 |
| YX | 0.625 → 0.3125 | 150 / 5,761 | 0.02019 / 1.26341 | 0.00044 / 1.32540 | 0.003567 / 0.006948 |

At 3.38 s XY, opening 462 shear is 710.78316, 707.22782 and 709.27841 kN in order of refinement. The last change is +2.05059 kN, comprising −0.06144 kN from the right end, +1.06483 kN from subtracting the inertia change, and +1.04720 kN from subtracting the damping change. The residual changes by only 6.12 × 10⁻¹¹ kN. The reversal in the direction of the correction makes extrapolation unreliable. Retain finer-step comparisons and test the damping assumption in the full model. Filtering solely by drift would obscure the 1.32540 kN difference at 710 in YX at 2.521875 s.

Both 0.3125 ms histories completed 11,520 steps without retries, taking 613.22 s XY and 618.92 s YX under concurrent load. Imposed resultant drift peaked at 0.38130% and 0.31530% respectively. Peak absolute vertical apex action reached 494.76 and 540.03 kN. Native force differed from the independent Maxwell replay by at most 1.38 × 10⁻⁹ kN on this grid. The largest local nodal force residual was below 10⁻⁵ kN. Strain and coupling responses were repeatable under same-state reassembly, with wall stress roundoff up to 4.37 × 10⁻¹¹ kPa. These timings include scans, with different concurrent machine loads across refinements. They cannot predict complete tower run times.

These observations cover two openings, 132 wall nodes and one inverted V assembly at storey 13. The remaining openings, core and building require their own high-drift equilibrium, stress consistency, sensitivity and capacity evidence.
