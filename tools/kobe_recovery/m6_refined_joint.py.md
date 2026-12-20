# Nonlinear quadrature control

Use the staged One_Metre directory with its RevisionDriver and the same solver environment as [the original cut](m6_joint215.py.md). Run `python <tools>/m6_refined_joint.py --division 1` and repeat in separate processes with `--division 2`, `--division 2 --stations` and `--division 1 --split 2`. Output names are unique and existing runs are protected.

This updates the earlier local equal-corner proxy for trapezoids. The script integrates floor gravity and translational mass using the horizontal bilinear map. It splits rectangular wall mass and axial line load by tributary area and length, reuses parent sections and leaves header weight at the actual stations. Total mass, load and first moments must remain unchanged after subdivision. Loads on the wall cut are still estimates. The original local patch, the new diagnostic and the building have different restraints.

At the 2.8375 s target the coarse cut recorded 49 retries and a peak free translational residual of 104.34 kN. Its half-step replay hit the gross-force guard at 2.2575 s. Refined continuous/station cases exhausted 64 rejections at 2.4000/2.40384 s. A recorded terminal row on a gross-force stop is invalid. Total dynamic reaction includes gravity and damping, so the recorded incident force plus inertia alone does not represent residual equilibrium. See [comparison](m6_opening_study.md).

## Local step and tolerance study

Use `--division 1 --clock 0.01 1e-7 24` on the original shared mesh. The optional `--cpu` selects an index in the available Windows affinity list. The local trial writes a fresh Step_Trials/Joint_* directory with Transfer.csv and Review.json. Compare both columns on the intersection of accepted times and normalize the largest signed difference by the reference peak on that intersection. Compare free equilibrium at every step as well. See [six trials](m6_direct_trial.py.md).
