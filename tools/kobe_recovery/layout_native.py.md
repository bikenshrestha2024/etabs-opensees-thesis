# Native shared-joint Kobe workers for M0 through M6

## Selected inverted V study

A bounded M6 run can capture all-node response repeatability and its
terminal structural tangent. Add `--terminal-audit` to the control. Add
`--terminal-audit --upper-arm-release` to rebuild the release sensitivity.
Choose the same interval count and orientation for both. The output roots
end in `_UpperArmControl` or `_ReleasedUpperArm`. Start both from their own
gravity states. See [the midpoint experiment](phase_release.py.md) and the
[all-node channels](nodal_refresh.py.md).

Each new M6 inverted V run also writes `Apex4860.csv`. After the normal
reaction evaluation, record X/Z translations (m) and velocities (m/s) at
1204, 1208 and 4860. Columns ending in RZ_kN mean **vertical reaction**
(DOF 3). Check the signed vertical component of each basic force against
the upper end action. The net applied vertical load has opposite sign.
The three dynamic reaction checks use the existing residual limit and never
release a partial record. See [the comparison](interface_review.py.md).

For a new M2, M4 or M6 inverted V history use the [native attachment adapter](layout_native_inverted.py.md) and the [pinned isolated runtime](wall_runtime.py.md). The source model and coupling reference remain the registered parents. Each run installs the selected legs before the fresh gravity analysis. The original queue and commands without `--inverted` retain the earlier assignments for reproducibility.

```powershell
python @runtime layout_native --inverted --check-all
python @runtime layout_native --inverted M2 XY --preflight
python @runtime layout_native --inverted M2 XY --pilot-steps 3
python @runtime layout_native --inverted M2 XY
```

The first command checks the three damped layouts and both assignments. The second runs gravity and the damping calibration. The third checks a short transient prefix. The final command requests the complete record. Use the corresponding layout and orientation for each run and the existing building slot controls. The separate output root is `Fitted_Kobe/Inverted`. Bounded pilots use `Verification/<runtime digest>/Adaptive_<intervals>` or `Half_<intervals>`. Preflights and complete runs use `Research/<runtime digest>`. Within those roots the existing layout paths apply. Each target must be new. Inspect the trial type `INVERTED_V_RESEARCH`, selection digest, native connectivity and recorded time coverage. Source checks and short prefixes cannot establish full-record response.

## Earlier layout runs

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

## Bounded M6 verification

Use `python -B -m tools.kobe_recovery.layout_native M6 XY --pilot-steps 12` for a 0.12 s control. Repeat for YX. Prefix lengths count original 10 ms intervals. To sample at most 5 ms per solve, add `--pilot-half`. The source pair is verified in full before both accelerations are sampled from zero through the requested knot with unchanged scaling. Diagnostics keep every adaptive subdivision. The last time, number of source intervals, recorder clocks and wall reactions must agree. The status must be `BOUNDED SOLVER COMPLETE` with `full_record=false`.

[Isolated research builds](wall_runtime.py.md) take the same arguments after `layout_native`. Outputs stay under `Fitted_Kobe/Verification/<binary SHA256 or Original>/<Adaptive or Half>_<count>/Cube`. Each pilot starts fresh at gravity. A different path under `Research` separates full-length experimental histories. The original queue cannot combine pilots with full rows. A short quiet interval checks software and timing only. A matched higher-drift comparison requires stations that include the critical reversals. Review [spring action checks](layout_native_record.py.md) and [load paths](layout_transfer.py.md) separately.

M6 records the six signed reaction components at 3967 and checks cached stress and strain vectors for all 112 adjacent shell layers at every positive commit. The first observation precedes energy sampling. The second follows dynamic reaction assembly. The additional columns in `Wall_Balance.csv` identify the largest change. The repeatability check requires identical strain and a stress difference no greater than 10⁻⁷ kPa, a numerical diagnostic selected to expose the [previous 1,791.801 kPa jump](m6_joint_reform.py.md). This is separate from force and moment screens. The original 0.12 s control has the free-wall envelope only.

## All connections and both short tower controls

New workers additionally use the [assembly scan](assembly_scan.py.md) at gravity and every accepted positive step. Trial.json records this requirement. Old trials without this evidence stay historical. The isolated runtime audit, sequence diagnostics and [live monitor](stress_tab.py.md) remain separate from full-history dispatch.

In the verification dataset the two 0.12 s corrected pilots reproduced the original control at all source knots for 18 response channels in both orientations with no retries. The corrected pilots ran individually in 93.03 and 91.84 dynamic seconds. Earlier concurrent workers took 121.69 and 122.28 s. The schedule differs, so this comparison cannot isolate a solver speedup. Two planned 5 ms solves per interval over the first 0.06 s took 142.83 and 106.77 s. Absolute roof differences stayed below 0.00038 mm over these quiet knots. The largest FVD velocity difference was 0.0000115 m/s against a very small reference. No conclusion on strong motion follows.

A full scan from the 0.02 s pilot stopped after gravity during duplicate OpenMP initialization. Fresh processes with sequential MKL completed 0.03 s in each orientation. Dynamic time was 26.45 s XY and 23.75 s YX. All 18 response channels matched the longer corrected pilots at the three common nonzero times in each direction. Across eight scans including gravity the wall and coupling changes were zero. The 3,900 free stations had maximum dynamic force component below 8 × 10⁻¹⁰ kN. Wall and coupling checks took about 2.69 and 2.56 s including gravity. The full scan adds overhead. Earlier [high-drift grid dependence](m6_joint_inertia.py.md) still prevents qualification for the 14 full Kobe histories.
