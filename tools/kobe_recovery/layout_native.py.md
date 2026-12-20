# Native shared-joint Kobe workers for M0 through M6

Use the [queue](layout_queue.py.md) to retain both existing M6 pilots and schedule the other twelve histories. For isolated checks the following examples start in the private `One_Metre` workspace using the same interpreter and environment. The first command reads all fourteen inputs and runs wall coupons. The optional second command assembles one model and solves gravity in a new preflight directory. It needs a free building slot. Do not start an extra building during a paired solve.

```powershell
python -B -m tools.kobe_recovery.layout_native --check-all
python -B -m tools.kobe_recovery.layout_native M0 XY --preflight
```

The [builder](layout_native_build.py.md) uses the gravity and 96-mode CQC receipts in [shared modal preparation](m6_shared_modal.py.md). Raw model, motion and demand data remain private. Each fresh worker rechecks its own model and demand digests against the startup probe. The matching case uses the registered 4,095 Kobe samples in each horizontal component. XY and YX interchange those two components. No extra spectral factor or time compression is introduced.

## What stays fixed

- Retain full 1D + 1L gravity and separate NBC Table 5-1 seismic weight. The existing conversion convention of 32 physical supports plus 44 transferred mesh points is preserved. This independent one-metre shared-node study uses 32 physical supports and 23 transfer stations. Do not equate its reactions with the archived model.
- The [project cube-grade basis](m6_cube_wall.py.md) uses M45 for the specified unconfined cube grade. It assumes a 36 MPa cylinder peak for web concrete. Confined boundary targets are calculated separately. The 16 monotonic coupon checks cover eight envelopes on both material axes. The assignment audit checks the generic material receipt for the active model, all 3,000 boundary panels and their fitted parameters. The 99.28 MPa archived coupon and earlier 45 MPa cylinder sensitivity stay separate.
- Keep all 4,250 nonlinear wall panels, 14,800 elastic floor shells, 100 shared-node coupling hinges and 925 shared floor contacts. No new mesh reduction, fictitious corner support, rigid joint, strength increase or damping is introduced. Review the [joint cut and assumptions](m6_joint_recovery.py.md) separately.
- Respect the [layout-specific devices](layout_native_build.py.md). M2 and M4 use their workbook coefficients. The selected M6 coefficients differ. Peak differences can include device sizing as well as layout. Device qualification and optimal sizing are unresolved.

## Evidence readout

Fresh M0 through M5 histories go to `Fitted_Kobe/Layouts/<layout>/<orientation>`. M6 uses `Fitted_Kobe/Cube/<orientation>`. `Trial.json` and `Native_Assembly_And_Gravity.json` retain solver controls, source identity, wall parameters and support evidence. The [recorders](layout_native_record.py.md) track gravity and committed substeps. Cross-check the [step log](layout_steps.py.md), roof displacement, support sums, interstorey drift, wall cuts, joint actions, device and spring response and energy. A base-shear versus roof-displacement loop contains inertial and damping effects. Evaluate nonlinear response with component force, deformation, material state and unloading paths.

The private input checks passed for all seven layouts and both directions. A separate native M0 assembly returned 25,500 elements and used about 7 GiB resident memory at assembly. No full response comparison follows from the assembly check. The stopped M6 pilots preserve the original control settings. Check matched time and mesh refinement, boundary conditions, reinforcement, brace stability, actual hardware and constitutive calibration before using results for thesis conclusions.

## Coupling beam interpretation

R. Hamburger, J. Moehle, J. Baker, J. Bray, C. B. Crouse, G. Deierlein, J. Hooper, M. Lew, J. Maffei, S. Mahin, J. Malley, F. Naeim, J. Stewart and J. Wallace (2017), [*Guidelines for Performance-Based Seismic Design of Tall Buildings*, version 2.03](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf#page=79), PEER Report 2017/06, §4.6.5.7, PDF p. 79, distinguish the reinforcement details and the contribution of a monolithic slab. A numerical check on a spring cannot establish the actual diagonal or longitudinal reinforcement, the anchorage, the share of flexure carried by the slab, or the coupling beam’s failure mode. Check those items against the drawings and test evidence before inferring member capacity. The current comparison retains the existing research hinge law.

## Rechecking free wall reactions after the solver commits

The [corner test](m6_joint_tangent.py.md) examines tensile softening at the wall intersection. A separate [inertia diagnostic](m6_joint_inertia.py.md) found a second issue. At 0.8325 s of the prescribed cycle, the mixed solver residual was 8.07e−7. Reassembling reactions at unchanged displacement produced a −55.63 kN residual at node 3967 in Y. The stress of an outer concrete layer in element 106048 changed by 1.79 MPa at unchanged strain. This observation is local to the test.

In OpenSees v3.8.0 [ShellMITC4.cpp, lines 1192–1214](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1192-L1214) reforms the resisting vector. [Line 1604](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1604) sets the section trial deformation again. The [plane stress law, lines 208–231](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L208-L231) computes a strain increment from committed state. Its [plastic and damage branches](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L377-L464) can depend on that increment. A solver residual alone therefore supplies incomplete evidence about later recorded forces.

Fresh histories read [nodeReaction](https://openseespydoc.readthedocs.io/en/latest/src/nodeReaction.html) immediately after the existing recorder has called [reactions with dynamic effects](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html). This avoids a second full force assembly. The audit covers free nodes of the wall shells, Timoshenko halves and zero-length springs. It excludes entire nodes with fixed, retained or constrained degrees of freedom because those reactions can include support or transfer forces. It cannot verify constraint forces at excluded junctions. The subsystem spring checks and transformed-equation monitor remain separate.

`Wall_Balance.csv` retains signed peak components, owning nodes and DOFs for each positive step. The new worker stops for research review if a component exceeds 0.01 kN or 0.01 kN·m. This diagnostic uses the numerical value of the existing solver residual cap for a component screen. It is not a code acceptance limit. A failed sample may already be present in raw files. Only use the prefix through the last published accepted clock. Earlier M6 workers started without this file and cannot be certified retrospectively from their solver norm.

Before publishing a completed worker record, `verify_wall_balance` checks the declared component limit in `Trial.json` and matches every wall entry to the time in `Committed_Iterations.csv`. The wall node count must remain constant and each force and moment must be finite and within the screen. The recorded state count includes one additional gravity sample. The queue repeats this verification when reading a completed case. Missing, truncated or mistimed evidence blocks completion. The original pilot histories remain available for partial review.
